import subprocess, random, re
import numpy as np
import json
import networkx as nx
import docker


# 根据upf_node_info的拓扑，和权重计算路径
class Router:
    # TODO: 参数是self，src，desc， weight[]，1. 根据权重，给出最优路径 2. 给出所有路径集（跳数排序） 3.随机给定路径
    def __init__(self, NODE_INFO_FILE, weights: dict = None) -> None:
        self.graph = nx.Graph()  # 无向图
        with open(NODE_INFO_FILE, 'r') as file:
            self.node_info = json.load(file)
        for i in range(0, len(self.node_info)):
            edge_info = self.node_info[i]
            self.graph.add_edge(edge_info["start_id"], edge_info["end_id"], weight=1)
            self.graph.edges[edge_info["start_id"], edge_info["end_id"]]["delay"] = edge_info["delay"]
            self.graph.edges[edge_info["end_id"], edge_info["start_id"]]["delay"] = edge_info["delay"]
        if weights is not None:
            self.update_graph_weight(weight_map=weights)

    def update_graph_weight(self, weight_map: dict):
        # weight-map: {(start_id,end_id)->weight}
        for edge in weight_map.keys():
            self.graph.edges[edge[0], edge[1]]["weight"] = weight_map[edge]

    def get_shortest_path(self, src, dest):
        # 参数是对应的upf编号，与NODE_INFO_FILE编号一致,按照graph的weight排序
        return nx.dijkstra_path(self.graph, src, dest)

    def get_all_paths(self, src, dest):
        # 获取 src, dest之间的所有简单路径
        return nx.all_simple_paths(self.graph, src, dest)

    def get_random_path(self, src, dest):
        paths = list(nx.shortest_simple_paths(self.graph, src, dest))
        index = random.randint(0, len(paths) - 1)
        return paths[index]

    def get_ecmp_path(self, src, dest):
        # 有点问题
        paths = list(nx.shortest_simple_paths(self.graph, src, dest))
        path_list = []
        len1 = len(paths[0])
        path_list.append(paths[0])
        for index in range(1, len(paths)):
            if len(paths[index]) <= len1 + 1:
                path_list.append(paths[index])
            else:
                break
        index = random.randint(0, len(path_list) - 1)
        return paths[index]

class Monitor:
    # TODO: 获取各个docker之间的时延和tx\rx
    def __init__(self) -> None:
        self.client = docker.from_env()
        # 这里设置一些普通的参数常量,比如特定的语句
        pass

    def getDelay(self, container_name, src_ip: str, dest_ip: str, times: int = 5) -> float:
        container = self.client.containers.get(container_name)
        cmd = "ping " + dest_ip + " -I " + src_ip + " -i 0.1 -c " + str(times)
        res = container.exec_run(cmd)
        # 通过ping命令获取时延
        if res.exit_code != 0:
            print("获取时延失败！请检查docker命令")
            # 超时惩罚
            avg_delay = 10000
            return float(avg_delay)
        temp: list = res.output.decode("utf-8").split("/")
        avg_delay = temp[len(temp) - 3]
        print("link delay (RTT) = " + avg_delay)
        return float(avg_delay)

    def getRx(self, container_name):
        container = self.client.containers.get(container_name)
        res = container.exec_run("cat /sys/class/net/eth0/statistics/rx_bytes")
        if res.exit_code != 0:
            print("获取RX失败！请检查docker命令")
            return None
        # print("Rx = " + res.output.decode("utf-8"))
        return int(res.output.decode("utf-8"))

    def getTx(self, container_name):
        container = self.client.containers.get(container_name)
        res = container.exec_run("cat /sys/class/net/eth0/statistics/tx_bytes")
        if res.exit_code != 0:
            print("获取TX失败！请检查docker命令")
            return None
        # print("Tx = " + res.output.decode("utf-8"))
        return int(res.output.decode("utf-8"))

    def getTotalRateByIftop(self, container_name):
        container = self.client.containers.get(container_name)
        res = container.exec_run("iftop -i eth0 -t -s 1 -L 0")
        if res.exit_code != 0:
            print("调用iftop失败，请检查docker命令")
            return None
        temp = res.output.decode("utf-8")
        pattern1 = re.compile(r"Total send and receive rate:(.+?)[KM*?]b")
        temp = pattern1.findall(temp)[0].split(" ")[-1]  # 输出结果Total send and receive rate: 79.8Mb -> 79.8
        return float(temp)



# 调用各个docker里面的gtp5gnl-link/tunnel实现对应的功能
class Excutor:
    def __init__(self) -> None:
        self.client = docker.from_env()
        # 这里设置一些普通的参数常量,比如特定的语句
        pass

    def modify_gtp5g_tunnel(self, container_name: str, operator: str, PFM: str, interface_name: str, seid: str, id: str,
                            option: str) -> int:
        # 不对option和其他的进行进一步校验
        container = self.client.containers.get(container_name)
        cmd = "./gtp5g-tunnel " + operator + PFM + interface_name + seid + id + option
        res = container.exec_run(cmd)
        return res.exit_code

    def modify_gtp5g_tunnel_by_cmd(self, container_name: str, cmd: str) -> int:
        container = self.client.containers.get(container_name)
        cmd = "./gtp5g-tunnel " + cmd
        res = container.exec_run(cmd)
        return res.exit_code

    def get_id_list(self, container_name: str, role_name:str = "pdr") -> []:
        container = self.client.containers.get(container_name)
        cmd = "./gtp5g-tunnel list " + role_name
        res = container.exec_run(cmd).output.decode()
        pattern = re.compile(r'\"ID\": \d+,')
        substr = pattern.findall(res)
        ids = []
        pattern = re.compile(r'\d+')
        for ID in substr:
            ids.extend(pattern.findall(ID))
        return ids

    def get_far_id_list(self, container_name: str) -> []:
        return self.get_id_list(container_name, "far")

    def get_pdr_id_list(self, container_name: str) -> []:
        return self.get_id_list(container_name, "pdr")

import time
import numpy as np
import subprocess
import requests, json
import utills
import Aco

UPF_NODE_INFO_FILE_PATH = "./upf_node_info.json"
SCRIPTS_PATH = "../free5gc/"
START_IP = "60.60.0.1"
START_TEID = 18
GTP5G_DEV = "gtp5glink"
RAN_IP = "172.16.3.2"
UPF_IP_PREFIX = "172.16.3"
DN_IP = "60.60.1.10"
DN_CIDR = "60.60.1.0/24"
UE_CIDR = "60.60.0.0/24"
UPF_MAX_BANDWIDTH = [100.0, 5.0, 12.0, 5.0, 12.0, 8.0, 10.0, 6.0, 10.0, 8.0, 2.0, 100.0]

# 蚁群算法超参
MAX_STEP = 30
ANT_NUM = 20
ALPHA = 0.6
BETA = 0.4
RHO = 0.3
Q = 100
MU = 0.2

# 运行时参数
IPERF_TIME = "200s"
IPERF_BW = "1M"


class Gtp5gNLEnv:
    def __init__(self) -> None:
        self.ENV = 'GTP5G'

        # 初始化各种工具
        self.router = utills.Router(UPF_NODE_INFO_FILE_PATH)
        self.monitor = utills.Monitor()
        self.excutor = utills.Excutor()
        # 一个数据结构记录对饮的每一个session的,ip,teid这些参数{upf_name/ran_name->{"PDR":[], "FAR":[]}},两层map的形式, PDR和FAR一一对应
        self.ip_map = dict()
        self.next_ue_ip = START_IP
        self.next_teid = START_TEID

        self.src = 1
        self.dest = 12
        self.iperf_ue_count = 0

        # 初始化获取图的各个节点的最大带宽
        for i in range(1, 12 + 1):
            self.router.graph.nodes[i]["MAX_BW"] = UPF_MAX_BANDWIDTH[i - 1]
        # 在启动docker的时候，对应docker上已经有对应的dev了
        client = self.excutor.client
        container = client.containers.get("upf12")
        cmd = "ip addr add " + DN_IP + "/24 dev lo"
        container.exec_run(cmd)
        # dn->ue routing
        container.exec_run("ip r add " + UE_CIDR + " dev " + GTP5G_DEV)
        # ran->dn routing
        container = client.containers.get("ran")
        container.exec_run("ip r add " + DN_CIDR + " dev " + GTP5G_DEV)

    # 每一次调度的算法：启动一个新的会话连接然后使用，获取当前网路的状态信息，然后用蚁群算法进行计算，最后得出结果
    def step(self, curr_bw):
        # 获取各条链路的时延和端口带宽
        # 使用获取带宽和ping获取时延
        for i in range(1, 12 + 1):
            rx1 = self.monitor.getRx("upf" + str(i))
            tx1 = self.monitor.getTx("upf" + str(i))
            time.sleep(1)
            rx2 = self.monitor.getRx("upf" + str(i))
            tx2 = self.monitor.getTx("upf" + str(i))
            bw = (float(tx2 + rx2) - float(tx1 + rx1)) / 1.0
            self.router.graph.nodes[i]["bw"] = bw * 8 / 1000000.0  # 转换为Mbps
        # 获取各个链路时延
        for edge in self.router.graph.edges:
            src = edge[0]
            dest = edge[1]
            if src < 10 and dest < 10:
                delay = self.monitor.getDelay("upf" + str(src), src_ip="172.16.3.20" + str(src),
                                          dest_ip="172.16.3.20" + str(dest))
            elif src >= 10 and dest < 10:
                delay = self.monitor.getDelay("upf" + str(src), src_ip="172.16.3.2" + str(src),
                                              dest_ip="172.16.3.20" + str(dest))
            elif src < 10 and dest >= 10:
                delay = self.monitor.getDelay("upf" + str(src), src_ip="172.16.3.20" + str(src),
                                              dest_ip="172.16.3.2" + str(dest))
            elif src >= 10 and dest >= 10:
                delay = self.monitor.getDelay("upf" + str(src), src_ip="172.16.3.2" + str(src),
                                              dest_ip="172.16.3.2" + str(dest))

            self.router.graph[src][dest]["delay"] = delay

        aco_agent = Aco.ACO(max_step=MAX_STEP, ant_num=ANT_NUM, alpha=ALPHA, beta=BETA,
                            rho=RHO, q=Q, mu=MU, graph=self.router.graph, src=1, dest=12)

        # ACO算法
        path = aco_agent.ant_colony_optimization()

        # 最短路径算法
        # path = self.router.get_shortest_path(src=self.src, dest=self.dest)

        #ECMP算法
        # path = self.router.get_ecmp_path(src=self.src, dest=self.dest)


        print("--------------------------------------------------------------------------------------------")
        print("ue ip = " + self.next_ue_ip + ": path = " + str(path))
        print("--------------------------------------------------------------------------------------------")

        # 新建一个pdu session会话，然后使用iperf进行发包、收包

        ue_ip = self.next_ue_ip
        # 将ue_ip放在localhost上
        self.excutor.client.containers.get("ran").exec_run("ip addr add " + ue_ip + " dev lo")
        self.next_ue_ip = self.ip_increase(self.next_ue_ip)
        # upf1是ran接入的upf，upf12是dn接入的upf，seid固定为0
        # 设置ran的参数
        if "ran" not in self.ip_map:
            self.ip_map["ran"] = dict()
        session_info: dict = self.ip_map["ran"]
        next_pdr_id = 1
        next_far_id = 1
        if "PDR" in session_info:
            next_pdr_id = len(session_info["PDR"]) + 1
            next_far_id = next_pdr_id
        downlink_pdr_cmd = "add pdr " + \
                           GTP5G_DEV + " " + \
                           str(next_pdr_id) + " --pcd 1 --hdr-rm 0 --ue-ipv4 " + \
                           ue_ip + " --f-teid " + str(self.next_teid) + " " + RAN_IP + \
                           " --far-id " + str(next_far_id)
        downlink_input_teid = self.next_teid
        downlink_far_cmd = "add far " + GTP5G_DEV + " " + str(next_far_id) + " --action 2 "
        self.next_teid += 1
        next_pdr_id += 1
        next_far_id += 1
        uplink_pdr_cmd = "add pdr " + \
                         GTP5G_DEV + " " + \
                         str(next_pdr_id) + " --pcd 2 --ue-ipv4 " + ue_ip + \
                         " --far-id " + str(next_far_id)  # + \
        # " --gtpu-src-ip " + RAN_IP
        uplink_far_cmd = "add far " + \
                         GTP5G_DEV + " " + \
                         str(next_far_id) + " --action 2 --hdr-creation 0 " + \
                         str(self.next_teid) + " " + self.get_UPF_ip(1) + " 2152"
        uplink_output_teid = self.next_teid
        self.next_teid += 1
        if "PDR" in session_info:
            session_info["PDR"].append(downlink_pdr_cmd)
            session_info["PDR"].append(uplink_pdr_cmd)
        else:
            session_info["PDR"] = [downlink_pdr_cmd, uplink_pdr_cmd]
        if "FAR" in session_info:
            session_info["FAR"].append(downlink_far_cmd)
            session_info["FAR"].append(uplink_far_cmd)
        else:
            session_info["FAR"] = [downlink_far_cmd, uplink_far_cmd]
        self.excutor.modify_gtp5g_tunnel_by_cmd("ran", downlink_pdr_cmd)
        self.excutor.modify_gtp5g_tunnel_by_cmd("ran", uplink_pdr_cmd)
        self.excutor.modify_gtp5g_tunnel_by_cmd("ran", downlink_far_cmd)
        self.excutor.modify_gtp5g_tunnel_by_cmd("ran", uplink_far_cmd)
        # 设置upf1~11的PDR和FAR
        for i in range(0, len(path) - 1):
            upf_name = "upf" + str(path[i])
            if upf_name not in self.ip_map:
                self.ip_map[upf_name] = dict()
            session_info: dict = self.ip_map[upf_name]
            next_pdr_id = 1
            next_far_id = 1
            if "PDR" in session_info:
                next_pdr_id = len(session_info["PDR"]) + 1
                next_far_id = next_pdr_id
            downlink_pdr_cmd = "add pdr " + \
                               GTP5G_DEV + " " + \
                               str(next_pdr_id) + " --pcd 1 --hdr-rm 0 " + \
                               " --f-teid " + str(self.next_teid) + " " + self.get_UPF_ip(path[i]) + \
                               " --far-id " + str(next_far_id)  # + \
            # " --gtpu-src-ip " + self.get_UPF_ip(path[i])
            if i == 0:
                downlink_far_ip = RAN_IP
            else:
                downlink_far_ip = self.get_UPF_ip(path[i - 1])
            downlink_output_teid = downlink_input_teid
            downlink_far_cmd = "add far " + \
                               GTP5G_DEV + " " + \
                               str(next_far_id) + " --action 2 --hdr-creation 0 " + \
                               str(downlink_output_teid) + " " + downlink_far_ip + " 2152"
            downlink_input_teid = self.next_teid
            next_pdr_id += 1
            next_far_id += 1
            self.next_teid += 1
            uplink_input_teid = uplink_output_teid
            uplink_pdr_cmd = "add pdr " + \
                             GTP5G_DEV + " " + \
                             str(next_pdr_id) + " --pcd 2 --hdr-rm 0 --ue-ipv4 " + ue_ip + \
                             " --f-teid " + str(uplink_input_teid) + " " + self.get_UPF_ip(path[i]) + \
                             " --far-id " + str(next_far_id)  # + \
            # " --gtpu-src-ip " + self.get_UPF_ip(path[i])
            uplink_far_cmd = "add far " + \
                             GTP5G_DEV + " " + \
                             str(next_far_id) + " --action 2 --hdr-creation 0 " + \
                             str(self.next_teid) + " " + self.get_UPF_ip(path[i + 1]) + " 2152"
            uplink_output_teid = self.next_teid
            self.next_teid += 1
            if "PDR" in session_info:
                session_info["PDR"].append(downlink_pdr_cmd)
                session_info["PDR"].append(uplink_pdr_cmd)
            else:
                session_info["PDR"] = [downlink_pdr_cmd, uplink_pdr_cmd]
            if "FAR" in session_info:
                session_info["FAR"].append(downlink_far_cmd)
                session_info["FAR"].append(uplink_far_cmd)
            else:
                session_info["FAR"] = [downlink_far_cmd, uplink_far_cmd]
            self.excutor.modify_gtp5g_tunnel_by_cmd(upf_name, downlink_pdr_cmd)
            self.excutor.modify_gtp5g_tunnel_by_cmd(upf_name, uplink_pdr_cmd)
            self.excutor.modify_gtp5g_tunnel_by_cmd(upf_name, downlink_far_cmd)
            self.excutor.modify_gtp5g_tunnel_by_cmd(upf_name, uplink_far_cmd)

        # 设置upf12的参数
        if "upf12" not in self.ip_map:
            self.ip_map["upf12"] = dict()
        session_info: dict = self.ip_map["upf12"]
        next_pdr_id = 1
        next_far_id = 1
        if "PDR" in session_info:
            next_pdr_id = len(session_info["PDR"]) + 1
            next_far_id = next_pdr_id
        downlink_pdr_cmd = "add pdr " + \
                           GTP5G_DEV + " " + \
                           str(next_pdr_id) + " --pcd 1 --ue-ipv4 " + \
                           ue_ip + \
                           " --far-id " + str(next_far_id)  # + \
        # " --gtpu-src-ip " + self.get_UPF_ip(12)
        downlink_far_cmd = "add far " + GTP5G_DEV + " " + str(next_far_id) + " --action 2" + " --hdr-creation 0 " + \
                           str(downlink_input_teid) + " " + self.get_UPF_ip(path[len(path) - 2]) + " 2152"
        next_pdr_id += 1
        next_far_id += 1
        uplink_pdr_cmd = "add pdr " + \
                         GTP5G_DEV + " " + \
                         str(next_pdr_id) + " --pcd 2 --hdr-rm 0 --ue-ipv4 " + ue_ip + \
                         " --f-teid " + str(uplink_output_teid) + " " + self.get_UPF_ip(12) + \
                         " --far-id " + str(next_far_id)
        uplink_far_cmd = "add far " + \
                         GTP5G_DEV + " " + \
                         str(next_far_id) + " --action 2"
        if "PDR" in session_info:
            session_info["PDR"].append(downlink_pdr_cmd)
            session_info["PDR"].append(uplink_pdr_cmd)
        else:
            session_info["PDR"] = [downlink_pdr_cmd, uplink_pdr_cmd]
        if "FAR" in session_info:
            session_info["FAR"].append(downlink_far_cmd)
            session_info["FAR"].append(uplink_far_cmd)
        else:
            session_info["FAR"] = [downlink_far_cmd, uplink_far_cmd]
        self.excutor.modify_gtp5g_tunnel_by_cmd("upf12", downlink_pdr_cmd)
        self.excutor.modify_gtp5g_tunnel_by_cmd("upf12", uplink_pdr_cmd)
        self.excutor.modify_gtp5g_tunnel_by_cmd("upf12", downlink_far_cmd)
        self.excutor.modify_gtp5g_tunnel_by_cmd("upf12", uplink_far_cmd)

        # 启动iperf进行发包
        self.iperf_ue_count += 1
        client = self.excutor.client
        container = client.containers.get("ran")
        # cmd = "iperf -c " + DN_IP + " -p 500" + str((self.iperf_ue_count + 1) / 2) + " -B " + ue_ip + " -t " + IPERF_TIME + " -i 1 -u -b " + \
        #       IPERF_BW + " -l 700 >/dev/null "
        cmd = "iperf -c " + DN_IP + " -p 500" + str(self.iperf_ue_count - 1) + " -B " + ue_ip + " -t " + IPERF_TIME + " -i 1 -u -b " + \
              curr_bw + " -l 700 >/dev/null "
        container.exec_run(cmd, detach=True)

        return 0

    # ipv4地址自加1
    def ip_increase(self, ip):
        ip_list = ip.split(".")
        for i in range(len(ip_list) - 1, -1, -1):
            if int(ip_list[i]) < 255:
                ip_list[i] = str(int(ip_list[i]) + 1)
                return '.'.join(ip_list)
            else:
                ip_list[i] = '0'

    # 组合成upf的ip地址
    def get_UPF_ip(self, upf_id: int):
        if upf_id < 10:
            return UPF_IP_PREFIX + ".20" + str(upf_id)
        else:
            return UPF_IP_PREFIX + ".2" + str(upf_id)

    # 工具函数，执行对应的filename脚本
    def exec(self, fileName):
        output = subprocess.run(["bash", SCRIPTS_PATH + fileName])
        if output.returncode != 0:
            return -1
        return 0

    # 重置整个环境，测试结果清空，不删除每个docker的tunnel
    def reset(self):
        self.ip_map = dict()
        self.next_ue_ip = START_IP
        self.next_teid = START_TEID

        # 重新安装gtp5g
        # res = subprocess.run("../free5gc/reset_gtp5g.sh")
        # if res.returncode != 0:
        #     print("reinstall gtp5g error")

        # 对gtp5gnl的环境的重置
        client = self.excutor.client
        # for ran
        container = client.containers.get("ran")
        res = container.exec_run("killall -9 iperf")
        far_ids = self.excutor.get_far_id_list("ran")
        for i in far_ids:
            res = container.exec_run("./gtp5g-tunnel delete far gtp5glink " + str(i))
        pdr_ids = self.excutor.get_pdr_id_list("ran")
        for i in pdr_ids:
            res = container.exec_run("./gtp5g-tunnel delete pdr gtp5glink " + str(i))
        # res = container.exec_run("killall -9 gtp5g-link")
        # res = container.exec_run("ip link del " + GTP5G_DEV)
        # res = container.exec_run("./tools/gtp5g-link add " + GTP5G_DEV + " --ran ", detach=True)
        # res = container.exec_run("sleep 0.1")
        # for iupf
        for ID in range(1, 12):
            container_name = "upf" + str(ID)
            container = client.containers.get(container_name)
            far_ids = self.excutor.get_far_id_list(container_name)
            for i in far_ids:
                res = container.exec_run("./gtp5g-tunnel delete far gtp5glink " + str(i))
            pdr_ids = self.excutor.get_pdr_id_list(container_name)
            for i in pdr_ids:
                res = container.exec_run("./gtp5g-tunnel delete pdr gtp5glink " + str(i))
        # for aupf
        container_name = "upf12"
        container = client.containers.get(container_name)
        far_ids = self.excutor.get_far_id_list(container_name)
        for i in far_ids:
            res = container.exec_run("./gtp5g-tunnel delete far gtp5glink " + str(i))
        pdr_ids = self.excutor.get_pdr_id_list(container_name)
        for i in pdr_ids:
            res = container.exec_run("./gtp5g-tunnel delete pdr gtp5glink " + str(i))
        # iperf server文件没有记录下来
        # cmd = "killall -9 iperf"
        # container.exec_run(cmd)
        # cmd = "iperf -s -u -B " + DN_IP + " -p 5001 -i 1 -x M -l 700 > ./result/iperf_server.txt"
        # container.exec_run(cmd, detach=True)
        print("--------------------------------------------------------------------------------------------")
        print("ENV Reset Success")
        print("--------------------------------------------------------------------------------------------")
        return 0

    def get_pdr_ids(self, docker_name: str) -> list:
        # TODO: 未完成
        client = self.excutor.client
        container = client.containers.get(docker_name)
        cmd = "./gtp5g-tunnel list pdr"
        res = container.exec_run(cmd)
        if res.exit_code != 0:
            print("获取pdr list失败！请检查docker命令")
            return []
        pass

    def get_far_ids(self, docker_name: str) -> list:
        # TODO： 未完成
        pass

    # 结束整个环境，包括gtp5g建立起来的tunnel
    def close(self):
        pass

    # TODO: 未完成
    def seed(self, random_seed):
        pass

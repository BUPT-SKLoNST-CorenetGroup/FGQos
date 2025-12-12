import random

import networkx
import numpy as np
import networkx as nx
from functools import total_ordering
from tqdm import tqdm

# 注意: graph中节点有属性值“MAX_BW”，表示最大的端口带宽、“bw”表示节点当前带宽；edge有属性“delay”表示该链路的时延
# edge有属性"tau"表示当前边的信息素
class Ant:
    def __init__(self, id: int, path: []):
        self.id = id
        self.path = path


@total_ordering
class Path:
    def __init__(self, path: [], graph: nx.Graph):
        if not path:
            return
        self.path = path
        self.graph = graph
        self.delay = self.cal_path_delay()
        self.bw = self.cal_path_bw()
        self.max_bw = self.cal_path_max_bw()

    def cal_path_delay(self):  # path的时延
        total_delay = 0.0
        for i in range(0, len(self.path) - 1):
            cur = self.path[i]
            nxt = self.path[i + 1]
            delay = self.graph[cur][nxt]["delay"]
            total_delay += delay
        return total_delay

    def cal_path_bw(self):  # 路径剩余的可用带宽
        min_bw = 1000000
        for i in self.path:
            cur_bw = self.graph.nodes[i]["bw"]
            usable_bw = self.graph.nodes[i]["MAX_BW"] - cur_bw
            min_bw = min(usable_bw, min_bw)
        return min_bw

    def cal_path_max_bw(self): #路径中最小带宽的链路
        min_bw = 1000000
        for i in self.path:
            min_bw = min(self.graph.nodes[i]["MAX_BW"], min_bw)
        return min_bw

    def __eq__(self, other):
        cost1 = 0.5 * self.delay / 100 + 0.5 * self.bw / self.max_bw
        cost2 = 0.5 * other.delay / 100 + 0.5 * other.bw / other.max_bw
        if cost1 == cost2:
            return True
        else:
            return False
        # if self.delay == other.delay:
        #     return self.bw == other.bw
        # else:
        #     return False

    def __lt__(self, other):
        cost1 = 0.5 * self.delay / 100 + 0.5 * self.bw / self.max_bw
        cost2 = 0.5 * other.delay / 100 + 0.5 * other.bw / other.max_bw
        if cost1 <= cost2:
            return True
        else:
            return False
        # if self.delay == other.delay:
        #     return self.bw < other.bw
        # else:
        #     return self.delay < other.delay



# 轮盘赌选择
def rand_choose(p: list):
    x = np.random.rand()
    for iter, t in enumerate(p):
        x -= t
        if x <= 0:
            break
    return iter


class ACO:
    def __init__(self, max_step, ant_num, alpha, beta, rho, q, mu, graph: networkx.Graph, src, dest):
        # 初始化
        self.max_steps = max_step  # 迭代的代数
        self.ant_num = ant_num  # 种群大小
        self.alpha = alpha  # 信息素重要程度因子
        self.beta = beta  # 启发函数重要因子
        self.rho = rho  # 信息素挥发因子
        self.Q = q  # 常量系数
        self.mu = mu  # 强化优化路径的信息素增量因子
        self.graph = graph  # 网络拓扑
        self.src = src  # 源节点
        self.dest = dest  # 目的节点
        self.K = 3  # 前三条路径最优
        self.tau_max = 100 # tau最大值
        self.tau_min = 1 # tau最小值
        self.gamma = 0.5 # 启发函数中实验和带宽的比值

        # 初始化信息素
        for edge in self.graph.edges:
            left = edge[0]
            right = edge[1]
            self.graph[left][right]["tau"] = 1.0


    def ant_find_path(self, ant: int, src: int, dest: int) -> []:
        graph = self.graph
        allowed_nodes = set(self.graph.nodes(data=False))  # 一个list，图的所有节点
        tabu = set()  # 禁忌表，存储当前不能到达的节点
        path = [src]  # 存储当前的路径
        tabu.add(src)
        allowed_nodes.remove(src)
        curr_node = src
        while curr_node != dest:
            next_nodes = set(graph.neighbors(curr_node))  # 返回的是一个列表
            # TODO：暂时不考虑能不能引起拥塞，因为不能知道当前流量的带宽
            # 不走环路，所以如果已经走了以前的节点，就不再走了
            if not allowed_nodes:  # 如果没有可用节点，直接退出
                break
            suitable_nodes = next_nodes - tabu
            if not suitable_nodes:
                break
            suitable_nodes_list = list(suitable_nodes)
            probabilities = self.cal_probability(curr_node, suitable_nodes_list)
            next_node = self.select_node(probabilities, suitable_nodes_list)
            path.append(next_node)
            curr_node = next_node
            tabu.add(curr_node)
        return path

    def ant_colony_optimization(self) -> []:
        ants = dict()
        best_path = (1000000, Path([], self.graph))
        for i in tqdm(range(1, self.max_steps + 1)):
            optional_path = []  # [(delay, path),()]
            for j in range(1, self.ant_num + 1):
                path = self.ant_find_path(ant=j, src=self.src, dest=self.dest)
                ant = Ant(j, path)
                ants[ant.id] = ant
                path_o = Path(path, self.graph)
                if path[0] == self.src and path[-1] == self.dest:
                    optional_path.append((path_o.delay, path_o))  # 加入路径集
                ants[ant.id] = ant  # 记录已经走完的蚂蚁 (id -> ant)
            # 根据对应代价函数对可能的路径进行排序
            sorted_path = sorted(optional_path)
            # 获取前k个路径的最好路径
            best_k_edge = set()  # [(1, 2), (node1, node2)]
            for k in range(0, self.K):
                if k >= len(sorted_path):
                    break
                temp_path = sorted_path[k][1].path
                for m in range(0, len(temp_path) - 1):
                    left = temp_path[m]
                    right = temp_path[m + 1]
                    if (left, right) not in best_k_edge and (right, left) not in best_k_edge:
                        best_k_edge.add((left, right))
            # 强化信息素
            for index in ants:
                ant = ants[index]
                self.enhance_pheromone(ant, best_k_edge)
            # 挥发信息素
            self.volatile_pheromone()
            # 比较并选择最佳路径
            index = random.randint(0, self.K - 1)
            chosen_path = sorted_path[index]
            # chosen_path = sorted_path[0]
            # if chosen_path[0] < best_path[0]:
            #     best_path = chosen_path
            # elif chosen_path[0] == best_path[0]:
            #     if chosen_path[1].bw > best_path[1].bw:
            #         best_path = chosen_path
            # else:
            #     pass
        return chosen_path[1].path

    def volatile_pheromone(self):  # 挥发信息素
        for edge in self.graph.edges:
            left = edge[0]
            right = edge[1]
            self.graph[left][right]["tau"] = (1 - self.rho) * self.graph[left][right]["tau"]
            # print("current node[" + str(left) + ", " + str(right) + "] " + "信息素为：" + str(self.graph[left][right]["tau"]))

    def enhance_pheromone(self, ant: Ant, best_k_edge: set):  # 增强信息素,一只蚂蚁
        for edge in self.graph.edges:
            left = edge[0]
            right = edge[1]
            cur_tau = self.graph[left][right]["tau"]
            # 这里暂时用时延
            delat_tau = self.Q / self.graph[left][right]["delay"]
            # 最大最小蚁群
            if delat_tau > self.tau_max:
                delat_tau = self.tau_max
            elif delat_tau < self.tau_min:
                delat_tau = self.tau_min
            if (left, right) in best_k_edge or (right, left) in best_k_edge:
                self.graph[left][right]["tau"] = cur_tau + (1 + self.mu) * delat_tau
            else:
                self.graph[left][right]["tau"] = cur_tau + delat_tau

    def cal_probability(self, curr_node: int, adj_nodes: list) -> []:  # 计算转移概率
        P = []
        for adj in adj_nodes:
            P.append(self.graph[curr_node][adj]["tau"] ** self.alpha * self.eta(curr_node, adj) ** self.beta)
        P_sum = sum(P)
        P = [x / P_sum for x in P]
        return P

    def select_node(self, probabilities: list, suitable_nodes: list) -> int:  # 选择下一跳节点
        index = rand_choose(probabilities)
        return suitable_nodes[index]

    def eta(self, left: int, right: int):  # 启发函数
        # eta = 1 / self.graph[left][right]["delay"]
        eta = 1 / (self.gamma * self.graph[left][right]["delay"] + (1 - self.gamma) * (self.graph.nodes[left]["bw"] / self.graph.nodes[left]["MAX_BW"]))
        return eta


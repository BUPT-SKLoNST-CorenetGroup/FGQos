import random

import Aco
import networkx as nx

# 蚁群算法超参
MAX_STEP = 30
ANT_NUM = 20
ALPHA = 0.6
BETA = 0.4
RHO = 0.3
Q = 1
MU = 0.2

G = nx.Graph(name="RIRM12")
G.add_edges_from([(1, 2, {"delay": 3.0, "tau": 1.0}), (1, 3, {"delay": 5.0, "tau": 1.0}), (2, 3, {"delay": 2.0, "tau": 1.0}), (3, 4, {"delay": 6.0, "tau": 1.0}),
                  (2, 5, {"delay": 4.0, "tau": 1.0}), (3, 6, {"delay": 4.0, "tau": 1.0}), (4, 9, {"delay": 6.0, "tau": 1.0}), (5, 6, {"delay": 2.0, "tau": 1.0}),
                  (5, 8, {"delay": 3.0, "tau": 1.0}), (5, 7, {"delay": 1.0, "tau": 1.0}), (6, 10, {"delay": 5.0, "tau": 1.0}), (6, 11, {"delay": 6.0, "tau": 1.0}),
                  (7, 9, {"delay": 3.0, "tau": 1.0}), (8, 10, {"delay": 2.0, "tau": 1.0}), (9, 12, {"delay": 1.0, "tau": 1.0}), (10, 12, {"delay": 1.0, "tau": 1.0}),
                  (11, 12, {"delay": 1.0, "tau": 1.0})
                  ])
G.nodes[1]["MAX_BW"] = 100.0
G.nodes[1]["bw"] = 5.0

G.nodes[2]["MAX_BW"] = 2.0
G.nodes[2]["bw"] = 1.0

G.nodes[3]["MAX_BW"] = 6.0
G.nodes[3]["bw"] = 4.0

G.nodes[4]["MAX_BW"] = 4.0
G.nodes[4]["bw"] = 1.0

G.nodes[5]["MAX_BW"] = 6.0
G.nodes[5]["bw"] = 2.0

G.nodes[6]["MAX_BW"] = 4.0
G.nodes[6]["bw"] = 1.0

G.nodes[7]["MAX_BW"] = 5.0
G.nodes[7]["bw"] = 1.0

G.nodes[8]["MAX_BW"] = 3.0
G.nodes[8]["bw"] = 1.0

G.nodes[9]["MAX_BW"] = 5.0
G.nodes[9]["bw"] = 2.0

G.nodes[10]["MAX_BW"] = 4.0
G.nodes[10]["bw"] = 2.0

G.nodes[11]["MAX_BW"] = 1.0
G.nodes[11]["bw"] = 0.6

G.nodes[12]["MAX_BW"] = 100.0
G.nodes[12]["bw"] = 5.0


def get_ecmp_path(graph, src, dest):
    paths = list(nx.shortest_simple_paths(graph, src, dest))
    path_list = []
    len1 = len(paths[0])
    path_list.append(paths[0])
    for index in range(1, len(paths)):
        if len(paths[index]) == len1:
            path_list.append(paths[index])
        else:
            break

if __name__ == "__main__":
    get_ecmp_path(G, 1, 12)

    aco_agent = Aco.ACO(max_step=MAX_STEP, ant_num=ANT_NUM, alpha=ALPHA, beta=BETA,
                        rho=RHO, q=Q, mu=MU, graph=G, src=1, dest=12)

    print(aco_agent.ant_colony_optimization())


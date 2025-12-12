import json
import utills
import Aco
import requests
import time

# 其它参数
UPF_NODE_INFO_FILE_PATH = "/loadbalancer/config/ACO/upf_node_info.json"
UPF_MAX_BANDWIDTH = [100.0, 5.0, 12.0, 5.0, 12.0, 8.0, 10.0, 6.0, 10.0, 8.0, 2.0, 100.0]
INT_COLLECTOR_URL = "http://192.168.88.1:8080/INTMetadata/"
HTTP_HEADER = {
    "Content-Type": "application/json"
}
UPF_NODE_COUNT = 12
# 蚁群算法超参
MAX_STEP = 30
ANT_NUM = 20
ALPHA = 0.6
BETA = 0.4
RHO = 0.3
Q = 100
MU = 0.2

# 算法描述，通过http协议获取upf的bw和各条链路的时延，然后
if __name__ == "__main__":
    # 读取配置文件获取对应的拓扑信息
    router = utills.Router(UPF_NODE_INFO_FILE_PATH)
    # 初始化获取图的各个节点的最大带宽
    for i in range(1, UPF_NODE_COUNT + 1):
        router.graph.nodes[i]["MAX_BW"] = UPF_MAX_BANDWIDTH[i - 1]
        router.graph.nodes[i]["bw"] = 0.1
    # 获取UPF的rx和tx信息
    endTime = int((time.time() + 1) * 1000000000)
    startTime = endTime - 3000000000  # 前3秒的结果
    url = INT_COLLECTOR_URL + "getNodeRXTX"
    nodeInfoReq = {
        "endTime": endTime,
        "startTime": startTime,
        "nodeIdList": []
    }
    resp = requests.post(url=url, json=nodeInfoReq, headers=HTTP_HEADER)
    if resp.status_code != 200:
        print("获取UPF的rx和tx信息出错")
        exit(1)
    nodeInfoDict = json.loads(resp.text)
    nodeInfoList = nodeInfoDict["nodeInfoList"]
    print(nodeInfoList)
    for i in range(0, len(nodeInfoList)):
        nodeInfo = nodeInfoList[i]
        nodeId = int(nodeInfo["nodeId"]) - 200
        rx = nodeInfo["rx"]
        tx = nodeInfo["tx"]
        bw = (rx + tx) * 8 / 1000.0  # 转换为kbps
        router.graph.nodes[nodeId]["bw"] = bw
    # 获取各条链路的时延
    url = INT_COLLECTOR_URL + "getLinkDelay"
    nodeInfoReq = {
        "endTime": endTime,
        "startTime": startTime,
        "nodeIdList": []
    }
    resp = requests.post(url=url, json=nodeInfoReq, headers=HTTP_HEADER)
    if resp.status_code != 200:
        print("获取链路时延出错")
        exit(1)
    linkDelayDict = json.loads(resp.text)  # 格式："upfid1-upfid2:delay"
    linkDelayList = linkDelayDict["linkDelayList"]
    print(linkDelayList)
    for i in range(0, len(linkDelayList)):
        linkDelay: str = linkDelayList[i]
        infoList = linkDelay.split(":")
        delay = float(infoList[1])
        upfIdList = infoList[0].split("-")
        startId = int(upfIdList[0]) - 200
        endId = int(upfIdList[1]) - 200
        router.graph.edges[startId, endId]["delay"] = delay
        router.graph.edges[endId, startId]["delay"] = delay

    aco_agent = Aco.ACO(max_step=MAX_STEP, ant_num=ANT_NUM, alpha=ALPHA, beta=BETA,
                        rho=RHO, q=Q, mu=MU, graph=router.graph, src=1, dest=12)

    # ACO算法
    path = aco_agent.ant_colony_optimization()

    upfprefix1 = "172.16.4.20"
    upfprefix2 = "172.16.4.2"
    output = []
    for i in range(0, len(path)):
        id = str(path[i])
        if path[i] >= 10:
            output.append(upfprefix2+id)
        else:
            output.append(upfprefix1+id)
    print('-'.join(output))  # 结果格式为：upf1-upf2-upf3, 每个upf以ip表示，见lbcfg


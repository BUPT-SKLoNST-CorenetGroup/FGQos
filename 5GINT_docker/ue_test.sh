#!/bin/bash

exe() {
    echo "\$ $@"
    "$@"
}

CONTAINER_NAME="ueransim"

IPERF_SERVER_NAME="upf12"

SESSION_ID=(1 2 3 4 5 6 7 8 9 10)
TIME=(20 20 20 20 20 20 20 20 20 20)
SERVER_IP=172.16.3.212
SERVER_PORT=5001
BANDWIDTH=(1m 1m 1m 1m 1m 1m 1m 1m 1m 1m)

UE_IP=()
SERVER_PID=()
PID_LIST=()

if [ -n "$1" ]; then
    postfix=$1
fi

# arg1: index = 0
function send_ue_reg() {
    echo "send ue reg for session: ${SESSION_ID[$1]}"
    exe docker exec $CONTAINER_NAME /bin/bash -c "./nr-ue -c ./config/uecfg.yaml" >/dev/null &
    sleep 1
    IP=$(docker exec $CONTAINER_NAME /bin/bash -c "ip a | grep 60.60. | sed 's/^.*inet //g' | sed 's/\/32.*$//g'" | sed -n '$p')
    echo "ue ip1: ${IP}"
    UE_IP+=($IP)
    echo "ue ip: ${UE_IP[$1]}"
    sleep 0.2
}

# arg1: index = 0
function ue_iperf() {
    port=500$1
    exe docker exec $IPERF_SERVER_NAME iperf -s -u -B ${SERVER_IP} -p $port -i 1 -x M -l 700 > ./result/RIRM_12/iperf_log/iperf_server${postfix}_${SESSION_ID[$index]}.txt &
    # iperf -s -u -B ${ServiceIp} -p $port -i 1 -x M > iperf_server_${ID[$index]}.txt &
    SERVER_PID+=($!)
    exe docker exec $CONTAINER_NAME /bin/bash -c "ping ${SERVER_IP} -I uesimtun$1 -i 1 -c ${TIME[$1]} > /ueransim/result/ping_log/ping${postfix}_${SESSION_ID[$index]}.txt &
    iperf -c ${SERVER_IP} -p ${port} -B ${UE_IP[$1]} -t ${TIME[$1]} -i 1 -u -b ${BANDWIDTH[$1]} -l 700" >/dev/null &
    PID_LIST+=($!)
    wait_test
}

function wait_test() {
    sleep 2
}

# ue registration
for index in ${!SESSION_ID[@]}; do
    echo "ue[${index}] registration"
    send_ue_reg $index
done

# ue ping and iperf test
for index in ${!SESSION_ID[@]}; do
    echo "ue[${index}] ue ping and iperf test"
    ue_iperf $index
done

wait ${PID_LIST[@]}

kill -9 ${SERVER_PID[@]}

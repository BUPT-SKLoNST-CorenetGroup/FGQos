SESSION_ID=(1 2 3 4 5 6 7 8 9 10)
SERVER_IP=60.60.1.10
SERVER_PORT=5001


function iperf_server() {
    port=500$1
    iperf -s -u -B ${SERVER_IP} -p $port -i 1 -x M -l 700 > ../result/iperf_server_icmp_${postfix}_${SESSION_ID[$index]}.txt &
}

if [ -n "$1" ]; then
    postfix=$1
fi

for index in ${!SESSION_ID[@]}; do
    echo "ue[${index}] ue ping and iperf test"
    iperf_server $index
done
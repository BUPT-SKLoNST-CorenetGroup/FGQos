#!/usr/bin/env bash

DN_CIDR="60.60.1.0/24"
UE_CIDR="60.60.0.0/24"

# 参数
case $1 in
    "ran")
        ./gtp5g-link add gtp5glink --ran &
        sleep 0.1
        # ip r add ${DN_CIDR} dev gtp5glink
    ;;
    "iupf")
        ./gtp5g-link add gtp5glink &
        sleep 0.1
    ;;
    "aupf")
        ./gtp5g-link add gtp5glink &
        sleep 0.1
        # ip r add ${UE_CIDR} dev gtp5glink
    ;;
esac

echo "libgtp5gnl is running"

# trap terminate SIGINT

while [ 1 ]
do
    sleep 0.1
done


# function terminate()
# {
#     echo "Receive SIGINT, terminating..."
#     killall -15 gtp5g-link
#     ip link del gtp5glink
#     exit 0
# }
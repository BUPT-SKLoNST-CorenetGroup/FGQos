#!/bin/bash
#
# Configure iptables in UPF
#
iptables -t nat -A POSTROUTING -o eth0  -j MASQUERADE
iptables -t nat -A POSTROUTING -o eth1  -j MASQUERADE
iptables -I FORWARD 1 -j ACCEPT
iptables -A FORWARD -p tcp -m tcp --tcp-flags SYN,RST SYN -j TCPMSS --set-mss 1400
# systemctl stop ufw
# sysctl -w net.ipv4.ip_forward=1

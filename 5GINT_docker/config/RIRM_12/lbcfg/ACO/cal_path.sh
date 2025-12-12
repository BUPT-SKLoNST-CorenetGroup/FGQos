#!/bin/bash

# 调用python脚本，使用http协议获取时延和实时带宽，然后调用aco算法计算路径并输出结果

acoPath=$(python /loadbalancer/config/ACO/ACO_INT.py)
echo "$acoPath"

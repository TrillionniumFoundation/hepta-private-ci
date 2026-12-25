# 十八个 HIA 模块的共同复算

[构建入口](schedule_set.py) · [固定清单](schedule_lock.json) · [重载结果](schedule_result.json) · [复算入口](order_replay.py) · [复算记录](order_replay.json) · [带签收的实验](PRICE_LIVE.md)

先按[十六模块流程](JOINT.md)准备相同的 Linux x86-64 工具链、公开资料、种群工具与已完成目录。再按[扩区实验](WIDE_EXTERNAL.md)取得同一提交的六个 AER 文件。沿用两处所定义的绝对路径，让 orders 是新的工作目录。只执行可信的源码和二进制。

```sh
set -eu
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
python3 -B "$lab/order_replay.py" "$work/Hepta" "$work/all/complete" \
  "$work/Rdatasets/csv" "$work/Datasets" "$work/orders"
cmp "$work/orders/completed.json" "$lab/order_replay.json"
```

这次在同一清单加入 [rank_guard](rank_guard.hepta) 和 [batch_cost](batch_cost.hepta)。首次构建用于基准计算，第二次构建由两个新进程分别核对映射中的指令字节。每个进程封存 18 个库，ELF 总计 251,528 字节，其中代码 33,994 字节。每个进程都走了全部 22 个入口，包含 7,207 次秩界计算、2,375 次分段计价和 2,520 次按既定方案的预测。重复预测只表示重放工作量。

复算从公开输入开始，订单、交付、预测及评分对照之前的摘要。随后并行验证[未来段扩区](WIDE_EXTERNAL.md)、[给定列序的最短前缀](ORDERED.md)和[给交互计费的策略](BATCH_PRICE.md)。逐项比对 13 份输出，附加的 35 项测试通过。核对既往订单不会产生新的签收记录。新签收和测时必须单独执行上面的带签收实验。此次也没有重做 GPU 试验或把整套包启用为默认服务。

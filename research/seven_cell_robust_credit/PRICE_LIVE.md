# 七个职责接入普通任务后，分段究竟节约了什么

[原计划](PRICE_LIVE_PLAN.md) · [首轮原始汇总](price_live_run.json) · [修订前的预测](SHARED_WIRE_PLAN.md) · [第二轮原始汇总](shared_wire_run.json) · [成本模型](BATCH_PRICE.md) · [构建和复算](SCHEDULE.md)

两轮分别在[显式段边界](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/f68b8ff4910f1ab18bd677734d1f05fbc6accac5)和[预装同一张表](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/203bf7a42897bade5cf8c4e1aa220f88b391ed0d)的候选上执行。同一批 84 项公开输入，每种方式分成四个各 21 项的宿主进程，每个进程另有一项启动任务。每轮的三个方式都得到了相同的 36 个购买决定、完全相同的 84 个预测，沿用[之前的分类成绩](SEVEN_LIVE.md)。共计两轮 504 次实测任务，但独立测试输入仅 84 项。

[普通任务的测试宿主](../../codex-rs/hepta-agentd/tests/support/learning_stream.rs)保管量化后的付费列，收到签收凭据后才能交付。逐条检查索引、次数、字节和请求顺序。[数值进程](price_peer.py)按免费输入下单，只能按顺序取得所买的区间。交付协议不传 C 标签。每种方式在十八模块包中实际调用了九个不同的入口，含 475 次 batch_cost。另十三个入口在[离线重建](schedule_result.json)时被执行。签收和驱动走真实代码，模型只在受控环境下回应规定的动作，当前测试没有独立的生产评价者。

| 交付方式 | 付费列字节 | 实际段数 | 第一轮总字节 | 第二轮总字节 | 第一轮签收后中位／P95 毫秒 | 第二轮签收后中位／P95 毫秒 |
|---|---:|---:|---:|---:|---:|---:|
| 整行 | 560 | 36 | 1,868 | 1,652 | 0.973／2.004 | 1.205／1.956 |
| 固定批宽 | 515 | 51 | 1,913 | 1,622 | 1.276／2.831 | 1.374／3.404 |
| 动态分段 | 487 | 76 | 2,035 | 1,619 | 1.384／5.492 | 1.104／3.688 |

令 B 为特征字节，r 为实际段数。第一轮双向流量为 13×84 + 6r + B。动态少发 73 字节特征，却多传 167 字节。第二轮双方事先持有相同的边界，第一段随签收消息传递，以后每次继续只用一个字节。总量变为 13×84 + r − 36 + B，三项全部命中事先的整数预测。整行与动态差距 33 字节，固定批宽与动态仅差 3 字节。若每批额外分发动态边界，三个位置就可能抵消其相对固定批宽的收益。

表中流量只计两端应用协议，不计装表、内核、账本与其他进程通信。时延针对 36 次购买。三个方式并发测试，单机两次测量不支持速度排序。以尾延迟为约束时继续把整行当默认对照，分段适用于获取某一列本身代价大的情况。行动前应按该场景的端到端价格重新核算。

## 重做带签收的两轮实验

先完成[数值复算](SCHEDULE.md)，再在有 Rust 工具链和受控本机测试环境的机器上运行。两个私有详情文件必须是新路径，勿把本地账本或进程日志提交。下列命令在当前代码上执行两种协议，测得时间不应逐字节比较。

```sh
set -eu
(cd "$repo/codex-rs" && cargo build --locked -p codex-cli --bin codex)
for mode in explicit shared
do
  set --
  if test "$mode" = shared
  then
    set -- --compact
  fi
  python3 -B "$lab/price_live.py" "$repo/codex-rs" "$work/orders/native" \
    "$work/orders/visible.json" "$work/orders/store.json" "$work/$mode-details.json" "$@" \
    > "$work/$mode-summary.json"
done
```

两版对应的 Agentd 测试分别通过 339、340 项，各跳过 6 项。两轮大量重叠。测试后执行定向修复与格式化，分别记录操作前后摘要，仍有提示。未把格式化后的文件声称为重新运行的二进制。

# 773 份日志的训练、选择与后续使用

[Rust 提交](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/dffab060396dff1eb53d818b5af8ee7da3b10026) · [原数值实验](OUTSIDE.md) · [宿主回放](readout_panel.py) · [逐批摘要](readout_panel.json) · [测试记录](readout_runtime.json) · [去重复算](readout_alias.json)

**先前仅在前 24 条的 A 上接通过 Rust。本轮所有 773 条都通过 CJ06 的 A，随后真实计算 B 的 32 个比较和 C 的选定输出。** 所有选择和 C 的逐序列误差和均与此前锁定的数值试验一致。13 次采用，760 次保持。这个扩大覆盖的验证使用已公开结果的同一批序列，不能当作新样本。

## 什么进入了计算

[新入口](../../codex-rs/hepta-neuron/src/cell_temporal_forecast.rs)与旧预览共享同一次覆盖日志与见证的重放。只有与此前已提交预测相接且在期限内的后续观测，才能进入拟合。给定两维资格、未取整的整数残差和已核验的路由增量，[整数求解器](../../codex-rs/hepta-neuron/src/cell_temporal_readout.rs)寻找 0 至 4096 内最小化实际平方误差的最小步长。拒绝空集和量程不符的输入。新端口在 HIA 与 Rust 对每一次信用、投影和参与步长评估的位置都同意后返回。冷恢复没有另存一份可变模型，按原请求和同一训练区间重新推导。

若方向内积为 g、步长为 k，HIA 实际读出为 \(\operatorname{trunc}_0(kg/2^{32})\)。[原推导](OUTSIDE_RADIUS.md)用任意精度整数给出区间端点。Rust 从精确连续最优点的最近整数开始，向两边依次计算连续平方和的向下取整。若种子的整数损失为 U，样本数为 n，则超过 \(U+n+\lfloor\sqrt{4nU}\rfloor\) 即可停止该方向。连续损失在这两个方向分别单调不减，向下取整保持此关系。所有可能追平的离散点都在界内，平局选最小 k。全平时直接用零。

避免先把所有分子平方相加。每行 \(|kg-2^{32}r|\le 3\cdot2^{60}\)，所以每个平方单独放得进 128 位，63 项直接累加则有溢出风险。把每项的高低 64 位分别累加至两个 128 位数，再把低位和的进位加回高位和，恰得总和除以 \(2^{64}\) 的整数部分。两份累加器均小于 \(63\cdot2^{64}\)。门限是保守的，可能比精确区间多保留点。这一批两种方式均测试 2,715 个步长。[回归](../../codex-rs/hepta-neuron/src/cell_temporal_readout_tests.rs)含完全平坦、最近偶数与最小并列点不同、63 项极值、随机输入、状态漂移与逐位修改标量返回值。

## 重放到底做了哪些事

| 阶段 | 实测 | 约束 |
|---|---:|---|
| A 时序训练 | 24,736 个逐笔观测，99,717 次寄存器调用，23,963 次信用，773 次最终投影 | 使用真实 HIA 库。模型头按持平策略发出预测。每条日志切断重开，未向拟合程序传参指定目标 |
| 精确步长 | 84,165 次实际读出 | 时间核在 A 复查两维。每组候选只有一个已确定方向 |
| B 选择 | 24,736 次读出，四个单路对手 | 无原始标签的预测提交在先，下一观测给分在后。Rust 累加五组损失，并复核所有候选费用之外的预测误差 |
| C 后续使用 | 24,539 个预测，344 次执行新读出 | 对 760 条保持者直接使用选定的旧分支。相对无条件执行少调用 24,195 次。所有对手的候选值仍由外部试验程序准备，不等于节约同比例总时间 |
| 时间迹 | 合计 98,747 次 | A 两路，B 和 C 各一路。构成 \(2\times24,736+24,736+24,539\) |

[模型选择及后续计分](../../codex-rs/hepta-neuron/src/cell_outside_readout_tests.rs)位于集成测试。B 和 C 的评估不写回训练日志，决策读取真实数值结果。宿主可接触完整数据，且用先前锁定的预期值验证执行。该试验不能为外部数据保管或生产发布背书。无任何预测函数取得模型切换权。

[逐批核对](readout_check.py)对 42 个小时批次和 36 个周批次做连续覆盖检查。两路同时运行，包含构建锁等待各耗时约 778 和 711 秒，不能相加作为研发时长。第一版夹具的确认字节与切片类型不匹配，未通过编译。修复后常规三包 972 项通过、8 项跳过。额外 78 次定向调用是重复执行同一个集成用例。测试后执行局部修正和格式化。修正没有改变八个输入文件的内容，格式化改变七个。

## 两类身份不能混为一谈

1. 同一日志重开后必须还原相同的信用摘要和读出摘要。独立重建会重新测量 [MEM 耗时](../../codex-rs/hepta-neuron/src/cell_mem_native.rs)，[提交记录](../../codex-rs/hepta-neuron/src/cell_mem_codec.rs)携带该值。两个运行不应强求拥有相同的物理记录摘要。前 24 个信用协议摘要全部与旧试验相同。另抽 4 条在全量重放前单独运行，两份结果除训练及绑定模型的摘要外逐字段一致。文件中的 `numeric` 排除这两个字段，`ordered` 和各批摘要保留。
2. 773 个不同训练和模型身份只产生 770 条不同的数值交互。W15 与 W16 完全相同，W71、W72、W73 中只有 W72 的索引 66 与另外两项不同，夹紧后相同。独立核查原始十进制输入，用训练尾 80 项加全部 C 去重保留 771 条。按 A 的 32 项或按 C 去重均保留 770 条。三种分析各频率内只保留最小编号，仍有 13 次采用、8 胜 5 负，平均改善约 0.0713%，都没有跨过 1% 的门槛。去重没有消除其它相关性。

## 复现

先完成[外部观测实验](OUTSIDE.md)的数值部分。保留其目录变量和仅用于验证的派生数据。以下两次执行可并行，输出目录必须未创建。目标机需要 Linux x86-64、仓库 Rust 工具和已构建的三组 HIA 映像。程序以 `just test` 调用限定的宿主测试。

```sh
set -eu
python3 -B readout_feed.py "$work/fits" "$work/test" "$work/exact.json" "$work/detail.json" "$work/feed"
set -- "$repo/codex-rs" "$work/image21" "$credit" "$work/readout" "$work/feed"
python3 -B readout_panel.py "$@" "$work/hour" 0 414 10
python3 -B readout_panel.py "$@" "$work/week" 414 359 10
python3 -B readout_check.py "$work/feed" "$work/hour" "$work/week" > "$work/panel.json"
python3 -B readout_alias.py "$work/train" "$work/test" "$work/detail.json" > "$work/alias.json"
cmp readout_alias.json "$work/alias.json"
```

对照 [readout_panel.json](readout_panel.json) 的 `numeric`、`counts`、`evaluated`、`adopt` 和别名组。物理凭证在新运行内独立核验。

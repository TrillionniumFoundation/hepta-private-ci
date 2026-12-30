# PRICE 严格区间原结果：独立只读复核

## 结论

已读取唯一执行的原结果、逐行 progress、终态回执和冻结协议，并在不运行科学源码、控制或模型的前提下，独立重聚合公开整数端点及预算有理数。31 条原错误行全部具有严格正的 remaining.lower；源/协议身份、83 个输入身份条目、31 条进度记录、控制及实际工作计数、预算恒等式和资源/终态均一致。

因此，在已经限定的原固定 h1、捕获 F32 merged 历史 parent 参数作为精确实数、全 768 行 W1 和完整线性 head 的 Frobenius 外包络内，原 32 条已见 TRAIN 最多能有 1 条分类正确。这个结论涵盖该实数扰动族的有限修改，并非只考察局部 Jacobian。它不是任意 native F32 LoRA 路径或原机器范数门的全域证明，也不覆盖新鲜 CPU h1、其他 encoder、ACT 真值或 NDU 收益。

本结果审查新增科学执行为零。独立重聚合只读原公开的聚合平方和、区间端点与 SHA；没有重算私有 affine 点积或 GELU，没有再次运行 79 个控制。

## 1. 原件与独审身份

| 文件 | SHA-256 |
|---|---|
| PROTOCOL.declared.public.json | 74102a343cc5ecfe5ccbfbf451914eac398c9dea53588a1316a2a78205dd1ab3 |
| RESULT.public.json | 2b1e1fa11b678c6045dff5a7d5ac3e416e82e1e98a91b9c20db20896bfe8624b |
| PROGRESS.public.ndjson | abd1a408c3c4ae7c3046cb6c0553f85f91ebd082dfcf5d1b6edb041979e40ea2 |
| EXECUTION.public.json | db6d63b20a78afe0dd643eda6708c89e79fa4c521651892931df709fa2e296d8 |
| SOURCE_REVIEW_ZH.md | 54ae7a65ea8150f3a8f00e232aae25570fed2ca827f0b215c493dc05cf48dc53 |
| INDEPENDENT_INTEGER_READBACK.public.json | f3c978824429f87f870ab7f33b9dfd83b6847be5fe45b8d2dbaf004b1e9afca5 |

原 RESULT 为 70,912 B，progress 为 57,188 B，执行回执为 2,240 B。执行回执记录的两个输出长度/SHA 与实际本地原件逐字相符。五源实际 SHA 与协议和 RESULT 同时一致；设计 SHA 也匹配。原未执行 v1 的控制与科学执行计数均为零；cap 修订经过预先源审，未被计成一次失败科学计算或隐藏重试。

83 个结果输入摘要中，69 个捕获文件与原 weighted_full_layer_v2 输入映射一致，其他 adapter、manifest、job、CPU_INPUTS、FEATURES、ACT packet/三张量和四份先前证据均与冻结协议对应。这里只复核已消费小输入的身份，不声称重新读取或重新验证完整 base 文件。

## 2. 独立整数复核

逐行核对记录顺序恰为原 31 个错误索引（0–6、8–31），j/y 都在 0..6 且不相等，类别对 canonical SHA 一致；progress 的 31 个 JSON 对象逐项等于 RESULT 的 per_wrong_row。源审已经核过同一 pinned logits 的首项 argmax 和同一标签规则，本结果审查没有再读取私有 logits 来重新选 j。

将公开端点按共同分母 2^128 解释，用独立 Fraction 运算重算 R1×Cw、R3×hidden-difference-norm，以及分步向外舍入的 R1×R3×Cu，全部与原三项端点一致。再独立核三项相加与 margin 区间相减，31 个 remaining 的两个端点均一致；31 个 lower 都严格大于零。每行所报 ratio 的有理数也等于 margin.lower / U.upper。

最小剩余 margin 出现在原行 14，其精确下界为：

12800275475295210655716056452303667225 / 170141183460469231731687303715884105728。

向下取 18 位小数可显示为 **0.075233257550892956**；该显示值没有向上舍入。最小 margin/U 上界比出现在原行 0，精确比值为：

545823199401293393883704198921184427749 / 292837400673105670280308247949370703108。

对应向下 18 位显示为 **1.863912185215015339**。这一比值是固定充分界的比值，不是最小分类翻转代价，也不代表任意 native 浮点候选的机器误差容限。

用公开精确平方和重新计算原 binary64 L/G 的全局平方预算、扣除固定 ACT 后的剩余、两层 min 半径平方，均等于原有理数。两个开方端点的平方包含相应精确半径平方，端点相差至多一个 Q128 单位。原 child W1/head/ACT/global 四门均通过精确比较，固定 ACT 的 128 次两步 RNE 计费记录一致。外矩形仍只是耦合全局可行域的安全放宽，不能把 R1/R3 同时饱和称为可行编辑。

常量公开端点也满足 π 有理包围、正态系数平方包围、g′ 上界小于 113/100 和 g″ 上界小于 4/5 的必要比较。完整解析依据已在 SOURCE_REVIEW 与 DESIGN 审过，本次没有以一个近似浮点 erf 取代证明。

## 3. 原执行计数与资源

| 原执行项目 | 实际记录及重聚合 |
|---|---|
| 固定边界控制 | 40 乘法/缩放 + 8 sqrt + 10 RNE + 10 IEEE + 11 GELU = 79；原 run 全通过 |
| 错误类别对 | 31 完成、31 严格排除、0 inconclusive |
| 精确 affine 点积 | 47,616 个，每个 768 项 |
| affine 整数乘法 | 36,569,088 |
| 标量 GELU 包围 | 47,616；零分支 0、多项式 42,934、尾分支 4,682 |
| 实际正项递推 | 5,538,486 = 129 × 42,934 |
| 原 wall / CPU 时间 | 8.763472758000717 / 8.718686863 秒 |
| cgroup peak / limit | 107,069,440 / 536,870,912 B |
| CPU quota / affinity | 100000/100000；1 个 CPU |
| OOM / kill | 两次资源快照均为 0 |

原作业 1a2c587df51-49c7-1dbca 只启动一次，reused=false；固定 512 MiB、CPU 100%、nice 15、180 秒。终态为 succeeded、exit 0、output_complete/durable 和 terminal_publication_confirmed 均 true；automatic_retry/cancelled/timed_out 均 false。stdout 223 B、stderr 0，回执中的 stdout 摘要与 RESULT 的状态、完成数和时间一致。没有新 base 下载/复制。

RESULT 同时明确模型/encoder/ACT/GPU 调用、训练步、新候选、新观察和生产写入全部为 0；这些零不抹掉表中实际做过的整数权重运算。pinned_inputs_unchanged=true。资源核对基于原执行回执和原 cgroup 记录，本审查没有重启远端作业或建立第二套计时。

## 4. 结论边界

本次既完成了计算/资源门，也单独满足全部 31 个严格排除判据，不能只凭 PASS 状态推结论。最多 1/32 不等于所有候选都恰好 1/32：原来正确的那一条仍可能变错。

严格向外区间补足的是该固定 merged 实数模型的数值包围。它仍不能约束任意未合并 RowLoRA 实现、不同 F32 乘加/舍入顺序、native GELU、生产范数门的全部边界、其他参数因子化或新 encoder 状态。三条 CPU 新鲜前向用的 h1 没有被纳入本界。全部 32 条都来自原已见、选择暴露的 TRAIN；这不是独立样本或新增收益实验。

原结果、progress、协议与执行源未被独审改动。本文仅新增结果审查和精确重聚合回执，无新增 bound family、候选或训练请求。

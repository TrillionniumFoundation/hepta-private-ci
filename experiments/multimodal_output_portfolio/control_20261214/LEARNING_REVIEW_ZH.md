# 有限联合效用策略学习：独立复核

审阅日期：2026-12-14。审阅时工作区 HEAD 为 `86db21ad768796aab30bd60c652b826c1e7668cd`；本报告针对下表哈希标识的实际工作区文件，不把尚未提交的文件冒称为已进入该提交。

## 1. 结论

**核心 policy-gradient 方法与保存的数值结果通过独立复核，报告需保留三项限定：`myopic_then_emit` 的真实执行语义、6/128 中的一个浮点近似 tie，以及同预算上限并非同实际成本。**

本次没有重训，没有执行 Adam 更新，没有调用 `learned_control.py::main`，没有覆盖原始 protocol、源码或结果。独立重建转移分布和 MLP 前向计算，沿时间正向传播完整路径质量及费用，复算 64 个训练 context 和 128 个 held-out context、每组 10 个策略，共 **1920 次 policy/context 评估**。原报告使用的反向 policy-evaluation DP 没有被用作指标 replay 的实现。所有保存标量及逐 context 收益/工作量的最大误差为 **2.6645352591003757e-15**，终端概率质量最大误差为 **6.661338147750939e-16**。

另外，在首个 seed 的初始化与保存的最终参数处，以独立正向评估目标作中心有限差分，重新检查每处 24 个坐标和 8 个方向，共 **64 项梯度检查全部通过**。两处最大绝对误差分别为 `6.562889446302955e-12` 和 `8.33915180277783e-12`；没有进行参数更新。本轮 replay 的实际 wall time 为约 1.082 秒，process CPU time 为约 0.926 秒。这些是复核开销，不是原训练耗时。

所有实际执行数值、输入和参数哈希，以及完整 replay 程序保存在 [LEARNING_REPLAY.json](LEARNING_REPLAY.json)。原实验记录见 [LEARNING_RESULTS.json](LEARNING_RESULTS.json)，原代码见 [learned_control.py](learned_control.py)，预先声明的配置见 [LEARNING_PROTOCOL.json](LEARNING_PROTOCOL.json)。

## 2. 输入与参数完整性

| 文件 | 独立计算的 SHA-256 |
|---|---|
| `learned_control.py` | `0ba27b6dcb1fe5bb9567c36ce8f5c62bd3567084d331b0ae58490391ad45a940` |
| `LEARNING_PROTOCOL.json` | `b075fdb1665eee13a83247c47be94454fbe7a19a74bed67cbaff62cdd340bd2e` |
| `LEARNING_RESULTS.json` | `b237c7bc914b1fb3c067a78bfe4e32e00cc5ea862340d57d29a52c030b68c1f0` |

源码和 protocol 的哈希均与保存 attempt 的记录完全一致；开始与结束时再次计算三份输入文件哈希，也完全一致。三个 seed 的全部 581 个最终参数重建为 float64 后，其 bytes 哈希逐一与记录一致。初始化参数、训练 context、held-out context、固定效用向量的哈希也匹配。训练与 held-out 的完整 context 行没有精确重复。

当前 archive 中有一个完整 attempt、三个完整 seed，所有 context 的结果均保留。哈希与源码执行顺序支持“这次运行使用了固定配置”的解释，但单凭这些文件不能独立认证协议确实在任何前期探索之前冻结，也不能证明未记录的历史尝试从未存在。这里不将自述的 `frozen_before_first_execution` 升格为第三方时间戳证明。[输入记录](LEARNING_RESULTS.json)

## 3. DP 与 occupancy 反传为何成立

令 c 为 context，s 为四位质量状态，h 为剩余细化步数。终端联合效用为 g(s)，输出 price 为 e，细化动作 a 的固定 price 为 k(c,a)。当前实验采用普通期望，且转移核 P、价格和终端效用都不依赖策略参数 theta。

源码 `policy_values` 计算：

\[
V_0(c,s)=g(s)-e,
\]

\[
Q_h(c,s,\mathrm{emit})=g(s)-e,\qquad
Q_h(c,s,a)=-k(c,a)+\sum_{s'}P_c^a(s,s')V_{h-1}(c,s'),
\]

\[
V_h(c,s)=\sum_a\pi_\theta(a\mid c,h,s)Q_h(c,s,a).
\]

`objective` 从初始状态开始，将训练 context 权重置为 1/n，按剩余步数从大到小正向传播尚未输出的 occupancy：

\[
d_{h-1}(c,s')=\sum_s\sum_{a\ne\mathrm{emit}}
d_h(c,s)\pi_\theta(a\mid c,h,s)P_c^a(s,s').
\]

对 softmax logits 的 adjoint 因而是：

\[
\frac{\partial J}{\partial \ell_h(c,s,a)}
=d_h(c,s)\pi_\theta(a\mid c,h,s)
\left[Q_h(c,s,a)-V_h(c,s)\right].
\]

这与源码的 `occupancy * pi * (q-v)` 一致。Emit 的质量不会传播到下层；不同 context、时间和状态对同一套 MLP 参数的导数相加，随后通过线性层、tanh 和输入层做链式反传。源码没有遗漏未来策略价值的导数：该部分由 occupancy adjoint 汇总。初始的 1/n 也正确实现训练 context 平均。

本轮独立有限差分用正向路径概率、终端奖励与每次实际选择的 price 计算目标，避免让检查和被检查代码共享 `policy_values`。结果支持当前有限期望模型中的梯度实现；它不是 Adam 全局收敛、最优策略唯一性或一般 NDU 可微性的证明。[代码](learned_control.py) · [独立梯度数值](LEARNING_REPLAY.json)

## 4. Held-out 与选择规则

源码在全部三个固定 seed 完成固定 1200 次 Adam 更新后，才构造 held-out 环境。checkpoint 使用每个 seed 的最后一步参数，没有 held-out early stopping、best-seed 筛选或 oracle action label 训练。特征归一化使用声明的分布端点，不使用 held-out 样本统计量。初始化、训练梯度检查和目标计算只接触训练 context。源码中没有发现本次运行的 held-out 泄露路径。[`main`、`environment`、`objective`](learned_control.py)

这仍是**已知环境参数的同分布泛化**：策略直接观察四个成功率、四个干扰率、四个细化价格、全部当前质量 bits、剩余步数和预算。held-out context 与训练 context 来自相同的独立均匀分布，只使用不同 seed；没有测试未知动力学估计、缺失状态、偏好漂移或分布外任务。网络学到的是该已知有限模型上的参数化控制规则，不是从原始媒体推断状态的 encoder。[协议](LEARNING_PROTOCOL.json)

## 5. 联合效用、模态顺序与预算

内部顺序一致为 **text / audio / image / video**，bit index 0、1、2、3 与四个 refinement action 顺序相同；pair 奖励对应 text/audio 与 image/video。目标是：

\[
g(s)=0.08\sum_j s_j+0.16(s_0s_1+s_2s_3)+0.36s_0s_1s_2s_3.
\]

所以此处确实存在跨模态联合项，不是将四个独立边缘分数简单求和。干扰则沿有向环将下一位清零。bits 表示合成质量状态，不表示输出模态是否存在；`0000` 仍允许输出一个质量低的完整 bundle。这里没有真实文字、声音、图像或视频 bytes，也没有评估各模态的内容保真度。[环境构造](learned_control.py)

最多四次细化，每次消耗一个 modeled work unit，最终输出另外消耗一个，因此路径最大工作量为 **5**。每次细化的 utility price 和最后一次 emission price 都计入目标一次。独立正向 replay 重建了提前停止和最终强制输出的每条路径质量，确认报告中的 `net = terminal utility - registered utility costs` 与预期工作量一致。

源码中的 violation probability 为常量 0；在这个固定 profile 中，它有“最多 4+1 次单位费用”的结构性理由，而不是从有限样本估计得到的零违约率。它不能外推到误估的真实 MAC、CPU/GPU 用时或不同 decoder 成本。预算与剩余步数还满足 `budget = steps+1`，两个特征完全相关；本实验没有训练独立变化的预算维度。[协议约束及 `measure`](learned_control.py)

### 相同上限与相同实际成本要分开

三个 greedy policy 的平均实际 modeled work 为 **4.912543026253454**，myopic baseline 为 **4.139252423710374**。对应平均 registered utility cost 分别为 **0.22924944241259979** 与 **0.16989401398047216**。

因此结果支持“相同上限、相同带 price 的目标下，学得策略取得更高净效用”，不支持“在相同实际工作量或相同实际成本下取得该增益”。若要提出效率或 Pareto 改善结论，需要另行冻结成本匹配或完整质量—工作量前沿的评估方案，不能从当前比较直接推得。[独立 replay](LEARNING_REPLAY.json)

## 6. 两个报告口径需要明确

### `myopic_then_emit` 实际是反复执行的一步前瞻

`baselines` 先计算“一步细化、随后输出”的动作价值，随后把这个一步贪心规则复制到所有剩余时域。真实 rollout 在细化之后仍会重新执行该规则，可能一直细化到时域结束。它**没有强制只细化一次就输出**。

保存的 0.19299848162565264 对应这种 receding one-step policy，本轮独立递归 baseline 与正向 rollout 已复现该值。建议报告在保留原机器字段名时增加这句解释，避免读者把名字理解为另一种 baseline；无需修改历史数值。[`baselines`](learned_control.py)

### 原始 6/128 包含一个舍入级近似 tie

下表是三个 greedy policy 的逐 context 平均值减去 myopic 值；index 从 0 开始。

| Context | 原始差值 | 解释 |
|---:|---:|---|
| 4 | -0.010047570500770237 | 明确低于 myopic |
| 27 | -5.551115123125783e-17 | 浮点舍入尺度的近似 tie |
| 44 | -0.00025124272980592277 | 明确低于 myopic |
| 64 | -0.0007122650310886769 | 明确低于 myopic |
| 104 | -0.008403464523443871 | 明确低于 myopic |
| 106 | -0.0037149550831846456 | 明确低于 myopic |

原始严格 `<0` 的计数 **6/128 = 0.046875** 应保留。作为数值解释补充，低于 `-1e-12` 的有 **5/128 = 0.0390625**，另一个是数值近似 tie。这个容差说明是本次审阅补充，不能冒称原先 protocol 已预注册了该分类。没有删除或覆盖任何 context。

每个 seed 单独低于 myopic 且差值小于 `-1e-12` 的 context 数分别为 **10、8、8**。跨 seed 平均后的 5 个明确不利 context，不等于每个 seed 只失败 5 次，更不能说策略逐 context 支配 baseline。[原始逐 context 数值](LEARNING_RESULTS.json) · [独立复核](LEARNING_REPLAY.json)

## 7. Held-out 主结果与置信区间

| Policy | 净效用 | Oracle gap | 预期 modeled work |
|---|---:|---:|---:|
| Exact Bellman | 0.2740501220 | 0 | 4.803623350 |
| Receding one-step baseline | 0.1929984816 | 0.0810516404 | 4.139252424 |
| Fixed round robin | 0.2208804414 | 0.0531696806 | 5 |
| Seed 11 greedy | 0.2572450820 | 0.0168050400 | 5 |
| Seed 29 greedy | 0.2612362006 | 0.0128139214 | 4.892428951 |
| Seed 47 greedy | 0.2613726424 | 0.0126774796 | 4.845200128 |

跨 seed 平均 greedy improvement 的独立 replay 值为 **0.06695282672315457**；使用原定 1000 次 paired-context bootstrap、seed 202612144，复现 95% percentile interval：

**[0.05674482444382262, 0.07651216712502806]**。

这与原记录相差浮点舍入量。重采样单位是 context，同一次抽样同时选择学习策略与 myopic 在该 context 上的值，因此配对方式正确。

该区间条件于三套已经训练好的固定参数，不包括重新抽取训练集、重新训练 seed 或重新选模型的全部不确定性。它也不检验分布外泛化、真实模态生成质量或物理计算成本。跨三个完整策略的平均收益可理解为在 episode 开始时均匀选择一套策略的平均表现；它不是在每一步先平均三套 logits 或动作概率所构造的新策略。报告原先对条件范围的提醒是合理的。[原报告](LEARNING_REPORT.md) · [replay](LEARNING_REPLAY.json)

## 8. 一般 recursive NDU 的外推条件

当前实验确实贯通了“固定联合效用 → 有限控制目标 → 策略参数梯度 → 优化更新 → held-out 评估”。这构成一个可复核的最小学习证据，但一般 recursive NDU 还需要独立解决以下问题。

1. **明确递归偏好。** 当前递归是线性条件期望加固定费用。一般 NDU 必须给出具体 aggregator、终端条件、时间一致性和状态扩充方式；若偏好或 belief 是隐藏状态，也需要充分统计量。仅把函数名换成 NDU 不会提供这些性质。
2. **重推 adjoint。** 非线性条件风险/递归效用通常需要使用 aggregator 对 continuation value 的导数。以固定参数 entropic CE 为例，导数含与 `P(s') exp(-eta V(s'))` 成比例的风险倾斜权重，不能直接照搬当前物理 occupancy。非光滑目标需有适当的次梯度或其他优化定义。
3. **端到端参数依赖。** 此处 P、g、prices 和输入状态均固定，只有 581 个策略参数训练。若 encoder、生成器或 reward/transition model 也随参数变化，梯度必须包含状态表示、转移分布、终端效用及相关估计器的参数依赖；当前实现没有这些导数，也没有训练媒体模型。
4. **预算和约束。** 固定 action support 与单位成本使可行性简单。真实 decoder 工作量、状态依赖费用、未见状态和硬预算边界会改变可行动作集合，需要定义相应估计、约束与反馈；不能假设当前 `budget = steps+1` 的简化继续成立。
5. **估计误差与规模。** 当前 exact expectation 用完整已知有限转移核计算，不存在采样方差或 transition learning 误差。大模型中使用近似 critic、离策略数据或采样梯度时，需要相应的一致性、偏差与方差证据。若采用 BSDE/FBSDE 表述，还必须验证其 well-posedness、离散化与求解误差，当前有限实验没有覆盖这些环节。
6. **最优性范围。** Exact Bellman 是这个已知有限期望模型的 oracle；MLP 使用非凸 Adam，保留了可测的 oracle gap。当前结果不证明训练全局收敛，更不证明全模态大模型的 optimal portfolio 已实现。

在这些条件补齐之前，准确结论是：**一个有联合奖励和成本约束的有限合成模型中，效用可以通过正确的策略梯度训练一个参数化控制器，并在独立同分布 context 上取得可复现的收益提升。** 它为后续真实 encoder/生成器训练提供了可检查的起点。

## 9. 复现本轮 replay

`LEARNING_REPLAY.json` 保存完整执行程序及其 SHA-256，因此无需增加第三个脚本文件。以下命令会再次进行评估与有限差分，并只更新本轮 replay 文件；不调用训练 main，不更新原结果。

```bash
python - <<'PY'
import hashlib
import json
from pathlib import Path

path = Path('experiments/multimodal_output_portfolio/control_20261214/LEARNING_REPLAY.json')
record = json.loads(path.read_text())
program = record['replay_program'].encode()
assert hashlib.sha256(program).hexdigest() == record['replay_program_sha256']
exec(compile(program, '<independent-learning-review>', 'exec'), {'__review_code__': program})
PY
```

该程序绑定本次路径和一个完整 attempt 的输入结构；若以后新增 attempt、改变协议或迁移目录，应另行审阅并形成新的记录，避免把不同实验混为同一次复现。

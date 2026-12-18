# 固定 entropic 递归效用学习：独立复核

审阅日期：2026-12-14。只新增本报告和 `RISK_REPLAY.json`，不重训、不更新参数、不改原始协议、源码或结果。

## 1. 审阅结论与实际执行范围

**当前固定 eta=2 的有限 full-randomness entropic profile，其策略随机性、风险倾斜 adjoint、普通资源记账与保存结果通过独立复核。** 该结论有明确边界：context 条件 CE 的平均不是 pooled CE；不同 seed 的 CE 平均也不是随机部署 seed 的 CE；六次拟合没有消除不利 seed、context 和 oracle gap。

本次没有调用训练 main 或 Adam 更新。独立 MLP 前向计算后，使用两套正向路径质量：普通概率质量用于成本和工作量，累计指数加权质量用于风险；没有调用原 `risk.values` 或 `risk.full_path_moments` 生成 replay 指标。独立递归构建 deterministic baselines，另用直接指数求和计算 environment-only 对照。

实际执行：

- **3456 次 policy/context replay**：24 个策略 ×（48 个训练 context + 96 个 held-out context）。
- **288 次初始化 checkpoint/context replay**：六个初始 checkpoint × 48 个训练 context，同时复核保存 final 的训练目标。
- **28 个独立随机方向有限差分检查**，在四个阶段/约定下进行，共 56 次扰动目标计算，每次 4 个训练 context；没有优化更新。
- 全部保存标量和逐 context CE、普通净效用、工作量的最大差异：**2.6645352591003757e-15**。
- 普通终端概率质量的最大误差：**9.992007221626409e-16**。
- 六个 initial/final 训练目标的最大差异：**8.326672684688674e-17**。
- 独立差分的最大绝对误差：**6.589512599854477e-12**，全部小于注册容差。
- 本轮实际 wall time 约 **0.582 秒**，process CPU time 约 **0.565 秒**。这是复核开销，不是原来的训练耗时。

完整执行程序、源码哈希、参数核验、每个策略的 replay 指标与差分结果见 [RISK_REPLAY.json](RISK_REPLAY.json)。原始记录见 [RISK_RESULTS.json](RISK_RESULTS.json.gz)，方法代码见 [risk_recursive_control.py](risk_recursive_control.py)。

## 2. Hash、warm-start 与六次训练记录

| 输入 | 独立 SHA-256 |
|---|---|
| `risk_recursive_control.py` | `ef838d2905bc5ee386a62a192759ac1e31b587e7b55065dae8a8b9f1ea36a32d` |
| `RISK_PROTOCOL.json` | `cefaba5d58dbb2ad60003e847c90d843dbeec904585e5c73dcf76956e717da74` |
| `RISK_RESULTS.json` | `36fa7d1920bc41a9bcf88c337df799d302ba87ce3ab9ef4d4849e86b8f6b5560` |

源码与 protocol 的哈希和保存 attempt 一致，三份期望模型依赖文件也匹配其 pin；复核结束再次检查，均未改变。六条 run 都是 complete，分别对应 cold/expected_pretrained × seeds 11、29、47；每个 final 都有 581 个参数，bytes hash 与记录一致，trace 均保留 100、200、…、800 步。六个 initial/final 目标都可以从相应保存参数重新计算。

三个 warm-start 的初始参数哈希逐一等于**相同 seed** 在 hash-pinned `LEARNING_RESULTS.json` attempt 0 中的 final 参数；并非事后挑选最好的 expected-policy checkpoint。三个 cold 初始值也与对应固定初始化匹配。本次没有重放 800 个更新来验证完整训练轨迹，因此不把 checkpoint replay 冒称为重新训练得到相同轨迹；源码和现有记录支持固定 6×800 更新的实验口径。[协议](RISK_PROTOCOL.json) · [初末参数核验](RISK_REPLAY.json)

源码在六个固定 run 都结束后才生成新 held-out，保存字段为 `heldout_started_after_completed_runs=6`。risk held-out 与 risk train、prior train、prior held-out 没有精确重复 context 行。代码没有使用新 held-out 选择 checkpoint、seed 或 initialization；所有六个 final 的 stochastic 和 greedy 版本都保留。但 hash 和执行顺序本身不是外部预注册时间戳，本报告没有认证更早未记录的探索历史。

### 一处已解释的参考源码 hash 变化

冻结 risk protocol 的文献性参考 `generation_control.rs` 是 `75ebe07…`，当前文件是 `dc4aa497…`，两者字节不同。`FORMATTED_MANIFEST.json` 明确保存了这次原始 hash 到格式化 hash 的映射，本次已核对两个完整 hash。该 Rust 文件不被此 Python 实验执行导入，Python 训练依赖没有变化，因此没有修改冻结 protocol 来掩盖差异。

[NATIVE_REMOTE_RESULTS.json](NATIVE_REMOTE_RESULTS.json) 另行记录了格式化后的实际原生编译和 1224 个 differential 查询通过；这是独立 native 验证记录，不等于本风险学习实验自动证明任意随机策略与 Rust 的逐字节一致，也不替代单独的 crate gate。[格式化映射](FORMATTED_MANIFEST.json)

## 3. Policy lottery 确实纳入风险

把一次最终输出的联合效用减 emission price 记为 g(s)，每次 refinement price 记为 c_a。对于固定 context，完整轨迹净回报为

\[
R=g(S_\tau)-\sum_{k<\tau}c_{A_k}.
\]

本次 full profile 计算

\[
U_h(s)=-\eta^{-1}\log\sum_a\pi_h(a\mid s)e^{-\eta Q_h(s,a)},
\quad Q_h(s,a)=-c_a-\eta^{-1}\log\sum_{s'}K_a(s,s')e^{-\eta U_{h-1}(s')}.
\]

设 M_h=exp(-eta U_h)，则

\[
M_h(s)=\pi_h(\mathrm{emit}\mid s)e^{-\eta g(s)}
+\sum_{a\ne\mathrm{emit}}\pi_h(a\mid s)e^{\eta c_a}
\sum_{s'}K_a(s,s')M_{h-1}(s').
\]

这说明 action 的抽样、后继状态抽样和被抽到 action 的 price 全部进入同一个终端指数矩。正向 replay 单独累计这项指数矩，确认实际保存值等于 `-log E exp(-eta R)/eta`；不是只对 environment 加风险后再把 action lottery 线性平均。

诊断例子中，两种确定回报为 0 和 1，各以 1/2 概率选择，eta=2：

| 约定 | 值 | 两个 logits 的导数 |
|---|---:|---|
| Full action + environment risk | 0.28310958475848635 | (-0.190398539, +0.190398539) |
| Policy lottery 线性平均 | 0.5 | (-0.25, +0.25) |

本次独立指数求和和导数计算均复现该差异。environment-only 是另一个被明确命名的约定，源码只对其做校验，六次训练使用的是 full profile。[结构检查与 replay](RISK_REPLAY.json)

## 4. 风险 adjoint 与普通资源 occupancy 的分工

对当前状态的 action 和 successor，定义

\[
\widetilde\pi_a=\frac{\pi_a e^{-\eta Q_a}}{\sum_b\pi_b e^{-\eta Q_b}},\qquad
\widetilde K_a(s')=\frac{K_a(s')e^{-\eta U(s')}}{\sum_zK_a(z)e^{-\eta U(z)}}.
\]

正确的局部导数为

\[
\frac{\partial U}{\partial\ell_a}=\frac{\pi_a-\widetilde\pi_a}{\eta},\qquad
\frac{\partial U_h(s)}{\partial U_{h-1}(s')}
=\sum_{a\ne\mathrm{emit}}\widetilde\pi_a\widetilde K_a(s').
\]

源码 `aggregate` 的中心化 `expm1` 表达式与第一个式子代数等价；`values` 的 Jacobian 与第二个式子一致。中心化基准的依赖没有被遗漏：该基准在 CE 平移恒等式中抵消。全局 adjoint 初始值为每个 context 的 1/N，再按这两个风险倾斜导数反传，随后通过固定 MLP 结构链式求导。

资源成本则仍由**实际** pi×K 的路径概率决定。源码 `measure` 调用 base 的普通记账，本次用独立普通质量重新核对。风险倾斜测度下的工作量不能替换它。例如 held-out warm seed 47 greedy：

- 实际预期 modeled work：**4.706302944632902**。
- 仅为诊断计算的 `E[work exp(-eta R)] / E[exp(-eta R)]`，再对 context 平均：**4.676271458638935**。

两者确实不同，保存的报告使用前者。所有路径仍为最多 4 次单位 refinement 加一次单位 emit；这只保证该模型预算 5，不保证真实 CPU/GPU 延迟。[代码](risk_recursive_control.py) · [普通/风险加权指标](RISK_REPLAY.json)

## 5. Conditional CE、pooled CE 与 seed lottery 不应混用

令 `M_c=E[exp(-eta R)|context=c]`。训练目标和报告主指标为

\[
\overline U=\frac1N\sum_c-\eta^{-1}\log M_c.
\]

如果把抽取 context 的随机性也放进风险算子，得到的是

\[
U_{\mathrm{pooled}}=-\eta^{-1}\log\left(\frac1N\sum_cM_c\right),
\]

通常小于前者。例如 entropic oracle 的条件 CE 平均为 **0.20414224511360965**，pooled-context CE 为 **0.19868715768862819**。这是两个不同目标，不是计算误差。源码使用条件 CE 平均，其 adjoint 在每个 context 初始权重 1/N 与该定义一致；若优化 pooled CE，外层 context 权重也应相应倾斜。

跨 seed 平均还多一个区别。以下全部由相同三个 greedy 策略的完整轨迹指数矩计算：

| 统计/部署对象 | Cold | Warm |
|---|---:|---:|
| 对 context 和 seed 的条件 CE 作算术平均 | 0.1864803014646751 | 0.19308768540851182 |
| 每个 episode 随机选 seed，将 seed lottery 纳入风险，再对 context 平均 | 0.1862807473653508 | 0.19302325911512655 |
| 连 context lottery 也纳入 pooled risk | 0.18057911927294334 | 0.18767943107671667 |

原报告的跨 seed 均值是训练重复实验的摘要，不能改称第二行的随机部署策略价值。此前 expected-utility 成本前沿中的线性 seed/policy 混合，也不能不加修改地套在 CE 数值上；需要先混合终端指数矩或完整分布，再重新计算风险值。[独立计算](RISK_REPLAY.json)

## 6. Held-out 指标、区间与负结果

独立复现对 entropic myopic 的跨 seed 平均 greedy improvement：

| 初始化 | 平均改善 | 原定 paired-context bootstrap 95% 区间 |
|---|---:|---|
| Cold | 0.02756080309289192 | [0.01961062867996942, 0.036211392795954596] |
| Expected-pretrained | 0.03416818703672863 | [0.026867358378172314, 0.04217192232478654] |

bootstrap 按协议以同一 RNG 顺序对两个 group 进行配对 context 重采样，本次结果与原数值相符。它条件于各组已经训练好的三个策略，不覆盖全部训练 seed 或训练数据不确定性，也没有建立同实际工作量的风险效用优势。[保存区间](RISK_RESULTS.json.gz) · [replay](RISK_REPLAY.json)

### 保留原始不利计数，并解释舍入尺度

| Group | 保存的严格 `<0` | 小于 `-1e-12` | 原计数中的近似 tie |
|---|---:|---:|---:|
| Cold | 27/96 | 25/96 | 2 |
| Warm | 21/96 | 17/96 | 4 |

Cold 的原始近似 tie 是 context 46、84；warm 是 43、74、84、94，差值绝对值均不超过 `5.56e-17`。独立正向求和的严格负数计数变为 26、19，说明浮点运算顺序确实会改变这些零附近的符号；使用 `-1e-12` 的计数则稳定为 25、17。原始 27、21 没有被覆盖，容差解释是审阅补充，不冒称原 protocol 预先规定了该分类。

### Risk adaptation 没有逐 seed 改善 prior

| Seed | Cold greedy 减同 seed prior greedy CE | Warm greedy 减同 seed prior greedy CE |
|---:|---:|---:|
| 11 | -0.00467519744857467 | +0.00055542062942282 |
| 29 | -0.00831226222945780 | **-0.00259811355016970** |
| 47 | -0.00558732488514541 | +0.00329006018907907 |

三个 cold 均低于对应 prior，warm seed 29 也退步。不同训练数据、目标和迭代次数阻止把这些差异解释成单独的风险训练因果效应；warm 消耗 prior 训练数据与 checkpoint，不是零成本初始化。

Warm seed 11 的 greedy 抽取还比其 stochastic 策略低 **0.00019166051700511555**。deterministic oracle 的存在不意味着任意拟合策略的概率 argmax 都改善 CE：oracle 选择的是正确 continuation Q 的最大值，而 argmax(pi) 选择的是网络给出的最大概率。原报告已经保留这些不利结果，本次独立 replay 确认数值。[RISK_REPORT.md](RISK_REPORT.md) · [RISK_REPLAY.json](RISK_REPLAY.json)

## 7. 对一般 NDU 的结论边界

本次比普通期望实验前进了一步：在**固定正 eta、固定有限转移、固定费用、固定终端联合效用**下，已经将 action lottery 纳入非线性递归风险算子，推导实际 Jacobian，并验证它到策略参数的梯度与保存训练结果。该结果不等于一般 recursive NDU 已完成。

仍未覆盖的内容包括：学习的 endogenous preference、状态依赖/时变 risk aversion、参数依赖 encoder/transition/reward/cost、连续时间噪声 Z 的估计、一般 martingale/jump 结构、隐式耦合 forward/backward 解的可微性、Q32 舍入投影的真实导数、状态充分性、真实媒体质量与物理预算。这里 eta=2 且收益有界，数值指数范围温和；不能将当前中心化实现宣称为任意风险参数与长时域下的数值稳健性证据。

原报告最后给出的 Brownian 特例连接，其符号在所列条件下成立：对固定 eta 和适当可积、可表示的连续鞅，entropic utility 的 drift 为 `-r + eta/2 * ||Z||^2`，相应 driver 为 `r - eta/2 * ||Z||^2`；非单位协方差要保留二次型，跳过程需要额外补偿项。但此次实验只计算离散有限指数矩，没有求解连续 BSDE/FBSDE、训练 Z head 或证明离散化极限。该附录已明确标为运行后添加的分析，不应改写成此次测量的内容。[理论与 scope](RISK_REPORT.md)

## 8. 复现本轮独立 replay

完整 reviewer 程序嵌入 `RISK_REPLAY.json` 并带 SHA-256。以下只进行保存参数评估与有限差分，并更新本轮 reviewer 文件；不调用任何训练 main。

```bash
python - <<'PY'
import hashlib
import json
from pathlib import Path

path = Path('experiments/multimodal_output_portfolio/control_20261214/RISK_REPLAY.json')
record = json.loads(path.read_text())
program = record['replay_program'].encode()
assert hashlib.sha256(program).hexdigest() == record['replay_program_sha256']
exec(compile(program, '<risk-independent-review>', 'exec'), {'__review_code__': program})
PY
```

程序绑定本次输入结构、路径与一个完整 attempt；后续改变数据、协议或 attempt 时须另立复核记录，不能混为同一次实验的重复执行。

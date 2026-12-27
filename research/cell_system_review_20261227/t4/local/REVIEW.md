# T4 v2 独立复核：数值契约闭合，优势解释仍需等预算步幅对照

审计对象：`research/cell-system-20261226-3aaa` 冻结提交 `42a5717d4c79f04160998724c8efb3b3eb366475` 中的 `research/cell_system_continuation_20261227/t4/v2/`。本次审计对应根代理在本地实际完成的原协议运行；不是此前超时的 T4 v1，也不是一份新的 Colab 成功证明。审计未修改实验源、数据、学习率、门槛或种子，未重跑训练、未额外调用 native ELF。

## 结论

1. **本次 T4 v2 的完整性与数值一致性通过独立复核。** 24 个族、4 个学习臂、每臂 48 步、每步 2 个 native 标量调用，合计 96 次拟合、4,608 行训练曲线、9,216 次调用；18,432 行日志逐条构成连续编号的 intent/returned 配对，无悬空 intent。所有 native 返回值与独立任意精度整数 Q32 oracle 相符，源锁中 14 个文件字节数及 SHA256 一致。
2. **精确递归 credit 的导数正确，但本次结果不支持它在固定学习率与 48 步下最优。** 它对 `unit` 为 0 胜 24 负，平均 assessment NDU 差为 −0.05144779044241621；对 `fixed_discount` 为 13 胜 11 负，平均差仅 +0.0006287307112843424。
3. **`unit` 的领先有强烈的有效步幅混杂。** 在完全相同的初始参数上，它的梯度范数平均是精确梯度的 3.9788666 倍，而方向余弦平均为 0.9975585。需要训练数据内选择学习率、以及统一梯度范数的预先声明对照，才能判断领先中有多少来自传播权重本身。
4. **`shared_broadcast` 是精确梯度到参数相等子空间的正交投影，不能解释成“无差别广播必然把梯度方向弄反”。** 本次它全程保留两参数相等，实际测试了受约束的一维策略族；对它的 24/24 胜同时混合了策略表达能力、更新尺度与 credit 分配的差别。
5. 这是有限、已知模型、合成分布内的开发实验。它推进了数学推导、source-locked native 标量执行和完整日志，不关闭未知模型学习、真实反馈 owner、独立评估 custody、Agentd adoption/next-use、长期保留、生命周期净收益或 RSI 的缺口。

## 1. 可追溯来源与完整性

冻结源：[t4/v2 目录](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/42a5717d4c79f04160998724c8efb3b3eb366475/research/cell_system_continuation_20261227/t4/v2)。GitHub 文件接口取得的 `SOURCE_LOCK.json` blob 为 `93283a60d7b2fadba3d87c280e53a2510acf25a4`；与本地运行目录中的文件逐字节相同，SHA256 为 `fb8cea776573099c62637b3a7350159ab8ebb8fbce4a7ad756a91045d140575d`。该远端来源副本保存于 `/tmp/hepta-cell-222d-t4-remote-source-lock.json`。

独立脚本 `/tmp/hepta-cell-222d-t4-verify.py` 仅使用 Python 标准库，未 import 任一原实验模块。它从保存的输入与参数重建后向向量敏感度，并将三个非广播学习臂的传播规则分别代入后向递推；原 `credit_gradient` 则使用前向状态权重。复核结果 `/tmp/hepta-cell-222d-t4-review.json` 的 `passed` 为 true。

| 项目 | 复核结果 |
|---|---:|
| source lock 文件 | 14/14 字节数与 SHA256 相符 |
| 独立有理数导数检查 | 18/18 精确相等 |
| 族 / 拟合 / 曲线 | 24 / 96 / 4,608 |
| 训练 worlds / assessment worlds | 288 / 768 |
| native 调用 / 日志行 | 9,216 / 18,432 |
| 悬空 intent / Q32 返回不一致 | 0 / 0 |
| 所有训练曲线梯度的最大绝对复算误差 | 1.1102230246251565e−16 |
| reference 梯度最大复算误差 | 2.7755575615628914e−17 |
| 训练 utility 最大复算误差 | 5.551115123125783e−17 |
| assessment utility 最大复算误差 | 2.7755575615628914e−17 |

共重建 4,608 × 12 = 55,296 个训练 world 上的值与梯度，另核对最终训练分数和全部 assessment 初始/终值。梯度重建的允许误差预设为 `2e-12*(1+abs(reference))`，实际残差远小于该值。全部 18 个 Fraction 检查按保存的原始有理数模型独立重算，直接要求相等。

日志 SHA256 为 `867dc680dfc938ba1c5700eba8bf72cfb2f6ffa7a29f51961be7136633f2e485`，大小 2,626,322 字节；独立重建的返回 trace SHA256 为 `ad7fc3c9fcc64b7dcaa04a53338681c0355c5f62e09b211edf1ba687201511f0`。不仅检查 receipt 的汇总数，还核对每对日志的顺序、单调时间、梯度输入、六个 Q32 参数、oracle 结果、训练曲线 delta 以及后续参数连续性。

native 镜像 SHA256 为 `89f1f72ae942c163dc481579fb56ccaf75512ae69a81641d7c512f514d27f099`。这是冻结 HIA 标量更新镜像；前向 Bellman 计算和梯度仍在 Python binary64 中。日志一致性与可审计源提供了本次执行的证据，不等价于独立硬件远程证明。

外层运行记录：`exit_code=0`、`successful_child=true`、`timeout=false`；实际 CPU 26.238138 秒、wall 71.03589797019958 秒。子进程自身从 main 起记录 CPU 26.107686276 秒、wall 70.68325185900176 秒，口径有明确边界差别。进程内实际限制为 CPU 220 秒、地址空间 1 GiB、单文件 32 MiB、core 0；外层 child wall 限制仍为 240 秒，未放宽原实验限额。文件名 `CLOUD_EXECUTION` 来自复用的 launcher，本次执行地点是本地。

## 2. value bound 与递归 credit 的数学检查

策略为 \(\pi_s(1)=(1+\theta_s)/2\)，\(\pi_s(0)=(1-\theta_s)/2\)。原实验将 \(\theta_s\) 投影到 Q32 表示的 ±0.9，因而两个行动始终有正概率。其递推目标为

\[
c_s=\sum_a\pi_s(a)r_{sa},\qquad
z_t(s)=\sum_{a,n}\pi_s(a)P_{san}V_{t+1}(n),
\]
\[
V_t(s)=c_s+\beta z_t(s)+\gamma z_t(s)^2,\qquad
k_t(s)=\beta+2\gamma z_t(s),\qquad U=\rho^T V_0.
\]

`ndu_model.py` 的 `evaluate` 在第 12 行起，`credit_gradient` 在第 29 行起，独立 `bellman_sensitivity` 在第 57 行起。源中的边界证明成立：\(|r|,|V_H|\le1/5\)、\(\beta=3/5\)、\(|\gamma|=3/20\)，如果 \(|V_{t+1}|\le1\)，则 \(|V_t|\le.95\)，故归纳有 \(|V_t|\le1\)、\(k_t\in[.3,.9]\)。本地 credit 的界为 1.1，H=10 时梯度界为 11；guard 12 留出了 binary64 余量。guard 验证发生在实际 native 调用前，而不是超界后悄悄截断。

**审计可给出更紧的界，但没有据此修改协议：** \(M=2/3\) 满足

\[
1/5+(3/5)M+(3/20)M^2=M.
\]

终端值处于该区间，故所有层 \(|V_t|,|z_t|\le2/3\)，从而 \(k_t\in[2/5,4/5]\)。对于固定策略，Bellman 映射在该不变区间内是 sup 范数下至多 4/5 的压缩映射。这是该固定已知模型中 value recursion 的稳定性，不是参数学习收敛、网络任意组合稳定性或 RSI 稳定性证明。

局部直接导数为

\[
b_t(s)=\frac{r_{s1}-r_{s0}}2+
\frac{k_t(s)}2\sum_n(P_{s1n}-P_{s0n})V_{t+1}(n).
\]

由于两行动 continuation expectation 的差的绝对值至多 \(2M\)，有 \(|b_t(s)|\le1/5+(4/5)(2/3)=11/15\)。令 \(\alpha_0=\rho\)，则

\[
\alpha_{t+1}(n)=\sum_{s,a}\alpha_t(s)k_t(s)\pi_s(a)P_{san},\qquad
\partial_{\theta_s}U=\sum_{t=0}^{H-1}\alpha_t(s)b_t(s).
\]

这与将 Bellman 表达式逐项求导得到的后向敏感度相同。对 recursive，\(\|\alpha_t\|_1\le(4/5)^t\)，所以每坐标梯度绝对值至多 \((11/3)(1-(4/5)^{10})\)；unit 的较松界为 \(10(11/15)=22/3\)，仍小于原 guard 12。fixed_discount 的传播 mass 为 \((3/5)^t\)。四臂都保留了正确的局部 \(b_t\)，仅更改跨时间传播或最后的坐标共享，源代码与其书面说明一致。

`run_ndu.py:55` 将负的 utility 梯度送给最小化 wrapper，因此实际 delta 用于上升 U；独立复核逐坐标确认该负号。`native_updates.py:25` 起执行最近整数 Q32 输入转换、三次依次向零截断乘法、delta clamp；`run_ndu.py` 随后执行 host 参数投影。它们与生产 NDU 的某种统一整数前向/导数契约不是同一项证明。

## 3. 全部学习臂与真实结果

下表以每族 32 个新 assessment world 的均值为族级观测单位。768 个 world 不是 768 个独立 agent 能力试验；四臂共享 24 个族，配对比较单位为族。

| 学习臂 | 平均 assessment NDU | 相对零策略平均增益 | 最差族增益 | 改善 / 恶化 |
|---|---:|---:|---:|---:|
| recursive | −0.004018000924 | +0.020813765594 | +0.000467173266 | 24 / 0 |
| fixed_discount | −0.004646731635 | +0.020185034883 | +0.000458730455 | 24 / 0 |
| unit | +0.047429789519 | +0.072261556037 | +0.001995609473 | 24 / 0 |
| shared_broadcast | −0.013786016908 | +0.011045749610 | −0.000050452332 | 23 / 1 |

recursive 对 fixed_discount 为 13 胜、11 负，最差差值 −0.0015942288467373153。对 shared_broadcast 为 24 胜、0 负，平均差 +0.009768015984096075，最差仍为 +0.00008450568067660744。对 unit 为 0 胜、24 负，平均差 −0.05144779044241621，最差 −0.1317683385209625。这些结果全部保留，不能将“正确导数”转述为“所有对照均被击败”。

**全部四臂**的 `gradient_dot_reference < 0` 次数均为 0，`reference_dot_actual_update < 0` 次数也均为 0。审计另将每步真实训练 U 的变化从相邻曲线及最后 fit 值重建，四臂均没有超过 `1e-12` 的训练 U 下降。后者是这次保存数据的观测，并非由一阶方向非负推出的普适有限步长保证。

## 4. unit 的领先：需要控制的步幅差异

| 诊断量 | recursive | fixed_discount | unit | shared_broadcast |
|---|---:|---:|---:|---:|
| 同一初始点：梯度范数 / exact 范数，族均值 | 1 | 0.99562565 | 3.97886660 | 0.61255143 |
| 同一初始点：与 exact 方向余弦，族均值 | 1 | 0.99998981 | 0.99755852 | 0.61255143 |
| 各自 48 步路径长度，族均值 | 0.22533595 | 0.22092199 | 0.82124505 | 0.13506115 |
| native delta 达到 clamp 的坐标次数 | 0 | 0 | 45 | 0 |
| host 参数投影改变 delta 的坐标次数 | 0 | 0 | 108 | 0 |

unit 在同一初始点的范数倍率范围为 3.38379610–4.72069280，方向余弦范围为 0.98548846–0.99999803。沿它自身训练路径，范数倍率均值 3.96050571，方向余弦均值 0.99684986；该后者比较是在每个 unit 参数点与该点 exact 梯度配对，并未把两个不同参数位置的梯度直接相除。

即使令 \(\gamma=0\)，recursive 的总时间权重为 \(\sum_{t=0}^9.6^t=2.484883456\)，unit 为 10，二者比为 4.0243336064。这不是一般梯度范数恒等式，因为状态占用和局部 credit 随时间变化；它解释了为何该有限模型中近乎相同的方向会有约四倍的有效幅度。实测相同初始点支持这一机制。固定共同学习率 `1/16` 和 48 步没有匹配参数路径长度，unit 更频繁达到 native 或参数边界。

现有证据支持“unit 领先中有很强的步幅因素”，但尚不能把领先全归因于尺度，也不能给出尺度解释的比例。归一化、训练内学习率选择及配对新族确认才是可判别的下一步。精确梯度提供正确微分，不自动提供有限预算下最合适的步长或预条件。

## 5. shared_broadcast 的实质与解释边界

设 exact 梯度为 \(g=(g_0,g_1)\)，广播梯度为

\[
h=\frac{g_0+g_1}{2}(1,1),\qquad
g^Th=\frac{(g_0+g_1)^2}{2}\ge0.
\]

它是到直线方向 `(1,1)` 的正交投影，在实数精确计算下不会出现原始梯度方向反转。它必须先知道两个 exact credit，才做平均，因此也不是只观察全局标量奖励的学习算法。

起点为 `(0,0)`，两个 native 输入与对称 clamp 相同，所以 Q32 参数在全部 1,152 个 broadcast 更新步中都严格满足 \(\theta_0=\theta_1\)。审计逐步核对了这一不变量。换言之，它在同一状态无关动作倾向的受限策略族中训练；recursive 可以给两个状态选择不同倾向。`recursive` 的 24 胜同时比较了策略表达能力和尺度，不是纯粹的 credit 分配优势实验。一个精确 tied-policy 对照应该承认并对齐这一约束；若用单参数 \(t\) 写 \(U(t,t)\)，其导数为 \(g_0+g_1\)，须对齐 `1/2` 尺度及 Q32 舍入，不能因不同参数化再引入二倍步长。

## 6. 建议预先声明的下一实验

以下仅为方案，审计没有发起新运行。根代理负责实现和冻结新协议。设计的首要问题应是：**匹配步幅或给三种传播规则同等训练内调参预算之后，exact credit 是否仍输给 unit；差别来自方向、尺度还是策略族限制？**

1. 保留本次 T4 为已完成的探索证据，不用它的 assessment NDU 挑选新参数或宣称新确认结果。新协议在新训练/验证/确认输入揭示前冻结；使用与本次不重叠的新族种子。若无法获得独立 custody，继续明确标为开发实验。
2. 对 untied 的 recursive、fixed_discount、unit 做传播规则 × 原始/统一 L2 范数的因子设计。归一化必须只使用该臂自己的梯度，不能拿 exact 梯度的范数为 unit 提供隐藏 oracle。归一化零值规则、epsilon、Q32 转换、坐标 clamp 和 host 投影均预先声明。另加 tied-policy 对照，将 broadcast 与一致参数化/有效步长的 exact tied 更新对齐。
3. 给每个规则/归一化配置完全相同数量的预声明学习率候选、拟合步数、训练 worlds 和验证读数。原始梯度与归一化梯度若使用不同的量纲合适网格，也必须提前固定、候选数量对齐并披露，不能根据 assessment 改网格。保留本次原始 `1/16` 锚点。学习率是全局按开发训练/验证族选择，不能按确认族择优。
4. 将可用于拟合的 world、仅用于选择的 training-validation world，以及最终确认 world 分开。先跑完并记录所有候选成本，只按预声明的 validation 聚合指标与固定 tie-break 冻结每个算法的配置，再生成/读取确认数据。若需重训，也对各臂等量计入成本。一次确认之后不得改学习率、步数或换种子再覆盖结果。
5. 主要指标用族级配对确认 NDU 差，报告胜负、均值、最差值与族级不确定区间；预声明正/负 gamma 分层。必须同时记录 raw gradient norm、归一化后范数、实际 Q32 update norm、路径长度、native clamp、host 投影、训练改善与确认退化。统一 pre-clamp 范数不自动等于统一实际步幅，投影后剩余差异须报告。
6. 等预算至少包含候选搜索、验证、最终拟合、assessment、诊断 reference、native 调用及日志成本；只说“每条轨迹 48 步”不足以支持等总预算。若 CPU/wall 不能严格对齐，分别报告同逻辑预算和实际资源消耗，不将其混为同一个结论。达到预声明限额的失败也作为结果保留。

为控制首次跟进规模，可以优先执行两个对照：共同候选数的训练内 LR 选择，以及统一 L2 范数的三种 untied 传播规则；把 shared/tied 表达能力问题保留为单独预声明机制对照。无需为得到 recursive 胜出而扩大训练时长或改变评价门。

## 7. 哪些 blocker 有实质进展，哪些仍未关闭

完成的是这次固定 toy 模型的导数一致性、Q32 ascent 符号/舍入/截断契约、source lock、全部调用日志配对、所有臂的真实输出和负面结果。v1 的超时历史依然保留，v2 本地成功不能补写成 v1 的成功或新的远端执行事实。

模型的 rewards、transition、initial 和 terminal 都明确给算法；评估直接计算已知 Bellman 递推。它没有从真实行动反馈估计 transition 或 critic，没有检验延迟/选择性反馈下的 credit，没有行为 propensity 或离策略纠偏实验。新 assessment world 来自训练族的同一生成器，族本身没有持出；operator 知道源和种子，后生成顺序不等价于独立持有。

`run_ndu.py:104–110` 的 fit/receipt 先保存、后生成 assessment 顺序成立，但它是一项研究进程内的顺序契约。`new_agentd_acknowledgements=0`、`production_nonlinear_ndu_registered=false`、`native_forward_or_gradient=false`、`full_lifecycle_net_benefit_claimed=false` 与代码实况一致。T4 没有将 NDU nonlinear evaluator 注册成生产 HIA owner，也没有让七类细胞自动分化、接入 adoption/next-use 或长期保留。其成功不应覆盖此前五期共同过门不存在、原 96-slot deadline 未全过、生产 canonical provider 未真实组成等独立问题。

## 复核材料

- `/tmp/hepta-cell-222d-t4-review.json`：本次全部复核计数、残差、额外诊断、方法结果、日志/source/artifact 摘要。
- `/tmp/hepta-cell-222d-t4-verify.py`：独立复算程序，无实验模块 import，无 native 调用。
- `/tmp/hepta-cell-222d-t4-remote-source-lock.json`：冻结 GitHub blob 的 source lock 原文副本。
- `/tmp/hepta-cell-222d/t4-local/hepta_t4_payload/results/`：本次原始训练输入、assessment 输入、曲线、fits、日志和 RESULT；保持原路径不动。
- `/tmp/hepta-cell-222d/t4-local/t4-CLOUD_EXECUTION.json`：本地 launcher 的实际资源和退出状态。

精确源码定位：`ndu_model.py:6,12,29,57,89,98,118`；`native_updates.py:15,25,42`；`native_journal.py:26,35,60`；`run_ndu.py:26,55,83,104–110`。以上路径均相对于本文首部固定 commit 的 `t4/v2/`，不能拿移动 branch HEAD 替换版本解释结果。

# Pocket4 当前 PRICE / ACT 目标边界：有限权重编辑能改变什么

## 结论及证据时间边界

对已审计的固定 Laya 图，只改变 ACT 末层两个 adapter 因子、同时固定 PRICE 参数、输入、样本顺序、标签和效用合同，在有效且确定的同一求值语义下，**PRICE logits、逐行 Brier 与当前原生 NDU 的数值严格不变**。这是完整有限编辑的功能依赖结论，范围大于“该点梯度为零”。所以 ACT 修复可以是有意义的 ACT 改进，但当前 PRICE-only NDU 无法奖励这种独立改进。[S1–S4]

该结论绑定到先前 2026-12-17 只读审计保全的“最新已完成 candidate”，不表示正在部署、已通过独立未来评估或之后没有新 checkpoint。其 adapter SHA256 为 94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0，父文件为 52adec4b889f2898d554877e3534f3121503f88850920868e9adc5b6547a7a73。旧四态捕获的六个 source 因子与该已完成 adapter 全部逐 F32 原字匹配；这只把旧诊断绑定到相同参数，不把四个旧状态变成新样本。[E1]

## 六个真实可编辑张量及方向

| 张量 | 形状 / 因子标量数 | 有效权重与前向依赖 |
|---|---:|---|
| model.scorer.1.A | 2×768 / 1536 | 与下一项形成 rank≤2 的 B A，写入 scorer 第一个 Linear 的输出行 0–3；可影响 PRICE，继而影响 ACT 的 PRICE 置信特征 |
| model.scorer.1.B | 4×2 / 8 | 同上；其余 764 输出行及 bias 冻结 |
| model.scorer.3.A | 1×768 / 768 | 与下一项形成 1×768 输出权重增量；可影响 PRICE，继而影响 ACT 的 PRICE 置信特征 |
| model.scorer.3.B | 1×1 / 1 | 同上；scorer 输出 bias 冻结 |
| model.act_head.2.A | 1×64 / 64 | 与下一项形成 2×64 增量，只写入 ACT 最末 Linear 的输入列 0–63 |
| model.act_head.2.B | 2×1 / 2 | 同上；ACT 其余 192 输入列和两个 bias 冻结；没有到 PRICE 的前向边 |

总计 **2379 个 adapter 因子标量**；相应允许改变的有效矩阵坐标为 3072+768+128=3968。因子标量、有效坐标、矩阵秩是不同数量，不应混称为完整模型的参数数或独立自由度。父 adapter 文件只有四个 scorer 因子（2313 标量）；ACT 的初始 A 与零 B 是 resident wrapper 初始化的，不能说父文件本来含这两个 ACT 因子。[S2–S3，E1]

ACT 的接口语义是 ACT / ESCALATE；训练目标来自冻结父回答是否正确，当前 closed-action 阶段使用其封存的 parent_correct 来源。这两个输出并不是 Call / Put 或 BUY / SELL。该 Laya 图也不能直接当成另一个 166 参数 Hepta Neuron / HCSN 或 4324 参数 projected-belief 图。[S3–S4]

## 实际共享的是前向信息，不是两个 head 的末层参数

固定源码的 DecisionModel.forward 先产生隐藏表示 H，再抽取 option marker 表示 m，计算

\[
z=P_{\theta_P}(m),\qquad p=\operatorname{softmax}(z).
\]

随后组装

\[
c(p,k)=\big[p_{\rm top1},\;p_{\rm top1}-p_{\rm top2},\;
-\textstyle\sum_jp_j\log(\max(p_j,10^{-9}))/\log k,\;k/255\big],
\]

并计算

\[
a=A_{\theta_A}\big([H_{\rm pooled},c(p,k)]\big).
\]

源码实际写的是 p = torch.softmax(logits.detach(), -1)。因此：

- 修改 scorer 可以改变 p 和 c，进而改变 ACT；这里是**前向数值依赖**。并非所有 scorer 修改都会改变概率，例如共同 logit 平移在精确 softmax 中保持概率不变。
- ACT loss 沿这四个置信特征回传到 scorer 的路径被 detach 截断。不能把前向耦合说成 ACT 梯度会直接训练 PRICE scorer。
- 冻结 backbone / typed head 提供两路共用的 H，但本 profile 不允许修改它们。PRICE 与 ACT 的六个 adapter 因子属于各自明确的模块，并没有 ACT 末层输出反馈到 PRICE 的边。
- 原始 forward 没有使用 temperature buffer；训练测量用原始 PRICE logits 的 softmax。更外层校准、筛选或执行路径若另有变化，必须另行绑定，不能从这个局部图推断其行为。[S1–S4]

## 有限编辑不变性的条件与证明

设固定评估对象 D 包括编码后的输入、option / mask、标签 y、样本顺序及 anchors；固定基座和 PRICE 因子记为 \(\theta_P\)。当前输入 PRICE Brier 为

\[
b_i(\theta_P)=\sum_{j=1}^{7}
\left(\operatorname{softmax}(z_i(\theta_P))_j-\mathbf1[j=y_i]\right)^2.
\]

对任意两个 ACT 因子集合 \(\theta_A,\theta'_A\)，只要编辑没有参数别名副作用、hook / 缓存污染或其他模块状态变化，且两次求值均合法完成并使用同一确定数值语义，PRICE 子图的全部输入和运算相同，故 \(z'_i=z_i\)，进而 \(b'_i=b_i\)。这不需要线性化 ACT，不要求 ACT 改动很小。

legacy native caller 只接收 brier、rows、dataset_id 和 objective_id。它生成 instant = −b_i/n、discount = exp(−max(0,t_{i+1}−t_i)/3600000)，末行时间差为零。固定这些输入后，原生 Q32 映射及递归的每一步输入也相同，由递归归纳得到相同的数值效用 \(U'=U\)。新 opt-in PRICE Brier v1 也把范围明确绑定为 PRICE_PREDICTION_ONLY，并未添加 ACT reward。[S4–S6]

这里的“有限”不是允许无限幅度或非法值：超大参数即使数学上有限也可能使实际浮点求值溢出、触发拒绝或不能返回有效结果。上述命题只比较有效的同语义求值。它也不承诺两个 candidate 的文件 SHA、proposal、完整 measurement 或 receipt 身份相同；这些对象可能绑定改变后的权重或其他证据。

该命题只作用于固定评估对象。ACT 决策若改变未来采样、执行、过滤、状态分布或哪些行进入评估，D 已变化，不能套用。它不说明实际交易效用不变，也不把相关状态行变成完整独立 episode。

## 当前训练记录为何不能把 PRICE 收益归因于 ACT

当前 resident 源码先更新 scorer，并以 PRICE logits 计算训练行 Brier；随后 closed-action 阶段使用单独的 ACT optimizer，冻结非 ACT trainable 参数，并检查 PRICE 参数逐值未变。ACT 的缓存输入取自最终已更新的 PRICE 模型。固定预算 episode 的最终 PRICE 测量因此可以在 ACT 阶段后沿用；这依赖明确的不变性 guard，不是 ACT 无效用评估的证据缺失。[S4]

如果未来 WSP 同时编辑 scorer，则必须重新计算 PRICE 评估，并重新形成 ACT 的置信特征 / hidden。把旧 Brier 或旧 ACT hidden 沿用到已改变的 scorer 上，会得到过期证据；不能把旧数值不变当成真实功能不变。

已完成 candidate 的 scorer 和 ACT 因子都相对 runtime-initialized parent 发生过变化。先前记录的原生 NDU 数值只归于 PRICE Brier 输入；不能仅凭同一个 candidate 同时存在 ACT 变化，就把该值的改善归功于 ACT，也不能由此证明金融目标改善。[E1，S4–S6]

## 对直接编辑器的最小约束

1. 每个编辑计划先绑定“参数 → 被测输出 → utility 输入”的依赖表。目标是当前 PRICE NDU 时，纯 ACT 末层编辑不能被标成有数值收益的候选；它可以作为独立 ACT 修复任务存在。
2. scorer 联合编辑同时需要重算 PRICE 和 ACT；冻结原始输入、mask、option 语义、anchors、对象版本及完整候选身份。不能复用旧四态 hidden 证明改变 scorer 后的 ACT 或未来策略质量。
3. ACT 质量证据应报告其实际接口目标；如要把它纳入全局 NDU，需要先定义有真实结果来源的 versioned objective / episode 合同和独立评估，再开展新的预冻结比较。现有 PRICE Brier v1 不包含该目标，不能靠更换单位标签补出 ACT 或交易收益。
4. 编辑安全、模型质量和目标真实性继续分开验证：同一 scalar utility 不代表权重未变，权重 hash 已变也不代表目标改善。[S2–S6]

## 本次验证与可复现范围

随附 verify_objective_boundary.py 只使用 Python 标准库：检查八份源码的 SHA256 / Git blob，核验上述 forward 和 Brier 的固定语法、两个 adapter 的实际表达式，并确认仅移除新增 opt-in 方法即可逐字恢复已安装 legacy native.py。它还重新绑定先前的现场比较回执，核对六个 tensor 的形状、2379 标量及六份 installed-source SHA。

这是源身份和依赖核验，不是通用 Python 纯度 / alias 证明，也不是模型重新运行。没有新市场 / broker 数据，没有执行 native utility，没有保存新权重或创建候选，没有新 Brier、NDU 或金融质量成绩。初拟的本地 Fraction / 四态有限代数 checker 在执行环境离线时未成功写入，因此没有把其推导冒充实际执行；当前交付只保留真正完成的标准库源核验及上述解析证明。

## 固定引用

- [S1] [Laya DecisionModel / common.py，a4a8921](https://github.com/NandhaKishorM/laya/blob/a4a8921afebfd852bba0000475cfb6ab737a124c/laya/common.py)。SHA256 09367ede4c900fba2116e3dfdfe857dce63aa717e773b63f91051a1bc1191e7f，与先前保全的 installed common.py 相符。
- [S2] [Trader model.py，ffec655](https://github.com/TrillionniumFoundation/heptatrader/blob/ffec655e69c610e0c4af41c00e3565e84edeb940/research/neuron_learning/laya_cell/model.py)。
- [S3] [Trader resident_model.py，ffec655](https://github.com/TrillionniumFoundation/heptatrader/blob/ffec655e69c610e0c4af41c00e3565e84edeb940/research/neuron_learning/laya_cell/resident_model.py)。
- [S4] [Trader resident_train.py，ffec655](https://github.com/TrillionniumFoundation/heptatrader/blob/ffec655e69c610e0c4af41c00e3565e84edeb940/research/neuron_learning/laya_cell/resident_train.py)。
- [S5] [发布分支 native.py，9c396eb](https://github.com/TrillionniumFoundation/heptatrader/blob/9c396ebe77200761092c7d9eff67f195c55843ae/research/neuron_learning/laya_cell/native.py)。新增入口仍为显式 opt-in，未迁移现场默认 caller。
- [S6] [PRICE Brier v1 合同，9c396eb](https://github.com/TrillionniumFoundation/heptatrader/blob/9c396ebe77200761092c7d9eff67f195c55843ae/research/neuron_learning/laya_cell/price_brier_contract.py)。
- [E1] 先前只读回执 LIVE_ADAPTER_COMPARISON_v2.json，SHA256 403e2f0329ac98aaa2875da21346695d6286c4308dd39dec603fa614d7ab38f2；旧四态 NPZ SHA256 1b1e62af65cbc5f050278ecd9a624b3e676d89c1314ffd8009e1697b9185b73c。它们的原始凭据仍保存在之前的私有 evidence archive；本次没有重新查询 Pocket4。

全部源、版本、SHA 与引用路径见 SOURCE_BINDINGS.json；实际执行结果见 OBJECTIVE_BOUNDARY_VERIFICATION.json。


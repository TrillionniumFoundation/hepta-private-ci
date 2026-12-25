# 精确 token-law NDU 的训练几何与初态参数冗余

这两项分析来自已经冻结的真实 QVI 实验目标，均可直接由目标和参数化推导。
它们影响训练方法和结果归因，不改变已冻结实验，不将旧结果重新命名为新方法。

## 1. Bernoulli 正确率目标的风险参数并不自动解决训练饱和

对第 i 个输入、固定出口，记真实 token 正确概率为 p_i，图像质量及完整费用
合并成 a_i=.5 I_i-C_i。token 正确获得额外 b=.5，不正确获得零。
令 d=1-exp(-ηb)，固定上下文概率ρ_i，则

\[
Z=\sum_i\rho_i e^{-\eta a_i}(1-dp_i),\qquad
J=-\eta^{-1}\log Z.
\]

**相同 a 的情形。** 若所有 a_i=a，则

\[
J=a-\eta^{-1}\log(1-d\bar p),\qquad \bar p=\sum_i\rho_i p_i.
\]

由于 d>0，J 对平均正确概率严格递增。因此在这一特例，任何固定 η>0
给出的政策排序与平均正确概率相同。不同上下文间正确概率的不均匀性，只要
平均相同，就不会被这个全局 terminal-law CE 区分。原因是混合后的实际
二值正确性仍为同一个 Bernoulli law；这不是一般 NDU 或含连续质量/费用的结论。
平均逐上下文 CE 是另一个目标，不能用它替换这里的 root CE。

**梯度。** 对不影响 a 的 token logit ℓ_ij：

\[
\frac{\partial J}{\partial p_i}
=\frac{\rho_i d e^{-\eta a_i}}{\eta Z},\qquad
\frac{\partial J}{\partial\ell_{ij}}
=\frac{\rho_i d e^{-\eta a_i}}{\eta Z}
p_i(\mathbf1[j=y_i]-p_{ij}).
\]

当正确类别概率 p_i 接近零时，logit 梯度也接近零。调大 η 不会移除这个
softmax 参数化产生的 p_i 因子。对照负对数似然的正确类 logit 导数为
p_i-1；两种训练目标的困难样本梯度不同。后者是一个可用的监督预训练目标，
不能把它的梯度冒称为原 0/1 回报 NDU 的梯度。

当 a_i 不同，token 分支的上下文权重由 exp(-ηa_i) 调整。图像质量、费用、
输出 token 若共享状态或动作，也必须同时保留它们对参数的导数。简单地把
上式解释为“根据 token 预测困难程度独立提高每个样本权重”并不准确。

下一方法改进可以比较监督初始化后再优化原 NDU、对合法概率坐标使用适当
预条件，以及联合训练可见政策与真实 QVI。每种方案都需保留原目标和实际
序列化输出评价；监督预训练的成本也必须计入。以上推导没有提前承诺哪种
方案在独立数据或计算成本上胜出。

## 2. 输入初态中的精确参数冗余

当前 conditioned 模型使用

\[
u_c=\theta_{68+c}+A_{c,5}+\sum_{j=0}^4 A_{c,j}x_j.
\]

对任意 c_c，变换 θ_{68+c}←θ_{68+c}+c_c、A_{c,5}←A_{c,5}-c_c
保持所有输入的 u、初态、后续 QVI 与输出相同。这是八个参数平移自由度。
在精确数学中，相同损失对这两块参数的导数相等。

若两块从零一阶/二阶 Adam 状态开始、用同一学习率且没有触碰投影边界，
它们的更新量相同。作用到 u 上的总偏置更新是单独更新一块时的两倍。
因此，本轮 conditioned 与 fixed 的差异同时包含输入斜率、额外参数及这种
优化几何差异；不能只用两者的分数差证明“输入相关初态”的独立因果收益。

新的联合训练 profile 可固定 base θ 的 68..75，仅训练 adapter bias。
在无界实参数化中，这保留相同的可表达初态族，又消除重复偏置更新；若保留
参数盒投影，还须同步变换总偏置的允许区间，否则应明确视为新的受限参数族。
已有导数接口仍
应返回完整数学 VJP；冻结哪些参数是 optimizer 的明确选择，不是把某段真实
导数删掉。已冻结的八个基线 run 保持其原协议，并如实报告这个混杂项。

FullSimplex 另有每 cell 对全部 49 个 mass logits 加同一个仿射函数而不改变
概率律的 softmax 平移自由度。合法状态含 400 个存储坐标，受八条质量和为一
约束，内点维数为 392。415 维 critic 输入也包含冗余读出和阶段内常数；它是
特征宽度，不是 415 个独立自由度。Ridge 能使这里的拟合线性系统可解，但
不会因此提供全域 critic 误差界或一般参数可辨识性。

## 源码依据

- [冻结目标与真实 QVI 组合](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/96e5dc0956f3bcc8b7c6379117de8c270ab04813/experiments/multimodal_output_portfolio/hepta_initial_state_20261225/joint_model.py)
- [冻结 optimizer 与数据用途](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/170b3a48fc84a7d570e2bb6a00ad967a1efab9f6/experiments/multimodal_output_portfolio/hepta_initial_state_20261225/train_qvi_study.py)
- [原生输入初态参数化](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2c29768d17b4b6dbdbe97865f10a537ba25c7188/codex-rs/hepta-neuron/src/hcsn_qvi_initial_state.rs)

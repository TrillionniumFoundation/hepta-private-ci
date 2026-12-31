# 只有 hard target 时的固定特征最小权重编辑

## 1. 固定问题

已知原读出 W∈R^(q×d)、此次输入在固定 backbone 下的隐藏向量 h∈R^d、期望 target class y。另行规定 margin m>0，以及正交列基 Q∈R^(d×k)、QᵀQ=I 表示的保护特征子空间。求解

\[
\min_{\Delta W}\tfrac12\|\Delta W\|_F^2,
\quad (w_y+\Delta w_y)^Th-(w_j+\Delta w_j)^Th\ge m\quad(j\ne y),
\quad \Delta WQ=0.\tag{1}
\]

这从已有模型生成满足终端行为的最小修改。目标 token 本身不包含 m、W、h 或 Q；它们是必要的额外输入。允许修改 bias 时可将常数 1 纳入 h，并相应定义保护空间和编辑代价。

## 2. 权重问题化为 logits 投影

令 P=I−QQᵀ、p=Ph。保护约束使每行 Δw_j 位于 Q 的正交补，故 Δw_jᵀh=Δw_jᵀp。若 p≠0，给定任意 score change δ∈R^q，所有满足 ΔWh=δ、ΔWQ=0 的矩阵中唯一最小范数者为

\[
\Delta W=\frac{\delta p^T}{\|p\|_2^2},\qquad
\|\Delta W\|_F^2=\frac{\|\delta\|_2^2}{\|p\|_2^2}.\tag{2}
\]

证明：逐行 Cauchy–Schwarz 给 ||Δw_j||²≥δ_j²/||p||²，等号仅在该行等于 δ_j p/||p||² 时取得。相加并检查两类约束即可。若 p=0，则保护约束允许的编辑都不能改变当前 logits；原 margins 已满足时最小解为零，否则问题不可行。

令旧 logits s=Wh、g_j=s_j−s_y+m，只需解

\[
\min_\delta\tfrac12\|\delta\|_2^2,
\qquad\delta_y-\delta_j\ge g_j\quad(j\ne y).\tag{3}
\]

这是非空闭凸多面体上的严格凸投影，唯一解存在。

## 3. 同时满足全部竞争类别的直接解

给定 δ_y=τ，其他坐标的最优值是 δ_j=min(0,τ−g_j)。因此只需最小化

\[
f(\tau)=\tfrac12\tau^2+\tfrac12\sum_{j\ne y}(g_j-\tau)_+^2.
\]

唯一驻点满足

\[
\boxed{\tau=\sum_{j\ne y}(g_j-\tau)_+,\quad
\delta_y=\tau,\quad\delta_j=-(g_j-\tau)_+.}\tag{4}
\]

f′(0)≤0，因此 τ≥0。把 g_j 降序排列，令 A={j:g_j>τ}，则

\[
\tau=\frac{\sum_{j\in A}g_j}{1+|A|}.\tag{5}
\]

从空集起依次加入仍大于当前 τ 的最大 gap，下一个 gap≤τ 时结束。已加入的 gap 仍不小于更新后的 τ，故终止时满足 active-set 条件和 (4)。排序 O(q log q)，扫描 O(q)。这同时处理全部类别约束。

式 (4) 给 Σ_jδ_j=0，故最小编辑保持 readout 的输出共同平移分量。将 (4) 代入 (2) 得 rank≤1 权重修改。该推导应用经典约束投影，不把 rank-one、active-set 或无反向传播称为新发明。

## 4. 保护成本和分布式组合

给定 δ，最小编辑范数恰为 ||δ||/||Ph||。查询特征逼近保护空间时，代价趋于无穷；Ph=0 且原目标不满足时无解。若保护空间为 R^d，所有非零读出编辑都被禁止。

局部合法补丁相加不自动得到全局合法模型。二分类、原 W=0，两个节点对同一 h 要求相反类别具有正 margin：各自可行，但两补丁相加为零，全局约束本身矛盾。即使 h_1=(1,0)、h_2=(0.9,0.1) 且类别相反，联合约束可行，独立最小补丁直接相加也一般不满足各自 margin。

一个充分的可合并条件是各补丁满足 ΔW_i h_j=0 (i≠j)，共享同一个 parent W、词表、特征和目标语义。总补丁对 h_i 的影响只有自己的 δ_i，故保持每项要求。实际编辑方向相互正交时，范数代价还可按块相加。缺少这些条件时须求联合目标或重新评价。

## 5. 参数路径的边值连接

给定 W(0)=W_0，终端满足 (1) 的行为和保护约束，最小化作用量

\[
\frac1{2\nu}\int_0^T\|\dot W(t)\|_F^2dt.
\]

固定终点时，Cauchy–Schwarz 给下界 ||W(T)−W_0||²/(2νT)，等号仅由匀速路径取得。因此 (1)–(5) 给该确定性终端约束问题的唯一最优终点和路径。它没有求解一般随机 FBSDE，也没有把 prompt x 混同于参数初值 W_0。

连续多个 token 对应耦合约束；自由生成改变后续前缀，又会改变隐藏向量。单步定理不自动证明完整生成质量或全模型训练。

## 6. 实现与数值边界

`margin_readout.py` 提供 score projection、保护空间中的最小修改因子及绑定 parent field identity 的 F64 候选物化。因子有 q+d 个 F64 数，另有元数据；dense update 有 qd 个数。这只是数值 payload。读 W、计算 logits、Qᵀh 和 Ph、身份验证、候选物化、格式舍入和实际消费者重新运行均另行计费。

点积、Q 的正交性和候选约束使用普通浮点。代码拒绝不合法输入、无法数值解析的正交方向和超预算编辑，保留保护及 margin 残差。Q 是否覆盖所需保留任务由数据和任务定义决定，不能把零空间维度当作未见任务保证。

测试以枚举全部 active sets 的小型 QP 作为不同算法的参照，另查多类约束、保护输出、共同 gauge、冲突、预算、近保护方向和错误 parent。具体接受状态以独立评审、源码身份和运行结果为准。

## 7. 既有文献

- Crammer, Dekel, Keshet, Shalev-Shwartz and Singer (2006), *Online Passive-Aggressive Algorithms*, Journal of Machine Learning Research 7, 551–585。[正式 JMLR 页面](https://jmlr.org/papers/v7/crammer06a.html)。约束优化和解析在线 margin 编辑已有成熟研究。
- Meng et al. (2022), *Locating and Editing Factual Associations in GPT*, NeurIPS 2022。[正式论文页面](https://proceedings.neurips.cc/paper_files/paper/2022/hash/6f1d43d5a82a37e89b0665b33bf3a182-Abstract-Conference.html)。单层 rank-one 关联编辑是已有模型编辑路线。
- *AlphaEdit: Null-Space Constrained Knowledge Editing for Language Models*, ICLR 2025。[正式论文页面](https://proceedings.iclr.cc/paper_files/paper/2025/hash/29c8c615b3187ee995029284702d3f43-Abstract-Conference.html)。零空间保护也是已有路线；本实现没有重跑或替代其 LLM 评估。

本文完整给出本项目的目标、代数和接口，不将经典方法重新命名为新的普遍逆问题理论。


## 实存 F64 预算补充核查

当 parent 两行均为 1e16、hidden=1、目标 margin=3 时，实数最小修改为 (+1.5,−1.5)，Frobenius 范数约 2.12132；F64 物化实际变成 (+2,−2)，范数约 2.82843。只检查请求范数会错误接受 budget=2.2，尽管实际 margin=4 已满足。

现在预算同时检查请求和 materialized F64 权重差，以上案例明确拒绝；budget=3 的案例仍通过。诊断新增 requested_update_frobenius_norm 与 materialized_update_frobenius_norm，update_frobenius_norm 指向实际 F64 差。独立测试包含该上舍入案例，原120个完整QP参照继续通过。F32或其他落盘格式仍须由实际消费者按实存权重另行检查。


## 保护空间应检查实存权重差

两行parent均为[1e16,1e15]、query=[1,−1]、Q=[1,1]ᵀ/sqrt(2)、margin=6时，F64物化可把理想修改±[1.5,−1.5]变为±[2,−1.5]。直接相减candidate@Q−parent@Q得到0，但实际(candidate−parent)@Q的Frobenius范数为0.5。

现在同时检查请求修改和实存权重差乘原Q，使用相对于目标logit位移的明确数值容差；此案例被拒绝。仍保留原直接输出差诊断，并另列requested/materialized protected parameter change norm。实数保护公式、普通F64数值检查与后续F32完整消费者各有独立条件。

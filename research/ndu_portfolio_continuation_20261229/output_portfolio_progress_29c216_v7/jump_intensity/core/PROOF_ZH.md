# Jump-risk 有限参考的数学及保存关系

父理论为 jump_reset_ndu_bridge_v1r1/THEORY_ZH.md，SHA256 `f98a52426a3b9226d086f3962d954eaf897ea8646f619083f6605542bd4a214d`。本证明只连接有限有理 fixture 与两个独立实现，不证明真实随机模型的存在或校准。

## 1. 原始标记到原目标

每个标记 j 的 d_j 由同一个 critic 身份下的 after−before−fee 得到；相同 state_id 必须保持 value/budget 一致。预算支出是独立整数状态约束。允许状态不变但收费，允许多个标记指向同一状态并拥有不同费用。

对 a∈Delta4，λ_j(a)=Σ_i a_i(λ0_j+λij)，故四顶点非负当且仅当该仿射强度在整个 simplex 非负。λ0 本身不必非负，因为 a=0 不在 simplex 内；实现检验物理域而不把域外截距误当物理事件率。

逐标记直接求和与展开后的 mean0/mean_a、variance0/variance_a 必须一致。每个 point 都保存标记强度、jump_mean、jump_variance，并独立接回这两条表达式。联合事件模式只允许完整单标记的整体状态值，不从单通道的 continuation 值推断。

## 2. 全局曲率及 cell 界

令 q=1+||z0+La||²+c0+c·a，u=Lᵀ(z0+La)+c/2，gq=2u。由物理强度非负，c0+c·a=Σλ_j(a)d_j²≥0，故 q≥1。固定 beta≥0 时

`Hess F = -R - beta LᵀL/sqrt(q) + beta gq gqᵀ/(4 q^(3/2))`。

对称 R 的有理 Gershgorin 下界给 κR。gq 仿射且 ||gq||² 凸，Delta4 上任一点为四顶点凸组合，Jensen 给 `Dq²=max_i ||gq(e_i)||²`。于是 `Hess F <= (κR+beta Dq²/4) I`。两个实现均从完整原始 mark 数据计算这些量；reader 不接受 producer 提供的 c、Dq² 或 κ 作为权威输入。

Q96 根证书 sL≤sqrt(q)≤sU 满足同点或相邻栅格与端点平方。root 下界至少 1，所以 τ∈[beta/sU,beta/sL]。共同 τ 的梯度为 r_total−Ra−τu。对每个 cell 顶点 d=v−w，使用 `base_gradient·d - min(τL u·d, τU u·d) + κ||d||²/2` 给有效上界。这个上界来自同一 scalar 区间，没有把梯度分量独立优化后声称精确梯度。

父覆盖骨架保持：标准 simplex、最长边固定 tie、两子 midpoint 覆盖父、两个子 cell 完整提交后才移除父、仅 Ucell≤best_lower 时剪枝。reader 按保存顺序独立重建 pending split 和 live cover，禁止缺子、错 parent、错边、提前 final 或 trailing row。

因此对完整 final，B≤F(aselected)≤F*≤U，严格得到 F*−F(aselected)≤U−B。max_splits/soft deadline 的 HOLD 不取消这个区间，只取消给定 epsilon 已达标的主张；没有完整 final 的失败前缀不具有完整覆盖资格。

## 3. 诊断与理论参考

有效 factor 是 1−beta*d/sqrt(q)，effective rate 是 λ 乘该 factor。正 global cases 由 beta*Umax≤1−margin 强制全盒 factor≥margin；每个保存 point 还核其有向根区间给出的 factor/rate 区间。诊断 q=4、d=1、λ=3，beta 分别为 1、2、3 的三例得到 factor 1/2、0、−1/2；其中 beta=2 和 beta=3 不进入 global admission。

共同跳跃反例取 x=1、增量=1、λ=1，原值1、单通道值4、完整联合值9。完整生成元8，边际相加6；完整净创新风险率64，错误单通道风险和18。输入和全部数字保留，不把后者解释成同一互斥模型。

controlled_birth 的方向从 e2 到 e1，强度由0到1；其精确仿射方向均值和 variance 系数都为1。沿此边，R贡献−1/16、风险贡献1/8，二阶导数为1/16。整个 simplex 上把质量从任一其他坐标移向 a1，其方向一阶导数至少 `1−1/32−1/4=23/32>0`，因此 e1 为唯一最优分配，值为 `95/64−sqrt(2)/2`。

paid_noop_beta0 的目标为 `−1/32−a2/32−a3/16−3a4/32+||a||²/8`。由 ||a||²≤1 与其余线性系数非正，F≤3/32，e1 取等。beta=0 不消除收费常数或均值系数。

## 4. 独立读取和负例

Reader 使用另一套原输入解析及显式循环形成均值/风险系数，以保存根的平方与相邻栅格关系核唯一规范 enclosure。cojump 反例 reader 使用展开多项式，方向曲率 reader 使用 `2 z·Ld+c·d`，与 producer 的完整 gq 点乘路径不同。双方共享 Fraction 的基本有理算术，不共享 producer 函数，不称这一实现差异替代完整源码审阅。

N01–N08 为完整输入域负例；N09–N16 为原 input/model、point/费用方差、u、有效率、κ、子覆盖和 gap 变异；N17–N18 为完整诊断证据变异；N19 为 cap-zero 的停止优先级；N20 为非相邻 root enclosure。变异输入/完整替换行与实际错误码必须保留。仅存拒绝计数不满足本合同。

本稿没有运行任何证明检查器或候选函数。所有理论参考是纸面结果；实测 root 数、时间、输出量和完成状态仍待首次执行。

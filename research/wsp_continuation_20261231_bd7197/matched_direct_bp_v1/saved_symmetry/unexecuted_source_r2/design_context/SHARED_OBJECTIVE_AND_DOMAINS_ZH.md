# 同目标与硬域的数学接口

以下是源码级推导，没有代入私人数组求值。输入每个 F32/F64 都先按冻结原字解码为其精确实数；这不消除实际运行时舍入。

## 共同目标

固定 current 的 old24，有效 old 分数 b_i；q_i 是同一保存的 24 维 joint。D12 的 x_i,h=q_i,2h−q_i,2h+1，z=a。D24 的 x_i,2h=q_i,2h、x_i,2h+1=−q_i,2h+1，z≥0。所以理想分数 s_i=b_i+x_iᵀz。

使用新的、明确命名 RAW_SCORE_SQUARED_TRAIN_SURROGATE：
J(z)=1/(2·384) Σ_i(s_i−y_i)² + λ/2 Σ_j S_j²(v_j(z)−v_j(z0))²，λ=1/256。
所有 y_i 只来自原 384 TRAIN，权重均为 1/384；没有从暴露的 64 条流定权。它不是原概率 Brier、NLL、ACT 或金融 NDU，也不宣称复现作者旧 ridge 损失。λ 和 128 BP 步是此事后探索协议的固定选择，不宣称最优调参。

在 D12，正则对角 D_h=S_even²+S_odd²；D24 为各列 S_j²。Q=XᵀX/384+λD，f=Xᵀ(b−y)/384−λDz0。S>0 保证 Q 正定，因此每个非空闭凸域上存在至多一个最优 z；预算给出有界性且 z0 资格通过才开工，所以存在唯一最优点。该结论属于理想连续域，不能提前签 F32 全局最优。

物理两行后验变化平方 Σ_kj[S_j(W_kj−W0,kj)]²=½Σ_jS_j²(v_j−v0,j)²。因此本正则项是 λ×该物理平方；历史 primary12 的 objective_value 则另有既有 1/2 因子，不能混用。

## 原硬保护

令 Γ=99u/(1−99u)、u=2^-53，T=196·2^-1074。
A_old,i=Σ_old |h_ij|(|W0j|+|W1j|)，b_i=Σ_old h_ij(W1j−W0j)。
原 row 的 sign s、margin μ 不变。

D12：
s b_i−ΓA_old,i−T−μ + Σ_h[s(q+−q−)−Γ(q++q−)]a_h ≥0。
D24：
s b_i−ΓA_old,i−T−μ + Σ_h[(s−Γ)q+ z_even +(−s−Γ)q− z_odd] ≥0。

成本 C_old=Σ_old S_j|v_current,j−v_parent,j| 为常数。
D12: C_old+Σ_h(S_even+S_odd)a_h≤4。
D24: C_old+Σ_j S_j z_j≤4。
加非负与每个半词的有限 F32 hull，分别为 379、403 个半空间。D12 嵌入 z_even=z_odd=a 后与 D24 的预算、分数、误差项和共同目标逐式相同。

Γ/T 仍只保护固定保存 feature 与原 F64 两行消费，在其原舍入环境假设下给出 error bound；它不是任意后端、状态生成或金融 payoff 的全域误差证明。最终物理候选须复核原完整 guard 以及实际 C.score 观测落入原 error bound，不能仅信连续域或 solver status。

## 两个优化器

DIRECT 是一次新监督 QP 提案；历史成本 QP 点不冒充这一次结果。拟用有限 active-set 原理：对于 c+A z≥0，KKT 为 Qz+f−Aᵀν=0，ν≥0，ν_r(c_r+A_rz)=0。独立检查必须重建这些条件并保存全部 slack/ν；64 次迭代/位宽/时间耗尽返回 UNKNOWN/INCOMPLETE，不写 infeasible。现有12D对角目标 solver 不等于本包 dense-Q、24D solver，后者的实现/独审尚缺。

BP 是 full-batch autodiff projected gradient，128 步、无 momentum、无随机初始化/mini-batch，使用同一 current z0 和 J。令 L=trace(Q)>0，步长 η≤1/L（从精确数值安全向下变为运行时 F64）；更新投影到同一个 P。投影是同域欧氏最小距离 QP，也必须单独完整计数，不能藏入“免费 norm check”。实际 float backward 是忽略舍入的理想多项式导数近似，绝不是离散 F32 程序的处处导数。实数精确投影下标准下降性质不自动成为 F64 运行证明；任何投影失败立即终止该 arm、保留前缀、回 current。

现有参考源码只定义投影接口，不冒称已有合格投影器。主执行必须完整绑定新的 dense-Q/24D 投影与独立核验源码后才可准入；本包不能直接派发。

## 共用 F32 接受

每 arm 仅最终点进入一次固定 RNE/anchor-path，128 步中间检查点只保存状态和训练损失，不作标签驱动的 candidate selection。顺序 τ=1,1/2,…,2^-63，首次通过完整原物理域者输出；若全拒绝，明确复制原 current 作为 fallback。两种方法共用此过程、逐试计账、保持 old48 原字与两行 canonical 模板；禁止微调 τ 来提升标签指标。0.5 旧恢复字段可另列固定背景，不是本轮默认起点。

不保证任何正 τ 给出不同且可行的 F32 字；活跃面及舍入可能只允许原字回退。连续可行也不保证 RNE 后可行。若首次通过的字段原字等于 current，要报告 IDENTITY_REALIZATION，不把 τ>0 当改权成功。

## 目标解释

354 个固定动作的正确率不变是同标签/消费者的逻辑结论，不意味着该集合原始平方损失不能改善。未保护30仍是 TRAIN。完整 48D、放宽保护和 ACT/NDU 都是另一个问题；四格结果没有这些量词。有限 BP 未达 QP 最优也不证明一般 BP 不可用；F32 最终质量与连续 J 最优是两项独立报告。

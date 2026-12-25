# 固定生成器上的条件策略改进与直接权重提案

状态：数学推导和待检验设计，尚未修改模型或取得训练收益。本文针对现有图像信用实验的entropic/OCE目标；原仿射形成控制和一般递归NDU保留各自定义。

## 1. 固定问题与证据

三次shared训练的保存记录中，多数correct-token条件TI−T净收益为负，少数正值也伴随很低的后继I概率。这提示检查优化几何，但不能单凭相关性认定因果信用缺陷。[保存诊断](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/e7098433fd505544ec0ef1284b72af346945bc13/research/ndu_portfolio_risk_20261221/image_credit_prefix_selection_20261222/saved_diagnostic)

已读固定shared training源的model、path_math、conditional_credit、conditional_credit_shared、torch_objective、proposal_masses。模型320叶；alpha为96×3、beta为3，在根、post-T、post-I共享。post-T合法动作STOP/I的费用是9568/14496，费率5e−6；label只进入终端评分。来源发布为[db7222b6](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/db7222b6b86069569221cf26e99d2c04b06d5c3c)。

以下固定encoder、生成器、终端收益、费用和输入。函数空间中可独立修改每个末端状态的策略，不自动等于共享权重可实现的策略。

## 2. 原目标与critic

对一个固定输入，有限叶law为P，净收益R=G−λc，β>0：

$$
C_\beta(P)=-\beta^{-1}\log\mathbb E_Pe^{-\beta R},\qquad
\psi_\beta(R,v)=\frac{1-e^{-\beta(R-v)}}{\beta}.
$$

费用在psi之前扣除。设J_P(v)=v+E_P ψβ(R,v)，则J'_P(v)=1−exp(βv)E_P exp(−βR)，J''_P(v)<0，唯一最大点v=Cβ(P)，最大值也为Cβ(P)。β=0单独取线性极限J=E_P R。

单输入且同一固定v时，J提升与Cβ提升同号。不同输入使用不同近似critic时，平均J提升一般不能直接推出平均Cβ提升，因为各指数矩的权重含exp(βv_i)。逐输入提升可以平均；只检查平均时须重算原平均Cβ，或将旧v_i固定为各输入精确最优点并使用下界。

## 3. 小概率梯度与函数空间解

固定已可见、下一步即终止的决策h，令p=π(I|h)=σ(η)，Q_a=ψβ(R_a,v)，ΔQ=Q_I−Q_STOP，上游到达权重w≥0，则

$$
L_h=w[(1-p)Q_{\rm STOP}+pQ_I],\qquad
\partial_\eta L_h=wp(1-p)\Delta Q.
$$

p接近零时该局部导数很小。这不能单独证明Adam停滞：自适应归一化可能抵消部分尺度，epsilon、共享梯度和其他决策仍影响更新。该式针对理想p；现有midpoint_q_integrand的q是停止梯度的有限格点质量，不是q的真实导数，p>0也可能q=0。

给定有限合法动作、严格正旧概率p_a、有限Q_a和τ>0，

$$
\max_{\mu\in\Delta}\{\langle\mu,Q\rangle-\tau D_{\rm KL}(\mu\Vert p)\}
$$

有唯一解μ*_a=p_a exp(Q_a/τ)/Z，Z=Σp_a exp(Q_a/τ)。完整证明来自恒等式

$$
\langle\mu,Q\rangle-\tau D_{\rm KL}(\mu\Vert p)
=\tau\log Z-\tau D_{\rm KL}(\mu\Vert\mu^\star).
$$

代入log μ*=log p+Q/τ−log Z并使用Σμ=1即可验证；KL非负且只在两分布相等时为零。旧p可行，因此

$$
\langle\mu^\star-p,Q\rangle\ge\tau D_{\rm KL}(\mu^\star\Vert p)\ge0.
$$

二动作下logit μ*_I=logit p_I+ΔQ/τ。对数几率增量没有p(1−p)，但仍付相对熵费用，实际全局增益仍受到达频率限制。若旧p_a=0，有限KL强制μ_a=0；恢复支持须独立定义探索或量化合同。

这是已有相对熵策略搜索/镜像更新的标准结构。本工作连接当前代码的费用、风险、信息、共享参数和q合同，不把指数倾斜本身称为新发现。[REPS](https://cdn.aaai.org/ojs/7727/7727-13-11257-1-2-20201228.pdf)；[TRPO](https://proceedings.mlr.press/v37/schulman15.html)；[解析策略更新](https://proceedings.mlr.press/v162/li22d.html)。

## 4. 固定末端决策的改进命题

对一个输入，只修改互斥末端状态h的STOP/I概率，固定上游w_h、全部叶净收益及其他叶概率。每个状态使用精确Q，critic可为任意固定有限v_h。psi对R严格递增，因此μ*_I−p_I与R_I−R_STOP同号，且

$$
M_{\rm new}-M_{\rm old}
=\sum_hw_h(\mu^\star_{h,I}-p_{h,I})
(e^{-\beta R_{h,I}}-e^{-\beta R_{h,\rm STOP}})\le0.
$$

所以原Cβ不下降；若某个正到达状态两收益不同且p在(0,1)，则严格提升。β=0直接比较净收益。多个输入逐点满足前提时，原平均效用也不下降。

共享alpha/beta修改一般会同时改变根和post-I，破坏前提。多步递归NDU还须保留原driver，并用候选自身Z构造Hamiltonian/延续价值；本终端命题不替代[一般递归控制条件](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/24f1d2316eb56229dbd110c919fc7a0d7a86a6e4/research/ndu_completion_20261219/recursive_control_20261222/RECURSIVE_CONTROL_ZH.md)。

## 5. 误差余量

若每动作|Qhat−Q|≤ε，μ*为Qhat下精确解，将真实Q替换为Qhat后用绝对值界可得

$$
\langle\mu^\star-p,Q\rangle\ge
\tau D_{\rm KL}(\mu^\star\Vert p)-\epsilon\|\mu^\star-p\|_1.
$$

若参数投影得到ν，且上游与其他决策仍保持不变，还须扣除(span Q)/2×||ν−μ*||₁。证明是将Q减去(max Q+min Q)/2，再用概率差之和为零。平均误差不足以给出该统一界；若投影改变上游，须重算完整目标或另加适用的全局误差界。

## 6. 可审阅的直接权重提案

将原标准化96维特征与常数1组成x∈R97，令w=(alpha_I−alpha_STOP,beta_I−beta_STOP)，post-T上η=xᵀw。固定d_h=ΔQ_h/τ、W≥0与λ_r>0，可求

$$
\delta=\arg\min_\delta\|W^{1/2}(X\delta-d)\|_2^2+\lambda_r\|\delta\|_2^2.
$$

这无需反向传播经过冻结生成器，但须支付Q、特征、矩阵求解和完整验证费用。具体可将I列加δ/2、STOP列减δ/2（含bias），T列保持；这只是一种提案子空间。

若保护有限其他状态，加入X_guard δ=0。令N为该零空间正交基，δ=Nz且

$$
z=(N^\top X^\top WXN+\lambda_rI)^{-1}N^\top X^\top Wd.
$$

约化矩阵正定。N为空时只允许δ=0，应报告本提案无法编辑；保护有限集合不保护未见状态，也没有穷尽其他可能的共享参数编辑。

## 7. 共享映射和费用的反例

一个输入有两个互斥末端上下文，到达概率1/4和3/4，公共actor特征相同。STOP收益均0，I收益分别+1、−1，β=log2。旧共享I概率1/2；只拟合第一个上下文，把共享概率改为3/4。第一个上下文改善，但完整指数矩从21/16增至47/32，差5/32>0；全局Cβ变化−log₂(47/42)<0。

若任务质量提高0.02，而TI额外费用为4928×5e−6=0.02464，净收益反而减少0.00464。使用未扣费质量做倾斜会选错方向。两反例是解析推导，不是已测训练结果。

## 8. 实施验收与HIA

先用有理数/固定高精度有限例检查倾斜恒等式、支持、误差、共享反例、费用及guard零空间，再固定已有checkpoint上的τ、ridge、全部输入和接受规则。label仅用于终端评分/训练目标，correct-token条件优势不能代替全部token状态。

保存旧/新参数、求解残差、受保护集合变化、全部额外费用和每个拒绝。320叶参考模型可重算原完整理想P效用；若声称实际q52策略改进，须另用原格点转换构造完整q叶law，保留正p零q及量化边界。新采样或目标合同显式分组，不能在旧结果上改名。

所有全树验证、求解、来源和保存费用单列；失败部署保持旧字节。当前512输入属于既有训练集合，新的独立质量结论还需要独立数据。没有实际编辑/验收前，不声称代替BP或获得时间优势。

HIA的具体接口是冻结状态/费用的Q计算、稳定归一化、合法菜单、线性求解、完整目标复核、原子参数替换及回滚。它们依赖真实能力发现和数值误差合同；现有整数selector资格及UNKNOWN operation不自动成为完整F64求解器或生产采用。

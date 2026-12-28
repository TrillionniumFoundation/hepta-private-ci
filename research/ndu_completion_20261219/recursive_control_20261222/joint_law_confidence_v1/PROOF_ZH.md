# 经验联合律 → 持续采样置信界 → NDU 图预算

## 1. 代码接点和限定目标

已审 main a09f6a410113eea200c5d4651d1c61d8dc7e0fea 的
codex-rs/hepta-bellman-operator/src/joint_world_model.rs：
blob 3b2712484c257e5ae2d61fb57fa523c6669e0cd3，
SHA256 880360613c7cd3400f8cdb7747b0d55f0ffad828d03157dafb7a6e62967a34b0。
它保留(next_state_id, exact outcome)的联合count和来源，最多16,384条样本、每组1,024个已观察atom；
未知state/action拒绝。原准确质量为count/sample_count，ProbabilityQ32另有largest-remainder量化。
它没有innovation/duration/reset字段，也没有证明观测atom集合就是完整真实支持。

已证明的Q48数学核要求正整数count、总质量≤64。
正在正常Rust门中验证的riccati_common_clock候选进一步限制children≤32；
count来自64个具名world的互斥mask的popcount，必须完整覆盖context.world_mask。
因此大样本经验律不能直接塞入现有owner；满足64槽数量也不等于具有原world语义。

下文给出统计置信、压缩和数值误差的合成证明与有限参考。
统计假设、算术保证和生产接入分别记录；sample/evidence去重不能证明采样独立性或条件稳定性。

## 2. 可持续采样的明确模型

预先固定具名cell j、正权重α_j，Σα_j≤1；总错误概率δ∈(0,1)。
每个cell绑定完整state/action、encoder/generator版本、law/profile、P、clock、成本及结果协议。
结果位于预先覆盖的有限字母表A_j，大小K_j，包含尚未观测的零count atom。

全局查询t在结果出现前选择cell，I_{j,t}对过去信息可测。
每次选择j时，给定全部过去信息，Y_t条件分布恒为p_j。
这允许查询位置、次数依赖过去；不要求不同cell相互独立。
它排除未建模的同cell漂移、按结果筛选样本和遗漏失败。

失败、超时、censoring应按事先定义的协议保留或建模；pending成本与clock照实留在ledger。
只保留成功结果，或按结果相关的完成速度筛选已完成任务，不能自动满足上述条件。
encoder/generator更新改变law时需要新的版本和采样论证；仅改变不影响条件law的actor策略，可继续自适应采样。
从数据中选择state划分再复用该数据，需要对划分集合同时有效的证明或新的验证流。

## 3. 全部样本次数同时有效的TV界

令τ_{j,n}为第n个cell j观察时刻，允许∞；\hat p_{j,n}为前n个完整结果的经验联合律。
TV(p,q)=1/2Σ_a|p_a−q_a|=sup_A(q(A)−p(A))。
K_j≥2时令C_j=2^{K_j}−2、δ_{j,n}=δα_j/[n(n+1)]。

**定理1。** 在上述条件模型下，以至少1−δ的概率，对全部j及全部实际到达的n≥1，
\[
TV(p_j,\hat p_{j,n})\le
\epsilon_{j,n}=\min\left\{1,\sqrt{
\frac{\log(C_jn(n+1)/(\delta\alpha_j))}{2n}}\right\}.
\]
K_j=1且支持确实完整时TV恒为0。n=0只能用全半径1。
K必须是完整支持大小，不能替换为当前观察到的atom数。

**证明。** 固定非空真子集A，X_t=1{Y_t∈A}，μ=p_j(A)。
条件于过去且选择j，X_t∈[0,1]、条件均值μ。
对λ≥0，条件Hoeffding引理给E[e^{λ(X_t−μ)}|past,selected j]≤e^{λ²/8}。
引理可由对数矩母函数ψ证明：ψ(0)=ψ'(0)=0；指数倾斜后的变量仍在[0,1]，
故ψ''=Var_λ(X)≤1/4；积分两次即得ψ≤λ²/8。

所以
\[
M_t=\exp\{\lambda\sum_{s\le t}I_{j,s}(X_s-\mu)-\lambda^2N_{j,t}/8\}
\]
是初值1的非负supermartingale。
对τ_{j,n}∧T停止后令T趋∞，得到E[M_τ1{τ<∞}]≤1。
在\hat p(A)−p(A)>ε且τ<∞上取λ=4ε，即M_τ≥e^{2nε²}，
故该事件概率≤e^{-2nε²}。
对C_j个子集union bound，再对j,n求和，利用Σ_n1/[n(n+1)]=1和Σα_j≤1，结论成立。
当平方根≥1，直接用TV≤1的确定界。证毕。

本构造采用成熟的time-uniform思想，log n开销可进一步优化。
基础来源：Hoeffding (1963), JASA 58(301),13–30，https://doi.org/10.1080/01621459.1963.10500830；
Howard, Ramdas, McAuliffe, Sekhon (2021), Annals of Statistics 49(2),1055–1080，
https://doi.org/10.1214/20-AOS1991。
本稿具体接合现有联合count、受限数值核和NDU图预算。

## 4. 有理半径的数值准入

实现可提交预选ε∈[0,1]，检查C_j e^{-2nε²}≤δ_{j,n}，避免未经包围的浮点log/sqrt。
固定参考令x=2nε²≤32，用64阶正Taylor：
\[
S_{64}(x)\le e^x\le S_{64}(x)+
\frac{x^{65}/65!}{1-x/66}.
\]
因而C_j/上界≤C_j e^{-x}≤C_j/下界。
上端≤δ_{j,n}即准入；下端>δ_{j,n}表示未满足本充分条件；
跨界返回未决。x≤32是本参考的预算域，不是定理1的限制。

## 5. 完整经验律的有限槽压缩

取1≤D≤64，n=Σc_i>0；完整支持允许c_i=0。
b_i=floor(Dc_i/n)，剩余D−Σb_i个槽给余数Dc_i mod n最大的atom；
同余数按冻结canonical顺序。得m_i≥0、Σm_i=D、q_i=m_i/D。

**定理2。**
\[
\epsilon_{\rm comp}=TV(\hat p,q)
=\frac{\sum_i|Dc_i-nm_i|}{2nD}.
\]
每个概率误差<1/D，故ε_comp<K/(2D)，并总≤1。
这是floor/ceil和质量守恒的直接结果，不需要独立舍入假设。
零count不会获得多余槽：剩余槽数等于正余数和/n，严格小于正余数个数。
外部契约仍保留完整支持和零质量atom；内核只接收m_i>0者。

例：c=(10,20,30,40)、n=100、D=64，m=(6,13,19,26)，ε_comp=3/320。
65个等质量atom压到64槽，一个atom为0，准确TV为1/65。
使用D=32可保证正质量atom≤32；D=64若正质量>32，则不能通过当前Rust atom cap。

人工压缩槽必须有新的compressed-law身份，绑定原count、canonical顺序、D、m、TV和来源。
它们不能冒充现有64个真实world，也不能通过重新编号隐式改变跨动作/时间耦合。
接入需要独立counted-law wrapper/profile及相应状态、成本、耦合语义证明；
本稿不修改正在验证的uniform-world Rust接口。

若再消费ProbabilityQ32，须另计其量化误差；直接用现有原整数count可避免这一层。
在定理1共同事件上，
\[
TV(p,q)\le\rho=\min\{1,\epsilon_{\rm stat}+\epsilon_{\rm comp}\}.
\]
若有独立证明的state abstraction/model mismatch界，可继续相加；未知误差不能填0。

## 6. Riccati误差合成

原完成时刻信息结构、相同held P和clock下，
F_E(y)=4Ey/[4+(1−E)y]，y∈[-4,0]，E≥1，且F_y≤E。
对任意真实后继值v_i∈[-4,0]，
\[
|\sum_i p_iv_i-\sum_iq_iv_i|\le4\,TV(p,q)\le4\rho.
\]
按概率差正负部分分解即可证明，4为完整值域长度。

已有后继区间[L_i,U_i]时，按q作Q48/Q32 meanFlow得[N_L,N_U]。
令κ=e_hi/2^48，r=ceil(4κρ·2^32)/2^32，
真实父值包含于[max(-4,N_L−r),min(0,N_U+r)]。

零q atom若没有完整求解分支，只有在其真实续值与预定fallback有有效[-4,0]界时，才可由TV项保守覆盖。
未知事件不在支持、没有续值范围或没有可执行fallback时，保持未决。
这不赋予遗漏atom精确值，也不产生可执行策略。

服务宽度预算为
\[
B_n=\beta_{\rm num,n}+2r_n+\kappa_n\sum_iq_{ni}B_i,\qquad
\beta_{\rm num,n}=(e_{\rm hi}-e_{\rm lo})/2^{48}+2/2^{32}.
\]
统计和压缩误差进入2r，再沿DAG所有入边传播；共享后继必须累加全部权重。
动作的relaxed upper取max，固定策略沿selected child。
dag_error_regret_v1的前向ω缺陷恒等式适用于这个固定q及其局部预算。

## 7. 采用门与策略遗憾

共同置信事件覆盖固定profile所有cell、所有n，其上区间对该固定结构内任意策略成立。
因此数据依赖选择策略、停止采样仍有效；不能每轮重置δ或只保留有利结果。

对共享public-key约束，relaxed upper是可行策略类上界；
下界须来自完整相容的可执行π。
以至少1−δ的概率，
\[
0\le V^*_{\rm feasible}-V^\pi\le U_{\rm relaxed}-L_\pi.
\]
lower_a>max_{b≠a}upper_b可确认共同事件上的local最优性。
平局、重叠、预算耗尽仍未决；统计置信结论和确定数值结论分别报告。

训练/权重编辑应在同一真实decision context比较完整NDU候选下界与现行上界。
已经发生的评估、求解、编辑、回滚费用和clock不可删除；未来费用按原terminal成本进入flow。
若当前有限策略类已经最优，proxy loss下降而policy不变不构成真实NDU提升。

## 8. 一个可解的样本分配子问题

固定policy、κ、图、物理单样本成本c_j>0，用确定最大n冻结log因子后，
统计根宽度上界为Σ a_j/√n_j加固定数值与压缩项。
连续放松min Σ a_j/√n_j subject to Σ c_j n_j≤B，对a_j>0有唯一内部解
\[
n_j=\frac{B(a_j/c_j)^{2/3}}{\sum_k a_k^{2/3}c_k^{1/3}}.
\]
Lagrange条件与n^{-1/2}的严格凸性给出证明；整数配额、最低样本和硬帽另处理。
a_j含完整前向ω、κ及统计因子；共享后继合并入边权重。

这是固定误差系数下的采样分配子问题；policy/law/cost变化后须重算。
固定D的压缩误差未必随n消失，达到此误差下限后增加样本可能无用。
需要更强且已证明的核、不同抽象或保留未决，不能只继续增加计算时间。

## 9. 自然连续模态的剩余条件

若真实law连续无原子，有限经验law与它的TV恰为1：取经验支持集即可证明。
因此不能把有限观测latent点当作完整支持并期待TV随n缩小。

可行接点是有证明的有限状态抽象和完整结果支持，或适合连续分布的距离及续值稳定性界。
Wasserstein需要相应Lipschitz界；first-passage/reset/argmax边界还要单独处理。
当前joint_world_model字段不自动证明这些条件；真实四模态adapter、状态充分性和动态P仍独立推进。

## 10. 固定参考范围

参考只验证预选半径的严格指数不等式、count槽压缩、准确TV和Riccati范围传播。
没有新训练数据、模型、云、原Rust执行或owner变更，也不宣称代码能验证采样假设真实性。
所有向量、解析期望及预算先冻结；RESULT/EXECUTION另记原实际与失败。

## 11. 独立审阅后的接合说明

策略比较中的 π 与 V* 必须属于同一可行策略类。若系统有 risk、actor、共享 public-key 或其他约束，
π 的完整可行性需要独立满足；单个节点的 strict gap 不会自动拼接成全局相容策略。
原遗憾上界仍使用完整相容策略的下界与 relaxed 上界。

样本分配中的冻结 a_j 包括依赖 q 的前向占用权重。
未来样本重新估计或压缩改变 q 时，应重算这些系数或使用已证明的统一上界，
不能把本次固定系数的连续放松解直接当作自适应全局 NDU 最优分配。

12 个固定统计场景是数值条件的独立检查场景，不是给 12 个新 cell 各分配 α=1/4 的联合置信活动。
实际接入时必须登记 cell 身份及 α，确保总和不超过 1；同一 cell 的不同 n 由定理1统一覆盖。

本可读证明保留原冻结正文，附上独立审阅说明。原 source/actual envelope 内的证明字节、
固定计划、参考入口和结果均保持原样；没有重跑原参考入口。

# 候选自身生成分布：离散目标、有限改进与可扩展验收

绑定 M fc39ac08d7fadf8fcb9d11e5c3ab8cb710e2ca7c、T ae8ae423f7811f6b896e9da2039fe07a426b9b0f、codec 1e6ede5207f0a41ab642e5d551460e025e1b5f97、W 97481871a5e3907985dc8bc9cbfa88364450a4d8。本推导属于后继方法论，不改冻结的一次14块更新、32底线、Q32间隙或预算，没有运行新候选。

## 实际目标与替代目标

实际T.integer_policy对legal菜单归一化，以D=16、每合法动作至少1份、剩余按最大余数分配。完整H2叶概率总数1024。文本经过合法UTF8选择和EOS，图像/视频经过8bit RGB、音频经过16bit PCM量化。实际字节决定反馈、结构完成状态、有理质量及支付；失败叶整体支付−1，概率保留。M.soft_partition使用连续策略、soft feedback和soft quality，提供可导提案信号。

**局部常值命题。** 把张量算术改为连续实数算术、保留实际离散解码和整数分配规则。若某参数处全部有限次解码、舍入、合法菜单及配额分配都处于同一严格分支区域，则存在邻域，使每条canonical路径的原始媒体、叶质量、支付和count不变。因此固定cohort实际CE及32条件均值在该邻域常值。

证明：根输出连续，有限严格比较给共同邻域使根离散输出不变。公共反馈固定后，连续advance/head/policy和严格比较给子节点共同邻域。有限深度归纳覆盖全树；固定count、质量、费用、FAIL给固定支付分布。不要求连续状态、head哈希或完整轨迹身份不变。实际F32 checkpoint域离散；上述是数学扩展，不把F32假作可微。没有严格分支余量的点不由本命题处理。

完整autograd链验证只证明声明的替代目标梯度。soft梯度不能当实际字节CE的无偏梯度，soft loss下降不推出实际law改善。当前全树门仍是独立接受步骤。

## 可导随机law的训练恒等式

后继若在开放参数邻域采用可导law p_theta(omega)、固定支配测度和共同正支持，支持外密度恒为零，并满足支付及密度的微分交换积分/可积条件，令

\[
Z_\theta=\int p_\theta(\omega)e^{-\eta R_\theta(\omega)}d\omega,\quad
J_\theta=-\eta^{-1}\log Z_\theta,\quad\eta>0.
\]

定义 dQ_theta=p_theta exp(-eta R_theta)/Z_theta d omega，则直接微分得

\[
\nabla J_\theta=
\mathbb E_{Q_\theta}[\nabla R_\theta-\eta^{-1}\nabla\log p_\theta].
\]

支持改变的边界不能省略零密度处的导数质量。例如p_theta=(1−theta,theta)、R=(0,1)、eta=1在theta=0的单侧真导数为1−exp(−1)，只按现有Q支持计算score却给1；该点不满足上述开放共同正支持假设。也可另用明确的密度导数绝对连续条件处理，但本页不扩展。

若omega包含完整离散token/媒体随机选择，支付仅依赖omega和固定目标，直接支付导数为零，剩风险加权score项。law导数必须对应实际采样规则；把连续softmax score用于当前D16整数law不满足此前提。Z、风险倾斜与score估计仍有方差和数值问题；此式也不证明权重编辑自动取代BP。当前实验未切换law；后继切换必须同时绑定训练、推理及验收，费用、FAIL、时间和停止仍属实际生成过程。

## 有限严格接受链

设未来每次都比较同一cohort、费用/质量/eta、Q32规则下的当前accepted模型。精确量化CE为J^Q_k，支付全在[−1,1]。每次提交满足

\[
L^Q_{k+1}-U^Q_k>\varepsilon,\quad L^Q_{k+1}\le J^Q_{k+1},\quad J^Q_k\le U^Q_k.
\]

则每次 J^Q_{k+1}−J^Q_k>epsilon。N次提交给N epsilon < J^Q_N−J^Q_0<=2，所以N<2/epsilon。epsilon=2^-32时，接受数至多2^33−1=8,589,934,591。

这只限制接受次数。两次接受间可能有任意多HOLD，循环仍可能无限提出拒绝候选；不是运行时间、驻点、Pareto最优、共享NN全局最优或总体优势证明。改变目标、规则或非当前基线后不可拼接此界。当前只有一次提案，未执行接受链。

## 大树抽样的明确条件与代价

支付R属于固定[a_R,b_R]，X=exp(−eta R)属于[a_X,b_X]=[exp(−eta b_R),exp(−eta a_R)]。候选在审计前冻结，对真实执行law取得n个条件独立样本。Hoeffding有界均值界对K项分配风险alpha，令

\[
r_n=(b_X-a_X)\sqrt{\log(2K/\alpha)/(2n)},\quad
\ell_X=\max(a_X,\bar X-r_n),\quad u_X=\min(b_X,\bar X+r_n).
\]

CE区间为[-log(u_X)/eta,−log(ell_X)/eta]。质量q属于[0,1]，用同式范围长度1。联合界不要求不同模态互相独立，每一项自身的样本条件仍须满足。全局CE按事前固定情境混合采样；分层估计须另用对应界，不能用变化的情境频率代替原目标。

K=34可对应两个全局CE均值与8×4候选条件质量均值，kappa为已精确冻结值。以CE新区间下端对旧上端、质量下端对kappa。精确已知旧CE可少采一项；若kappa也靠抽样，需要额外误差项。

R属于[−1,1]、eta=1时，log导数界给每个区间端点对plug-in CE的偏差至多

\[
(e^2-1)\sqrt{\log(2K/\alpha)/(2n)}.
\]

控制该上界到g/4的充分条件是

\[
n\ge8(e^2-1)^2\log(2K/\alpha)/g^2.
\]

K=34、alpha=.05时，g=2^-32给约4.34644×10^22，g=.001给约2.35621×10^9。这是此保守通用界的充分标定，不是必要样本下界、实测成本或实际门接受保证。精确小树的极小Q32间隙不能直接视为廉价抽样精度。方差信息、公共随机数配对、控制变量与专门界需另证和实测；本推导不改当前间隙或底线。

## 饱和底线与结构证明

文字kappa精确为1。有限次[0,1]质量样本全为1不能无额外结构地证明均值1。令q以概率delta>0为0、其余为1，n样本全1概率(1−delta)^n可任意接近1。一个对所有均值<1均控制错误接受概率alpha的有限样本规则，不能仅凭全成功数据，在均值1边界获得高于alpha的统一接受把握。

三支持文本命题提供结构路径：固定memory路由的三种完整文本都正确，就精确保证该context每个正概率叶的文字q=1。新候选仍须重新检查支持；其余24底线分别验收。该推理不自动覆盖任意prefix、连续噪声或新FAIL定义。

可扩展训练因而需要精确不变量与统计检验结合。把32个精确非降条件全部替为有限样本下界，在零余量处会遇到功效问题；证明相同输出可处理某些等式约束。

## 自适应提案与反复查看

若第t候选只依赖过去，冻结后取得新审计样本，可取alpha_t=6alpha/[pi^2(t+1)^2]。条件覆盖加联合界使全序列错误接受概率<=alpha。候选内部若依观测选择停止样本数，固定n界不自动适用；需固定n、对查看次数再分风险，或使用满足前提的time-uniform confidence sequence。同一开发集反复选择后套用固定候选界不满足条件。

这是后继协议推导，尚未实现。HIA可承载law/参数版本不变性、审计样本归属、风险额度和Q32比较；F32张量、采样、反向传播和环境成本仍需接线。当前训练继续原完整枚举协议。

## 原始文献

Hoeffding (1963), Probability Inequalities for Sums of Bounded Random Variables, Journal of the American Statistical Association 58(301):13–30, https://doi.org/10.1080/01621459.1963.10500830 。只使用有界独立均值浓缩；CE变换、law绑定、数值标定及饱和论证在本页推导。

Howard, Ramdas, McAuliffe and Sekhon (2021), Time-uniform, nonparametric, nonasymptotic confidence sequences, Annals of Statistics 49(2):1055–1080, https://doi.org/10.1214/20-AOS1991 。引用time-uniform框架作为后继方法，未声称已实现或复现其算法。

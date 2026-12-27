# 有限校准数据到受限 NDU 训练组合的同时系数界

本文接续[联合采样与受限步长定理](../JOINT_CONVEX_THEORY_ZH.md)，解决其中二阶矩、成本和梯度强度未知的问题。下文为条件性推导与数据合同；当前分类任务头实验并未提供真实全模型梯度。

## 1. 固定当前模型与校准律

冻结参数 theta、完整目标 f、K 个合法采样层以及 p_i>0、sum p_i=1。f可以是固定风险系数下与全局 entropic NDU 同序的完整路径指数矩；一般递归NDU需要其正确全模型导数，不能用终端分类loss替代。真实单样本全目标导数为H_i，均值mu_i，定义

\[
g=\nabla f(\theta)=\sum_i p_i\mu_i,\quad
A_i=p_i^2E\|H_i\|^2,\quad M=\|g\|^2,\quad c_i=E C_i.
\]

p是完整目标分解权重，q是计算样本的采样概率；二者都不自动等于推理时的输出组合控制。模型变化后重新建立系数身份。

要求采样前已知确定支持界

\[
\|H_i\|\le G_i,\qquad 0\le C_i\le B_i.
\]

G、B不能取已观测最大值。各层样本数m_i>=1在本轮采样前固定；不同校准episode独立，当前参数和law不变。一个episode内的梯度与成本可以相关，梯度坐标不要求独立。

对于归一化指数矩X=exp[-rho(R-a)]，固定rho>0，并在本轮对theta求导时冻结归一化常数a。若真实总reward下界a、完整轨迹score范数S_i、reward总参数导数范数T_i都有合法支持界，则H=X(score-rho*dR)满足G_i=S_i+rho*T_i。若a随theta变化，完整导数还必须包含X*rho*grad a，支持界也应加入该项；不能沿用冻结a的公式。这需要完整模型、停止、失败依赖的导数；局部分类梯度或经验counts不自动提供它。原导数接口见[固定风险系数指数矩训练](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/10db4253a1fcd19d66ac27b32d1ac87eb11d4d30/research/ndu_completion_20261219/recursive_control_20261222/policy_state_training_v1/moment_training/ENTROPIC_MOMENT_TRAINING_ZH.md)。

## 2. 二阶矩与成本上界

记录并绑定以下统计量：

\[
\bar H_i={1\over m_i}\sum_j H_{ij},\quad
\bar U_i={1\over m_i}\sum_j\|H_{ij}\|^2,\quad
\bar C_i={1\over m_i}\sum_j C_{ij}.
\]

选择失败预算delta_Ai、delta_Ci∈(0,1)，定义

\[
r_{Ai}=G_i^2\sqrt{\log(1/\delta_{Ai})/(2m_i)},\quad
r_{Ci}=B_i\sqrt{\log(1/\delta_{Ci})/(2m_i)},
\]

\[
\bar A_i=p_i^2\min\{G_i^2,\bar U_i+r_{Ai}\},\quad
\bar c_i=\min\{B_i,\bar C_i+r_{Ci}\}.
\]

分别有P(A_i<=bar A_i)>=1-delta_Ai、P(c_i<=bar c_i)>=1-delta_Ci。证明：把||H||²与C缩放到[0,1]，应用单侧有界均值偏差界；确定支持上界与统计上界的最小值仍是上界。G_i=0或B_i=0的对应量恒为0，直接处理。

基础不等式见Hoeffding (1963), Theorem1 (2.3), JASA58(301),13–30，DOI [10.1080/01621459.1963.10500830](https://doi.org/10.1080/01621459.1963.10500830)；[原文扫描](https://www.cs.rpi.edu/academics/courses/spring06/random/hoefding.pdf)。

## 3. 不依赖参数维度的梯度强度区间

令

\[
\widehat g=\sum_i p_i\bar H_i,\qquad
V=\sum_i p_i^2G_i^2/m_i.
\]

独立episode的零均值误差交叉项消失，因此

\[
E\|\widehat g-g\|^2
=\sum_i{p_i^2\over m_i}E\|H_i-\mu_i\|^2\le V,\qquad
E\|\widehat g-g\|\le\sqrt V.
\]

替换一个层i样本，F=||hat g-g||的变化不超过2p_iG_i/m_i；所有样本变化常数平方和为4V。于是

\[
P\left(\|\widehat g-g\|>\sqrt V+
       \sqrt{2V\log(1/\delta_g)}\right)\le\delta_g.
\]

记右侧半径为R_g，由反向三角不等式，在同一事件上

\[
m_-=(\max\{0,\|\widehat g\|-R_g\})^2\le M,
\]

\[
M\le m_+=\min\{(\|\widehat g\|+R_g)^2,(\sum_i p_iG_i)^2\}.
\]

V=0时所有有贡献的H_i恒为0，直接返回[0,0]。上述推导无需各坐标独立。

### 有界差分步骤的自包含证明

设输入X_j独立，第j输入的变化对F影响至多a_j。逐个暴露输入形成Doob条件均值鞅；固定已暴露前缀后，第j增量均值为0，条件支持区间长度不超过a_j。后者来自对未来输入使用相同耦合，逐点比较后取均值。

任意均值0、支持区间长度a的Z，令psi(lambda)=log E exp(lambda Z)。其二阶导数是倾斜law下的方差；该law仍在原区间，故psi''<=a²/4。由psi(0)=psi'(0)=0积分，psi(lambda)<=lambda²a²/8。逐次条件化得E exp[lambda(F-EF)]<=exp[lambda² sum a_j²/8]。Markov不等式取lambda=4t/sum a_j²，得P(F-EF>=t)<=exp[-2t²/sum a_j²]。代入4V和t=sqrt(2V log(1/delta_g))即得本节常数。

有界差分方法的原出版条目为McDiarmid (1989), Surveys in Combinatorics141,148–188，DOI [10.1017/CBO9781107359949.008](https://doi.org/10.1017/CBO9781107359949.008)；本节给出了实际使用的单侧推导。

## 4. 对所有合法q和步长同时有效

并集界给出

\[
P\{A_i\le\bar A_i,c_i\le\bar c_i\ (\forall i),m_-\le M\le m_+\}
\ge1-\delta_g-\sum_i(\delta_{Ai}+\delta_{Ci}).
\]

该事件约束真实系数，而非枚举q。所以可以看到校准结果后，在连续的q_i>=l_i、sum q_i=1与合法步长空间优化，无需额外按q的候选数做并集。

这不包含反复查看同一数据后自适应增加m_i。本文样本数本轮预先固定；序贯增加需要给每次查看分配同时失败预算，或另证适用的置信序列。

更新必须使用校准数据以外的新样本。条件于校准结果，从所选q抽I，再按层i的真实law抽H_i，用Y=p_I H_I/q_I，则E[Y|calibration]=g。n个新样本条件独立；q由校准选择不破坏这条无偏性。

错误复用的精确反例：两层p=(1/2,1/2)，H_1=H_2=1，真g=1。先均匀抽一个pilot层I，然后设q_I=3/4、另一层1/4。若把pilot当成新q样本重新加权，p_IH_I/q_I恒为2/3。条件于新q，原I已经不是从q抽取。保留原propensity用于其他合法估计是另一种更新律，不能给旧样本更换新分母。

## 5. 校准和求解成本计入同一轮

将已支付的校准成本与求解、导出、固定调度的有效成本上界合计为k0>=0，并在选择(q,eta)前冻结。求解器本身采用预先固定的工作上限，避免用求解结束后才知道的成本反过来声称先前配置已经最优。实际成本低于上界不影响下面的保证；事后用实测成本评价同一候选也可以，但不能把它标为针对新成本重新求得的最优解。固定新批次大小n，令

\[
\widetilde c_i=\bar c_i+k_0/n,\quad
\bar C(q)=\sum_i\widetilde c_iq_i,\quad
\bar S(q)=\sum_i\bar A_i/q_i.
\]

要求所有tilde c_i>0。条件于本轮校准及求解结果，全轮期望成本<=n*bar C(q)。所有成本使用同一物理单位；漏掉校准或求解成本会夸大每成本改善。

设f真实平滑常数L，所有可能更新线段位于合法域。对theta'=theta-eta*Ybar，在校准有效事件上，

\[
E[f(\theta)-f(\theta')\mid calibration]\ge
\Delta(q,\eta)=\eta m_--{L\eta^2\over2n}
              [\bar S(q)+(n-1)m_+].
\]

再要求真实全轮条件期望成本严格为正。tilde c_i>0只保证成本上界为正，不足以保证真实分母非零。若Delta>=0，除以全轮期望成本上界得

\[
{E[f(\theta)-f(\theta')\mid calibration]\over
 E[\mathrm{cost}_{whole\ round}\mid calibration]}
\ge{\Delta(q,\eta)\over n\bar C(q)}.
\]

这是期望改善除以期望成本；单路径改善/成本的期望、随机截止批次另需分析。

采用t_i=tilde c_i*q_i/bar C、H=sum t_i/tilde c_i、z=eta*H，得到联合凹优化

\[
\Psi(t,z)={m_-\over n}z-
{L\over2n^2}\left[\sum_i{\bar A_i\widetilde c_i z^2\over t_i}
+{(n-1)m_+z^2\over H}\right],
\]

\[
\sum_i t_i=1,\quad t_i\ge l_i\widetilde c_iH,\quad
0\le z\le\eta_{\max}H.
\]

若局部平滑域为当前点半径r的球，||Ybar||<=max_i p_iG_i/l_i，所以eta_max<=r/(max_i p_iG_i/l_i)足以保留全部更新线段；分母0时更新本来为0。其他参数或输出风险约束仍需按实际更新验证，欧氏半径不会自动保留任意非线性约束。

m_-=0时Psi最优值为0，z=0达到。这表示当前数据不能保证正改善，不是模型达到全局最优。后续有界轮可使用更多校准数据或更紧有效支持界。

## 6. 有理包围计算

每个失败预算可选2^{-b}，b为预注册正整数。由于log2<1，以b替换log(1/delta)=b*log2只扩大半径。二阶矩半径用G_i²*sqrt(b_Ai/(2m_i))，梯度半径用sqrt(V)+sqrt(2V*b_g)，并集失败预算仍不大于sum 2^{-b}。

使用受计数整数平方根的向上界；不得向下近似置信半径。如果||hat g||∈[u_-,u_+]、R_up>=R_g，取

\[
m_-=(\max\{0,u_--R_{up}\})^2,\qquad
m_+=\min\{(u_++R_{up})^2,(\sum_i p_iG_i)^2\}.
\]

预算耗尽时保留已完成合法界；无法建立界则返回未完成。此计算只需有理算术及整数平方根，不调用模型或随机数。

可手核配置：K2，p=(1/2,1/2)、G=(1,1)、m=(4096,4096)、b_g=8，故V=1/8192、R=5/sqrt8192，R²=25/8192<1/256。若hat g=1，向上半径1/16给m_-=225/256、m_+=1（使用确定支持上界）。这是系数算术示例，不是真实模型观测。

## 7. 多轮自适应参数

轮t开始时，条件于过去，冻结当前theta和合法law；用本轮独立校准及新更新批次完成上述过程。选择sum delta_t<=delta，例如delta_t=delta/[t(t+1)]，t>=1。各轮条件失败概率的期望与并集界，给出所有轮系数事件同时成立概率至少1-delta。

有效事件上的结论是每轮条件期望下降。个别实现的更新可以变差，也不自动证明最终候选的测试集泛化。实际逐输出风险与独立保留集评价仍按整体目标执行。

## 8. 梯度截断的接法

不能靠事后截断原梯度来证明本文Gi。截断估计tilde H的均值tilde g一般不等于真实g，线性下降项随之改变。

若另有真实有效偏差界||g-tilde g||<=beta，对截断样本应用前述区间，得||tilde g||∈[a,b]，则

\[
g\cdot\widetilde g\ge\|\widetilde g\|^2-\beta\|\widetilde g\|
\ge a^2-\beta b=:s_-.
\]

二阶矩使用截断后的bar A与tilde M上界b²。如果s_->0，把联合目标线性系数m_-换为s_-、D换为(n-1)b²，仍是同一凹结构的有效下降下界。若s_-<=0，只能报告零步的保守保证，不能把负alignment界截成正数。此偏差版本应有独立数据profile，s_-不得标为真实||g||²下界；beta未知仍是未知。

## 9. 接入点

实现读取一次冻结校准批次，核对完整梯度/成本向量、原law、支持界、固定m_i与失败预算，输出bar A、tilde c、m-/m+及原统计来源。送入joint capped solver，再按实际q抽新的更新批次，保留完整参数更新、全轮成本与独立风险结果。

当前FIT64任务头/共享表实验提供任务读出与有限law推理值，不提供本章真实H_i。HIA可以实现有界统计累计、定点/区间转换、求解与成本记录；全模型梯度law及其支持界由模型层提供。

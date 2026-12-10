# 带完整特征邻域约束的 Q24 动作编辑

## 本轮修正的具体问题

原点合同要求修复一个已知错误、保持另15个已知状态的路由。LP、SLSQP与后续精确整数最优解均通过了这个合同和真实native回放。但最小改变量目标会把某些保护状态推到动作边界；原LP最小guard gap为19个Q24单位，SLSQP为22，精确整数最优解为1。此前的逐行包络无法为其中一个guard保证一个Q24单位的特征扰动。

新的合同事前固定 r=32，保护每个已知中心周围全部3,072维整数特征的L∞邻域，同时保持原参数mask、15个guard、原4,194,304 logit漂移限额、target的65,536 margin与全部原生范围。这里增加的是条件化数值域要求；没有新增用户、任务标签或把曝光过的样本重新称为holdout。

## 1. 鲁棒连续约束

沿用Q=2^24，真实归一化特征x、中心c和rho=r/Q。mask含F=31个可编辑feature与一个bias。每个action的实数增量为delta_a，统一epigraph为t，满足每个可编辑坐标|delta_aj|<=t。bias输入固定为1，不计入F。

设z_a(c)是parent共同整数累加器除以Q²，phi(c)是mask上的归一化特征（包括bias1）。当全部输入坐标偏离中心至多rho时，有

\[
|\delta_a^\top\phi(x)-\delta_a^\top\phi(c)|\le F\rho t.
\]

parent输出变化界使用全部3,072维真实权重，而非只看可编辑子空间：

\[
|z_a(x)-z_a(c)|\le\rho\|w_a\|_1,
\]
\[
|(z_a-z_b)(x)-(z_a-z_b)(c)|\le\rho\|w_a-w_b\|_1.
\]

上述w是归一化实数权重w_q24/Q。量化增量每坐标误差<=1/(2Q)，整个邻域上的统一每行误差界为

\[
E_{\max}=\frac{\|\phi(c)\|_1+F\rho}{2Q}.
\]

因此，对期望winner a与每个b，以下线性不等式足以保证实际Q24输出的整数margin至少m：

\[
z_a(c)-z_b(c)+(\delta_a-\delta_b)^\top\phi(c)
\ge\rho\|w_a-w_b\|_1+2F\rho t+\frac{m+2}{Q}+2E_{\max}.
\]

guard取m=1，target取原65,536。对candidate每个action的合法输出范围，采用

\[
|z_a(c)+\delta_a^\top\phi(c)|+\rho\|w_a\|_1+F\rho t
\le8-E_{\max}-1/Q.
\]

对于原guard数值漂移限额T，采用

\[
|\delta_a^\top\phi(c)|+F\rho t
\le T/Q-E_{\max}-2/Q.
\]

绝对值展开为两条不等式。统一的t仍由所有正负epigraph约束绑定，目标仍是min t；这是新鲁棒充分域上的优化问题。旧点合同的有理数最优值及整数全局最优值不能搬到这里。LP是浮点proposal，最后是否合格由实际量化后的精确整数检查决定。

## 2. 量化后直接检查完整邻域

最终采用对增量nearest-even后的真实整数参数。为避免把浮点LP容差当成证明，代码重新计算每个行差在有界整数feature box上的最小共同累加器差D_min。

对任意整数A，s=trunc0(A/Q)，余数A-Qs满足|A-Qs|<=Q-1。于是

\[
Q(s_a-s_b)\ge(A_a-A_b)-2(Q-1),
\]

从而在整个box上

\[
s_a-s_b\ge\left\lceil\frac{D_{\min}-2(Q-1)}{Q}\right\rceil.
\]

此界保留了两行共用同一个输入的关系。实现同时计算逐行区间给出的下界，取两个有效下界的较大者。guard还检查parent在同一box的原winner，避免只保证candidate而漏掉父行为变化。

设DeltaA(x)是candidate与parent同一行累加器的差，精确仿射区间给出M=max_x|DeltaA(x)|。则整个box的整数logit漂移至多

\[
|s'_a-s_a|\le\left\lfloor\frac{M+2(Q-1)}{Q}\right\rfloor.
\]

以上两个式子都覆盖累加器跨零。全部action/value/U的原生输出范围、非负U和不abstain同时检查。value/U权重、bias、threshold必须与parent逐字一致；head digest不因数值辅助行不变而保持。

两个未修改child head也按当前真实选择逐个检查整个box，保证严格semantic winner与合法范围。原profile和全部head先按实际Rust canonical前像重算身份，JSON解析拒绝重复键和非有限值。未经认证的特征来源仍不能因通过数值检查而获得数据使用或部署授权。

## 3. 当前执行结果

冻结r=32后只有一个HiGHS提案。数值目标为0.6855571225910811，最终最大整数增量为11,501,740；原点合同整数全局最优为11,442,199，两者解决不同约束的问题。新候选的全部精确整数box检查通过：15个guard的最大漂移上界为4,194,286，小于原4,194,304限额；candidate最小guard margin下界801；target margin下界66,335，大于原65,536；child最小semantic margin下界29,469。

这些是由最终整数参数推出的域内下界和上界，不是随机扰动抽样。构造过程中有95次参考head读出、0次fresh encoder/teacher/native调用；实际native材料化和完整Circuit冷回放另列原件，不能由此参考结果代替。

随后真实Rust任务 `1a25e63c22e-10ced-1230` 完成材料化、独立head冷加载、parent与candidate各自的Circuit prepare/SQLite恢复六步，exit 0。取回实际candidate文件SHA256为 `869174e33a295a13af097eeca8e8519746b4198f2b21f109fa2451aea8c73e50`，canonical head digest为 `0c598964df879a0132710e353cfc930f286ff2fcdd7196042c1b8f4e5ea58147`。

`verify_robust_native.py` 对这份实际载荷重新计算parent、candidate与两个child的canonical身份；逐参数核对实际结果与request的nearest-even整数增量；核对16个中心点的实际材料化读出、冷Circuit路由与所选child语义；最后直接从实际整数权重复核整个box。全部通过，得到与proposal逐项相等的边界值。此复核新增80次纯参考head读出，0次solver/native/encoder/teacher调用。实际六步native回放的143次head执行按源控制流单列，未把参考检查重复计成原生执行。

源码与原始协议均保留：先前identity-v1包络程序只比较claimed digest，后来补上Rust canonical前像重算。原始v1输出未覆盖；v2和实际载荷复核才用于最终身份判断。独立复核还验证529组跨零/整除边界累加器对、174个有符号/裁剪feature点，以及r=0时65变量/268约束与原点合同矩阵完全一致。

这个结果说明可以保留原任务及原数值门，同时把“只在点上正确”的提案推进为具有明确feature域的候选。它尚未给出原始prompt扰动到feature距离的界，也没有给出新任务结果标签，因此不作为新的任务泛化或真实用户效用证据。

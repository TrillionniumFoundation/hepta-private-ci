# 已保存 A 二原子 law 的一维降维、Lipschitz 界与有限区间误差界

## 0. 身份、目标与本次实际范围

本文件使用冻结 A `hard_quality_finite_dag_law_v1r1`，MF `ec4b07840044aa3c9a02f0e73f6dee4c330956829c79e82778478be41153d119`，以及根审过的五份私有输入原件。BEFORE 为22143 B / `2f71388b73f5705b2bd9c851a42c01499158b78288323803bcdb7940290c5ede`；ROOT_NEW_INPUT_REVIEW 为 `bdde29bb1a28bfed8e881b86c23b600cdefc7ebd9a0420655a9c592c0fbf2309`。全部精确 pin 与保存有理数表在 `evidence/SAVED_RATIONAL_REVIEW.json`。

根已审来源声明的是两个原观察、36束/144个已保存 payload、1692个公共 logit 词和18个固定二元支持；并不声称本文件重新下载了39MB原 subset、重新评分、执行了新 A/B 或获得训练收益。本次只核保存数据与解析公式，没有计算任何新 exp/log/tanh/cubic、端点、DP、模型、codec 或 native。

本定理中的 J 是 **新 A 的 exact-word-real 二原子 law 的 `J_raw`**。原 encoder、W、T_bias、state、event、ψ、费用与硬 payoff 均固定。它不是旧实际 IEEE J，也不是普通94字符 deterministic codec 的质量函数。以下连续扩展和未来网格是新分析方案，不改变旧 A 的一次固定提案/两个端点入口、输入或接受标准。

## 1. 源码精确定义

`hq_inputs.validate` 固定公共 pre-target top2，并核每个二原子 hard joint 为 `(mean(H_T,H_I,H_A,H_V)+min(H_T,H_I,H_A,H_V))/2`。实际18个支持全按顺序为 `[105,97]`。`hq_oracle.evaluate` 使用

`Fraction(original_logit_word) + Fraction(beta_word)`，

没有先把新 logit 和舍回 binary64。原 `strict_n2.evaluate._terminal` 对这两个原 hard payoff 使用 η=4 的 normalized CE。其余 `_row` 保留8个 C0、两次 action raw CE 和一次 context raw CE，以及原费用位置。

对节点 v 记两原 logit 的精确差 d_v=ℓ_v,105−ℓ_v,97，硬 joint 为 h_v,105、h_v,97。令

\[
\delta=\beta_{105}-\beta_{97},\quad
p_v(\delta)=\frac{e^{d_v+\delta}}{1+e^{d_v+\delta}},
\]

\[
T_v(\delta)=-\frac14\log\{p_v(\delta)e^{-4h_{v,105}}+
(1-p_v(\delta))e^{-4h_{v,97}}\}.
\tag{1}
\]

这一定义逐项对应保存源码；没有从普通 argmax 输出重建新的 hard outcome。

## 2. 精确降维定理

**定理1。** 固定上述原输入和所有非 β 数据，在源码准入的1/16盒内，存在由该原树唯一确定的一元函数 F，使新 A 的 exact-real J 满足

\[
J(\beta)=F(\beta_{105}-\beta_{97}).
\tag{2}
\]

证明：18个 normalized terminal CE 的分子、分母同时乘上 `exp(β97)` 后完全约掉；其它92个 β 根本不出现在这18个固定支持中。8个 C0 的权重、增量、a、κ、A 和费用固定；action/context log词也固定。沿65节点有限树逐层代入，所有后继值只能依赖 δ。证毕。

因此 exact-real 梯度为 `F'(δ)(e105−e97)`，Hessian 的秩至多1；92个未使用坐标加上共同平移方向组成93维平坦子空间。这里的“唯一”指由固定原输入确定的 F，不是唯一的最优 β。

注意 `J_raw` 的名称并不破坏本定理：**终端仍 normalized，action/context 才 raw，且后两层 log词不随 β 变化。** 两行固定 raw-mass offset 可能不同，穿过 context 非线性聚合后不能笼统合并成一个全局常数；本文件完全保留原 raw 计算，没有把 J_raw 换成 J_normalized。

实际 β 盒 `|β_c|≤1/16` 的连续像恰为 `I=[−1/8,1/8]`。反向提升可取 β105=δ/2、β97=−δ/2，其余0。对原有限 binary64 owner，只能断言其 contrast 集合是 I 的子集；任意实 δ 不一定是该格式可表示的 owner。第7节的 dyadic 网格专门选取可精确表示的提升。

## 3. 终端的一维导数与全局界

记 Δh_v=h_v,105−h_v,97，σ(t)=1/(1+exp(−t))，t=d_v+δ。由两个 logsumexp 求导，

\[
T'_v(\delta)=\frac{\sigma(t)-\sigma(t-4\Delta h_v)}4.
\tag{3}
\]

由于 `σ'(t)=σ(t)(1−σ(t))≤1/4`，对所有实 δ 有

\[
|T'_v|\le\min\{1/4,|\Delta h_v|/4\}=:L_v.
\tag{4}
\]

更紧的解析界为 `tanh(|Δh_v|)/4`；本文选用全有理的(4)，完全不需要计算 tanh。式(3)的符号与 Δh_v 相同。18个保存差号已逐项核对：row0 的九个 gap 都是 −5/152；row1 的七个为34942333/732441600，视频两个依次为31100543/651059200、839716289/17578598400，均为正。

在以下已核正偏导路径下，若18项全部非负且至少一项严格正，便可由(3)及链式法则推出 F 在 I 严格递增，右端点最优；全部非正且有一项严格负则左端点最优；全零则恒定。本次实际是9负、9正，因此这个快捷判据不适用。两行各自严格单调且方向相反，root 的正加权组合没有由此确定符号；不得跳过区间验证而报告端点最优。

H_I、H_A、H_V 在每个节点的两个 payoff 原字有理值相同，所以其 normalized terminal CE 恒等于该 payoff；后继 H 路径也只用固定 logs 与 normalized CE。这三列对 δ 的导数严格为零。H_T 不满足这个不变性。该结论由固定 payoff 表得到，不是新质量测量。

## 4. 本次固定系数的 C0 单调与 Lipschitz 条件

每个 event 的原常量为 p0=r0/(r0+r1)、p1=1−p0，s=x+−x−>0，a=1+ρ≥1，κ≥0，A≥0。按源先在两个 gross child 上减同一个 terminal fee，得到 u0、u1，然后定义

\[
a y+\kappa y^3=p_0u_0+p_1u_1-A\tanh^2 z,
\quad z=(u_1-u_0)/s.
\tag{5}
\]

左侧导数 `D=a+3κy²≥a`，因此所需有限输入范围内唯一解且光滑。令 K=2A tanh(z)sech²(z)，则

\[
\partial_{u_0}y=(p_0+K/s)/D,\qquad
\partial_{u_1}y=(p_1-K/s)/D.
\tag{6}
\]

一般不能省略绝对值而直接称 C0 收缩：若某个分子为负，子值增加可能使 y 减少。普适的安全界是

\[
|\partial_{u_0}y|+|\partial_{u_1}y|
\le (1+8A/(5s))/a.
\tag{7}
\]

证明所需有理常数：对 r=|tanh z|∈[0,1]，`r(1−r²)` 最大值为 `2/(3√3)<2/5`，最后一不等式平方化为25<27。因此 |K|≤4A/5。

于是以下纯有理条件充分保证本次固定 event 系数及共同 child 盒 `[-1/4,1]²` 上坐标单调：

\[
\min(p_0,p_1)\ge\frac{4A}{5s}.
\tag{8}
\]

成立时两偏导非负，且其和为1/D≤1/a，故对任意两对 child

\[
|C_0(u)-C_0(v)|\le a^{-1}\|u-v\|_\infty.
\tag{9}
\]

这是在本次共同 child 盒内沿线段积分均值定理的结论。后文所谓全域只指本次8组固定A系数及给定 contrast 域 I；不是对一般C0参数盒或普通codec的结论。若以后训练让 p、s、ρ、κ、A 变化，必须加其参数导数或重新证明，不能复用本固定系数常数。

## 5. 八个实际系数的精确验证记录

本次按原 IEEE 词的精确二进制有理值核了(8)，不是先四舍五入小数再比较。八个 margin `min(p)-4A/(5s)` 全严格正，最小值大于0.423。下表仅用近似小数显示；精确分子/分母和来源SHA全在保存验证记录。

| row / mode | a（显示值） | s（显示值） | 单调余量（显示值） | paid 对 δ 的 Lipschitz 上界（显示值） |
|---|---:|---:|---:|---:|
| 0 / 0、1 | 1.0892307318 | 2.0001241706 | 0.4237452571 | 0.00754999283 |
| 0 / 2、3 | 1.0892307318 | 2.0001478692 | 0.4232376921 | 0.00754999283 |
| 1 / 0、1 | 1.0892236992 | 2.0001255101 | 0.4237345158 | 0.01094968995 |
| 1 / 2 | 1.0892236992 | 2.0001499640 | 0.4232140358 | 0.01094968995 |
| 1 / 3 | 1.0892236992 | 2.0001499640 | 0.4232140358 | 0.01096405638 |

共同 terminal fee 保留在(5)内；current fee、dynamic-root fee 留在 C0 后；critic 留在 action CE 后。它们均与 δ 无关，因此减法的 Lipschitz 常数为1，但不能凭此把费用从 C0 内移到外面。

fixed-log raw/normalized CE 对 child 的偏导都为正且和为1。因此每行上界为其 Stop 上界与四个 paid 上界的最大值；最后 context 再取两行最大值。实际精确结果为

\[
L_0=5/608,\qquad L_1=34942333/2929766400,
\]

\[
\boxed{L=34942333/2929766400\simeq0.0119266617980191185,\quad
|F(\delta)-F(\delta')|\le L|\delta-\delta'|.}
\tag{10}
\]

该 L 在本次固定输入的 I 上有效，不扩大源码1/16输入盒，也不推广到其它C0系数或普通codec。它是保守上界，不是实际最大导数或观测收益。两行导数相反时真实 root 斜率可能小得多；本文件没有用未算出的抵消来缩小误差界。

## 6. 实值域与实现拒绝门

normalized terminal CE 总在[0,1]；减 terminal fee 后在[−1/4,1]。式(5)右侧在[−1/2,1]，唯一 y 在[−1/2,1]；减 current 与 dynamic-root fee 后 paid 在[−1,1]。Stop 在[−1/4,1]。

action logs∈[−16,0]且至少一个≥−2，故 action raw CE 在 `[−1−log(5)/4,3/2]`；再减 critic≤1/4，行值在 `[−7/4,3/2]`。context logs∈[−2,0]且至少一个≥−1，得到 root 在 `[−2,7/4]` 的保守实值域。它们均留在原 CE `[-4,4]` 门内。原 public logits绝对值≤255，加 |β|≤1/16 后仍<256；terminal anchored exponent 的真实跨度<515，远小于原1024上限。

这证明精确实函数的值域，没有替代实现的有向区间宽度、正 log 下界、4096-bit、operation、record、deadline 门。未来任何 grid 点若被这些原门拒绝，必须保存失败并返回未完成/INCONCLUSIVE，不能跳过该点又宣称全局误差界已完成验证。

## 7. 可实施的有限 epsilon-global 网格误差界

预声明 m、N=2^m、0≤m≤52、固定点数 K=N+1；取

\[
\delta_j=-1/8+j/(4N),\quad j=0,\ldots,N,
\]

并提升为 β105=δj/2、β97=−δj/2、其余0。这些 dyadic 数都可精确写入 finite binary64，满足原1/16盒；不需采用一个不可表示的连续最优点。

新注册的只读值评估器对每点返回严格区间 `[l_j,u_j]`，包含同一精确 F(δj)，并保存完整来源/owner/记录。定义

\[
LB=\max_j l_j,\quad
UB=\max_j u_j+\frac{L}{8N}.
\tag{11}
\]

I 内任意 δ 距某网格点≤1/(8N)，故 `sup_I F≤UB`；取实现 LB 的可表示网格点 j*，其真实值≥LB。因此只要 `UB−LB≤ε`，便得到

\[
\sup_{\delta\in I}F(\delta)-F(\delta_{j^*})\le\epsilon.
\tag{12}
\]

同一 UB 也界住 I 内全部原 binary64 owner；j* 是可行的实际字 owner。这是“固定 I 内值的 epsilon-global 误差界”，没有宣称 optimizer 唯一、严格局部增益、原 ordinary codec 改善或外部采纳。

若各点区间宽≤w，则 `UB−LB≤w+L/(8N)`。使用精确有理 ε、L、l/u 比较；浮点显示数字不参与门。也可把已保存当前点当作基线，只有 `l_j>u_current` 才能另作新 A 值严格改善声明。

| 预声明点数 | 只由 Lipschitz 造成的最大空隙 | 每点900000 gate 的总算量上限 |
|---:|---:|---:|
| 17 | 约9.31770453e−5 | 15,300,000 |
| 257 | 约5.82356533e−6 | 231,300,000 |
| 4097 | 约3.63972833e−7 | 3,687,300,000 |

表中全为有限整数/有理规划，没有运行这些点。这些上限不是时间保证，也不被旧 A 的 CPU600、598-record 或一次提案预算自动覆盖。第一版可预声明最多17点并只争取约1e−4级误差界；若区间宽或资源不足就明确 INCONCLUSIVE。

## 8. 更经济的区间分支方案与严格终止

也可预先固定最大深度 d、最多 K 次值调用和记录/字节/CPU/wall上限。初始取 I 两端；对任何已覆盖子区间 `[a,b]`，已有端点区间给出安全上界

`U_cell = min(max(u_a,u_b)+L(b−a)/2, u_a+L(b−a), u_b+L(b−a))`。

可再与一个确实覆盖该整段的有向 interval evaluator 上界取 min；不能把点 oracle 返回当整段返回。当前全局下界仍是所有已求点的最大 l。只细分满足 `U_cell>LB+ε` 的区间，按“最大上界、再最小左端点”固定顺序选取，中点用 dyadic 精确字提升。覆盖区间的并始终必须恰为 I；所有区间都被证到 `≤LB+ε` 才 PASS。达到K/d/字节/硬期限、任一点失败或仍有未覆盖/未剪枝区间时返回 INCONCLUSIVE/FAIL，不能把未完成区间丢掉。

来源最小集是已审五输入、ec4b完整源身份、此新 contrast/grid合同、每点完整 owner 与原299数学记录、网格覆盖/有理LB/UB关系。已有大生成档不需要为每点重读；其根准入与输入原件一次绑定，所有后续 source/input 前后不变仍须核。此方案不重跑模型、目标正文或 codec。

## 9. 为什么不能把误差界直接套给普通 codec

`hq_proposal.propose` 的 ordinary-codec 预测使用完整94个词，逐坐标 `RN64(original_word+beta)` 再取首 argmax；零偏置保留原 signed zero。它没有按两个原子抽样，也没有执行旧 codec/评分。式(2)证明的是 exact shared addition 后的 normalized 两原子 law；它没有证明原字 argmax 的 ties、其它92个 logits 的竞争或 downstream payload 相同。

即便另证某段内94-way赢家始终落在105/97，仍需单独处理两词舍入和首 argmax边界；即便预测改变，也需真实 codec、全 payload seal、旧 target release和完整 paid J验收。本文件既不增加支持、不更改旧A输入，也不把 law 上界当 ordinary codec 质量的上界。

## 10. 本次已完成与未执行

已完成：冻结源全文阅读；数学证明；5原件pin核同；36个已保存 hard joint分式关系；18个支持/logit join及gap（9负、9正）；8个固定系数下共同 child 盒的单调有理条件；式(10)精确L；三个网格预算例和舍入反例的小型有理复算。

未执行：A新端点、全局网格/分支区间、exp/log/tanh/cubic、oracle/DP/adjoint、ordinary codec、native、模型、H与Git refs。实际最佳δ、epsilon-global结果、性能、owner采纳全部为 null。后继需要独立冻结新profile与实际资源，再由root授权运行；本文不是可绕过旧接受门的normal。

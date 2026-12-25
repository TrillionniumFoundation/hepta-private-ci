# 固定输出头包络：可审查的 F64 排除条件

状态：纯推导及输入合同；未读取新的模型、fit、selection 或 evaluation 数组，未计算包络数值，未运行科学程序；不改外部 CE 训练的冻结方案。

## 1. 三个不同的对象

Θ 为原有效受限类：仅 body[0:68] 与 driver_raw 的78坐标可变，其余 encoder、初态、adapter、head、actor、创新 law、target law、费用及输入 cohort 固定；候选仍须通过原状态/CFL/有限值准入。这里只研究外部 pooled CE 的必要可行性，不证明 NDU 全局最优。

必须区分：理想实数方程；使用实际 F64 状态/图像字、但对概率字作数学精确归一化的辅助物理 law（CE记为 \(C_*\)）；原程序实际返回的 F64 分数 \(\widehat C\)。浮点 softmax 的各字作为实数求和未必等于1，不能直接将它们代入精确 simplex 定理。

目标是对全部 Θ 得到
\[
C_*\le U_*,\qquad \widehat C\le U_*+\epsilon_{\rm score}. \tag{1}
\]
所有误差界均需覆盖全部合法候选与可能历史，不能只取已经访问路径上的最大差。

## 2. 最小算术与转录合同

固定完整 NPZ/F64LE 字节、dtype、shape、endianness、SHA，将有限 binary64 字看作精确 dyadic 有理数。显示小数/JSON重新解析不得冒充同一字。若接受已知 head 转录误差 \(|\Delta W_{jk}|\le e_{jk}\)、\(|\Delta h_k|\le e_{h,k}\)，在 \(|r_j|\le R_j^{abs}\) 上须增加
\[
e_{{\rm trans},k}=\sum_j e_{jk}R_j^{abs}+e_{h,k}. \tag{2}
\]
原身份合同通常要求误差为0；允许非零是另外明确扩张的分析类。

固定实际基础运算、RN-even、FMA、FTZ/DAZ、BLAS及SIMD实现。无溢出、逐渐下溢的基本操作可采用
\[
|\operatorname{fl}(x\circ y)-(x\circ y)|
 \le u|x\circ y|+\zeta,\quad u=2^{-53},\quad\zeta=2^{-1075}. \tag{3}
\]
\(\zeta\) 只在精确数学中表示半个最小subnormal，不能用普通F64算成0。若真实FTZ存在，必须改用覆盖flush的绝对误差合同。exp/log另须具有经证明的区间包含或统一误差函数；有限差分通过不是这个证明。

证书程序可用Fraction做有理运算，MPFR RNDD/RNDU为实数超越函数端点提供可靠定向舍入。MPFR自身的正确舍入不会自动证明NumPy与MPFR相差多少。[MPFR4.2.2 §4.4](https://www.mpfr.org/mpfr-4.2.2/mpfr.html#Rounding)

NumPy文档说明matmul可用优化BLAS、sum归约可因轴/布局变化、CPU会动态选择SIMD核。因此不能仅从数组维数猜真实归约顺序。[matmul](https://numpy.org/doc/2.3/reference/generated/numpy.matmul.html)；[sum](https://numpy.org/doc/2.3/reference/generated/numpy.sum.html)；[SIMD](https://numpy.org/doc/2.3/reference/simd/index.html)

## 3. 不需证明400-state接近实数轨迹，也能包围boundary

令 \(\ell,s,d,\lambda\) 分别为实际LOW、SPAN、DT、RELAXATION字的精确有理数，\(s>0,\ \kappa=d\lambda\in(0,1)\)。这里另显式要求 d>0、λ>0；以下误差展开使用这些正性。这里不能未经证明把 \(\kappa\) 换回十进制理想值3/160。

源顺序是
\[
\widehat t=\operatorname{fl}(\ell+\operatorname{fl}(s\widehat\sigma)),\
a=\operatorname{fl}(\widehat t-\widehat b),\
v=\operatorname{fl}(\lambda a),\
z=\operatorname{fl}(dv),\
\widehat b'=\operatorname{fl}(\widehat b+z). \tag{4}
\]
稳定sigmoid若exp返回非负值且最终结果有限，其两个分支 \(1/(1+e)\)、\(e/(1+e)\) 在RN基本运算下都在[0,1]：分母分别至少为1及e。这个较弱的**值域合同**不需要高精度exp误差界，但不能替代后续紧pixel/softmax界的准确性合同。

由(3)，目标包含于
\[
\widehat t\in[\ell-E_t,\ell+s+E_t],\quad
E_t=u|\ell|+(2u+u^2)s+(2+u)\zeta. \tag{5}
\]
若连上述值域合同都缺失，就不能用(5)，只能退回单独证实的目标区间。

令B、T统一界所有有效步骤的 \(|\widehat b|,|\widehat t|\)。B可取validator实际舍入后的准入端点，须含原2e−14容差。定义
\[
\begin{aligned}
A&=B+T,&E_a&=uA+\zeta,& A_f&=(1+u)A+\zeta,\\
E_v&=u\lambda A_f+\zeta,&V_f&=(1+u)\lambda A_f+\zeta,\\
E_z&=udV_f+\zeta,&Z_f&=(1+u)dV_f+\zeta,\\
E_b&=u(B+Z_f)+\zeta,&E_{\rm step}&=\kappa E_a+dE_v+E_z+E_b.
\end{aligned} \tag{6}
\]
逐项展开(4)：
\[
\widehat b'=(1-\kappa)\widehat b+\kappa\widehat t+e,\quad|e|\le E_{\rm step}. \tag{7}
\]
令精确坐标 \(\widetilde r=2(\widehat b-\ell)/s-1\)，
\(D=(2\kappa E_t+2E_{\rm step})/s\)，\(\rho_t=(1-\kappa)^t\)。从同cohort实际初始boundary字出发归纳得到
\[
\widetilde r_t\in
[\rho_t\widetilde r_0-(1-\rho_t)(1+D/\kappa),\
 \rho_t\widetilde r_0+(1-\rho_t)(1+D/\kappa)]. \tag{8}
\]
证明是每步误差≤D，几何级数和为 \((1-\rho_t)/\kappa\)。每步与有效状态区间相交仍保持包含。实际readout又执行减、乘、除、减，必须外包围这四次舍入；缓存中已舍入的readout不能冒充精确 \(\widetilde r_0\)。

该证明不需要active/age/escape接近连续解；它使用每一步实际boundary更新和值域，因而覆盖所有合法body/driver。它不证明QVI连续极限。新增直接boundary reset后必须重推。


## 4. 固定head和actor的外包围

对每个depth的最终盒 \(\mathcal B=[c-R,c+R]\)，用实际权重字作精确有理运算。若真实head核已证明
\[
|\widehat z_k-(W_k^\top r+h_k)|\le e_k,
\]
则 \(\widehat z_k-\widehat z_y\) 落在精确对比 \((W_k-W_y)^\top r+h_k-h_y\) 的盒极值，外加 \([-e_k-e_y,e_k+e_y]\)。权重差不能在未界误差的普通F64里重新计算后当精确值。

\(e_k\) 可从真实reduction图逐操作区间得到。只有已经证明其图含至多m次合规乘加/加bias、无下溢时，才可用 \(\gamma_m=mu/(1-mu)\) 的绝对和误差界；有下溢另传播绝对项。m不能仅由矩阵宽度猜测。

理想softmax关于实际logit字的概率界可由对比指数得到；actual log_softmax/exp与它的差还须纳入。令正token输出字为 \(w_y\)，\(S=\sum_yw_y\)、\(p_y=w_y/S\) 是辅助归一化概率。若已有
\(w_y\in[w_y^-,w_y^+]\)、\(S\in[S^-,S^+]\)、\(S^->0\)，则
\[
p_y\in[\max(0,w_y^-/S^+),\min(1,w_y^+/S^-)]. \tag{9}
\]
保留共同约束 \(\sum p_y=1\)。区间不相容应报certificate_invalid，不能随意重标定各端点来修复。

像素须有包含actual sigmoid字的区间。没有紧exp合同可退回[0,1]；结果可能无用但仍安全。每个目标原子的点到像素区间平方距离除64给真实MSE下界。要界实际MSE标量，还应减去subtraction/square/mean误差并与0取最大。只有visible-copy与目标像素字完全相同时，相关项才严格为0。

actor15输入同样处理：8readout、固定encoded5及clock/budget2。实际三概率字归一化后取得停止概率区间。理想floor区间[1/16,7/8]不能未经舍入及normalizer分析直接当机器区间；root固定向量可直接用原字精确归一化。

## 5. 保持LP系数和最优值的正确方向

辅助目标law的下界为 \(\alpha_s^-\)，像素盒给 \(m_s^-\le{\rm MSE}_s\)。取
\[
a_s^-\le\alpha_s e^{-\eta(1-{\rm MSE}_s)/2},\quad
\chi^+\ge1-e^{-\eta/2},\quad 0<\chi^+<1 .
\]
定义 \(B^-=\sum_sa_s^-\)、\(A_y^-=\sum_{s:y_s=y}a_s^-\)。每项token因子非负，因此
\[
M\ge B^--\chi^+\max_{p\in\mathcal P}A^{-T}p=:L. \tag{10}
\]
B、A用同一组下系数，不必把不相关的 \(B^-\) 和 \(A^+\) 相减。全部下系数正时，\(L\ge(1-\chi^+)B^->0\)。

端点可取有理outward数；greedy LP用Fraction准确排序/填充和固定token tie。普通浮点LP的一个可行解只给最大化的下界，代入(10)反而可能夸大L。若不用精确solver，必须有经认证的最大化**上界或dual见证**。

保留完整累计动态4/22/40单位及独立Emit3费用。对depth1停止区间，
\[
H^-=\min_{q\in[q^-,q^+]}
\{q\,e^{\eta c_1}L_1+(1-q)e^{\eta c_2}L_2\}. \tag{11}
\]
正乘法/exp取下端；q检查两端或精确判断系数差。root概率若仅有区间，也对 \(q_0T_0+(1-q_0)H^-\) 取两端最小值。创新/action的辅助概率非负且归一，因此统一后继下界在条件均值下成立，不以选定最坏端点的support替代全部可能历史。最后均值向下舍入，得 \(Z_*\ge\underline Z_*>0\)。

深度盒、逐目标像素最优、simplex外多面体、不同历史共享参数的放宽、停止概率与质量的解耦，只能放松下界；它们不是可部署oracle。

## 6. 从辅助law到实际打分：不能漏概率质量误差

对任意正权重字 \(w\)，令 \(p=w/S\)、\(S=\sum w\)，则精确有
\[
\log w_e-\log p_e=\log S. \tag{12}
\]
每条raw路径与辅助归一化路径的log比，是沿途actor/innovation normalizer的log和；actual log、累加的误差另外传播。nominal近零事件不能静默舍弃，只有真正强制零动作可不入可能路径。

terminal也有特殊区别：程序token因子使用 \(1-\chi w_y\)，辅助categorical law用 \(1-\chi p_y\)。若 \(|S-1|\le\sigma\)，且二因子均≥m>0，则
\[
|\log(1-\chi w_y)-\log(1-\chi p_y)|
 \le \chi\sigma/m. \tag{13}
\]
例如取不超过 \(1-\chi(1+\sigma)\) 的正下界m。原源码计算 \((1-w_y)+e^{-2}w_y\) 的舍入还须计入。目标law的raw权重归一化产生一次 \(\log S_\alpha\)，不因物理树有多个节点就重复支付目标信息。

合并path累加、terminal内部logsumexp、MSE、费用乘法和score组装，得到每个叶
\[
\widehat a_{ih}=a^*_{ih}+\delta_{ih},\qquad
\delta_{ih}\ge-\varepsilon_{\rm path}. \tag{14}
\]
\(a^*\) 使用辅助路径law及同一个完整target/token联合回报。仅界payoff而忽略(12)不充分。

若最终pooled logsumexp输出的下误差≤\(\varepsilon_{\rm pool}\)，则单调性给
\[
\widehat{\log Z}\ge\log Z_*-\varepsilon_{\rm path}-\varepsilon_{\rm pool}.
\]
最后除η的舍入界为 \(\varepsilon_{\rm div}\)，故
\[
\widehat C\le-\eta^{-1}\log\underline Z_*
 +(\varepsilon_{\rm path}+\varepsilon_{\rm pool})/\eta
 +\varepsilon_{\rm div}=:U_{\rm machine}. \tag{15}
\]
这不假设误差独立、不靠平均误差抵消。ε必须覆盖全部合法输入区间，也可直接interval执行完整scalar scorer图获得对应方向界。



## 7. 可执行证书所需的量与严格退出条件

### 7.1 实数合同与机器合同分开编号

`real_equations_from_words` 把全部冻结输入、参数及**已解析的常数字**作为精确有理数，并按明确的实数公式求值。需要对固定初态 prefix 的 affine/sigmoid 等运算也作实数区间包围，不能把普通 NumPy 算出的初态直接当成这个实数 prefix 的值。LOW、SPAN、DT、费用 PRICE 都须记录实际解析字；例如源码中 SPAN 已经是一次 F64 减法的结果，不能不加说明地改用两个输入字的精确差。

若另选“以保留的实际初态字为给定起点、后续动力学按实数方程”的分析对象，应明确这个混合起点合同。它可以作为(7)–(8)机器包围的起点，却不等于原 encoder 从头按实数运算得到的值。两种实数对象不能共用一个未说明的 `exact` 标签。

`machine_enclosure` 使用实际 prefix 字、有效状态验证界、逐操作误差和真实核身份，最终给出(15)。没有完整 libm/归约合同的时候，可以完成第一种实数证书，而机器结论必须仍为 `not_certified`。

### 7.2 最小输入与见证表

| 必须固定或计算的量 | 证书中保留的见证 | 缺失时的准确状态 |
| --- | --- | --- |
| 78坐标域、冻结块、源、目标联合 law、cohort | 完整字节身份、合法参数/状态条件 | `certificate_invalid` |
| 常数、初始 boundary、encoded5、head/actor | 解析字及实数区间 prefix，或明确实际字起点 | 对象未定义，不给排除结论 |
| 每个depth的boundary/readout盒 | (5)–(8)每层端点和有效状态交集 | 无动力学全类上界 |
| head与actor实际计算误差 | 运算图、FMA/归约/FTZ合同与累计误差 | 只能出实数对象的证书 |
| token、pixel与目标 law | exp/log包含区间、normalizer范围、每个联合原子 | 保留相关性，不能改成独立目标边际 |
| probability-box simplex LP | 每个有理下/上界、排序、填充、目标最优值 | 不能用浮点可行点冒充最大值上界 |
| 根、depth1停止概率与完整费用 | 4/22/40各累计费、root固定值、两个端点 | 不能用免费最优门控替换实际actor |
| 原程序scalar评分误差 | 每个normalizer/logsumexp/MSE/费用/除法的方向界 | `machine_enclosure` 不成立 |
| baseline与接受阈值 | 同cohort、同源/环境的实际 Emit3 分数及最终阈值字 | 不与其他split或其他收费版本比较 |

LP的精确实现很小：先填每个概率下界，剩余质量按 A 的下系数降序、固定索引打破平局，依次填至上界。若两个坐标满足 A_i>A_j、i未满且j在下界之上，将正质量从j移至i严格增加目标，故该填充取得最大值。所有容量、剩余质量、比较和目标和用Fraction运算；留下完整填充向量及排序。上下界总和不容纳1时，报告合同不一致，不默默修改输入。

### 7.3 最终严格比较

实数对象先得到全类指数矩下界 Z_lower 与固定 Emit 的指数矩上界 Z_Emit_upper。对门槛差 δ，只有严格满足

> Z_lower > upper(exp(−ηδ) · Z_Emit)　(16)

才能排除该**已明确的实数模型类**。右侧乘法和指数均向外取上端。区间相交只表示未排除，不是存在可行参数的证明。

实际程序门槛是已经记录的字 T_hat = fl(C_Emit3_hat + δ_hat)。把该字当作精确有理数；对(15)再作向外上取整得到 U_machine_upper。只有严格满足

> U_machine_upper < T_hat　(17)

才排除同一机器合同下所有合法候选通过原门的可能。这里不需要把baseline也解释成精确实数CE，比较对象正是原程序实际使用的门槛。若baseline在下一环境或另一个归约布局重算，则必须重新绑定或给它的区间，不能沿用旧字。

严格证书至少区分三种退出：输入/算术合同不成立为 `certificate_invalid`；所有区间合法但(16)/(17)不严格为 `not_excluded`；满足对应严格不等式才为 `excluded`，并同时标明 `real_only` 或 `machine_enclosure`。若有无法界定的操作，不能给它填0误差再报告后一状态。经验 ULP 最大值、方向差分通过、已访问候选数量，都不是完整误差合同。

## 8. 对恢复负结果能说明什么

固定搜索没有跨过 Emit3 门，而整个机器类又有合格的(17)证书，才可将这次不可行归因到该冻结类的能力与收费上限：继续同类参数优化不会改变结论。若只能证明(16)，准确结论是对应实数方程类被排除；是否覆盖机器实现，仍取决于剩余误差桥。

若包络返回 `not_excluded`，存在至少三种尚未分开的可能：当前优化方法没有找到可行参数；松弛太宽；真实受限类仍不可行。不能只选其中一种叙述。depth盒放弃不同时间共享同一参数、像素逐点最优放弃同一head、token LP与像素最优解耦、actor质量相关性放宽，都会削弱排除能力；它们的方向安全，但可能导致很宽的界。

下一次模型修订需要独立协议，针对可确认的输入记忆、输出头表达或真实观测条件，并保留同输入、同费用、同训练/选择预算的可训练直接基线。不能在已看评价后延长本轮优化、调费用、压低 Emit 或换头，再把它拼接成原协议成功。

本文没有读取新的研究数组、计算任何包络数值或声称已有 F64 排除证书；它给出可实现证书的充分条件及方向，保留真实 libm/归约证明和数值区间实现为后续独立资格。

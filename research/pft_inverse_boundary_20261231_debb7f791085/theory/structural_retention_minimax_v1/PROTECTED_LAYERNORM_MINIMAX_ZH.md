# LayerNorm 结构保持下的直接头编辑：SOCP、对偶与存储误差

## 1. 结果与对象

本文把已有的 LayerNorm 全特征振幅公式推进为可直接优化的保护头编辑问题。固定主体、最后 LayerNorm、未共享线性输出头与真实未编辑词表行之后，最大 logit 改变振幅是凸半范数；硬保护加固定端点或完整词表 margin 都可写成有限二阶锥规划。本文给出最优值取得、显式原/对偶、残差下界，以及一个硬保护下严格优于 Euclidean 最小范数的解析例子。

它构造给定父模型的有限参数族编辑，不从 prompt/solution 唯一辨识历史全模型权重，也不把已知动力学的 FBSDE 控制当作未知网络系数的反演。当前为解析推导，模型、优化器、前向和性能调用均为零；有理数几何实现及有限资格另行记录。

## 2. 几何范围和真实 outside

设 \(d\ge1\)，\(P=I-\mathbf1\mathbf1^\top/d\)，\(r=\sqrt d\)，LayerNorm 仿射参数为有限 \(\Gamma,\beta\)，标准情形 \(\Gamma=\operatorname{diag}(\gamma)\)。在方差除数 \(d\)、稳定项 \(\epsilon>0\) 的精确算术中，
\[
h=\beta+\Gamma z,\quad z\perp\mathbf1,\quad \|z\|<r.
\tag{1}
\]
任意这样的 \(z\) 可由零均值输入
\(u=z\sqrt{\epsilon/(1-\|z\|^2/d)}\) 得到。因此连续函数的上确界可在闭包
\[
\mathcal H=\{\beta+r\Gamma Pu:\|u\|\le1\}
\tag{2}
\]
上计算。实际主体的可达集可以更小；边界不一定由有限输入达到。

只编辑 \(k\) 个真实输出行，其余非空词表集合 \(O\) 保持不变。\(W\in\mathbb R^{k\times d}\) 为相对同一父模型的增量，\(w_i\) 是第 \(i\) 行的转置，\(w_0=0\) 代表真实 outside 零位移。令
\[
\mathcal P=\{(i,j):0\le j<i\le k\},\quad
a_{ij}=e_i-e_j,\ e_0=0,\quad v_{ij}=W^\top a_{ij}.
\]
则完整词表改变的最大振幅恰为
\[
R(W)=\sup_{h\in\mathcal H}\operatorname{osc}(\operatorname{pad}(Wh))
=\max_{p\in\mathcal P}\{|\beta^\top v_p|+r\|P\Gamma^\top v_p\|\}.
\tag{3}
\]
证明：将振幅写成有限行对差的绝对值最大，再交换有限最大与上确界并取球的支持函数。对角 \(\Gamma\) 也不能把 \(P\Gamma v\) 换成 \(\Gamma Pv\)。没有真实未编辑行时，额外加零会改变目标。

同一前缀、有限 logits、同一正温度 \(\tau\) 下，有界方差的 log-sum-exp 积分给
\[
D_{\rm KL}(p\|q_W),\ D_{\rm KL}(q_W\|p)
\le R(W)^2/(8\tau^2).
\tag{4}
\]
两方向分别应用该不等式，不由 KL 对称性推出。振幅公式精确不意味着一般父 logits 下的最大 KL 也等于此上界。

## 3. 半范数、不可见方向与取得性

定义紧凸对称集合及其矩阵原子集
\[
\mathcal Z=[-\beta,\beta]+r\Gamma P\mathbb B_2,\qquad
\mathcal A=\operatorname{conv}\bigcup_{p\in\mathcal P}
\{a_p z^\top:z\in\mathcal Z\}.
\tag{5}
\]
其支持函数满足
\[
R(W)=\sup_{M\in\mathcal A}\langle M,W\rangle_F.
\tag{6}
\]
所以 \(R\) 是有限、连续的凸半范数。令
\[
U=\operatorname{span}(\{\beta\}\cup\operatorname{ran}(\Gamma P)).
\]
由于每个 \((i,0)\) 都存在，
\[
R(W)=0\ \Longleftrightarrow\ W\Pi_U=0.
\tag{7}
\]
限制所有权重行属于 \(U\) 后，\(R\) 是范数；\(U=\{0\}\) 单独作为零特征情形处理。

下面的目标及保护特征须属于 \(U\)，例如精确满足式 (2) 的特征。投影 \(W\mapsto W\Pi_U\) 保持其线性约束与 \(R\) 不变。因此，对于这些特征上的非空闭多面体可行集，最小 \(R\) 必定取得：投影后取一个可行 \(W_0\)，有限维范数等价性使 \(R(W)\le R(W_0)\) 的闭子水平集有界，与可行集的交为非空紧集。若 \(U=0\)，所有可行要求须与零作用兼容。

最优权重未必唯一，但可以在最优半径的闭凸集合上再最小化 \(\|W\|_F^2\)，得到唯一最小范数代表。先最小 Euclidean 范数、或另加正则项，一般是不同目标。若实际浮点特征不能证明属于 \(U\)，不能直接套用本节投影论证；应采用第 8 节的误差扩展或另一个真实包含它们的支持集合。

## 4. 固定端点的原问题与显式对偶

令保护特征 \(K\in\mathbb R^{d\times m}\)、目标特征 \(H\in\mathbb R^{d\times n}\)，指定目标增量 \(D\in\mathbb R^{k\times n}\)。设
\[
X=[K,H],\quad T=[0,D],\qquad
r_*=\min\{R(W):WX=T\}.
\tag{8}
\]
可行当且仅当 \(T=TX^\dagger X\)：必要性是每一目标行属于 \(X\) 的行空间，充分时 \(W=TX^\dagger\)。奇异系统不支持任意指定端点。

增加每对的标量 \(c_p\)，原问题等价于
\[
\begin{array}{ll}
\mathrm{minimize}&t\\
\mathrm{subject\ to}&WX=T,\\
&c_p\ge\beta^\top W^\top a_p,\quad c_p\ge-\beta^\top W^\top a_p,\\
&r\|P\Gamma^\top W^\top a_p\|\le t-c_p\quad(p\in\mathcal P).
\end{array}
\tag{9}
\]
这是 SOCP。可行 \(W\) 固定后，可以取更大的 \(c_p,t\) 严格满足新增锥约束。\(k=3,d=128\) 时权重变量384个、行对6个，另有6个绝对值辅助量和1个半径。12目标、32保护给132个标量等式，实际可能相关，不能以计数代替 rank。未计特征提取、读取、原生误差与通信成本。

由式 (6)，凸共轭 \(R^*\) 是 \(\mathcal A\) 的指示函数：集合内矩阵的内积被支持函数控制；集合外由分离超平面及正比例放大得到正无穷。拉格朗日函数
\(R(W)+\langle Y,T-WX\rangle\) 因此给显式对偶
\[
\boxed{\max_Y\langle Y,T\rangle
\quad\mathrm{s.t.}\quad YX^\top\in\mathcal A.}
\tag{10}
\]
其中 \(Y\in\mathbb R^{k\times(m+n)}\)。集合成员有直接 SOCP 表示：
\[
q_p\ge0,\quad \sum_pq_p\le1,\quad |s_p|\le q_p,\quad \|u_p\|\le q_p,
\]
\[
YX^\top=\sum_p a_p(s_p\beta+r\Gamma P u_p)^\top.
\tag{11}
\]
证明：将同一行对的凸组合合并；反向补上剩余权重的零原子。\(q_p=0\) 强制 \(s_p=u_p=0\)，不除零。

**强对偶与上下界。** 原问题可行时，其最优值由第 3 节取得。连续凸目标处处有限，约束仿射，精化 Slater 条件保证对偶取得同一最优值；等式不需满行秩。

也有直接几何解释：在商空间上，正最优半径球的内部与仿射可行集分离。支撑矩阵 \(M\) 必须正交于可行集的正负自由方向 \(\ker(W\mapsto WX)\)，所以 \(M=YX^\top\)。归一化其对偶范数为1便有 \(M\in\mathcal A\) 且 \(\langle Y,T\rangle=r_*\)。最优值为零时 \(T=0\)，取 \(Y=0\)。

于是任意真实可行的原/对偶点给
\[
\langle Y,T\rangle\le r_*\le R(W).
\tag{12}
\]
这是固定结构目标的最优值区间，不是历史全模型参数的识别区间。

## 5. 直接优化完整词表 margin

固定父 logits \(\ell_t\)，目标 token \(y_t\) 位于编辑集合 \(J\)，要求 margin \(\gamma_t\ge0\)。令
\[
b_{jt}=\gamma_t-(\ell_{y_t,t}-\ell_{j,t})\quad(j\in J\setminus\{y_t\}),
\]
\[
b_{0t}=\gamma_t+\max_{o\in O}\ell_{o,t}-\ell_{y_t,t}.
\]
完整词表 margin 精确等价于
\[
(e_{y_t}-e_j)^\top Wh_t\ge b_{jt},\qquad
e_{y_t}^\top Wh_t\ge b_{0t}.
\tag{13}
\]
outside 最大竞争者只压缩这一列的固定父 logits，不能用 outside 总概率代替最大 logit。

编号后写成 \(\langle A_q,W\rangle\ge b_q\)，其中
\(A_q=(e_{y_t}-e_j)h_t^\top\) 或 \(e_{y_t}h_t^\top\)。直接问题与对偶为
\[
\min_W R(W)\quad\mathrm{s.t.}\quad WK=0,\ \langle A_q,W\rangle\ge b_q,
\tag{14}
\]
\[
\boxed{\max_{\lambda\ge0,Y}b^\top\lambda
\quad\mathrm{s.t.}\quad
\sum_q\lambda_qA_q+YK^\top\in\mathcal A.}
\tag{15}
\]
对偶来自 \(R(W)+\sum_q\lambda_q(b_q-\langle A_q,W\rangle)-\langle Y,WK\rangle\)；\(Y\) 自由，其符号仅为约定。式 (9)、(11) 分别给原/对偶 SOCP。

原问题仍可能不可行，例如同一硬保护特征上的父输出不满足要求的新 margin。若可行，第 3 节给原最优值取得；连续有限目标加仿射约束的精化 Slater 条件给强对偶及对偶取得，不要求所有 margin 都严格可行。

其几何乘子解释也明确：最优半径球与可行多面体的分离得到 \(M\in\mathcal A\)，使 \(W_*\) 同时最小化线性函数 \(\langle M,W\rangle\)。有限维 Farkas 分离给
\[
M=\sum_q\lambda_qA_q+YK^\top,\quad
\lambda_q\ge0,\quad
\lambda_q(\langle A_q,W_*\rangle-b_q)=0.
\]
因此 \(\langle M,W_*\rangle=b^\top\lambda=R(W_*)\)。零最优值时零乘子即可。优化 margin 可以同时选择端点，不必先锁定一个与全范围保持无关的 \(D\)。

## 6. 硬保护下 Euclidean 与结构最优方向的解析区分

取 \(d=3,\Gamma=I,\beta=e_1,k=1\)，
\[
K=e_1,\quad H=(3/2,-1/2,0)^\top,\quad D=1.
\]
两点都在 LayerNorm 开几何范围：分别对应 \(z=0\) 和 \(z=(1/2,-1/2,0)\)，后者平方范数 \(1/2<3\)，式 (1) 的输入构造适用于任意 \(\epsilon>0\)。

所有可行编辑为 \(w=(0,-2,t)\)。其 Euclidean 范数平方为 \(4+t^2\)，故最小者 \(w_E=(0,-2,0)\)。结构振幅却满足
\[
R(w)^2=3\|Pw\|^2=6+2(t+1)^2.
\tag{16}
\]
所以结构解唯一为 \(w_R=(0,-2,-1)\)，其振幅平方6，Euclidean 解为8。二者保护作用都严格为0，端点作用都严格为1，但结构解范数平方5大于4。

这是一条解析结论，说明较大的参数改动可以给更小的结构风险。若另构造两个 token 的零父输出头，所有父分布恒为 \((1/2,1/2)\)，温度1，则
\[
D_{\rm KL}(p\|q)=\log\cosh((w^\top h)/2).
\]
该特殊模型的最坏 KL 上确界也从
\(\log\cosh(\sqrt2)\) 严格降至 \(\log\cosh(\sqrt{3/2})\)。一般真实 LLM 的父 logits 非恒定，不能把此特殊等价性移植过去，也未据此声称真实模型收益。

## 7. 数值对偶残差的有效下界

若只核过 \(M\in\mathcal A,\lambda\ge0\)，而驻点等式有残差
\[
E=\sum_q\lambda_q A_q+YK^\top-M,
\tag{17}
\]
不能直接把 \(b^\top\lambda\) 当作下界。

令 \(C_0=\beta\beta^\top+d\Gamma P\Gamma^\top\)，其值域为 \(U\)。当 \(U\ne0\)，若已严格证明
\(0<c_0\le\lambda_{\min}(C_0|_U)\)，令 \(c=\sqrt{c_0/k}\)。每个 outside 行对都存在，且
\[
g(w_i)^2=(|\beta^\top w_i|+r\|P\Gamma^\top w_i\|)^2
\ge w_i^\top C_0w_i,
\]
故
\[
R(W)\ge c\|W\Pi_U\|_F.
\tag{18}
\]
对投影后的任意可行 \(W=W\Pi_U\)，
\[
b^\top\lambda
\le\langle M+E,W\rangle
\le R(W)+\|E\Pi_U\|_F\|W\|_F
\le R(W)(1+\|E\Pi_U\|_F/c).
\]
因而
\[
\boxed{r_*\ge
\frac{\max\{0,b^\top\lambda\}}{1+\|E\Pi_U\|_F/c}.}
\tag{19}
\]
固定端点问题将分子换成 \(\max\{0,\langle Y,T\rangle\}\)，
残差换成 \(YX^\top-M\)，证明相同。

数值实现须对分子向下、残差向上、\(c\) 给严格正下界，另核锥成员与非负性。若这些量无法验证，就不发布该下界。真实可行候选的向外半径才是上界；未处理的原约束残差不能冒充可行上界。病态结构可能使 \(c\) 很小，残差处罚大，这是问题几何的一部分，不由 solver 名称消除。

## 8. 原生特征、真实 F32 差与输出误差

### 8.1 存储增量与可精确评价的根式

父行和候选行均由有限 F32 字节给定时，应评价
\[
W_{\rm stored}=\operatorname{real}(\text{candidate F32})
-\operatorname{real}(\text{parent F32}).
\tag{20}
\]
在有理数或有向算术中解释这个差，不能先再 cast 成 F32。相近值消去、极端相减时额外量化会改变实际所评编辑。其他行、bias、embedding alias、主体和 tokenizer 的未改动身份仍须外部完整绑定；四个输入数组不能证明这些事实。

对角 \(\Gamma\) 时，每对的根式平方可精确写成
\[
q_p=d\sum_\ell(\gamma_\ell v_{p,\ell})^2
-\left(\sum_\ell\gamma_\ell v_{p,\ell}\right)^2\ge0.
\tag{21}
\]
有限 F32 作为 dyadic 有理数解释时，求和与乘法均可精确，最后再对平方根给向外包围。精确负数应视为实现错误，不能悄悄截零。它也保留了 \(P\Gamma\) 的正确顺序。

### 8.2 统一原生误差的扩展

若另有独立证明，全部允许真实输入均满足
\[
h_{\rm native}=\beta+\Gamma z+e_h,\quad
z\perp\mathbf1,\quad\|z\|\le r,\quad\|e_h\|\le\nu,
\tag{22}
\]
则用
\[
g_\nu(v)=|\beta^\top v|+r\|P\Gamma^\top v\|+\nu\|v\|,
\qquad R_\nu(W)=\max_p g_\nu(W^\top a_p)
\tag{23}
\]
给全范围振幅上界。这是 \(\mathcal Z+\nu\mathbb B_2\) 的支持函数，每对增加一个范数锥仍为 SOCP；\(\nu>0\) 时覆盖空间是整个 \(\mathbb R^d\)。原/对偶公式把 \(\mathcal Z\) 换成扩展集合即可；原子式中再增加 \(\nu t_p\)、\(\|t_p\|\le q_p\)。此时 \(R_\nu(W)\ge(\nu/\sqrt k)\|W\|_F\)，可用 \(c=\nu/\sqrt k\) 对扩展问题应用第 7 节的残差推导。

式 (22) 必须来自实际允许范围的统一误差依据。保护样本最大误差不能证明它，数组有限也不能证明 \(\nu=0\)。无此依据时零误差结果只评价理想几何。

若原生完整 logit 增量还满足
\[
\Delta\ell_{\rm native}
=\operatorname{pad}(W_{\rm stored}h_{\rm native})+e_\ell,\quad
\operatorname{osc}(e_\ell)\le\eta
\tag{24}
\]
于全部允许前缀，则
\[
D_{\rm KL}(p_{\rm native}\|q_{\rm native})
\le(R_\nu(W_{\rm stored})+\eta)^2/(8\tau^2).
\tag{25}
\]
这里概率指对原生有限 logits 应用数学 softmax；原生 softmax/log 数值误差另计。

半范数三角不等式给
\[
|R_\nu(W')-R_\nu(W)|\le R_\nu(W'-W).
\tag{26}
\]
因此可以直接向外评价存储后的实际差，不把实数 optimizer 的半径贴到 F32 工件。存储后的端点与硬保护仍须分别验收。

## 9. 连续编辑、多 owner 和真正的执行成本

结构上界在固定主体和参数合同内覆盖全部允许前缀，无需 IID；它与相邻的时间统一协方差稿互补。协方差方法控制明确分布上的平均风险，结构方法可能更保守，但有效结构和误差前提可覆盖整个允许范围。不能省略条件后只挑较好数字。

连续头编辑使用相对同一父版本的累计 \(W\)。若主体、LayerNorm 或坐标改变，旧几何不自动有效。对最多 \(T\) 步、EOS 后共同吸收的父/编辑采样序列，同温度及允许前缀条件下，KL 链式法则给
\[
D_{\rm KL}(P_{\le T}\|Q_{\le T})
\le T(R_\nu(W)+\eta)^2/(8\tau^2).
\tag{27}
\]
小概率 KL 不直接保证 greedy 字符串或 NDU 收益。

物理坐标分块时，即使 \(\Gamma\) 对角，式 (21) 也包含
\[
d\sum_s\sum_{\ell\in s}(\gamma_\ell v_\ell)^2
-\left(\sum_s\sum_{\ell\in s}\gamma_\ell v_\ell\right)^2.
\tag{28}
\]
可以聚合每对的块平方和、块和、\(\beta\) 点积，但不能丢掉全局平方的交叉项。所有 owner 共享父版本、行索引、维数、坐标和完整分区；缺失块不可当零。可加的是给定候选的评价统计，不是各自独立求出的最优权重。全局目标、保护和 margin 仍耦合 owner，分布式求解的收敛、通信及完整成本须实测。

下一实际候选应只使用预定目标、既有拟合保护及绑定的结构参数。新增32比较点已曝光，保留比较身份，不并入拟合后再称未见。应顺序完成：

1. 固定父 checkpoint、主体/最后 LayerNorm/head 路径，实际 \(\gamma,\beta\) 原字节、\(H,K\)、完整 margin 常数和编辑行。
2. 声明理想或已有统一原生误差界的几何，核验特征范围与可达性。
3. 求解固定端点或直接 margin，核原/对偶可行性、半径上下界，计入全部 solver 成本。数值优化不调用主体 BP，也不应因此称完全无梯度。
4. 用真实父/子 F32 重建式 (20)，验收存储后的振幅、保护和端点。
5. 冻结未参与选择的新任务评价，再测原生 teacher/free-generation、序列保持、NDU 和完整成本，保留失败。
6. 跨 owner 或 HIA 比较时，强基线获得同样输入、缓存权利、输出算术与错误条件。

解析例子及有限算术资格不替代真实模型质量、全部物理先验、原生统一误差和 HIA 完整性能资格。

## 10. 来源和本稿新增范围

已按固定提交 cd22ed74ebb6943f146a3e62225a9d8e825d9a96 阅读：

- [LayerNorm 振幅公式](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cd22ed74ebb6943f146a3e62225a9d8e825d9a96/research/pft_stable_transport_20261230_9712/layernorm_all_prefix_kl_v1/LAYERNORM_ALL_PREFIX_KL_INDEPENDENT_PROOF_V1_ZH.md)，blob 5d14a956d08cbdda4401e9c11d6fa8fa652d373c。
- [KL 与范数 Pareto 端点](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cd22ed74ebb6943f146a3e62225a9d8e825d9a96/research/pft_stable_transport_20261230_9712/population_pareto_hia_math_v1/SPARSE_HEAD_KL_NORM_PARETO_V1_ZH.md)，blob 45b490b36c041d5af6b88e31e70b17971d2a953f。
- [总体风险与保护 Gramian](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cd22ed74ebb6943f146a3e62225a9d8e825d9a96/research/pft_stable_transport_20261230_9712/population_pareto_hia_math_v1/POPULATION_RETENTION_RISK_AND_PROTECTED_GRAMIAN_V1_ZH.md)，blob 50ecc2b635213e7e0a6c59a51e40dbb56363fec1。
- [新增实际比较](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/cd22ed74ebb6943f146a3e62225a9d8e825d9a96/research/pft_stable_transport_20261230_9712/kl_actual_compare_v1)，保留原候选、阈值、样本用途及失败。

标准 SOCP、凸对偶和精化 Slater 条件见 Boyd–Vandenberghe [Convex Optimization 作者公开书稿](https://web.stanford.edu/~boyd/cvxbook/bv_cvxbook.pdf) §4.4.2、§5.2.3。已实际读取相应章节定位和精化条件；没有声称逐页读完714页，也不主张 SOCP 或一般凸对偶本身为新方法。

本稿新增的是将已证结构振幅变成保护编辑的直接目标，给出不可见方向、取得性、显式原/对偶、残差下界、真实存储增量，以及严格区分 Euclidean 与结构方向的解析例子。独立审阅与几何算术资格另行记录。当前未据此声称真实 LLM 候选已求出或通过。

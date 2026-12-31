# HIA 原生四联合事件风险节点：D=1024 的整数包围与量化误差

状态：SOURCE_ONLY；本稿和附带参考源码没有执行、导入、AST 检查、编译或调用 HIA。新的风险节点实际执行计数为 0。此前 28 项联合矩菜单的实际结果由 Root/conditional_owner 另行保存；本文不把它改写成风险算子已经执行。

本稿固定原目标
\[
 F(\pi,Y)=\mu-\tfrac14(\sqrt{1+v}-1),\qquad
 \mu=\sum_j\pi_jY_j,\quad v=\sum_j\pi_j(Y_j-\mu)^2.
\tag{D0}
\]
这恰是仓库 \(F_{\beta,\delta}=\mu-\beta\delta(\sqrt{1+v/\delta}-1)\) 在 \(\beta=1/4,\delta=1\) 的实例。D 是表示精度，不是时间步长或风险偏好参数。本文不执行、不替换外层 H，也不把一个条件风险节点说成整个递归 NDU。

## 1. 完整输入与同事件语义

固定 \(D=1024=2^{10}\)，四个联合事件 j=0..3、四个模态 m=0..3。28 个输入字均为 u64，按 p[4]、alpha[4]、行优先 L[16]、C[4] 排列。合法域为
\[
0\le p_j,\alpha_m,L_{jm}\le D,\quad 0\le C_j\le D/4,\quad
\sum_jp_j=\sum_m\alpha_m=D.
\tag{D1}
\]
必须先逐字检查范围，再检查两个质量和；不能先对未限界 u64 求和。即使 p_j=0，该行 L/C 仍须通过固定接口的范围检查。零名义质量合法，不取 log 或除以 p_j。

真实量是 \(\pi_j=p_j/D,\ a_m=\alpha_m/D,\ \ell_{jm}=L_{jm}/D,\ c_j=C_j/D\)。四行是同一次条件实验的完整联合事件，随机成本与该行输出配对：
\[
Y_j=-\sum_m a_m\ell_{jm}-c_j
    =-\frac{T_j}{D^2},\qquad
T_j=\sum_m\alpha_mL_{jm}+DC_j.
\tag{D2}
\]
因此 \(Y_j\in[-5/4,0]\)。若输入只给四个模态的边缘分布，或者成本行无法与输出行配对，就没有满足 D2；本节点不会恢复缺失的联合相关结构。

令
\[
M_1=\sum_jp_jT_j,\quad M_2=\sum_jp_jT_j^2,\quad
V=DM_2-M_1^2.
\tag{D3}
\]
精确归一化为
\[
\mu=-M_1/D^3,\qquad E[Y^2]=M_2/D^5,\qquad v=V/D^6.
\tag{D4}
\]
这里不是把 C_j 当作整数成本；成本的真实分母也是 D。先形成完整 T_j 再平方，保留
\[
T_j^2=\sum_m\alpha_m^2L_{jm}^2+
2\sum_{m<n}\alpha_m\alpha_nL_{jm}L_{jn}
+2DC_j\sum_m\alpha_mL_{jm}+D^2C_j^2.
\]
所以全部模态交叉项、随机成本平方及输出–成本协方差都在同一个 M2 内。单独平均成本后再代入会改变目标。

## 2. u64 的逐层安全界

所有检查以精确整数解释。下表只在 D1 全部通过后使用；每一部分和因非负而不超过相应完整和。

|中间量|上界|严格位宽范围|
|---|---:|---:|
|未归一化的 sum p、sum alpha|4D=4096|小于 2^13|
|alpha_m L_jm|D²|小于 2^21|
|sum alpha_m L_jm|D²|小于 2^21|
|D C_j|D²/4|小于 2^19|
|T_j|5D²/4=5·2^18|小于 2^21|
|T_j²|25D^4/16=25·2^36|小于 2^41|
|M1|5D³/4=5·2^28|小于 2^31|
|p_j T_j² 以及 M2|25D^5/16=25·2^46|小于 2^51|
|D M2、M1²|25D^6/16=25·2^56|小于 2^61|

非负性有一个不依赖浮点抵消的精确恒等式：
\[
V=\sum_{i<j}p_ip_j(T_i-T_j)^2\ge0.
\tag{D5}
\]
D5 来自 \(\sum p=D\)；是证明式，不要求在 u64 中直接用有号的 T_i-T_j 求值。实现可以安全地执行已证明不下溢的 \(DM_2-M_1^2\)。

最简安全界为 \(0\le V\le25\cdot2^{56}\)，于是
\[
N=D^6+V\le41\cdot2^{56}<2^{62}.
\tag{D6}
\]
还可以证明更紧的、同样无需新运行的界。对 \(T\in[0,T_{\max}]\)，由 \(E[T^2]\le T_{\max}E[T]\)，
\[
\operatorname{Var}(T)\le E[T](T_{\max}-E[T])
\le T_{\max}^2/4.
\]
故
\[
 V\le25D^6/64=25\cdot2^{54},\qquad
 D^6\le N\le89\cdot2^{54}<2^{61}.
\tag{D7}
\]
D6 足以证明后续整数程序安全；D7 可用于独立检查，但不应为新界改变已冻结的候选菜单。D7 可达：两行各概率 D/2，一行全部损失/成本为零，另一行损失全 D、成本 D/4。

这些界覆盖 u64 加、乘、减的所有实际中间数。非法输入不能借 wrap 变成合法质量和；合法输入不需要依赖 wrap 语义。若编译器仍使用 checked u64，合法路径上的溢出分支由上述界排除。

## 3. 恰好 31 次试探的整数平方根

参考算法：

1. k=0。
2. b 按 30,29,...,0 递减；令 candidate=k+2^b。
3. 若 candidate²≤N，则 k=candidate；否则保留 k。
4. 返回 k。

证明覆盖全部分支，而不是只列若干测试点。由 D6，\(\sqrt N<2^{31}\)。在处理位 b 之前保持
\[
 k^2\le N<(k+2^{b+1})^2,\quad
 k\text{ 的低 }b+1\text{ 位全为零}.
\tag{D8}
\]
初始 b=30、k=0 成立。若接受，新的 k 是旧 k+2^b，原上界成为新 k+2^b；若拒绝，比较本身给 \(N<(k+2^b)^2\)。两分支均给下一层不变量。b=0 后，
\[
 k^2\le N<(k+1)^2,\qquad k=\lfloor\sqrt N\rfloor.
\tag{D9}
\]
等号必须走接受分支。每次 candidate≤2^31−1，故 candidate²<2^62，u64 乘法安全。算法恰好 31 次乘法和比较；不需要主机 sqrt、f64、除法或未限定循环。对通用输入 0≤N<2^62 也成立；本 profile 还有 \(k\ge D^3=2^{30}\)，因为 N≥D^6。第一位30因此必被接受。

可复核的源级边界包括：N=0、1、(2^30)²、(2^30+1)²−1、(2^30+1)²、2^62−1；最后一项应返回 2^31−1。这是预声明边界，不是已执行结果。实际风险输入只占 D7 的更小域。证明不要求把所有这些通用 N 都伪装成可实现的四事件风险输入。

## 4. 原风险的端点与无符号编码

D4 给出精确式
\[
F=\frac{D^3-4M_1-\sqrt N}{4D^3}.
\tag{D10}
\]
由 D9，
\[
\frac{D^3-4M_1-k-1}{4D^3}<F
\le\frac{D^3-4M_1-k}{4D^3}.
\tag{D11}
\]
闭区间写法当然仍成立。其宽度恒为
\[
1/(4D^3)=2^{-32}.
\tag{D12}
\]
即使 N 完全平方，保留这一固定宽度也正确；这时上端点恰是真值，不应把保守下端点误记为真值。

不能在 u64 里直接计算 D³−4M1−k。应使用
\[
A=4M_1+(k-D^3)\ge0
\]
并返回无符号整数对
\[
(\mathrm{lower\_magnitude},\mathrm{upper\_magnitude})=(A+1,A),
\quad
(F_{\mathrm{lo}},F_{\mathrm{hi}})=(-(A+1),-A)/2^{32}.
\tag{D13}
\]
k−D³ 在真实风险域内已证明非负；先做这个差。由 4M1≤5D³ 和 k<2D³，
\[
 A<6D^3<2^{33},\quad A+1\le6D^3<2^{33}.
\]
所有返回字仍在 u64 内。A 可以等于零：零损失零成本给 \(M1=V=0,\ k=D^3,\ A=0\)，区间为 [-2^-32,0]。因此两个返回字不是都“严格正”，合法语义是前者正、后者非负。

这是符号–幅值编码，不能把负数 reinterpret 为 u64、不能用 wrap negate，也不能把 A 较大的结果排为更优。若候选和旧值均已封存，严格改进的纯整数充分条件是
\[
 A_{\mathrm{candidate}}+1<A_{\mathrm{old}},
\]
对应候选下端大于旧上端。相等只说明两个包围接触，不能宣称严格改善。该判断只针对已评价的两个条件风险节点，不是连续 portfolio 全局最优性。


## 5. 固定四原子表的表示量化

本节不改变生成器、条件 law 或 next-state。给定一个固定实数四原子表：
\[
\pi,a\in\Delta_4,\quad \ell_{jm}\in[0,1],\quad c_j\in[0,1/4].
\]
对概率和分配分别作分母 D 的 largest-remainder 量化；并列小数部分用固定索引顺序处理。对损失和成本作最近网格量化，固定 tie 规则。D/4 是整数，端点可精确表示。

令 f_i={Dx_i}、r=sum f_i，则 r∈{0,1,2,3}。增加1的 r 个最大余数之和至少 r²/4，因此
\[
\mathrm{TV}(x,\widehat x)
=\frac{r-\sum_{\mathrm{top}\ r}f_i}{D}
\le\frac{r(1-r/4)}{D}\le1/D.
\tag{D14}
\]
r=0 独立解释为零误差。损失与成本各满足点误差≤1/(2D)。对每个固定事件，
\[
|Y_j-\widehat Y_j|
\le\mathrm{TV}(a,\widehat a)+1/(2D)+1/(2D)
\le2/D.
\tag{D15}
\]
分配项使用损失范围 [0,1] 和质量差总和零；不是误乘成两倍 TV。

两个 payoff 向量以及其整段都在 [-5/4,0]。原风险对 Y 的权重为
\[
q_j=\pi_j\left[1-\frac{(Y_j-\mu)/4}{\sqrt{1+v}}\right],
\quad q_j\ge(11/16)\pi_j,\quad \sum q_j=1.
\tag{D16}
\]
所以原 F 在完整共同盒上单调，并对固定 law 的 sup-norm 扰动 1-Lipschitz。零概率行不妨碍此证明。本盒也属于原 F 与 monotone envelope 相等的域，但实现仍直接计算原 F，不换目标。

对同一 payoff 向量、宽度 W≤5/4 的两个 law，
\[
|F_\pi(Y)-F_{\widehat\pi}(Y)|
\le(W+\tfrac18 W^2)\mathrm{TV}(\pi,\widehat\pi).
\tag{D17}
\]
证明：均值误差≤W TV；由
\(\mathrm{Var}_\pi(Y)=\min_{b\in[\min Y,\max Y]}E_\pi(Y-b)^2\)，
方差误差≤W² TV；\(|\sqrt{1+x}-\sqrt{1+y}|\le|x-y|/2\) 给风险项系数1/8。无正概率下界前件。

合并 D14–D17 得统一表示误差
\[
|F_\pi(Y)-F_{\widehat\pi}(\widehat Y)|
\le \frac2D+\frac{185}{128D}
=\frac{441}{131072}.
\tag{D18}
\]
这约为 0.003365，不是声称误差已经足够任何下游任务。原生区间仅宽2^-32；实际主导误差通常是表示或模型误差。连续表的严格包围可写成
\[
[-(A+1)/2^{32}-\epsilon_{\rm quant},
 -A/2^{32}+\epsilon_{\rm quant}].
\]

### 5.1 可显著缩小而不增加模型前向的逐输入界

若原始表和量化表都可读，优先使用
\[
\eta_j=\operatorname{osc}_m(\ell_{jm})\,\mathrm{TV}(a,\widehat a)
+\sum_m\widehat a_m|\ell_{jm}-\widehat\ell_{jm}|
+|c_j-\widehat c_j|,\quad \eta=\max_j\eta_j.
\tag{D19}
\]
令 \(\widehat W=\max\widehat Y-\min\widehat Y\)，则
\[
\epsilon_{\rm quant}\le
\eta+(\widehat W+\widehat W^2/8)\mathrm{TV}(\pi,\widehat\pi).
\tag{D20}
\]
还可在同一表的精确矩可获得时直接使用
\[
|F-\widehat F|
\le|\mu-\widehat\mu|+\frac{|v-\widehat v|}{8}.
\tag{D21}
\]
D21 来自精确分母
\(|\sqrt{1+v}-\sqrt{1+\widehat v}|=
|v-\widehat v|/(\sqrt{1+v}+\sqrt{1+\widehat v})\)；
若有已证明的方差下界，可再扩大该分母下界以收紧。
D18、D20、D21 均有效时可取最小值。D19/D21 可按原 binary64 的精确二进制实提升计算；不能用未经控制的浮点相减再声称严格误差界。

如果原 law/分配本已在该网格，且 L/C 也已在网格，表示误差为零。反之，若 a 改变真实 decoder law、输出分布、费用或 next-state，必须另加那些模型响应误差；D18 不是控制系统变更后的总误差。

## 6. 外层 H、递归与决策边界

若同一个已定义外层 H 在相关区间严格递增且 H_u≥m>0，两个风险右端的误差最多经逆映射放大为原误差/m。这里只提供这一数学衔接；当前 u64 节点没有执行 H，也没有为 logcosh、H 求根或动态 Bellman 表新增资格。

两个连续表的比较需要各自误差项；若其原生端点为 [L0,U0]、[L1,U1]、量化/模型误差分别 eps0、eps1，严格改进须检查 L1−eps1>U0+eps0。共同 H 严格递增保持排序。若 H 本身、setup/硬件成本、终止规则或初始分布也变化，必须额外接合，不能仅凭这个不等式宣称完整 NDU 改善。

当前计算是原 F 的一个四原子有限节点。它不证明 learned encoder 充分性、不把边缘抽样当联合事件、不证明任意动态控制的全局最优，也不计未实测的 decoder/硬件运行成本。

## 7. 实际新源的只读接合

本轮已全文读取 joint_risk_d1024.hia：22537 B，SHA256 5d002597a0cfd30bf72206ef5988ff62e619cc912a47db3e08caa567e25d340e；来源路径为 /workspace/scratch/282018167c22/ndu_r380_hia_joint_risk_source_v1/joint_risk_d1024.hia。读取不包含 assemble、Core admission 或 native 执行。

源的实际顺序与 D1–D13 相接：

- entry 先检查输入224 B、输出96 B；失败 status10，无输入 load 或输出 store。
- load_fields 对28字逐项检查：前24字≤1024、成本4字≤256；失败 status11。
- normalize 以 checked add 检查两份质量和1024；失败 status12。
- compute 先构造4个完整 joint、M1/M2/V，全部 checked，随后 N=D^6+V。
- 平方根31段每段为 const→checked add→checked square→compare.le→select；上一个 k 的引用及31个位值按30..0完整相接。
- scale_six=1152921504606846976=D^6；scale_three=1073741824=D³；denominator=4294967296=4D³。
- 两幅值的真实顺序是 4M1+(k−D³)，随后加1，保留 A=0。
- 12输出字依次 T0,T1,T2,T3,M1,M2,V,N,k,A+1,A,2^32，对应0..88每8 B一个 store；所有运算完成后才写出。

新源使用的 select(cond,yes,no) 与前驱固定 native 后端 hia_program_native.py 第408–420行一致：cmov 路线先加载 no，再在 cond 非零时选 yes；分支路线同义。该后端原件为53423 B / SHA256 5bac6e889e87b82a1b5169908357e4fe582b3bdd76e8cae0f6bde70db3211066。这里只读这段源码，不宣称新版本已通过相应编译路线。

已审的 D=16 前驱联合矩包：
- complete Git blob d3146ce625e7ac44b05baa7a71b0598358879436，456698 B，SHA256 b2eea3945e2157658b72cb3f56548d1f26c69288e96799c3b46755df38b347db。
- 前驱数学/ABI独审 106091698e09da14a089426baeb46d11a2ad7fdd，10101 B，SHA256 1a87ecea678361390e24fee195e73ae444da0b3106ccc34d956c6253bcfa80c0。
- 完整 E2E 误差主证明 b63a2ec90ab862a67a3e6abe85e896223393c92a，25128 B，SHA256 39ec736b9e961d55f1dee326a9bf04c7a11b538a0ce3715817bb4782c2315199。

D=1024 新编译器 pin、borrowed ABI wrapper 与实际结果仍须由新版本独立绑定，不能继承 D=16 的实际 PASS。输入 guard 早于算术和写出已经在本 HIA 源看见；外部调用者仍须保证真实 allocation、指针存活、长度、只读/可写借用不重叠以及无并发修改。失败不能将半写产物解释为成功。前驱 offset1/3 布局测试不自动证明地址实际 mod8，除非新菜单保留该事实。

附带 Python 仅为可读的独立整数规范：拒绝非法整数字段、按 D2–D13 返回全部中间量和两个无符号幅值，明确不含 ctypes/HIA/provider、H 或主机数学平方根。它没有被导入或运行，不是新科学结果；不替代 conditional_owner 的独立 Fraction/stdlib-isqrt 对照与已冻结菜单。

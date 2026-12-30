# 有限 fuel 非线性 Bellman 的域内验证定理

状态：PAPER_THEOREM / SOURCE_ONLY。独立的非线性证明，不引用线性伴随逆算子结论。没有运行程序、数值例、策略迭代、模型、H 或 CI。

## 1. 问题、动作与不变性

I 非空有限；fuel f_i∈{0,...,K} 为整数，K=max_i f_i。每个状态的 A_i 非空有限，并且不随迭代向量 v 改变。共同定义域是非空有界闭长方体
\[
D=\prod_i[\ell_i,u_i].
\]
每个动作 F_{ia}:D→R 属于下列一类：

- Flow：只依赖同 fuel 坐标，逐坐标单调；对全部 x,y∈D，
\[
|F_{ia}(x)-F_{ia}(y)|\le
\kappa\max_{j:f_j=f_i}|x_j-y_j|,\qquad 0\le\kappa<1.
\tag{1}
\]
κ 必须对完整 D 和所有 Flow 统一成立，单点 Jacobian 不足以证明它。
- Reset：F_{ia}(v)=v_j-d_{ia}，其中 f_j<f_i，固定成本 d_{ia} 在差值中消去。物理合同可再要求 d≥0。
- Stop：F_{ia}(v)=g_{ia} 为固定常数，与 v 无关。

令
\[
(Tv)_i=\max_{a\in A_i}F_{ia}(v),\qquad
(T_\pi v)_i=F_{i,\pi(i)}(v),\qquad
\Pi=\prod_iA_i.
\tag{2}
\]
π 是确定的状态反馈。区分两项条件：

**B（Bellman 不变）**：T(D)⊂D。  
**A（逐动作不变）**：F_{ia}(v)∈[\ell_i,u_i] 对全部 i,a,v∈D 成立。

A 推出 B，且保证每个 T_π 都把 D 映到 D。完整“任意策略评价”版本采用 A；第 7 节列出只用 B 仍可保留的较弱结论。整个证明不使用可能出域的 v±εw，也不假定未声明的域外扩张。

## 2. 域内差值引理与 weighted contraction

定义
\[
c=\frac1{1-\kappa},\quad w_i=f_i+c,\quad
C=K+c,\quad\alpha=1-\frac1C,\quad
\|x\|_w=\max_i\frac{|x_i|}{w_i}.
\tag{3}
\]
对 x,y∈D 记 M=||x−y||_w。每个动作都满足
\[
|F_{ia}(x)-F_{ia}(y)|\le(w_i-1)M.
\tag{4}
\]
证明：
Flow 的同层权重相同，故差值≤κw_iM，而
w_i−1−κw_i=(1−κ)f_i≥0。
Reset 的整数 fuel 至少降低 1，故 w_j≤w_i−1；
Stop 差值为 0 且 w_i≥c≥1。
这些估计只比较实际 x,y。

利用 |max s_a−max t_a|≤max|s_a−t_a|，(4) 对 T 和每个 T_π 的第 i 坐标同样成立。因此
\[
\|Tx-Ty\|_w,\ \|T_\pi x-T_\pi y\|_w
\le\alpha\|x-y\|_w,\qquad 0\le\alpha<1.
\tag{5}
\]
这只是 D 内的收缩式；不变性须另外核对。κ=0、K=0 时 C=1、α=0，公式依然有效。

## 3. 存在唯一与确定反馈

在 B 下，任取 z∈D，作 z_{m+1}=Tz_m。所有点在 D，且
\[
\|z_{m+1}-z_m\|_w\le\alpha^m\|Tz-z\|_w.
\]
几何级数给 Cauchy 性；有限维闭集 D 完备，故极限 V*∈D。由 (5) 的连续性，TV*=V*。若两点均固定，(5) 迫使其距离为零。故 V* 存在唯一。

对任何 T_π(D)⊂D 的策略，同一证明给唯一 V^π∈D。特别地，A 保证所有 π 都有值。算子单调，且 T(V^π)≥V^π；从 V^π 迭代 T 单调不减并趋于 V*，故
\[
V^\pi\le V^*.
\tag{6}
\]
动作有限，在 V* 每个坐标取一个 argmax 构成 π*；于是 T_{π*}V*=V*，从而 V^{π*}=V*。值唯一不要求策略唯一，并列 argmax 可任选。

该“最优”仅针对注册的有限动作和共同递归目标。它没有把未注册的连续控制、随机 law-mixture 或额外历史信息纳入比较。A 下，对任意确定的非平稳序列与 z∈D，
\[
T_{\pi_0}\cdots T_{\pi_{m-1}}z\le T^m z\to V^*,
\]
由单调性和 T_π≤T 逐层推出；固定 π* 的复合也趋于 V*。这给已定义递归策略类的确定反馈取得，不自动建立真实过程的 Markov 充分性；m 是递归深度，不是未经证明的物理时间。

## 4. 真实 residual 的 Cε 后验界

取 v∈D，若真实残差满足 ||Tv−v||∞≤ε，则
\[
|V^*_i-v_i|\le w_i\varepsilon,\qquad
\|V^*-v\|_\infty\le C\varepsilon.
\tag{7}
\]
证明：M=max_i|V*_i−v_i|/w_i 在有限集合取得。取最大坐标 i，由固定点与 (4)，
\[
w_iM\le |(TV^*)_i-(Tv)_i|+|(Tv)_i-v_i|
\le(w_i-1)M+\varepsilon,
\]
故 M≤ε。不需要 v±εw 属于 D。
同理，只要 V^π∈D 存在，
\[
\|T_\pi v-v\|_\infty\le\eta
\ \Longrightarrow\ |V^\pi_i-v_i|\le w_i\eta .
\tag{8}
\]

不能把普通 weighted Banach 后验式粗换范数后称作 (7)；那通常只立即给 C²ε/c。Cε 来自逐坐标绝对缺额“w_i−1”。

取 ε>0。C 对整个结构类是 sharp：状态 k=0,...,K，底层 Flow κv_0，上层 Reset v_{k−1}，成本零；可各加 Stop=−M。令 M=Cε、D=[−M,M]^{K+1}，全部动作不变，V*=0，v_k=−ε(k+c)∈D。各坐标残差都为 ε，顶层误差恰 Cε。Stop 不改变最大算子，因为其余动作输出均≥−M。这是纸面精确构造，没有执行例子。

## 5. 策略改进与并列

在 A 下，设 U=V^π，且 π' 满足
\[
T_{\pi'}U\ge U .
\tag{9}
\]
从 U 迭代 T_{π'} 单调不减，域内收敛给 V^{π'}≥U。若 (9) 某坐标严格，则新策略值在该坐标也严格，因为其极限至少是第一次迭代。

精确 greedy 选择使 T_{π'}U=TU≥T_πU=U。若 TU≠U，至少一坐标严格改善；若 TU=U，唯一性说明 U=V*。

在每步精确评价、残差为零即停的数学策略迭代中，有限集合 Π 上不可能重复先前策略或值：每次非终止的值都逐坐标不减且至少一处严格增加。因此至多 |Π|−1 次严格换策后达到最优。这依赖每次精确评价，并不声称一个有限精度非线性求解器可有限时间实现该 oracle。

若只看策略 ID 而不看残差，等值 argmax 之间可能无限换名。可保留旧动作处理 ties，或直接以 TU=U 为停止条件。值唯一不要求策略唯一。

## 6. σ-greedy 的 residual-to-policy-gap

v∈D，真实 ||Tv−v||∞≤ε。所选 π 的真实 greedy defect 满足
\[
0\le(Tv)_i-(T_\pi v)_i\le\sigma,\qquad\sigma\ge0.
\tag{10}
\]
假设 V^π∈D 存在；A 是充分条件。于是
||T_πv−v||∞≤ε+σ，由 (7)、(8) 及 (6)，
\[
0\le V^*_i-V^\pi_i
\le |V^*_i-v_i|+|v_i-V^\pi_i|
\le w_i(2\varepsilon+\sigma),
\]
\[
\boxed{\ \|V^*-V^\pi\|_\infty\le C(2\varepsilon+\sigma)\ }.
\tag{11}
\]
若实际另有 η=||T_πv−v||∞ 的更紧包络，可以用 w_i(ε+η)。

对固定外部初态概率 ν，
\[
0\le\nu^\top(V^*-V^\pi)
\le\Big(\sum_i\nu_iw_i\Big)(2\varepsilon+\sigma)
\le C(2\varepsilon+\sigma).
\tag{12}
\]
不能改变 ν 后仍把目标改善归因于同一生成质量。

σ-greedy 不保证相对旧策略单调改善。单状态 D=[−1,1]，κ=0，Stop=0，另有 Flow 常值 −1/2；从 Stop 改选后者是 σ=1/2 greedy，却把值从 0 降到 −1/2。若还要“不下降”，必须另保留 (9) 或足够强的实际旧目标严格接受门。gap 上界不是改善证据。

## 7. 仅有 B 时的精确适用边界

B 已足够证明 V* 存在唯一以及 (7)，不能把 A 说成这两项的必要条件。还可保留：

1. 在 V* 取 argmax 得 π*，直接有 T_π*V*=V*，因此该策略的 D 内固定点已构造，且由 (5) 唯一。没有保证从任意域内 terminal vector 迭代 π* 都不出域。
2. 任何已经有同域固定点 U 的策略仍满足 U≤V*：从 U 迭代单调的 T 即可。
3. 若 π' 在这个 U 上满足 (9)，序区间 [U,V*]⊂D 对 T_π' 不变，因为
\[
U\le T_{\pi'}U\le T_{\pi'}x\le T_{\pi'}V^*
\le TV^*=V^*,\quad U\le x\le V^*.
\]
因此该序区间上的收缩给存在唯一 V^{π'}≥U。无需预先要求整个 D 对这个新策略不变。若每个状态有 Stop 且 g∈D，Stop 策略提供一个已知合法起点，精确受保护策略改进可以从它开始。
4. (11) 可以用于另行证明有 V^π∈D 的 σ-greedy 策略；单凭 (10) 不推出这个存在前提。
5. 若要一次保证所有策略都有值、并保证第 3 节任意域内 terminal vector 的非平稳递归解释，A 是清楚的充分条件；也可对实际使用策略逐项证明相应性质。

B 不保证所有策略评价的反例：D=[0,1]，Stop=0，Flow(v)=v/2−1。Flow 同层单调且 κ=1/2，T=max(0,Flow)=0，故 B 成立。但恒选 Flow 的方程解为 −2，不在 D 内，且第一次策略迭代就可能出域。若函数只在 D 定义，不能因公式看似可计算便擅自延拓。

## 8. Reset 费用、clip 与 unit-Reset 伴随的连接

仿射 Reset 的逐动作不变性可直接核：
\[
[\ell_j-d_{ia},\,u_j-d_{ia}]
\subset[\ell_i,u_i].
\tag{13}
\]
同一个统一盒 [ℓ,u] 配正 reset 成本 d>0 会违反下端条件。可以选择每层兼容区间，但还须同时核全部 Flow/Stop 的不变性；不能只改一个下界就宣布所有动作通过。

若显式把动作输出 clip 回对应区间，这是一个新的实际算子。标量 clip 单调且 1-Lipschitz，所以对同层 Flow 或严格降 fuel 的单 child，(4) 的差值证明可以重新成立；然而不能因此声称 clip 后的目标等于原目标。

这里还要区分值定理与导数源码。未 clip 的固定成本 Reset 对 child 的导数恰为 1，正好符合 unit-Reset 伴随合同。clip 的饱和分支导数可为 0，在边界可能不可普通微分；需要单独固定/认证可微分支及完整局部参数项。既有 unit-Reset reference 不自动覆盖这些改变，更不自动覆盖任意 weighted Reset。Flow 局部导数也必须真的来自同一 V、参数与目标；本证明并未产生梯度数组。

例如把 Reset 擅改为 a v_j、a>1，已可能破坏原 C：底层常值 Flow=0，顶层该加权 Reset，K=1、κ=0 给 C=2；取 v_0=−ε、v_1=−(a+1)ε，则两 residual 都为 ε，但顶层误差为 (a+1)ε>2ε。可以给两层选兼容盒，所以错误根源是放宽了 unit 条件，不是没有 clip。

## 9. 数值 residual、非光滑与训练范围

ε、σ 都须针对相同完整注册动作的真实算子。相邻迭代差、有限采样 residual、局部 Lipschitz 或未经资格的近似 Q 不自动给出它们。

若在当前 v 上全部状态/动作有已证明的统一误差
|Ftilde_{ia}(v)−F_{ia}(v)|≤δ，近似 residual 与近似 greedy defect 分别为 εtilde、σtilde，则最大值误差≤δ，故可认证
\[
\varepsilon=\widetilde\varepsilon+\delta,\qquad
\sigma=\widetilde\sigma+2\delta .
\tag{14}
\]
这不提供 δ 的实际资格；也不免除所选策略的同域值存在条件。

hard max ties 不影响前面的存在、最优反馈取得、策略改进或 gap 定理，但普通参数导数不一定存在：单状态两个常值动作 θ 和 −θ，κ=0，给 V*(θ)=|θ|，在 0 不可普通微分。梯度连接须另证固定策略、唯一稳定最优动作或正确方向导数合同，不能把一个 tie selector 的导数直接当最优值的普通梯度。

所有结论固定状态、动作集合、参数和原目标。它们不证明真实状态充分性、law 校准、神经参数空间全局最优或实际模型改善。本文给的是有限注册递归控制的条件定理；实际资源、完整输入、来源、数值包络和硬目标接受门仍需分别准入。

## 10. 交付状态

上述全部例子和算法陈述仅作纸面推导。没有执行函数、测试或策略算法。主界 Cε 与 C(2ε+σ) 已给完整域内证明；采用它们的合同必须标出 B/A 或实际策略的同域存在依据。所有 actual 字段应保持 null，执行/根批准 flags 保持 false。

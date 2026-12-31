# Protected LayerNorm minimax：独立数学审阅

## 1. 固定来源与结论

固定提交 f54e5b9591ab161fefc7f462a88c2d933437fb66，只新增
research/pft_inverse_boundary_20261231_debb7f791085/theory/structural_retention_minimax_v1/PROTECTED_LAYERNORM_MINIMAX_ZH.md。
已完整读取327行、17730 B；blob b2ac400ce4df0073cf74e742cc6cc3764fd2da6e；SHA256 0386f13f67960912750093af89aad40cd8dfae3011c386d777d51d7f06f4b60c。没有重新做仓库 inventory 或覆盖原文。

**在特征属于 U、真实非空 outside、固定理想 LayerNorm 或另有统一 native 误差合同下，式 (1)–(26) 未发现实质数学错误。** 固定端点与 margin 的 SOCP、显式对偶、最优值取得及残差下界成立；结构最优与 Euclidean 最小范数不同的解析例也正确。

式 (27) 应补明共同固定 prompt，或共同 prompt 分布并按同一前缀取条件分布。不同初始 prompt 分布的联合 KL 须另加初始 KL；否则 W=0 也可反驳无条件式 (27)。该范围补充不改变点态/SOCP结论，不修改当前 Euclidean affine 实验。

还应明示隐含 k≥1；k=0 是 R=0 的独立退化问题，不代入 √(c₀/k)。以下按 d≥1、k≥1、正 LayerNorm ε、正温度 τ 讨论。本轮仅文本、身份与纯推导；没有数组、模型、优化器、资格、HIA、进程或云执行，也没有求实际 γ/β、rank、c₀、编辑或 native η。

## 2. 可达集合与 minimax 精确性的范围

精确 LayerNorm 的中心化输入 u 给
z=u/√(||u||²/d+ε)，故 z⊥1、||z||<√d。对任意这种 z，取
\[
u=z\sqrt{\epsilon/(1-\|z\|^2/d)}
\]
便得到它。因此经 β+Γz 映射的闭包确为
\[
\mathcal H=\beta+\sqrt d\,\Gamma P\mathbb B_2,\qquad P=I-11^\top/d.
\]
Γ 奇异也成立。有限输入未必达到闭包最坏点，连续函数的 supremum 仍相同。固定 body 的前缀特征一般只是子集；LayerNorm 本身不能证明该 body 覆盖或稠密于此闭包。

真实 outside 非空且位移零，a_ij=e_i−e_j、e₀=0，则
\[
\sup_{h\in\mathcal H}\operatorname{osc}(\operatorname{pad}(Wh))
=\max_{i>j}\bigl(|\beta^\top W^\top a_{ij}|
+\sqrt d\,\|P\Gamma^\top W^\top a_{ij}\|_2\bigr).
\]
有限 pair 最大与 supremum 可交换；球的支持函数给出每项。P 在 Γᵀ之后作用；对角 Γ 也一般不能交换。原式 (3) 正确。

因此 SOCP 对声明的结构集合是精确 robust minimax；对实际 body 可达集通常只是保守包围。它不是实际父 logits 下 worst-case KL 的精确优化。没有真实 outside 时，虚构零位移会改变目标。对偶可使用原子的凸组合；这里不额外声称存在某一个固定特征、固定 pair 的纯策略鞍点。

\[
\mathcal Z=[-\beta,\beta]+\sqrt d\,\Gamma P\mathbb B_2,\quad
\mathcal A=\operatorname{conv}\bigcup_{i>j}\{a_{ij}z^\top:z\in\mathcal Z\}.
\]
集合紧、凸、中心对称且含零，R=h_A。由于含全部 (i,0)，R(W)=0 恰好是各行同时正交 β 与 ran(ΓP)，即 WΠ_U=0。真实 outside 对这个零空间结论很重要。

## 3. 硬保护零空间的独立化约

取 N 为 ker(Kᵀ) 的正交列基，列数 s=d−rank(K)。则
\[
WK=0\iff W=ZN^\top,\quad Z=WN,\qquad
\bar H=N^\top H,\quad Z\bar H=D.
\]
所以可达条件也可写成
\[
D=D\bar H^\dagger\bar H.
\]
它与原稿 T=TX†X 一致，不要求原 K/H 满秩。若 s=0，只有 W=0；若 H 全在 ran(K)，则 \bar H=0，非零 D 不可达。

保护后的正确结构目标是
\[
\bar\beta=N^\top\beta,\quad A_N=N^\top\Gamma P,
\]
\[
R(ZN^\top)=
\max_{i>j}\bigl(|\bar\beta^\top Z^\top a_{ij}|
+\sqrt d\,\|A_N^\top Z^\top a_{ij}\|\bigr).
\]
原 d 和原 P 必须保留，不能在 s 维空间重新造一个“LayerNorm P_s”，也不能把 √d 换成 √s。正交 N 保持 Frobenius 范数；若实现使用非正交基，最小范数代表的代价应含基的 Gram metric。

当 K/H 列均属于 U，投影 W→WΠ_U 保持全部约束与 R。限制行在 U 上，R 是范数；非空可行集与一个有限闭子水平集相交为紧集，故最优取得。最优半径集合闭凸且非空，随后最小化严格凸、coercive 的 ||W||F²，才得到唯一最小范数代表。原 R 最优解和对偶乘子本身不必唯一。

## 4. 对偶符号、取得性与锥表示

R 是闭凸集合 A 的支持函数，故其共轭为 A 的指示函数。固定端点拉格朗日
\[
R(W)+\langle Y,T-WX\rangle
\]
对 W 取下确界，得到原稿对偶
\[
\max_Y\langle Y,T\rangle,\qquad YX^\top\in\mathcal A.
\]
margin 问题的拉格朗日为
\[
R(W)+\sum_q\lambda_q(b_q-\langle A_q,W\rangle)-\langle Y,WK\rangle,
\]
故对偶为 λ≥0、\(\sum_q\lambda_q A_q+YK^\top\in\mathcal A\)，目标 bᵀλ。自由 Y 的符号与原稿一致。

不要求所有 margin 严格可行。一个直接证明是：R 在全空间有限连续，非空可行集 F 是多面体。最优点 W* 满足
\[
0\in\partial R(W_*)+N_F(W_*).
\]
支持函数的次梯度可选为 M∈A 且 <M,W*>=R(W*)。固定等式的法锥是 {YXᵀ} 的符号自由空间；margin 法锥由活跃 −A_q 的非负组合和自由 YKᵀ 构成。于是得到原稿的 M 分解及互补条件，从而对偶可行点恰好达到 R(W*)。约束冗余不会破坏此结论，只可能使乘子不唯一。零最优值取零乘子即可。

原稿锥成员表示也是双向等价：
\[
q_p\ge0,\ \sum_pq_p\le1,\ |s_p|\le q_p,\ \|u_p\|\le q_p,\quad
M=\sum_p a_p(s_p\beta+\sqrt d\,\Gamma P u_p)^\top .
\]
正向按每个 pair 合并凸组合；反向对 q_p>0 除以 q_p 得原子，剩余权重补零。q_p=0 已强制 s_p=u_p=0，不产生除零。原问题中的 c_p、t 可以取充分大，使新增范数锥严格可行；仿射 margin 不必严格。

本轮另外读取 Boyd–Vandenberghe 作者书稿 §4.4.2 的 SOCP 定义/椭球支持函数段，以及 §5.2.3、式 (5.27) 和随后的 dual attainment 段。其精化条件确认：全空间连续有限目标配仿射约束时，可行性足以；未声称读完整书。这里的具体符号、原子及保护化约是独立逐式推导。原始 URL：
https://web.stanford.edu/~boyd/cvxbook/bv_cvxbook.pdf

## 5. 残差下界

C₀=ββᵀ+dΓPΓᵀ 为 PSD，ker(C₀)=U⊥；U≠0 时限制在 U 上为正定。若严格证得 c₀≤λ_min(C₀|U)、c₀>0，则
\[
R(W)^2\ge\max_i w_i^\top C_0w_i
\ge(c_0/k)\|W\Pi_U\|_F^2.
\]
令 c=√(c₀/k)。对真实可行、已投影 W 和已核 M∈A、λ≥0，E=ΣλA+YKᵀ−M 给出
\[
b^\top\lambda\le\langle M+E,W\rangle
\le R(W)+\|E\Pi_U\|_F\|W\|_F
\le R(W)(1+\|E\Pi_U\|_F/c).
\]
取下确界并结合 R≥0 即得原式 (19)。固定端点改用 <Y,T> 与 E=YXᵀ−M，同样成立。残差与对偶下界不能忽略 feature∈U 条件。

实施该下界时，分子须向下、残差向上、c 用严格正下界；锥成员和 λ 非负必须另核。无法准确处理 Π_U 时，可用 ||E||F 的上界保守替代 ||EΠ_U||F，不能使用未经核验的近似投影降低处罚。真实可行候选的向外 R 才是上界；原约束尚有残差时不能直接当可行上界。

U 门不可省略。取 d=2、k=1、β=e₁、Γ=0、K空、H=e₂、D=1，则 R(w)=|w₁|，w=e₂ 可行且最优值0。取 Y=1、M=0，E=e₂ 而 EΠ_U=0，若误用式 (19) 会得下界1。此例违反 H∈U，故不反驳原稿；它说明 native 特征偏离 U 后不能继续沿用零误差残差式。

ν>0 的扩展集合给 R_ν(W)≥ν||W||F/√k，全部方向可见；原对偶与残差推导可用 c=ν/√k。ν 必须有真实统一依据，不可为了使证明非退化而臆造。

## 6. 单目标、多目标及退化情形

- U=0：全部声明特征为零，固定端点要求 D=0；margin 必须已由父 logits 满足。R=0，最小范数代表 W=0；不使用正 c₀。
- d=1：P=0，特征恒为 β；若 β也为零即上一情形。多个有限输入不会产生新的归一化方向。
- K 的列张成 U：硬保护使所有允许特征上的作用为零，非零端点增量或正的必要 margin 增量不可达。
- 多目标：只在 D=D\bar H†\bar H 时可达。分别单目标可行不表示联合可行；相同投影特征指定不同增量就是反例。不能将各目标独立最优编辑直接相加。
- 最优值取得不推出最优编辑、dual 或活跃 pair 唯一；仅原稿随后最小化 Frobenius 范数的代表唯一。

一个单行、单目标的精确化约可进一步核对这些边界。k=1，令 \bar h=Nᵀh，\bar U=NᵀU，
\[
g_N(z)=|\bar\beta^\top z|+\sqrt d\,\|A_N^\top z\|,\quad
\gamma_N(\bar h)=\max_{\substack{z\in\bar U\\g_N(z)\le1}}\bar h^\top z.
\]
若 \bar h≠0，则 \gamma_N 有限、正且取得，固定标量端点 D 的最优值为
\[
r_*=\frac{|D|}{\gamma_N(\bar h)}.
\]
证明由极性不等式 |zᵀ\bar h|≤g_N(z)\gamma_N 和单位球支撑点的缩放组成。若 \bar h=0，仅 D=0 可达；D=0 最优值0。单个 margin zᵀ\bar h≥b 在 b≤0 时可取零；b>0 且 \bar h≠0 时最优值 b/\gamma_N。一般 g_N 不是 Euclidean 范数，不能未经推导用一次普通 Gramian 最小范数解替代它。

## 7. 解析区分例与存储/native 范围

原例 d=3、Γ=I、β=e₁、K=e₁、H=(3/2,−1/2,0)ᵀ、D=1，全部可行 w=(0,−2,t)。直接代数得到
\[
\|w\|^2=4+t^2,\qquad R(w)^2=3\|Pw\|^2=6+2(t+1)^2.
\]
所以 Euclidean 选 t=0，结构 minimax 选 t=−1；振幅平方从8降至6，而范数平方从4升至5。两特征均在原稿理想 LayerNorm 开范围。这里是手算证明，不是实际参数实验。

两个 token、父输出恒零时，KL(p||q)=log cosh(wᵀh/2)，故对应结构集合的 worst KL supremum 严格下降。它不能移植为一般父 logits、固定 body 真可达集或实际 LLM 的收益；原稿已正确限定。

实际 W 必须是新旧 F32 字节的精确实数差。对角 Γ 下
\[
d\sum_\ell(\gamma_\ell v_\ell)^2-
  \left(\sum_\ell\gamma_\ell v_\ell\right)^2
\]
确为非负；精确计算为负就不是可“clip 修好”的几何情况。该根式不证明其他行、bias、embedding alias 或 body 不变。

ν/η 扩展只在统一全范围合同成立时有效：
h_native∈H+νB₂，且完整 native logit 增量与 pad(W_stored h_native) 的差的 oscillation≤η。这个 e_l 是完整新旧增量的误差，不能只控新 head 一侧或漏掉 outside 分量。给这些条件后，振幅三角不等式推出 (R_ν(W_stored)+η)²/(8τ²)；数学 softmax 与 native softmax/log 的数值误差仍须分开。

R_ν 的三角不等式可控存储前后半径差，但不自动保持端点/硬保护可行性。当前正在运行的精确 affine μ=1 问题与本结构 minimax 目标不同，不应据本稿改写它的固定目标、来源或接受门。

## 8. 式 (27) 的最小范围补充

建议只补下列条件，不改原式及前文：

“在同一固定 prompt 下，或同一 prompt 分布上比较联合的 prompt/continuation 分布；tokenization、温度、EOS/stop 及吸收规则一致，并且所有相关历史处于已证允许范围。若比较的 prompt 分布分别为 μ、ν，则联合 KL 还须加 KL(μ||ν)。”

证明是条件链式法则：
\[
\mathrm{KL}(P_{X,Y_{\le T}}\|Q_{X,Y_{\le T}})
=\mathrm{KL}(\mu\|\nu)
+\mathbb E_{X\sim\mu}\sum_{t=1}^{T}
 \mathbb E_{P(\text{past}|X)}
 \mathrm{KL}(P_t(\cdot|X,\text{past})\|Q_t(\cdot|X,\text{past})).
\]
共同 prompt 分布使首项为零，逐步统一界便给原式 (27)。共同 EOS 吸收后的条件项为零。若只看 continuation 的边缘分布，可由数据处理得到不大于该联合上界。

若没有共同初始条件，W=0、R_ν=η=0，而两个 prompt 分布支撑不相交，联合 KL 已是无穷；故不能无条件把右侧写成零。这是需要明确的范围，不是前述点态 LayerNorm/对偶证明的反例。

## 9. 与原 raw 门的关系及仍需实际证据的部分

本节 ε>0 专指 raw 接受容差，不是 LayerNorm 的稳定项。

原稿优化的是振幅，不是逐坐标绝对改变。令
\[
A_{\rm raw}(W)=\sup_{h\in\mathcal H}\|Wh\|_\infty
=\max_i\bigl(|\beta^\top w_i|+\sqrt d\,\|P\Gamma^\top w_i\|\bigr).
\]
因为真实 outside 为零，
\[
A_{\rm raw}(W)\le R(W)\le2A_{\rm raw}(W).
\]
k=1 时两者相等；k≥2 时一般不同。因此 R≤ε 足以通过整个结构集合的 raw ε 门，但 R*>ε 不能证明 raw 门不可行。只有例如严格下界 R*>2ε，才排除这个完整结构集合上的 raw ε 可行性；仍不能据此排除较小真实 body 集合上的可行性。

精确区分例：d=1、β=1、k=2、outside 真实存在，唯一目标特征 h=1，固定 D=(ε,−ε)ᵀ。W 唯一取该值，raw supremum=ε，但 R*=2ε。这里原 raw 门通过，不能因 R*>ε 宣判失败。同样，R 的严格下界不是实际 KL 的下界；原式 (4) 是上界关系。

本稿真正补齐的是：将已有结构包围变成可优化的全局凸目标，给出零空间处理、达到最优值的显式 dual，以及在经验证误差下可用的下界。其 SOCP 最优值不会自动变为 F32 存储工件、native 端点成功、所有真实前缀的 raw 保持或原生成任务的收益。

在本冻结稿/本审阅里，以下仍需独立来源或实际工作：
- 真实 γ/β、body/head/alias、目标与保护特征的完整来源绑定；需要属于所用集合的证据。
- 实际求解和严格原/对偶可行性、c₀/残差/平方根外向界，包含全部成本和失败。
- 存储后真实端点/保护验收，以及若声称 native 全范围结论所需的统一 ν、η。
- 未参与选择的新任务评价、teacher/free/EOS 原生链、保持/NDU 与真实分布式或 HIA 成本。

共享候选的给定 pair 评价可以聚合块平方和、块和与 β 点积，但不能删去全局平方交叉项，不能把各 owner 独立最优权重相加。有限 SOCP 的存在也不意味着零 solver 成本、零导数成本或历史全模型权重可辨识。

**审阅建议：** 保留原稿及其来源身份；仅给式 (27) 追加共同 prompt/初始分布条件并明示 k≥1。其余数学无需为了本次静态审阅重新实验。保护基化约、退化分支与 raw/osc 两倍关系可作为实施说明，不修改当前冻结的科学门或唯一 affine 运行。

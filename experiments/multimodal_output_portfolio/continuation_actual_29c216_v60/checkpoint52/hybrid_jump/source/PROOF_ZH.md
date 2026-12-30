# 两条精确路径与可核验命题

本文只证明源码使用的有限关系及其覆盖，不把尚未执行的候选记录写成 actual。理论全文为 `provenance/HYBRID_THEORY.original.md`，独立 peer 为 `HYBRID_PEER.original.md`；有限概率支持父定理为 `FINITE_SUPPORT_THEORY.original.md`。原稿不改。

## 1. 唯一合成输入

固定正归一化 \(\pi\)、中心化 \(\sum\pi_kz_k=0\)、正跳跃强度 \(\lambda_j\)，以及外生 \(\beta\ge0\)。定义

\[
p_k^h=(1-h\Lambda)\pi_k,\quad p_j^h=h\lambda_j,
\qquad v_k^h=V+\sqrt h z_k+h a_k,\quad v_j^h=V+r_j.
\]

本包没有省略余项，以上是每个固定有限 h 的精确定义。四个正平方根由输入明示并独立平方核验。\(h\Lambda<1\) 保证所有名义概率严格正。J=0 和 β=0 分别处理；β=0 的唯一可行概率就是 p，不能把 τ=0 代入除法式。

## 2. 极限生成元与完整前缀

记 \(\kappa=\sum\pi z^2\)。β>0 时唯一最优点的 τ>0，且

\[
\eta_k=-\tau z_k,\qquad\mu_j=\lambda_j(1-\tau r_j)_+.
\]

对严格正强度支持 B：

\[
M_B=\beta^2-\sum_{j\notin B}\lambda_j>0,
\quad A_B=1+\kappa+\sum_{j\in B}\lambda_jr_j^2,
\quad T_B=\tau^2=M_B/A_B.
\]

所有非正 r 必须在 B 内。正 r 在 B 内当且仅当 \(M_Br_j^2<A_B\)，在 B 外则为反向弱不等式。相等的 r 整组保留。B 因而是按 r 递增的完整 tie 前缀，包括空前缀；枚举最多 J+1 项并保存每个拒绝理由。唯一通过的前缀给出

\[
\mathcal F_\beta=\sum_{B}\lambda_jr_j+\beta-\sqrt{M_BA_B}.
\]

producer 用原加权二阶矩，reader 用独立两两差式核 bulk 方差。reader 又把 \(N\)、线性项和惩罚展开成 \(a+b\tau\)，逐系数核 \(N=\beta^2-T_B\) 及目标等于上述闭式。

本固定注册的极限正强度支持依次为：`[], [0,1], [], [], [0], [0], [], [0], [], [0,1], [], [0,1], [0], [0], [], [0,1,2]`。前两项 β=0 的列表表示名义正强度，而非 τ>0 KKT。其余可直接按上述有理不等式核查；reader 对此覆盖注册也作精确比较。

## 3. 有限概率支持

对按 v 升序的非空完整前缀 A，定义

\[
P=\sum_Ap_i,\quad m={\sum_Ap_iv_i\over P},\quad
C=\sum_Ap_i(v_i-m)^2,
\]
\[
M=h\beta^2-(1-P)/P,\qquad H=h+C,\qquad T=M/H.
\]

必须 M>0。正概率为

\[
q_i=p_i/P-\tau p_i(v_i-m),\quad i\in A;\qquad q_i=0,\quad i\notin A.
\]

若 \(d_i=v_i-m\le0\)，选中坐标自动严格正；对选中且 d>0 者核 \(M P^2 d_i^2<H\)。未选坐标必须 d>0 且 \(M P^2 d_i^2\ge H\)。完整并列组不能拆开，未选相等阈值归零。每个候选的全部坐标与拒绝理由均保留。值为

\[
G_h^+=m+h\beta-\sqrt{MH}.
\]

reader 的 C 采用

\[
C=P^{-1}\sum_{i<j,\ i,j\in A}p_ip_j(v_i-v_j)^2,
\]

再与 producer 的原始一、二阶矩和中心矩逐一联接。所有支持判断只比较有理数，不靠近似根选支持。q 的区间允许在已证明概率合法性后与 [0,1] 相交；空交集立即拒绝，不裁剪错误的候选概率以制造合法性。

## 4. Q96 见证和代数表示

每个正 β 点仅为 τ 与值各构造一个根。记 \(Q=2^{96}\)，producer 使用整数平方根找 n；若 \(n^2=R Q^2\) 保存单点，否则保存相邻网格 n/Q 与 (n+1)/Q。reader 不求根，只核非负整数、相邻网格和精确端点平方。对 2/3 一类非 dyadic 根不得要求 Q96 两端相等。

已选支持内的 q、η、μ 和导数全部存成 \(a+b\tau\)。producer 使用二系数乘法；reader 独立卷积得到二次多项式，再以 \(\tau^2=T\) 约去二次项。即使 T 恰是有理平方，保存的标准系数关系也必须完整成立，不能用一个浮点代入值替代。

## 5. 完整概率变换的独立核验

有限最优 q 转换为

\[
\mu_j=q_j/h,\quad
\eta_k={q_k/\pi_k-1+h\sum_j\mu_j\over\sqrt h}.
\]

reader 分别从 q 直接计算 \(\chi^2(q\Vert p^h)/h\)，以及从 η、μ 计算

\[
D_h={\sum\pi\eta^2+h(\Lambda-\sum\mu)^2\over1-h\Lambda}
       +\sum_j{(\mu_j-\lambda_j)^2\over\lambda_j}.
\]

两者必须精确相同，且等于 \(\beta^2-T\)。同时核 \(\sum q=1\)、\(\sum\pi\eta=0\)。令 N 去掉质量修正和分母后，有

\[
D_h-N={h\over1-h\Lambda}
 \left(\Lambda\sum\pi\eta^2+(\Lambda-\sum\mu)^2\right)\ge0.
\]

该非负表示是有限 h 的精确恒等式。把 D_h 直接替换 N 的 N05 负例，保留完整错误对象并由不同路径拒绝。

均值的精确展开为

\[
{q\cdot v^h-V\over h}=\bar a+\sum\pi\eta z+\sum\mu r
 -h(\sum\mu)\bar a+\sqrt h\sum\pi\eta a.
\]

后两项不因其渐近消失就可在有限 h 删除。五项分别保存；reader 直接用 q·v 重算左端并逐项核右端。N07 在 C11 去掉非零最后一项；N08 改初始 η 破坏中心化来源。

## 6. 参数导数的核验范围

极限正 β 的导数为

\[
\partial_{z_k}\mathcal F=\pi_k\eta_k,\quad
\partial_{r_j}\mathcal F=\mu_j,\quad
\partial_{\lambda_j}\mathcal F={1-(\mu_j/\lambda_j)^2\over2\tau},\quad
\partial_\beta\mathcal F=1-\beta/\tau.
\]

z 按固定 π 的中心化切空间解释，普通坐标协向量必须带 π；只有改成等价欧氏/加权坐标时才能写无 π 的代表式。reader 对 λ 不复制分段闭式，而核 \(2\tau g_\lambda+(\mu/\lambda)^2-1=0\)。N13、N14 分别错用 μ 和漏掉 π。

有限概率算子在概率单纯形切空间上的一组代表导数是

\[
D_vG=q,\qquad g_{p_i}=-(q_i/p_i)^2/(2\tau),
\]
\[
\partial_\beta G=h(1-\beta/\tau),\qquad
\partial_hG=-(\beta-\tau)^2/(2\tau).
\]

reader 用交叉乘法的二次关系核验，避免对根区间做未经证明的反演。这里 \(\partial_h\) 固定 p、v；本包 p(h)、v(h) 的总变化是另一回事。β=0 的右 β 导数未求值，清晰保存 null；不借此多构根，也不把 β=0 写成光滑两侧情形。

这些是固定有限数学问题的导数。没有交换 h→0 与求导，没有证明真实 encoder 的充分性。边界 μ=0 允许相对跳跃倾斜为 −1，不能仅由 Lipschitz 推出需要严格大于 −1 的跳跃 BSDE 比较。

## 7. 两个关键反例

C06：λ=r=1、β=2、z=a=V=0。极限 B 为空，\(\mathcal F=2-\sqrt3\)。对本四个 h，有限支持仅 bulk，

\[
G_h^+/h=2-\sqrt{4-1/(1-h)},\qquad
G_h^{signed}/h=3-2\sqrt{2-h}.
\]

两者极限之差 \(2\sqrt2-\sqrt3-1>0\)，reader 必须验证独立端点所得严格下界为正；四个有限差也必须严格为正。不能把全部有限概率球换成允许负 q 的球。

C08：λ=(1,2)、r=(1,1)、β=2、z=a=V=0。极限 τ=1，两个 μ 都为零，\(\mathcal F=1\)。有限 h 的全部三个概率仍严格正，因为

\[
4(1-3h)^2<4-9h\iff0<h<5/12.
\]

因此 \(G_h^+/h=5-2\sqrt{4-9h}\to1\)。完整并列支持在有限问题与极限问题不同；此处要求标签相同反而是错误验收。N10 专门把有限跳跃 q 错设为零。

## 8. 渐近结论与有限实验边界

父定理给出固定有限参数下的局部一致性；本包保存实际四个归一化差区间，不把四点数表当成全序列收敛证明，不以“支持相等”或未经登记的浮点容差通过。可验证的有限声明是：每个闭式、支持、原始概率、D_h、均值展开和导数见证满足对应精确关系。

peer 中两个澄清已落实：有限 bulk 系数 z 与 Euclidean/加权坐标分开；跳跃比较条件独立保留。没有把当前固定 gamma、真实 DS ticks、控制器 Reset 或逐 token 事件称为这里的 h→0 过程。

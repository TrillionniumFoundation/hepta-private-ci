# 固定步长 PhaseNetwork 的离散状态有界充分条件

本说明补上当前 encoder 初值桥接所用 **具体 RK4 步长** 的状态增长界。它不改变原始物理场、离散算法、桥接源或训练目标；也没有通过新增轨迹实验挑选步长。结论是：在下述固定系数和有界 affine drive 下，每个 cell 的实数算术 RK4 子步满足

\[
\|s_{n+1}\|_P\le q\|s_n\|_P+\beta M,
\qquad q<0.995013<1,\quad \beta<0.015944,
\]

因而全时域状态界可使用保守增益 \(3.197113\)。这里的 \(q\) 仅对应拆出的线性阻尼项；它不是完整非线性映射的 Lipschitz 常数，也不是反向梯度的收缩因子。

## 1. 来源、既有结果与新增范围

物理与离散源固定在 commit `17568f4011b1947a3731dbc764689244b6ef0ac5`，逐文件身份见 [SOURCE_MANIFEST.json](SOURCE_MANIFEST.json)。桥接源为 [bridge.py](bridge.py)，SHA256 为 `83af33e9b6bab95ea561d251c76ac47d0a5553f47ee8a477f52550df657c0e60`。

原 [Phase THEORY §1–2](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/17568f4011b1947a3731dbc764689244b6ef0ac5/tools/hcsn/fixed_upper_phase_20261222/THEORY.md) 已给出 Call/Risk 的全局有界常延拓、连续时间能量耗散和有界输入状态界。本说明不把那些结果重新列为新成果。原 [PhaseNetwork README](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/17568f4011b1947a3731dbc764689244b6ef0ac5/tools/hcsn/fixed_upper_phase_network_20261222/README.md) 已说明当前下层端点通信、sample-and-hold RK4 和对应离散 VJP，并明确连续耗散不能直接保证任意步长 RK4 稳定。

此处新增的是对桥接实际 `DT=0.1, SUBSTEPS=2` 的代数充分条件及标准库有理数核验。这里的 phase cell 是固定 H、双状态、连续演化模型；常延拓不是 reset、反射或状态截断，不含 refractory age 或 renewal law。

## 2. 线性项与有界 forcing

按 [phase.py 的 rhs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/17568f4011b1947a3731dbc764689244b6ef0ac5/tools/hcsn/fixed_upper_phase_20261222/phase.py)，令 \(s=(x,v)^\top\)，可写为

\[
\dot s=A_0s+e_1w(s,u),\quad
A_0=\begin{pmatrix}-d&-1\\\epsilon&-\epsilon\gamma\end{pmatrix},\quad
e_1=(1,0)^\top,
\]

\[
w(s,u)=u-a_c c(x)-B p(x).
\]

当前 \(d=\epsilon=0.1,\gamma=1,a_c=1\)，\(B=6.2594850859985565\)。源中的通道满足 \(0\le c\le1\) 和 \(0<p\le p_{\max}<1\)，其中 \(p_{\max}\) 是该固定场的 `risk_amplitude`。如果 \(|u|\le D\)，则每个 RK4 stage 均有

\[
|w(s,u)|\le M_D:=D+a_c+Bp_{\max}.
\]

这个界不要求 stage 留在 \((b,H)\) 内；通道在区间外已有全局常延拓。当前 \(b=-0.5,H=1.75\)。

取 \(P=\operatorname{diag}(\epsilon,1)\)，记 \(\|s\|_P=\sqrt{\epsilon x^2+v^2}\)。因为当前固定系数恰满足 \(d=\epsilon\gamma\)，

\[
P^{1/2}A_0P^{-1/2}=-dI+\sqrt\epsilon J,
\quad J=\begin{pmatrix}0&-1\\1&0\end{pmatrix},
\quad J^\top=-J,\ J^2=-I.
\]

该变换后的矩阵是正规矩阵，故 \(\|A_0\|_P=\sqrt{d^2+\epsilon}\)。这里的线性旋转频率是 \(\sqrt\epsilon\)，不能替换成完整非线性 Hopf 线性化中的频率。

## 3. 一个 RK4 子步的严格分解

令 \(h=\mathrm{DT}/\mathrm{SUBSTEPS}\)，\(X=hA_0\)，\(R_4(z)=1+z+z^2/2+z^3/6+z^4/24\)。四个 stage 的 forcing 值记为 \(w_1,\dots,w_4\)，它们可任意依赖各自 stage 状态。直接展开经典 RK4 的四级递推，得到恒等式

\[
s^+=R_4(X)s+\frac h6\sum_{j=1}^4 B_j(X)e_1w_j,
\]

其中

\[
\begin{aligned}
B_1(X)&=I+X+\tfrac12X^2+\tfrac14X^3,\\
B_2(X)&=2I+X+\tfrac12X^2,\\
B_3(X)&=2I+X,\\
B_4(X)&=I.
\end{aligned}
\]

由正规矩阵公式，线性部分的诱导范数为

\[
q:=\|R_4(hA_0)\|_P
=\left|R_4\!\left(h(-d+i\sqrt\epsilon)\right)\right|.
\]

再令 \(\alpha=h\sqrt{d^2+\epsilon}\)。由 \(\|e_1\|_P=\sqrt\epsilon\)、三角不等式及 \(|w_j|\le M_D\)，四个 forcing 系数的范数上界相加给出

\[
\beta:=h\sqrt\epsilon\left(1+\frac\alpha2+\frac{\alpha^2}6+\frac{\alpha^3}{24}\right),
\qquad \|s^+\|_P\le q\|s\|_P+\beta M_D.
\]

这是绝对状态的增长不等式。由于 \(w_j\) 随状态改变，它不蕴含两个解之差满足同样的 \(q\) 收缩界。

**命题 1（有界 forcing 的全时域端点界）。** 若 \(q<1\)，且全部子步满足同一 \(|w_j|\le M_D\)，则对于 \(r_n=\|s_n\|_P\)，

\[
r_n\le q^nr_0+\beta M_D\frac{1-q^n}{1-q},\qquad
\sup_{n\ge0}r_n\le\max\left\{r_0,\frac{\beta M_D}{1-q}\right\}.
\]

证明：对上一子步不等式递推，形成有限几何和；右侧第一式是 \(r_0\) 与 \(\beta M_D/(1-q)\) 的凸组合。无需假定 forcing 随时间不变。

## 4. RK4 中间 stage 也有有限界

仅有端点界并不自动覆盖非线性函数实际求值处。逐级展开本算法的 stage 状态，并沿用 \(r=\|s\|_P\)，可得

\[
\begin{aligned}
\|s_2\|_P&\le(1+\alpha/2)r+(h/2)\sqrt\epsilon M_D,\\
\|s_3\|_P&\le(1+\alpha/2+\alpha^2/4)r
+h\sqrt\epsilon(1/2+\alpha/4)M_D,\\
\|s_4\|_P&\le(1+\alpha+\alpha^2/2+\alpha^3/4)r
+h\sqrt\epsilon(1+\alpha/2+\alpha^2/4)M_D.
\end{aligned}
\]

证明同样只用 stage 的线性展开与三角不等式。把命题 1 的端点上界代入，得到全时域各 stage 的统一有限上界。该结果仍然不声称这些界落在通道非恒定的内区。

## 5. 实际 binary64 系数的有理数核验

不能把代码中的 binary64 `0.1` 偷换成精确十进制 \(1/10\)。[check_discrete_state_bound.py](check_discrete_state_bound.py) 先核对三份源文件和桥接 SHA，再用 AST 读取实际默认系数和步长；`Fraction.from_float` 将这些已经冻结的浮点值解释为精确有理数。子步 \(h\) 取 Python 实际计算的 `DT / SUBSTEPS` 后再转为有理数。

为避免平方根近似参与判定，令 \(x=-dh,y^2=\epsilon h^2\)，将 \(R_4(x+iy)=a+i y b\) 展开，其中 \(a,b\) 都是有理数；直接比较 \(q^2=a^2+y^2b^2\)。判定中的全部不等式均为严格有理数比较：

\[
\begin{gathered}
0<q^2<(0.995013)^2<1,\qquad
\alpha^2<(0.016584)^2,\qquad \epsilon<(0.316228)^2,\\
h(0.316228)\left(1+\frac{0.016584}{2}
+\frac{(0.016584)^2}{6}+\frac{(0.016584)^3}{24}\right)<0.015944,\\
\frac{0.015944}{1-0.995013}<3.197113.
\end{gathered}
\]

仅供阅读的十进制显示为 \(q^2\approx0.99004983376991935453\)、\(q\approx0.99501247920310997200\)。判定不依赖这些显示值或数值轨迹。

因此命题 1 可使用更容易审计的保守界

\[
\boxed{\sup_n\|s_n\|_P\le\max\{\|s_0\|_P,\ 3.197113\,M_D\}.}
\]

复核入口仅使用 Python 标准库，不导入神经网络依赖，不读取数据集，不积分轨迹，不更新参数：

```bash
python research/ndu_hcsn_bridge_20261223/check_discrete_state_bound.py \
  --reference-root <包含三份冻结源码的目录> \
  --output <新回执文件.json>
```

实际回执为 [evidence/discrete_state_bound.json](evidence/discrete_state_bound.json)，含源文件、脚本、本文的 SHA，binary64 十六进制值，有理数分子/分母，以及各独立检查的布尔结果。

## 6. 两层桥接的参数约束如何提供 drive 上界

[bridge.py](bridge.py) 固定两层宽度 \((4,4)\)，外部输入恒为零且 \(U_0=0\)。可训练的 24 个 body 参数是 `bias_0`、`U_1`、`bias_1`，目前约束 \(|\mathrm{bias}_{\ell,i}|\le4\)、\(|(U_1)_{ij}|\le1\)。第一层因而有 \(D_0\le4\)。设第一层各 cell 的初值范数上界为 \(r_{0,\mathrm{init}}\)，则可取

\[
R_0=\max\{r_{0,\mathrm{init}},\ 3.197113(4+a_c+Bp_{\max})\}.
\]

源代码的上层 held drive 使用刚刚求出的下层端点 margin \(x-b\)，而不是未更新的旧下层状态。由于 \(|x|\le R_0/\sqrt\epsilon\) 且每行 \(U_1\) 的绝对值和至多 4，第二层有

\[
D_1\le4+4(R_0/\sqrt\epsilon+|b|).
\]

把 \(D_1\) 代入命题 1 就得到第二层全时域界。每一宏步的两个子步保持同一 drive；drive 随后改变也不影响统一界。这一递推依赖网络是由下到上的无环级联；若引入跨层反馈环，必须另行证明闭环输入界。

encoder 的 \(\tanh\) 隐状态有界，桥接初值 `CENTER + SCALE * hidden` 因而有有限初值范数。训练 encoder 不会破坏这一结构；参数框也给全部允许 body 参数一个共同的保守 drive 界。与此同时，独立训练 bias/coupling 会移动平衡点；初始化时的中心补偿只在初始化成立。

## 7. 给训练协议的用途与限制

本结果可以作为当前固定步长、固定物理系数和 body 参数框下的 **实数算术离散状态有界充分条件**。原训练协议对有限值、参数框、阶段范围的实际诊断仍应保留。

它没有证明 IEEE 浮点逐次舍入误差界，也没有证明任意步长稳定、全部状态留在 \((b,H)\)、原中心平衡不变、Hopf 条件或极限环保持、完整非线性增量收缩、梯度收缩、梯度不消失/不爆炸、优化收敛或任务质量提升。尤其状态有界不能替代 VJP 资格检查；既有坐标和真实目标的方向导数核验处理的是另一个问题。

本说明不增设轨迹 toy，不改变已经封存的 continuation、确认实验或性能实验结论，也不把这一双状态 fixed-H 桥接称作 reset-HCSN 或全模态训练完成。

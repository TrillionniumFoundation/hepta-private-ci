# 固定 A 二原子输出律的全域严格递减与实际端点最优

## 1. 结论与范围

对本包逐字绑定的 A 输入，原精确实数目标只依赖一个 contrast：

\[
J(\beta)=F(\delta),\qquad \delta=\beta_{105}-\beta_{97},\qquad
\beta\in[-1/16,1/16]^{94},\quad I=[-1/8,1/8].
\]

本次独立复核得到全域二阶导数误差界

\[
|F''(\delta)|\le M=
\frac{6339610293533449}{1072941394821120000}
\quad (\delta\in I).
\]

原实际执行、独立保存读回已通过的 `INTERVAL_ADJOINT.json` 给出零点导数上界

\[
F'(0)\le G=
-\frac{5322746587392537646227109095757998393243389172625602545}
 {3138550867693340381917894711603833208051177722232017256448}.
\]

精确有理数检查证明

\[
G+M/8=
-\frac{1537249791290963178089967319901806966496361996348820601660630174953}
 {1605740139818157712160031318575795404234915815557646006510031994880000}<0.
\]

因此 `F` 在整个 `I` 上严格递减。唯一最优 contrast 为 `-1/8`。原实际提案的两个有效词恰为 `beta[105]=-1/16`、`beta[97]=+1/16`，故该已执行提案是本次固定 A 参数盒内的全局最优点之一。未使用的其余 92 个参数形成平坦方向，不能称整个 94 维参数向量唯一。

这是原保存数据上的新数学增量，不是新值函数求值。原 `ROOT_COMPLETE_ADMISSION.json` 的 `whole_parameter_global_optimality=false` 保持原字，记录它产生时的结论。本包没有修改旧源、旧结果或该字段。

“全域”严格限于以上固定输入、固定两原子支持、固定状态/事件/偏好/费用和给定 contrast 域。它不覆盖普通确定性 codec、重选 top-two 支持、原模型权重或 `T.bias`、其他观察样本、一般 C0 系数盒、真实 IEEE/native 递归、外部 owner 采纳或整个训练目标。

## 2. 原始来源与实际前提

本证明绑定以下完整原字，而不是把摘要或报告的成功字段当作数学论据：

| 对象 | 字节 | SHA-256 |
|---|---:|---|
| 原 A `SOURCE_MANIFEST.json` | 8621 | `ec4b07840044aa3c9a02f0e73f6dee4c330956829c79e82778478be41153d119` |
| 原 A 完整 55 成员源 ZIP | 142697 | `4e250a5bee88a9b4d541bb5c1b7b8525fd445f3cac47e375ff8882cb4ea4129d` |
| `BEFORE.json` | 22143 | `2f71388b73f5705b2bd9c851a42c01499158b78288323803bcdb7940290c5ede` |
| 完整 120 成员实际外层 ZIP | 1470873 | `5c3a2a388ce279c7276fc312ce4a9076c494c55944b5dd4e8385ddf430e172fe` |
| 内层 `ARTIFACT_INDEX.json` | 3727 | `088800fa1ea1e0622ae7a9ef18e14f6aab9c1cb0184ff7a2ffa65479faa3c284` |
| 原实际 `INTERVAL_ADJOINT.json` | 29570 | `46b8c62fe8290013debbe226df53fec6a70fb2833416bdbd11220ca1832def84` |
| 原实际 `RESULT.json` | 14479 | `5f59aa078843a7243bb1544a24ebbc4f7030ebc8bc2271890ab8c16c1542db16` |
| 原实际 `PROPOSAL.json` | 74911 | `ba7f6b82daa77d2a5e15a7cee120c103fc1b3e57a5063b7d96c4f30e8f0a9891` |
| 已完成的独立读回 `READ_RESULT.json` | 2127 | `518d764a809ffebc6480d60b71f2059b53d59b21c52d249d69b82d99e679175a` |

原 A 实际 job 为 `1a2c1f68085-49c7-16547`；独立保存读回 job 为 `1a2c1fb8751-49c7-16625`。后者的 11788 项保存关系包括完整 65 节点伴随和 94 参数梯度区间、前后各 299 条核心记录，以及前后原语保存关系。本包另读全 120 成员、逐成员 EOF/CRC 和本地原件相等，并按原 index 核全部 32 个 A 文件；不再次执行该 reader。

来源授权仍由原 root admission 负责。本次校验不重新打开目标、不产生新的硬分数，也不把旧的 target 准入重发为本包自颁许可。

## 3. 目标与费用的逐源对应

| 原文件/函数 | 对本证明有用的真实语义 |
|---|---|
| `source/hq_inputs.py:validate` | 原 `law5`、support size 2、原始 hard Fraction、`exact_one_plus_rho`；固定 pre-target top-two 支持与 94 原 logits 相连；新 head 与原 encoder/T.bias 分离。 |
| `source/hq_oracle.py:evaluate` | 只向每个 terminal 的原 logit 精确实数加同一个 ASCII bias；没有 RN64 后再用新词替代共享实参数。事件、状态、policy/context logs 和费用原字不变。 |
| `strict_n2/evaluate.py:_terminal` | 五个 terminal 列均取 normalized CE，`eta=4`；本证明只用 hard joint 的第 0 列。 |
| `strict_n2/evaluate.py:_row` | Stop 先减固定 stop fee；paid 两个 child 都先减同一个 terminal fee，再 C0；current fee 与 dynamic root fee 在 C0 后，critic fee 在 action raw CE 后。 |
| `strict_n2/math_cells.py:c0` | raw weights 精确归一，`s=x_plus-x_minus`；系数 `a=1+exact(rho_word)`，没有用 RN64 的 a 或 native 返回替代。 |
| `source/hq_factors.py:ce,c0` | terminal logit bar 为 `(prior-posterior)/4`；C0 child bar 与下述隐式微分同式。新 head 至事件、状态、偏好系数和费用的路径为零。 |
| `source/hq_dag.py:topology,reverse` | 18 terminal、8 C0、2 action、1 context 的 scalar J 路径进入完整 65 节点反向；同一 ASCII 参数跨 18 处累加。 |
| `saved/hqr_derivative.py:verify` | 独立从已保存原语重建上述 local factors 与全部伴随，再比对原 94 梯度区间；此代码已在上述 reader job 实际通过。 |

两个 action raw CE 的 log-mass 各自固定但未必相同，不能把它们草率移出 context 或删去。本证明始终保留原 raw 值；固定 logs 对 child 变化的微分公式并不要求 log-mass 等于 1。

## 4. 精确一维降维与 terminal 导数

18 个 terminal 的有序支持全部为 `[105,97]`。对任一 terminal，令原 logit 差为 `t0`，两个原 hard joint payoff 为 `h_i,h_a`，`d=h_i-h_a`，`t=t0+delta`。其 normalized CE 正是

\[
T(\delta)=h_a-\frac14\{\log(1+e^{t-4d})-\log(1+e^t)\}.
\]

向两个 logit 同加常量在 numerator/denominator 中抵消，故只依赖 `delta`。其他 92 个 head 坐标不进入任何冻结支持。外层所有 logs、事件参数与费用固定，于是整个目标也只依赖 `delta`。

记 `sigma(x)=1/(1+exp(-x))`。直接微分得到

\[
T'=\frac{\sigma(t)-\sigma(t-4d)}4,
\qquad T''=\frac{\sigma'(t)-\sigma'(t-4d)}4.
\]

由 `sup |sigma'|=1/4` 和均值定理，`|T'| <= |d|/4`。再令 `v=2 sigma-1`，则 `sigma''=-v(1-v^2)/4`，其全实轴绝对上界为 `1/(6 sqrt(3))`。平方后 `1/108 < 1/100`，无须浮点估计即可得

\[
|T''|\le |d|/(6\sqrt3)<|d|/10.
\]

因此为每个 terminal 使用保守有理界 `L_T=abs(d)/4`、`M_T=abs(d)/10`。

18 个 `d` 是 9 负、9 正。row 0 的九个全部为 `-5/152`；row 1 前七个为 `34942333/732441600`，最后两个为 `31100543/651059200`、`839716289/17578598400`，均为正。不能从各 terminal 的一阶符号直接得出全树单调；本证明使用下述二阶界加一个真实、已验证的基点导数。

## 5. 八个 C0 的共同值域与二阶界

对一个事件，令固定精确概率为 `p0,p1`、固定 span 为 `s>0`，`a=1+rho`，`k=kappa>=0`，`A>=0`。两个 terminal 减去同一固定 fee 后得到 `u0,u1`，而 `y` 满足

\[
a y+k y^3=p_0u_0+p_1u_1-A\psi(z),
\quad z=(u_1-u_0)/s,\quad\psi(z)=\tanh^2z.
\]

本包逐字数据的两 hard payoffs 均在 `[0,1]`，normalized CE 总在两 payoff 之间。每个 terminal fee 在 `[0,1/4]`，所以所有 contrast 下 `u0,u1 in [-1/4,1]`。原字 `a>=1`、`0<=A<=1/4`、`k>=0`，故 RHS 在 `[-1/2,1]`。左侧是严格递增满射；其唯一根也在 `[-1/2,1]`。因此 `|y|<=1` 和 `D=a+3ky^2>=a` 是全域事实，不是只在原零点或实际终点抽样成立。

由 `|psi'|<=4/(3 sqrt(3))<4/5`，记

\[
b_0=p_0+A\psi'(z)/s,\quad b_1=p_1-A\psi'(z)/s.
\]

逐项精确检查八组 `min(p0,p1)-4A/(5s)>0`。其中最小值为

\[
\frac{85844440543184981994269226364007}
 {202839304195668207316063936839680}>0.
\]

于是所有 `delta` 上 `b0,b1>0` 且 `b0+b1=1`，原 C0 child 偏导为 `b0/D,b1/D`。若两 child 的一阶和二阶界分别不超过 `L_c,M_c`，则

\[
D y'=b_0u'_0+b_1u'_1,\qquad |y'|\le L_c/a.
\]

再次微分时要同时包含风险项与隐式分母的变化：

\[
D y''=b_0u''_0+b_1u''_1
-\frac{A\psi''(z)}{s^2}(u'_1-u'_0)^2
-6ky(y')^2.
\]

`psi''=2(1-v^2)(1-3v^2)`、`v=tanh(z)`，所以 `|psi''|<=2`。结合 `|u1'-u0'|<=2 L_c` 和 `|y|<=1` 得到

\[
L_y=L_c/a,
\qquad M_y=\frac{M_c}{a}
 +\frac{8A L_c^2}{a s^2}
 +\frac{6k}{a}\left(\frac{L_c}{a}\right)^2.
\]

共同 terminal fee 的导数是零；C0 后的 current/dynamic fee 以及行末 critic fee 的导数同样为零。这里的零来自已冻结 head 接口，不是用名字推断偏好或现金不变。

## 6. 两层固定 log-law CE 的二阶传播

对任意固定有限 logs，raw CE 为

\[
C(\delta)=-\tfrac14\log\sum_i e^{\ell_i-4u_i(\delta)},
\qquad q_i=\frac{e^{\ell_i-4u_i}}{\sum_j e^{\ell_j-4u_j}}.
\]

精确微分为

\[
C'=\sum_iq_i u'_i,\qquad
C''=\sum_iq_i u''_i-4\operatorname{Var}_q(u'_i).
\]

所有 `q_i` 非负且和为 1，所以可取

\[
L_C=\max_iL_i,\qquad M_C=\max_iM_i+4(\max_iL_i)^2.
\]

方差的负号保留；这里给绝对值界，使用 `Var <= E[(u')^2] <= L_C^2`。normalized CE 只比 raw CE 多一个固定 log-mass 常量，其 child 导数相同。本案 row action 和根 context 使用原 raw CE，全程没有更换目标。

各个有理系数、八个 C0 的三项误差界及 max 选择在 `SAVED_RATIONAL_RESULT.json` 中完整保留。最终简化结果如下：

| 层 | 一阶绝对界 L | 二阶绝对界 M |
|---|---|---|
| row 0 的 action CE | `5/608` | `329/92416` |
| row 1 的 action CE | `34942333/2929766400` | `11458253951584009/2145882789642240000` |
| 根 context CE，即 F | `34942333/2929766400` | `6339610293533449/1072941394821120000` |

所有选择和比较只用 `Fraction`，展示用小数不参与证明。根二阶界约为 `0.0059086268123622766`。

## 7. 实际梯度为何就是 F'(0)

原 `PARAMETERS` 按 ASCII `33..126` 排序；105 的索引是 72，97 的索引是 64。由 `delta=beta105-beta97`，有

\[
\partial_{\beta_{105}}J=F'(\delta),\qquad
\partial_{\beta_{97}}J=-F'(\delta).
\]

因此不需要把实际 `g105` 再乘 2。若沿对称 lift `beta105=delta/2,beta97=-delta/2`，链式导数是 `(g105-g97)/2`，仍为 `F'`。

原 before owner 的全部 94 词均为精确零。独立 reader 已检查原 local factors、65 节点反向与所有梯度区间；本包再次核对原 source/index/result/adjoint 和 owner 字节关系，使用原 `g105` 区间的上端点 `G`。`g105` 区间与 `-g97` 区间相交；其余 92 个保存区间恰为 `[0,0]`。区间端点无需逐字负对称，舍入传播允许其宽度略有不同。

这里引用的是 Q192 实数梯度区间。原另存的 Q32 shadow 只作有限代数检查，本证明没有用它替代真实导数。

## 8. 全域严格递减、实际最优点和收益下界

由上节 `F in C^2` 和 `|F''|<=M`，任意 `delta in I` 满足

\[
F'(\delta)\le F'(0)+M|\delta|\le G+M/8<0.
\]

一个便于人工复核的更松有理链是 `M<591/100000`、`G<-339/200000`，因此 `F'(delta)<-153/160000<0`。原精确上界更紧，约 `-0.0009573465551312987`。

严格递减给出 `max_I F=F(-1/8)`。该 contrast 在原参数盒内强制两个有效坐标分别位于 `-1/16,+1/16`；原实际 proposal 正好如此，且其 after owner 与保存 proposal 全字段相等。其余 92 词为零，是平坦方向中的一个合法选择。

从基点积分还能得到保守收益下界

\[
F(-1/8)-F(0)\ge -G/8-M/128>0,
\]

约为 `0.00016582946636299262`。原两次完整 oracle 的严格保存差区间约为 `0.00021356822877145298`；确切端点与积分下界均在 JSON 验证记录中。最大值本身被原 after 的 Q192 区间包围，无须新增第 3 个 endpoint。

本证明给出函数在闭区间上的数学结论，并不额外声称原 Q192 程序会对区间内每个实数参数编码成功、每次都在运行时限内完成。实际被调用和独立读回的仍只有原 before/after 两点。

## 9. 本轮做了什么、没有做什么

`CHECK_SAVED_CURVATURE.py` 只使用标准库的文件/JSON/ZIP、整数与 `Fraction`；没有导入项目源码，没有 exp/log/tanh/cubic/encoder/native/codec/target 调用，没有新增 oracle 或随机抽样。一次实际本地检查成功，完整工具返回另存 `CHECK_RUN.original.json`。小数只在 `DISPLAY.json` 中显示。

本包完整保留原 A 源 ZIP、已读的原函数、原 120 成员执行档、内层 32 个 A 文件、root admission、原独立 reader 结果、实际输入和准确 readset。元数据封包会核所有包成员 SHA/CRC/EOF，并只做 AST 解析。

17 点网格方案保留为此前未执行的方案，不再为本案启动。对于不同 hard payoffs、不同原子支持、不同状态/事件/费用或未获严格负导数余量的输入，该结论不自动复用；应重新核条件，必要时再使用有界网格或区间方法。

普通 codec 的 argmax、四模态新 payload、原 hard J 验收、参数更新的真实训练效益与外部采纳仍是单独问题。此处得到的是本次新 A 二原子 law 目标的精确全局结论。

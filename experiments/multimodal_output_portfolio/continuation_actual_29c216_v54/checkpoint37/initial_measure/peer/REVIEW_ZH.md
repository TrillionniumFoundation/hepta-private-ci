# 初态测度归因界：独立数学与源码同行审阅

## 结论和审阅对象

结论为 **ADMIT_CONDITIONAL_MATHEMATICAL_SOURCE_ONLY**。在本文明确的数学域和源码链中，未发现必须修改的公式、常数、严格号或区间方向。该结论不包含新实际诊断、候选成功、primitive 误差资格、hard codec 导数或总体分布结论。

全文对象为 root_initial_measure_attribution_bounds_v1/THEORY_ZH.md，9,436 字节，SHA256 c4349af4f34c8711935923473d1b73eb19f477cecc0f46d5bc6e9e2b7678dc3d。本次不修改根稿。源码来源固定为 encoder_joint_initial_source_v1/source_package，MF f4cb89f7522f49060332c1ef4b922f842409444d7af86f7917549a2a9476a3ca；不把 fixed-μ 后继或后来选中的 W 默认为本稿来源。

本次独立检查全部十二个展示公式、证明链、producer 与 saved value 的相关接口。READSET 保存准确原字、SHA 和阅读范围；字节读取或 AST 解析不等于其余整个项目的语义审阅。

## 1. 原聚合器、方差和常数

对权重 \(p,1-p\) 和差 \(d=v_0-v_1\)，直接展开：
\[
\mu=pv_0+(1-p)v_1,\qquad \operatorname{Var}_p(v)=p(1-p)d^2.
\]
源 jw_law_risk.point 使用
\(\mu+h\beta(1-\sqrt{1+\operatorname{Var}/h})\)。
jw_contract 的初始常数 \(h=1/2,\beta=1/4\) 给出 \(h\beta=1/8\)、
\(\operatorname{Var}/h=2p(1-p)d^2\)，恰是根稿式 (1)。没有把四原子 flow 的 \(h=1/4,\beta=1/2\) 混入初始层。

数学值与保存区间须分开：sqrt_interval 用整数平方构造包围，interval 向外落到 \(2^{-72}\) 格点，enclosure 以正梯度对逐行区间两端求包围，intersect_box 与独立证明的 K 相交。因此本文界作用于保存区间所包含的真实数学值，不把区间中心当真值。

原行值盒 \(K=[-1/16,1]\)，统一差幅为 \(17/16\)。本稿对初始二原子公式证明更大的有限实数域，没有由此扩大执行准入域、整数长度 cap 或四原子节点域。

## 2. 命题 1：全域正梯度、凹性与现金平移

记 \(t=p(1-p)>0,\sigma=\sqrt{1+2td^2}\)。独立微分：
\[
\partial_d\sigma=\frac{2td}{\sigma},\qquad
q_0=p-\frac{td}{4\sigma},\quad q_1=1-p+\frac{td}{4\sigma}.
\]
故 \(q_0+q_1=1\)。对有限 d，
\[
\frac{t|d|}{4\sigma}\le\frac{\sqrt t}{4\sqrt2}
\le\frac1{8\sqrt2}<\frac18.
\]
配合 \(p,1-p\in[3/8,5/8]\)，两梯度分量严格在 \((1/4,3/4)\)。d=0 时 \(q=(p,1-p)\)，仍严格成立。最终严格号由 \(1/(8\sqrt2)<1/8\) 保证，无需将每个中间式都误写为严格不等式。

现金平移不改变 d，因此 \(U(p,v+c\mathbf1)=U(p,v)+c\)。又
\[
\frac{d^2}{dd^2}\sqrt{1+2td^2}
=\frac{2t}{(1+2td^2)^{3/2}}>0,
\]
所以固定 p 的 U 凹。沿任意两行向量间线段积分：
\[
|U(p,v')-U(p,v)|\le
\int_0^1\sum_iq_i\,\|v'-v\|_\infty\,dt
=\|v'-v\|_\infty.
\]
正梯度、现金平移及无穷范数 1-Lipschitz 均正确，未使用 hard codec 可微性。

## 3. 命题 2：概率导数的符号、常数和凸性

\(\partial_p\sigma=(1-2p)d^2/\sigma\)，故
\[
\partial_pU=d-\frac{(1-2p)d^2}{8\sigma},\qquad
\partial_{pp}U=\frac{d^2}{4\sigma}
+\frac{(1-2p)^2d^4}{8\sigma^3}.
\]
两项系数与正号正确。严格凸性要求 d 非零；d=0 时 U 不随 p 变化。

因 \(|1-2p|\le1/4,\ p(1-p)\ge15/64\)，修正项相对主项满足
\[
\frac{|1-2p||d|}{8\sigma}
\le\frac1{32\sqrt{2p(1-p)}}\le\frac1{4\sqrt{30}}<\frac1{20}.
\]
最后比较等价于 \(400<480\)，无需数值 sqrt。因此 d 非零时导数与 d 同号，并有
\[
|\partial_pU|
\le\left(1+\frac1{4\sqrt{30}}\right)|d|
<\frac{21}{20}|d|.
\]
根稿式 (4) 位于 d 非零语境，并另列 d=0 时导数为零，没有误用 \(0<0\)。

这说明只改初始权重即可向较高行值提高目标，不说明较低行值改善，也不把外生任务频率改称可控生成事件概率。

## 4. 命题 3：坐标门及真实源码桥

\[
s(x)=\frac{x}{1+x^2},\qquad s'(x)=\frac{1-x^2}{(1+x^2)^2}.
\]
\(2|x|\le1+x^2\) 给出 \(|s|\le1/2\)；
\(|1-x^2|\le1+x^2\le(1+x^2)^2\) 给出 \(|s'|\le1\)。
逐坐标均值定理得到
\[
|\Delta p|\le(|\Delta e_0|+|\Delta e_1|)/8.
\]
两坐标各受 \(\tau\) 门时为 \(\tau/4\)，当前为 \(1/4096\)。

已静态核实完整的数值字段对应，而非仅名称对应：

| 原源与函数 | 被核关系 |
|---|---|
| dependencies/W/source/ow_contract.py | UNIT_MAX_COORDINATE_DENOMINATOR_BITS=10 |
| dependencies/W/source/iw_contract.py | 原样导入该阈值 |
| iw_trust.assess | 两行×四模式×768个 unit F32 词；共同分母 \(2^{149}\)，整数门 \(2^{149-10}\) |
| iw_projection.forward | pair 前3072字节是 pooled，后3072字节是 unit；后半段经 unpack F32 / pack F64 精确提升 |
| iw_projection.embeddings | 完整 embedding_f64le_hex 恢复为 (1,4,768)，核 row、packet、W 和 ticket SHA |
| jw_endpoint.run | 同一 embedding 留证并进入联合生成和 endpoint_value |
| jw_value.endpoint_value | 两个 embedding[row][0,0,0] 原词进入 initial_law |
| jw_law_risk.initial_law | from_word 后用 Fraction 计算 s、ν、导数，没有先把 p 再浮点舍入 |
| jw_experiment 的 trial 段 | assess 为真后才生成完整 trial endpoint |
| saved/jwr_value.endpoint | 保存律接回两行 embedding 的首8字节、完整 row value 与 ACK |

所以，来源已准入且通过 drift gate 的完整 trial，所需两坐标确实被覆盖。失败、未执行或未过门的 proposal 不能套此统一界。W 参数差或其它 embedding 量不能替代实际输出词门。

## 5. 式 (7)–(10)：分解和区间

令 \(A=U(p,v),B=U(p,v'),C=U(p',v')\)。则
\(C-A=(B-A)+(C-B)\) 是同一中间量 B 的恒等式，不需要独立性。

若新逐行区间为 \([\ell'_i,u'_i]\)，则
\[
d'\in[\ell'_0-u'_1,u'_0-\ell'_1].
\]
绝对值在此闭区间的最大值正是根稿的
\(D'=\max(|\ell'_0-u'_1|,|u'_0-\ell'_1|)\)。
p 到 p' 的线段仍在合法概率范围，积分得
\[
|C-B|\le E=\frac{21}{20}|p'-p|D'.
\]
若任一乘子为零，E 与重加权项同时为零，因此采用非严格 \(\le E\) 正确。精确保存的真实概率差优于统一漂移帽，不需新 sqrt。

统一常数重新约分为
\[
\frac{21}{20}\frac1{4096}\frac{17}{16}
=\frac{357}{1310720}.
\]
若 \(A\in[L,U],C\in[L',U']\)，由 \(B-A=C-A-(C-B)\) 得
\[
B-A\in[L'-U-E,U'-L+E].
\]
区间方向正确；左端严格正才证明固定旧测度改善，等于0不构成严格改善，未分离不表示下降。

如果反事实 \(B\in[L_B,U_B]\) 已完成同源准入，直接区间为
\([L_B-U,U_B-L]\)，可与式 (10) 相交；空交集必须 FAIL。
由于共享中间量的相关性，两个独立扩张区间的端点和不能冒称精确分解端点，根稿对此区分正确。

源码 initial_decomposition 保存 old/new ν、完整 old/new rows、old U、fixed-old-ν/new-row U、新 U 与三差区间。jw_value.compare 保留原 trial.lower > current.upper 门，saved comparison 接回相同两端点。因此新诊断不需要改变原候选选择。

## 6. 式 (11)：逐行混合符号下界

固定 p，单调性给
\[
U(p,v')-U(p,v)\ge U(p,\ell')-U(p,u).
\]
设 \(a_i=\ell'_i-u_i\)。沿 \(u+ta\) 积分时 \(q_0\in[1/4,3/4]\)，从而
\[
\min_{q\in[1/4,3/4]}(qa_0+(1-q)a_1)
=\frac{a_0+a_1}{2}-\frac{|a_0-a_1|}{4}.
\]
适用任意符号的 a；两分量严格正时该表达式正，一升一降时须保留完整式的实际符号。闭梯度区间给保守下界，与命题1的严格内点范围不矛盾。

## 7. 固定 μ 及不可删除的其它梯度路径

代入 p=1/2 得 \(\sigma=\sqrt{1+d^2/2}\)，所以
\[
\partial_{v_0}U_\mu=\frac12-\frac{d}{16\sigma}.
\]
式 (12) 的16因子正确，另一个分量为1减它。固定外生测度只消除初始 \(\partial_pU\,dp\)，不能消除每行内生 law 的 dp/dW、input/state forward、reset origin 或 shared W 其它路径。原稿明确保留这些路径，未把 conditional seed 说成硬目标真实导数。

## 8. 适用条件和未闭合范围

没有需要修原稿的数学 blocker。后继使用仍须满足：

1. 概率、区间、逐行值和坐标门来自同一 current/trial、输入、费用、源和 owner；未经准入的摘要不够。
2. 统一漂移界只用于通过6144词门的 candidate，不保证预注册两步长中存在有效或改善者。
3. 保存逐行值是 own-policy 值，离散 policy 可以改变；端点区间关系不因此成为 hard-policy 或 IEEE 程序导数。
4. 固定旧 p 的反事实不等于固定 μ=(1/2,1/2) 的新训练目标，也不等于 ordinary paid-J。
5. 数学全实数正梯度不扩大实际 K、概率支持、rational bit cap 或资源门；达到 cap 仍应 FAIL。
6. 新实际诊断结果为空。本次没有对真实端点运行诊断、求根、梯度或候选，没有预填真实收益归因比例。

根稿已陈述关键分界，可保持当前原字。完整阅读全文数学条件的结论与尚未执行的消费者资格分开。

## 9. 执行事实

仅静态阅读、标准库文件/SHA/ZIP/AST 元数据处理和纸面有理恒等式推导。0 项目函数、0 新科学、0 H/云、0 模型/native、0 refs。没有运行 jw_law_risk 或 allocation 函数。准确读集及局部范围见 READSET；本同行不能代替未来保存消费者的实际执行。

# 固定联合场景上的精确两端点 NDU 搜索

## 1. 来源与新增范围

本文件与 affine_line_search.py 为 SOURCE_ONLY。原依赖完整字节来自
029d6b5b805ef23a9aec36431636bd596f2f7256：
affine_simplex.py 为 7459 字节/ad5726b3de9769fe21e71c088f4816cc47e87ab6706d605f9092db5280e5e57e；
finite_cost_envelope.py 为 11818 字节/c9f3edb940b6136a35278e0c152815491f4a7a1d55bc24b41f85b7517f9db415。
两者原字不改；旧 affine NDU 凹性与切线 gap 继续按原证明归属。
新增内容是主动选择一个实际有理权重，不只检查调用者给定的候选。
未导入/调用候选或新测试，未重放旧菜单，没有模型/训练/HIA/提供方执行。

输入为同一有限联合场景 law，严格正的精确概率和为1。每个场景含共同 offset
与 d 个 return；两个端点 u,z 都是合法 simplex 权重。
对 x∈[0,1]，w(x)=u+x(z-u)，Y(x)=offset+Σ_i w_i(x)R_i=A+xD。
共同随机费用可以作为 offset=-C 存入，不能丢弃它与方向的协方差。
异构输出是否具有同一个可加净终值、共同场景是否真实、费用是否完整支付，均是外部前件。
三个 physical/paid flags 始终为 false。随机只路由一个资产不是本仿射 law。

目标为 J(x)=EY(x)-βδ(√(1+Var(Y(x))/δ)-1)，β≥0、δ>0。
固定 affine law 的凹性不需要 β·support_width≤1。
算法不接受随 x 改变的概率、随机 offset 或有跳变的启用费用；
固定启用模式的仿射费用须已正确编码到 offset/returns。

## 2. 精确矩与退化情形

记 μA=EA、m=ED、q0=Var(A)、v=Var(D)、k=Cov(A,D)。
从实际配对场景求 EA、ED、EA²、ED²、EAD，再去均值。
原始二阶矩的工作位宽门仍可拒绝，不能用最终方差小绕过该门。
Var(A+xD)=q0+2kx+vx²。

β=0 时目标是 μA+mx。v=0 时 D 在该正概率 law 下几乎处处恒定，
所以 k=0，目标也只剩斜率 m 的线性变化。
两者均在 m>0 时选 x=1，在 m≤0 时选 x=0；m=0 平局保起点。

## 3. 严格凹分支与闭式点

β>0、v>0 时，令 x0=-k/v，qmin=q0-k²/v，t=x-x0。
同一真实联合 law 的 Cauchy–Schwarz 给 qmin≥0。于是

Var(A+xD)=qmin+vt²，
J'(x)=m-β√δ·v t/√(δ+qmin+vt²)，
J''(x)=-β√δ·v(δ+qmin)/(δ+qmin+vt²)^(3/2)<0。

对所有实数 x，|J''(x)|≤β√δ·v/√(δ+qmin)≤βv。
全实数曲线只用于代数误差证明，返回权重仍在实际 simplex 线段。

令 B=β²δv-m²。风险导数绝对值严格小于 β√(δv)，因为 δ+qmin>0。
B≤0 时 m 必非零，J' 符号等于 m，故对应端点精确最优。
B=0 仍严格单调，不产生虚假的有限根。

B>0 时 J'=0 要求 t 与 m 同号，平方并保符号得唯一实根
r=x0+sign(m)√(m²(δ+qmin)/(vB))。
m=0 时 r=x0，不调用步长平方根。线段唯一最优点为 clip(r)。
不得省略 sign(m)；反向非dyadic回归区分根区间的端点交换。

## 4. 实际有理选择、单调性与线 gap

原 Arithmetic.root 对 T≥0 给 [l,h]，l²≤T≤h²，h-l≤2^-p，0≤p≤64。
直接复用整数 isqrt 包围，不引入浮点或隐藏迭代。
未裁剪根区间在 m>0 时为 [x0+l,x0+h]，m<0 时为 [x0-h,x0-l]。
实现选 xhat=clip(rlo)，有意不用区间中点。

这保证声明 law 上 J(xhat)≥J(0)：
r≤0 时 xhat=0；r>0 时 0≤xhat≤min(r,1)，J在该段非减。
退化/单调端点分支同样不下降。这不自动包含新物理执行费用。

设 W=rhi-rlo=h-l。若裁剪最优点与选择点未相同，则 |r-xhat|≤W；
由 J'(r)=0 与全域曲率界，
0≤max_[0,1]J-J(xhat)≤J(r)-J(xhat)≤βvW²/2。
两裁剪端点相同时根已确定在同一边界或是精确根，线 gap 置0。
否则保存该有理上界，不把有限精度权重称为精确 argmax。

例：安全 -11/20 与风险 -Bernoulli(1/2)，β=1/2、δ=1/8，r=2/√17。
p=4 得 [7/16,1/2]，选7/16，线 gap≤1/4096。
反向线段给 [1/2,9/16]，选1/2，检查负 m 的有向端点。

## 5. 全 simplex 检查与有限轮消费

实际权重 w_hat=u+xhat(z-u) 逐坐标精确生成后，唯一调用原 bound_affine_simplex，
保原 request、journal、全部操作与返回身份。它给所选 J 区间及整个声明 simplex 的 gap。
line_regret_upper 只覆盖本线段，不能替代 simplex_regret_upper。
新回归令两个端点相同：线 gap=0，而全 simplex gap=1，防止误称全局最优。

后继有限轮选择器可冻结同一 law，每轮以当前权重为起点、任一合法权重为终点。
每个完成轮在该 law 下非下降；全 simplex gap≤ε 可作实质停止条件。
本版本没有循环，不保证固定轮数达到任意 ε，也不保证固定精度下渐近收敛。
跨轮须另计总预算，保最后完整候选，维持 law/费用/目标身份。
内部 Arithmetic 重建不能被写成跨轮计算免费。

## 6. 精确工作与位宽

原域 1≤d≤16、1≤n≤256；接受 Fraction 的分子/分母位长≤256。
原 add/sub 原始结果最多513位，mul/div最多512位；
拒绝结果已进入操作 journal，失败 serializer 不再施加256位输入门。
root缩放整数最多384位。checked-call 不是全部CPU指令或 gcd/isqrt 迭代数。

设 L0=5d+n(4d+11)+7，为线性分支含最终上界相加的 checked-call。
严格凹分支系数额外9次；非零m根分支再额外12次。
旧 checker 精确公式：
β=0：n(6d+5)+5d+4；
β>0：n(6d+5)+10d+14。

故一次成功搜索合计：
β=0：10d+n(10d+16)+11≤45227；
β>0：15d+n(10d+16)+42≤45338。
最多2次 isqrt：步长1、候选风险1；β=0无根。

旧 checker 自建 Arithmetic，未提供注入接口。新层不修改或 monkey-patch：
调用前依据固定源码精确预留 checker 全部工作，再留1次后处理加法，
要求与已用工作之和≤原50000门；返回后核实际计数恰好等于预留。
失败时两个原 journal 的实际计数相加，不隐藏重置。

## 7. 拒绝与前缀

必须给 fresh empty dict。原输入先挂；每行 A/D 累积、五矩、
逐个已返回系数、所选权重前缀、checker入口及其原 journal 都先挂再做下一步。
原 Arithmetic 留 operation/operands/已产生 result；异常留原 type/message。

固定晚拒绝：单场景 p=1、offset=1、returns=(0,2^128)，u=(1,0)、z=(0,1)、β=δ=1。
输入合法，先保 EA=1、ED=2^128、EA²=1；
ED²乘法产生2^256（257位），原门拒绝。
保22个已进入操作、当前行、超限原结果；completed_rows=0，checker未进入。

新回归15搜索：12正常返回、3精确拒绝、12独立中心矩参考，
checked-call总1607，原整数sqrt15次；参考无sqrt/isqrt。
float β和bool precision拒绝是新入口边界，不运行旧测试菜单。
SOURCE_ONLY阶段仅允许完整字节/AST校验；实际资源和唯一请求独立冻结。

## 8. 范围与非结论

本新选择器不采样、不生成output、不训练、不改任何旧模型或旧菜单；
不认证真实联合law、成本结算、encoder充分性、留出成绩或物理仿射执行。
随机共同cost的回归只是声明law的算术反例。
无理根的有理选择允许精度不足而留非零gap，位宽拒绝允许保守失败。
general physical flags保持false，不能由测试PASS升级。

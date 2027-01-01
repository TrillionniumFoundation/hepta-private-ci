# Joint76：舍入深度预算与预先固定的 h=8 条件界

V1；source-only。原dot-bound及teacher迁移源均不变。本稿不执行F32解码、dot、solver、RNE或模型，不扫描深度，不改变1/5000保护门。

## 1. 深度是每项经过的舍入次数

沿已审FP32合同，n=128，U=2^24，u=1/U，η=2^-126。每个原乘积使用一次、无fanout，求值是全精度nearest的乘积/二叉加和树，允许兼容FMA，至多255个加性误差节点。将每个原乘积到输出路径的最大舍入次数收紧为h，1≤h≤128。则

    γ_h=h/(U−h)，绝对误差放大≤U/(U−h)。

相同D和旧残差不随h改变。设T=2^298，R=|R_units|，S=SP+SC，两套SP/SC是原已算绝对乘积和的整数，η单位为e=2^172。当parent与candidate两个点积各自的舍入路径深度都≤h时，增量误差满足

    B_h=[(U−h)R+hS+510Ue]/[(U−h)T]。

255节点乘以两个点积给510。原输入非零subnormal的DAZ排除、FTZ/gradual/FMA及无额外bias/算术假设与原稿相同。h只限制乘积误差和加性误差在树上放大的深度，不把255改成h。

固定h=8来自128个分别舍入的F32乘积，加七层平衡加和。它是一个明确的理论树形，不是已验证的Torch/GPU实现。即使预算容许h，也仍需证明实际kernel符合该深度/精度/路径合同。h<8的整数预算不自动意味着存在本128独立乘积实现。

## 2. h=128的接线恒等式

U−128=128·131071。原基本界分子为

    N_old=131071R+SP+SC+510·131072·e。

故新的h128分子恰为128N_old，分母恰为128·131071T。源码对全部228项逐项核分子等式，并核共同分母等式；不重新求任何signed dot或RNE。原raw中的not_established与0/192保护充分门保留原值，不能因新h8结果覆盖历史。

## 3. 保护门直接化为一个正分母商

只对保护192项，D=0，三角不等式给R≤S。源码显式核此门；teacher36含非零D，不能套用R≤S的推导，因此不为teacher输出保护深度预算。

保护条件B_h≤1/5000，交叉乘正数U−h、T后等价于

    h C≤A，
    C=5000(S−R)+T>0，
    A=U[T−5000R−2550000e]。

因此在正整数域1..128上：

    若A<0或floor(A/C)<1，h_max=0；
    否则h_max=min(128,floor(A/C))。

0只是“没有可准入的正整数深度”的哨兵，不是h=0得到证明。A<0、A=0、正商不足1和cap128均有明确分支。原门是≤，商的整数相等边界也算通过。

BigInt的/对负数趋零而非floor。源码先取q0=A/C、r0=A%C；当r0<0，改q=q0−1、r=r0+C。随后验证

    A=qC+r，0≤r<C。

每项只做一次直接商/余数，不遍历h。另验证h_max正值可行、域内后继h_max+1不可行；h_max=0时核C>A。固定h8同时核直接B8门、8C≤A及h_max≥8三者一致。192项共同最大准入深度就是它们的min；仍是本误差包围的预算，不是实际native失败/成功的必要判据，也不改变权重。

## 4. 继承防溢出与noDAZ门

单dot在深度h的误差为

    E_h(Ss)=[h Ss+255Ue]/[(U−h)T]。

对0≤h≤128，其关于h的导数正比U(Ss+255e)>0，所以E_h≤E_128。原456个Ss/T+E_128<2^127联合充分门若全成立，则所有较小深度同样无overflow。源码只核继承bool的完整性和一致性，不重新计算或改变该原门。noDAZ原输入门同样继承；数据未变，不新解码F32。

固定h8的192个门全过且上述继承门成立，最多得到相同hidden上head-only的条件性保护充分界。body/hidden一致、outside分数、实际kernel深度、argmax/EOS与native执行均未由本模块证明，输出这些字段恒false。

## 5. 固定工作、位宽和输出

输入仅两个已保存JSON：基本界62901B/SHA0396517802b6366f467c01267745cde6ace7e22a6ad8268b6a3f8011dd9e27ad；原diagnostics51695B/SHAe1acaaf4e9193d930f92e12e420e7fdd3242e1501168e1b609c7f1f3da8b0269。两次SHA逻辑字节114596，随后JSON.parse。只解析SP228、SC228、原signed R228、旧界分子228，共912个BigInt。没有F32/base64解码、旧dot/RNE/solver/model/NPZ。

主要算术基数4980，加2次动作×负remainder调整次数，加1次动作×域内后继检查次数；最多5556，硬cap10000。基数由12个常量、228×10个全项动作、192×14个保护动作组成。每项floor含独立/和%两原语，不把两者冒充一次底层除法。192个Euclidean阶段保留attempted/returned/validated、商和余数；主算术亦分attempted/admitted/returned/validated。比较、解析、hash、JSON、BigInt内部和输出费用不伪称免费。

输入SP/SC cap561bits，R563，旧分子581；新计算结果cap2048bits。两个cap内整数相乘的未检查临时至多4096bits。利用固定公式可得更紧、远小于cap的结果界：S<2^562；N_h<2^588；保护R≤S，|A|<2^600、C<2^576，Euclid验证的qC=A−r仍受这些界控制。受保护的阈值乘法也小于2^601。cap是有界失败门，不宣称任意无界外部整数均可准入。

本次已固定原件的纯文本长度扫描（不作BigInt数值运算）还给出：SP/SC各hex长度76，R绝对hex最长70，旧分子最长77。由此本固定输出更紧：h8分子最多78 hex位，A最多81位，C/remainder最多80位，商最多6位。192个商见证对象和228个h8分子连同固定metadata在131072B输出cap内有余量；源码仍在返回前对完整UTF8序列化作硬门，失败不扩cap不重跑。

这是“本误差充分条件”能容许的最大深度，不是actual native错误的必要门，也不是最优权重、最优代码或性能结论。深度小不等于总工作少；实际kernel与执行成本没有在这里测量。

## 6. 状态、保存及适用范围

输出保留全部228个固定h8分子/共同分母，192个h8保护bool、逐项h_max、A/C/商/余数见证和共同min，以及228个h128分子缩放等式和共同分母缩放核对计数。保护矩阵为每行old32后exposed32；witness的column保留原76列编号。

h8充分门未过或继承门不成立时返回not_established，不断言native失败。字段actual_kernel_depth_verified、native_protection_verified、body/hidden、outside、teacher margin/argmax、EOS/生成全为false。teacher迁移不在本源码调用；新h8分母也不能直接冒充旧teacher冻结器要求的131071·2^298分母。旧teacher代码和旧结果不改。

普通错误保留部分trace后抛出，进程终止/无法写回等不承诺完整回执。纯V8 CPU/RSS为null，Date.now只可作外层观察wall；不声称OS硬限或完整进程成本。64保护点均已曝光，不是新留出或总体保证。

本稿和源在冻结前未编译、未调用，未求任何新h_max或h8数值。一次作者化functions脚本因文本拼接SyntaxError在脚本解析时失败，未产生core调用；源已从原片段正确拼接，未据此增加资格/科学尝试。Root独立审后拥有唯一固定实例调用和分支发布。

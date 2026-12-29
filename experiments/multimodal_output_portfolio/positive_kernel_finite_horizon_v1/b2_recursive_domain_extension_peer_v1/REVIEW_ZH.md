# 新递归共同域与固定费用 checker：独立对抗式静审

## 结论

绑定根新包 `SOURCE_MANIFEST.json` SHA `7239d15d9cd223180f3fd38ff985f2d46850b063e640f3c8191752468ea847b2`，全文读三件源/协议/证明。**在声明的 exact-real、固定归一化有限控制模型条件下，主要不等式、下界递推和宏步收缩成立，未发现需要改动这些数学公式的阻断。** 本次没有调用checker、任何候选函数或数值案例；没有模型/native/目标/H/Git/Rust/CI执行。

源码输出的一项范围标签建议在采用前澄清：`Stop_and_terminal_covered` 实际只由两笔费用≤b得到。它不是完整Stop/terminal值域的独立证明。应明确条件为“未扣费gross∈[0,1]、费用位置与计数已独立准入”，或将字段改成条件性名称并另设full-value-domain-verified=false。此建议不改变费用、公式或计算阈值。

## 1. 原离散law到正核下界

令p=w+/(w-+w+)、q=1-p。由两条平方不等式及x-<0<x+，

\[
d\ge\frac78\left(\sqrt{p/q}+\sqrt{q/p}\right)
=\frac7{8\sqrt{pq}}.
\]

因max(p,q)≤15/16，得到

\[
\min(p,q)d^2\ge\frac{49}{64\max(p,q)}\ge49/60.
\]

这不是covariance=1假设。记score为S=qv-+pv+-A tanh²((v+-v-)/d)。利用全局 |(tanh²)'(z)|≤2|z|，在共同盒[-b,1]上有

\[
d^2\partial_{v_\pm}S\ge49/60-2A(1+b)
\ge49/60-(1+b)/2.
\]

因此b<19/30是严格正性的充分门；b=2/5给7/60。偏导和恰为1。比较同盒中的常量min(v)、max(v)即得score介于孩子最小/最大值之间。证明需要两原子law、系数与整个被比较盒共同固定；仅观测到两个状态满足门不足以推出所有未来状态。

## 2. cubic逆映射与成本不变性

F'(y)=1+rho+3kappa*y²≥21/20，因此逆映射对score的灵敏度≤lambda=20/21。正核score的导数和1给共同sup范数Lipschitz界lambda。

对负端点，F(-b/(1+rho))≤-b，故 F^{-1}(-b)≥-b/(1+rho)≥-lambda*b。这里的负号方向正确；不能反写为≤。扣除同层非负外置成本c≤cmax后，下界是-lambda*b-cmax，因此保留-b所需条件为cmax≤(1-lambda)b=b/21。b=2/5给2/105。正端点由score≤1、逆映射向零收缩与非负成本保持≤1。

该论证还要求Stop/terminal本身已位于共同盒。规范化max、固定策略CE和固定context均是1-Lipschitz且保区间的后续操作；它们不额外制造lambda折扣。若context另扣费用，该费必须在正确层加入。

## 3. 有限时域与固定点

没有更低Stop时 b[n+1]=lambda*b[n]+c；有Stop下界-smax时为max(smax,lambda*b[n]+c)。统一半径max(b0,smax,21c)是合法上包围，条件是所有所用盒仍满足正核门，且末端边界误差单独处理。

宏步收缩需要**定义良好的固定完整状态算子**：可行动作、law/系数、费用和固定策略不随价值迭代变量改变，所有继续路径在连接下一次价值输入前至少含一次上述C0，Stop没有后继。有限/已定义的规范化context组合及max不能把lambda放大。共同盒的有界函数集在sup范数下闭且完备，盒不变性加lambda<1才给Banach固定点与几何值迭代界。

“每条路径至少有C0”不能替代宏步本身定义良好的要求；一个未解析的内部递归/循环不是现成函数。原稿已排除无C0的context循环，本审的收缩接受范围也仅限已定义的模型映射，绝不扩成共享网络训练全局最优或部分可见历史的状态充分性结论。

## 4. 固定费用 checker 的实际覆盖

只读核对其引用的保存B2 RESULT整体SHA与声明一致，并读取fee_policy/两个fee_records元数据。原两行visible_count为16459、16455；每行四个current分数字段原字相同，critic原字段为1/2000。未运行Fraction费用/上界运算，未调用checker。

源码按 exact saved refine/emit/extra 词、名义P=1/2000、setup=1/1024、copy=V/2^24分别处理；没有把F64 price词和名义P偷偷相等。`reference_fees_match_saved`核的是原dynamic_root+critic+current[0]的和，固定这份原件中四个current确实一致。对其他profile或未来不同模态费用，不能据此只取第0项作为全动作cmax。

最大整数V的floor实现对正分母Fraction使用numerator//denominator，包含端点、并以V+1失败核边界，方向正确。如果常量成本已经超cap，合法非负整数集合为空；本固定checker还要求两条实际非负V通过，因而不会据负cap假称实际行通过。但它不是一个通用资源规划器。

checker将lambda、K、A和b当预声明数学条件；不会从保存native词重新核所有law/系数。`strict_score_margin`是这些条件下的统一余量，不是已验证全部未来law。源码保留new_profile_implemented_or_executed=false、future checks required与raw/machine allowance excluded，范围正确。

### 建议的小范围字段澄清

将 `Stop_and_terminal_covered` 解释/另版命名为：

`Stop_terminal_fee_lower_bounds_fit_assuming_gross_in_0_1`

并记录 `Stop_terminal_full_value_domain_verified=false`，除非另有被绑定的gross范围/费用放置证据。原因是单看cost≤b只控制下移幅度；它不检查未扣费Stop/terminal是否非负、是否≤1，也不检查费用已经发生在正确位置。数学正文的独立Stop/terminal前提应与机器字段保持一致。此次不修改根原包。

## 5. 实际接线必须保留的边界

1. **raw及机器误差有两侧方向。** 正raw质量偏移或向下机器误差消耗下界预算；负raw偏移或向上机器误差可能破坏上界。当前稿证明的是规范化模型，checker明确排除这些通道。未来raw实现若只加“向下有效成本”仍不能宣称整个[-b,1]盒闭合；须另验上界及Stop分支余量。
2. **-2/5不是exact binary64边界。** 新profile若用F64字-0.4，其实数解释不恰等于-2/5。应绑定实际边界词并证明外包/相应余量，或将有理域与机器比较转换明确区分。现checker仅算名义exact-real域，不是改一个float常量就完成native准入。
3. **旧profile不追认。** 旧adapter只接受旧盒；本新域需要独立profile身份、所有输入和费用门、Stop/terminal与预算停止策略。原失败、旧[-.35,1]合同及全部价格不变。
4. **保存两行不是未来保证。** V上限与cmax必须在每个未来允许状态/动作的同一合同中执行；未来超限不能静默扣除，选择更宽盒仍须满足max(smax,21cmax)≤b<19/30。

所列边界属于把条件定理接入实现时必须完成的准入，不否定本稿的exact-real充分条件。不存在新数值结果，也没有将静审记作候选运行通过。

# 矩形 TV lower 的单端逆包络与一次叶计算：组件预算推导 V1

状态：SOURCE_ONLY，数学与源码计数研究；没有新求值器实现，没有候选、参考、fixture、测试、AST、模型、provider 或 ref 执行。
现有42件 f745dca35685f1c714326f7792d8c3ab9c40e697、75件 b95d2f81462e8456fc06c06e884959423fac3833、94件 ecbd5b3151a34c374cdd38ce893bcb6fad8e880b 均不改动。
本稿沿用完整选行误差稿 eea441a86f03e2f5c1233da395645000f6849a62 及其独审 f605c9365b83dbbb93cb076142f35419626a37d4，不重建新收敛理论。
## 1. 当前成本与新比较对象

94件在一个相同图和w下调用：名义完整P0 → values-only lower → 完整P*重估；每个非叶通常出现三个inverse预留，每次原口径为200000。
它保留两条完整模型的值/梯度/Gap，并分别选择最小内部误差和最小全域Gap。这是一个有用能力，不能把删掉第一模型称为所有输出逐字等价。
可研究的新入口为：共同全准入和准备 → 每叶一次 → lower选全部行 → 仅完整P*的所有非叶值/梯度 → 一次原Gap22。
所有行集合仍固定且与w无关、整体矩形；同图/同paid face/同点/同报告/同费用。原M9、P256、F64字常数、输入位宽和零质量轴不变。
## 2. 单端逆包络

固定Delta=1，rho=5764607523034235/2^58、lambda=5764607523034235/2^60、beta=3602879701896397/2^55；9beta<1，均为原binary64字的精确有理值。
令S=2^256，原h(u)=(1+rho)u+lambda logcosh u，u∈[-9,0]，C=(1+rho-lambda)^-1<1，g=h^-1。
完整rhs为[a,b]，先要求其原Interval类型、a<=b及b<=0。然后调用原e.inverse(point(a))；原函数仍以h_point(-9S).hi验证a属于可证明的合法像域。
因a<=b<=0，原lo门与这个完整hi门合在一起，仍证明整个[a,b]⊆h([-9,0])。不能只检查a而接受b>0，也不能把非法rhs先裁剪到合法域。
假设原点调用成功返回[l,u]，包含g(a)。对任何t∈[a,b]，
g(a)<=g(t)<=g(a)+C(t-a)<=u+C(b-a)，且g(t)<=0。
因此[l,min(0,u+C(b-a))]是覆盖完整逆像的有效区间；它同时保留了原point(a)区间，不能只输出新拼成的两整数而丢失来源。
由于u>=l、C>=0及b>=a，新的上端不小于l；最小值与0相交不会破坏有序性。
P256实现应先用原向外div求C的区间，再以向外mul/add包住u+C(b-a)，最后只取上端与0的最小值。不得用host float算C或向内四舍五入。
原POINT结果的lo和旧完整e.inverse(rhs)的lower分支来自完全相同的a、常数和子函数，所以在该分支成功时lo逐字相同。这里不假设旧完整调用的upper分支也会成功。
## 3. 完整范围门与整数宽度

原费用≤1/32，原lower的Phi与[-9,0]相交，所以rhs⊆[-9-1/32,0]；一般h像的门仍由原inverse执行，不因这个粗范围而省略。
rho、lambda均为冻结dyadic点。1+rho-lambda>1，原P256的C上端≤1；rhs宽≤10，故C乘宽的直接整数乘积保守≤517bit，远小于原4096bit门。
计算C的原div只涉及S²与正的约257bit分母；rhs端点差与新增Interval构造沿原整数门。没有扩大所有概率/权重的Fraction准入。
若点区间宽为delta_point，C向外误差≤1/S，则新包络宽至多delta_point+C(b-a)+(b-a+1)/S，另与0相交只会缩小宽度。
这个上界不宣称新宽度必优于旧双端区间。旧完整inverse的两端数值位置和舍入可能不同；本稿只保证包含性与相同lower。
## 4. lower与完整P*保持关系

新旧使用同一精确叶值区间、同一费用和固定行。按拓扑归纳：所有子lower相同 → 原TV24稳定排序/CDF选行相同 → rhs完全相同 → 单端lo与旧lower分支相同。
因此在相应调用都成功且输入不变时，整图lower整数L和全部选中prepared_law可逐字保持。共享节点、零边、非等深路径均沿原图，不能按概率零删除历史。
完整P*必须先冻结全部行；之后所有非叶的值与梯度均重新传播，不能用一部分旧P0内部梯度补齐。
叶评分与当前P无关，且同一个w/报告/效用/观测tuple已完全绑定，所以同一次调用保存的原叶值和有号梯度可以重用。跨w、report、epoch或重新加载参数的叶缓存不在此结论内。
原lower有效性不依赖名义P0的内部值，它只用原叶、费用、固定行和各次选行。删掉名义整图backup不能删掉完整结构、所有原law输入、scope或准入检查。
特别地，原输入中每条名义CommonDenominatorLaw仍须完整enclose并通过其TV成员门，之后才进入叶；不能因为最终要选另一条行就忽略一个非法输入。
## 5. 已有D递推仍适用

把每个非叶delta_v改为本次保存的单端扩展区间宽；叶delta保持原叶宽。原误差稿立即给
D_leaf=delta_leaf，D_v=delta_v+C max_child D_child，
0<=J*_v-L_v<=D_v，以及U*_root-L_root<=D_root+width(I*_root)。
必须保留完整rhs、原点inverse区间、新扩展区间和相同prepared_law，使这一关系可核。所有整数宽转成真值仍除S。
这个推论不要求立即新增运行时D求值器；原直接差U*-L已经可供Gap22使用。
## 6. 一个明确的新预留口径

以下计数把冻结elementary.py内每次显式f函数调用、每次直接f.Interval构造各计1；调用内部的integer检查、mul/div的多角点和构造开销归属于该原有界原语。
这与原Arithmetic.call的粗粒度原语口径对应，不是机器指令、CPU时间、内存字节或真实计费。Python循环/类型检查有独立有限上界，不因此称为免费物理工作。
原Arithmetic.call在调用非sqrt函数前执行work.take(name)，sqrt走work.atomic(name,1,...)；TracedArithmetic.call也按一个显式原语走Trace.step或atomic。原inverse则是整函数固定200000预留，内部没有逐原语take。二者不可混称相同的实际by_kind逐项轨迹。
不得只因少算一个端点把原200000改成100000；下面从实际冻结源码的80/128项与128步帽重新给出保守界。

| 源函数 | 显式原语/构造计数上界 | 推导 |
|---|---:|---|
| cosh_point | 248 | point+square输入2，80×3，first-tail2，ratio1，tail2，Interval1 |
| log_cosh_point | 643 | cosh248；4个sqrt；z3；z²1；127×3；first1；tail3；Interval1；scale1 |
| h_point | 648 | logcosh643加其余5个原语 |
| _inverse_point | 83463 | 初始slope与target6；128×(h648+4)；保守加一次返回Interval |
| inverse(point) | 84112 | 左像边界h648+一个83463+最终Interval1 |
| inverse(interval) | 167575 | 左边界648+两个83463+最终Interval1 |
这些是可同时放大的安全上界，未利用“128步后若尚未收敛会拒绝、不会再成功返回”的额外节省。零目标/零midpoint和lo=hi只会更少。
因此一个全新命名的lower_inverse_point_reserved=100000可以覆盖84112；原full inverse_reserved=200000仍覆盖167575。旧200000标签与历史计量保持，不回写为100000。
这是一项可供实现审查的组件收费合同，不表示已有新Work字段/solver已运行或ROOT已接受新费率。
## 7. 与实际原库计数的对应

原e.WORK记录h_evaluations、cosh_series_terms、log_series_terms、inverse_calls、inverse_point_calls、inverse_iterations；原f.WORK只记录integer_square_root_calls。计数发生在原函数写明的位置，失败前已加的计数不回滚。
一次非零点inverse的组件上界为：inverse_calls≤1、inverse_point_calls≤1、inverse_iterations≤128、h_evaluations≤129、cosh_series_terms≤10320、log_series_terms≤16512、integer_square_root_calls≤1032。
一次双端inverse对应上界为1、2、256、257、20560、32896、2056。每个log_cosh调用最多4次sqrt_bounds，每次原函数执行2次isqrt；零分支只会减少。
84112和167575不是这些字段的和。前者是显式有界原语/构造模型的推导数，后者各字段是原库实际执行后观察的不同维度，必须分别报告。
Work.atomic先take预留，再保存库计数起点；finally记录单调差值并检查原绝对deadline。若已有primary，观察/末检查失败只按原合同留secondary，不换掉原异常；否则末检查失败仍是失败。
Trace.atomic在内部函数返回时已保存result和completed，随后外层末检查可能失败；新入口必须保留这份局部完成原件，而不能把它当成公共成功返回。
原ROOT_BITS=160、MAX_ROOT_STEPS=128不变。这个预算既不保证每个合法rhs都收敛，也不保证5秒或其他物理时限内返回；协作检查仍在原atomic前后，未新增每个series项的时钟轮询。
若原完整rhs恰为点，旧e.inverse本来也只求一个端点，因此不能把“新单端调用”叙述成所有输入实际运行时间减半。
## 8. 图级组件预算及尚未实现的薄层

记F为叶数、J为非叶数、N=F+J≤257、E≤512；R≤J为TV行数，E_TV≤E为其边数。完整可达非空有向无环图给F≥1，故J≤256。
原固定P0已证明的组件预算为
B=63720F+201128J+144E+80N+24096+94R+24E_TV≤51707224。
新组织方式使用这个预算覆盖一次完整共同准入、原名义TV行准备、每叶一次和最后P*的一次全部非叶backup；并不先计算名义P0的内部值。
这里按原逐阶段组件付费，不能把只做这些阶段的对象假称成原public evaluate已经完整返回；新公共结果与阶段记录需独立命名。
原lower在此之外的预算，把新namespace单点预留代入后为
B_lower=4096+128N+128E+100064J+94R+24E_TV+Σ_r T(L_r)，
T(L)=4096+256L+32L bit_length(L−1)。
因L≤256，ΣT≤4096R+512E_TV≤1310720，故B_lower≤27065984。该式保留原lower的全部其他计量、稳定CDF调用、精确缩放、所选行第二次enclose及零质量轴。
新完整rhs上端门、point构造、点结果留存、区间宽、C乘宽/上加、零盒交及最终区间构造，设计允许额外≤16J个显式原语/有界步骤；全图一次C准备与来源记录另≤32。
因此已有组件加这项局部设计的上界为
51707224+27065984+16×256+32=78777336。
若未来独立薄层的绑定/阶段计数/完整模型组装/同点Gap128/返回检查还被逐行证明≤4096+64N+32E≤36928，则全入口上界≤78814264<原100000000帽。
最后这个薄层尚无源码，本稿明确把78814264列为条件设计预算，不是已接受程序或已观测费用；实现如超过任何组件，应修正计划，不能凭本稿跳过真实take。
原94保守总预算156118384与可能在100000000中止的事实保留。新程序不通过修改原Work.MAX_UNITS、旧200000标签或静默清零累计账来获得返回。
即使所有预留之和合帽，截止时间、有效输入、闭盒门与区间收敛仍可失败。物理CPU、宿主保留、实际模型费用和校准覆盖均未由本稿测得。
## 9. 输出能力与不能省略的历史

新入口只能返回一个完整P*的值/梯度/Gap，以及同一lower的L；它不再计算本次名义P0的支持平面。其目标合同必须独立于原94的双模型最小Gap结果。
即使新lower和所有选行逐字相同、完整P*继续沿原backup得到相同数值，也只能与94的第二个ModelPoint对应；不能据此声称原inner_selected_index、gap_selected_index或两模型最小值全部相等。
在固定点，两个可行完整模型可以给不同方向的支持平面。按lower选行使内部误差受已有D递推控制，不证明U*小于旧U0，也不证明它最小化U*+S_G-L；原名义P0有可能给更好的全域Gap。
因此历史已保存的较优P0及其完整来源/同点证据不得删除。若调用方已有同目标、同点、同fee/face/uncertainty的旧证据，可保留为另一个完整记录；本稿不授权无绑定地混用旧梯度。
如未来确需重新得到本次名义P0平面，须另付完整非叶计算和Gap费用，并恢复双记录语义；这不是上述单P*预算的一部分。
选择变量始终只是固定图/策略下的w；law集合与费用均独立于w。对控制策略再取max一般不保凹，不得把此Gap升级为全策略、共享神经参数或自然训练的全局证书。
## 10. 最小实现义务与后续验证边界

新独立namespace应复用原准入、完整TV行转换、叶评分、TV24、原完整非叶backup和原Gap22；原42/75/94、原P256与200000接口不改。
旧75的Result要求真实完整名义P0结果，不能用未计算的placeholder填入。新schema应准确记录共同准入、名义行准备、一次叶、lower、完整所选行模型、P*非叶、Gap这七个阶段及各自attempt/return/partial。
完整图、零边、ordered axes、scope、w、epsilon、paid zero、fees和所有原输入先准入；全部所选行固定后才能完整传播P*的值/有号梯度，不允许逐节点重新选行后拼接梯度。
保持同一个caller-owned Work和绝对deadline。Gap仍由外层128预留覆盖、使用原严格GapWork并取外层deadline与局部5秒的较早者；局部返回之后必须过外层末检查。
每个新inverse记录完整rhs、原点结果和向外扩展结果。完整rhs.hi>0应在点调用之前拒绝；原lo像门不绕过；所有失败保留first primary/原traceback和已经完成的计数，不把末检查失败标成成功。
未来小量普通测试可核：新旧lower/选行一致；非法完整rhs上端拒绝；点区间与扩展包含关系；零宽/边界；共享节点与零边；预算中止前缀；局部成功后外层末检查失败。这里没有新增或执行这些测试。
本稿没有新外层优化器、runner、自然数据实验或运行授权，也不声称所有最大合法图会在现有墙钟帽内返回。
## 11. 可核原文与研究状态

基本算术：interval_fixed.py 7d7bf149a0492c24849bdfc3a28a302202d7a437；elementary.py 93b1fec5081d5a3f045ec24a180ab40dde261b9e。
原收费入口：inherited_arithmetic.py 2c01e690377be3a1c3eb104b18a66fda74d09bd1；tracing.py 4048a682a0a12f41f97060f176df7219c484ca34；inherited_work.py 2f6327145a601bc3cdc58f3e7b1fd7d99ebf7830。
原lower.py f98eaeafe7e0cd76c724a4e9989668124a77e9e2 与 extrema_call.py e73b81618d888c057217a069429abdab53bd4a59 的其他收费与行语义不在本稿内改写。
原固定P0 admission.py 03dba70fbad7bfff84ddce4ee96b57e1974c1573 提供B的真实分项；完整数学与依赖均仍由31/42/75/94原包固定。
作者完整阅读上述相关源码与既有方法；本稿是可审的证明/计数建议，等待独立ROOT复核。元数据hash/readback不能代替源码实现、性能测量或科学结果。

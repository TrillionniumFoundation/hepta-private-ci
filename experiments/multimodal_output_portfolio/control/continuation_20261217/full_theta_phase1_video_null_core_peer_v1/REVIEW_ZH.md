# video-null 稀疏方向核心：独立静态审阅

## 结论与范围

对 video_null_basis.py（Git dfc5dcfa91b0d382d5cd0710855177fbc502d1c7，27,658 B）和 METHOD_ZH.md（a8095eb006cc45f5f94cdd992f27d89c9ca8bd69，4,290 B）全文审阅后，在本核心的固定输入前提下未发现阻断性的索引、RREF、范数、矩阵或 signed-κ 符号错误。源码不是完整生产协议：新的父协调器、LP child、实际 INPUT/PROCESS、端点不变性报告及 cold 验收尚未交齐，不能据本意见启动或宣布整链已通过。

本次只有不可变 Git 文本的完整读取、身份核对和纸面推导。没有 import/AST、Torch、RREF/范数/收缩/LP、模型/codec、H、项目测试或 refs 操作。保存结果的身份与字段读取不是重新验证其科学数值。

正文依赖的完整 Git 身份、具体阅读范围列在 READSET.json。未重新全文审阅 anchored_radius 的不被调用旧 basis/norm 实现；只核了本核心实际引用的布局、有理上界接口及原 radius/LP 行映射上下文。

## 1. 三种参数身份确实分开

新核心常量明确：

- proposal/VJP/κ−Q/first views：full93，SHA256 acac681858970a22da8d23e1b706f783a628e9c4dc1eb32f150f41bed1d9dab6；
- 原 H/S filter：quarter，129e5fc1c5f1f4ac826e8fc4c42512902f59814a2d95afcb1d566dbfcb6d2f38；
- 总参数半径中心：677ddee8fdf8751826202bf153a4b5ddf69e395777c13c0f4832d80aef360cb8。

ROOT 已保存的接受回执 5bf03036a6a86e4d75a32eeaecf4202a581f443d 选 quarter，79/96，thetaF=null，且明确允许后继另行声明不同 proposal origin。旧 cold RESULT 40ab626c9cb7bbe5cbf14473794a3277313e74b1 的 full checkpoint 对应上述 acac…，其 norm 为冷验保存的原 θ0 距离；不是 full 被 H/S 接受的证明。

remaining_radius（65–126）要求显式 cold-verified-proposal-origin-norm.v1，proposal_origin_is_retained_reference=false；检查完整两 checkpoint SHA、4 个保护块原字、P=827123、保护词291920、原 exact squared norm 和原 1/8 门。它消费已经接收的有理 norm，不自己重建全参数平方和，报告对此如实标记。新的 receipt adapter 仍须在父链把所有字段逐项绑定真实 cold 原件，不能仅造符合字段的 JSON。

## 2. fresh 首次 video private input 的完整索引链

joint 629c3090 的 FIRST[n]=4+9n；n=6,7 的 mode=n//2=3，故实际首次 video 两 head 为58、67。其 emit 先用 h0，innovation为−1、+1。model 281650ab 的 head 在创新非零时先执行 private=tanh(h+innovation*delta)，再 linear("head3",private)。

joint.LinearCapture 记录的是该 linear 接收到的 lift.primal32(x).clone()，不是 TREE 的 head_argument_state，也不是未经创新变换的 h0，更不是旧 h1。真实键为 ("head:58","head3") 和 ("head:67","head3")；保存名为 quality/context_CC/linear/head_58_head3_input.f32le 等，与本核心175–185完全一致。

FirstViewCapture 要求 context顺序0..7、purpose=quality、vjp_calls=0、seed/full93一致、无额外 reference forward、canonical actor/state reuse标志；每个64B F32输入核记录dtype/shape/bytes/SHA，矩阵由这些实际字节精确提升为 Fraction，再附bias1。因此 X 的16行来自当轮八个已计费质量图。父调用仍须在六次VJP之前调用 capture，并保留整个 fresh native 产生及文件身份链；核心本身没有执行额外 forward。

视频布局 W0=618227、B0=814835、12288行×16权重，与固定 SHAPES 的 head3_w/head3_b 索引相符。validate_layout另外核这两个块；父准入应调用它而不仅调用保护块布局别名。

## 3. exact RREF/null：确定性和有限含义

canonical_null（202–253）从左到右找pivot列，每列取当前剩余行中的首个非零项，交换、除pivot，再消去所有其他行；因此得到精确有理 RREF。bias列全1保证rank≥1，16×17保证至少一free column。选择最小free列令其系数1、其余free为0，pivot变量取−RREF对应系数；逐行 exact dot==0 最后核全16方程。以最大绝对值统一归一，并令首非零为正，确定了唯一的本菜单向量。

F64表示是一个独立步骤。代码对 float(Fraction) 的结果检查上下相邻数距离和tie偶数位；记录非零→零下溢，之后重新用 represented F64 的精确有理值计算 Xz64。此步骤不把 z64 伪称仍在精确零空间。缩放每列后又重新计算全部16个 represented residual，保持同一边界。

证明的对象仅是16个已保存实数线性输入下的 affine nullity。F32参数更新、线性累加、tanh与codec舍入会改变机器结果；其误差不能由 rank≤16 消除。后继private view落在rowspace(X)时，任何此null方向对其理想线性输出也无作用；不落在rowspace只表示某方向可能有作用，不保证本次唯一规范向量、所选48行或任何原质量门改善。

## 4. row selection、统一缩放与原 box

记录16/17按固定6条/context顺序正是c2/video continuous和legacy_fixed_cell。两条完整 native F64文件均校验6616984B、SHA、shape及有限性。每个输出row的17项斜率按权重0..15再bias、独立乘加构造；以两family绝对值的最大值评分，分数降序、pixel升序排序。筛除的仅是 null64 非零支持上已有 |θfull|=4 的无对称余量row。至少48候选是显式准入条件，少于则有限失败，不能推原问题不可行。

每列使用同一null64的统一2^−shift缩放，保持17维方向的同一实数射线；不是逐坐标headroom乘法。因为存在subnormal舍入，代码只把实际represented17词的精确norm和residual作为记录，并保留缩放下溢。每个候选都检查 exact sum squares≤ρ² 与逐词abs≤min(1,4−|θfull|)。

还有一个纸面充分性边界：若已有48候选、ρ≥1/1024，则所有非零支持对应的合法F32 θfull严格位于box内部；距±4最近的不同F32值相差2^−22，故正headroom至少2^−22。因|max z64|=1，shift22已同时满足逐词box和norm²≤17·2^−44<2^−20≤ρ²，并保留一个±2^−22非零词。现有0..32菜单足够，无需增大菜单。该结论不证明有48候选，不绕过有限算术/时间门，也不替代实际端点检测。

## 5. 48列、2304个新收缩、一个D

48个不同pixel的支持集合各为16权重+bias，彼此不交，总816词。选行后从全部48个 fresh native 文件重新取得48×17 operands，每个A_ij按17次独立F64乘加；报告保存全部 operands、basis词及2304个结果。没有复用旧A，也没有用只含两条评分g代替48条完整质量g。两条评分读取加48条矩阵读取共50完整文件；compose不再读native文件。

A是保存F64算术形成的连续proposal模型。其有限值及可精确回读，不证明原hard-codec/离散分配导数，也不证明同一算术结果等于无限精度 g·B。完整VJP的真实性仍来自父fresh图/反传链和接收范围；本核心没有独立重做该证明。

compose_direction（418–449）核全部48个represented coefficients有限且精确L1≤1，逐列解码17词，核索引/序号、支持不交，分别F64乘后写入。不存在跨列求和顺序歧义。由三角不等式，理想组合norm≤ρΣ|c|≤ρ，逐坐标同样落在对称headroom内。代码还对实际816个F64乘积精确求平方和，要求norm≤ρ+2^−40。

在标准RNE下，每词乘法误差≤2^−53|B_ij c_j|+2^−1075，故整个组合误差L2≤2^−53ρ+sqrt(816)2^−1075<2^−40。此纸面说明该宽裕误差门的用途；实际代码的精确norm检查和最终完整F32/θ0半径门仍须保留。

**父候选生成的阻断门：从full93原始字节复制，仅更新selected support中的实际非零D词；其余词完整byte-identical。** 只有冻结其余14个整块还不够：head3两个块内未选中的词也应原字copy，尤其−0不能被add-zero改成+0。作者已接受这一要求，但新父源尚待审。若最终父实现不能证明该逐词原字分支，不得以本核心意见放行。

## 6. signed-κ LP接口

make_fresh_lp_input（452–498）逐law、context、modality保留原96位置。q0来自full93实际law，κ来自原floors；text要求q0=κ=1，并用零row。其余row索引6c+2(m−1)+legacy_indicator正确，fine使用continuous proposal但保留自己的实际q0/κ，未冒充fine真导数。

deficit=κ−q0保留负slack，upper_float给最小F64上包围。以m=||A_i||∞，在||c||1≤1,t≥0下有A_i c+t≥−m，所以只有 dbar≤−m 的row可以在数值模型中作冗余零槽。原科学行仍在记录和实际验收；不会把每条已通过质量直接删去。原 reserve/K/affine-cell guard均不复用，新数据schema也不同。

单次child必须用新48列与full93 signed RHS重新编译，核cleanup后exact L1、原单位elastic t及合法weakdual。elastic模型可行、t下降、numeric optimal或null残差小都不等于原96实际质量可行。具体child尚未在本scope内。

## 7. 必须保留的实际不变性与科学接受层

“不变”诊断以full93为基点，不能用quarter；quarter只供H/S接受门。需要比较实际首次video payload/head反馈、全部9 state/policy words、全部非video payload及对应精确质量。freeze policy参数本身不能推出policy输出不变；head→feedback→flow→policy仍可能改变。

即使这些条件成立，literal public alias由原payload字节等共同确定，必须重建完整cohort，不能复用旧partition。精确null、算法诊断、cell/alias状态均不能替代原domain/text/actions/protected/norm/all96κ或原quarter H/S。所有三λ均完整评估，实际通过规则预先固定，所有拟接受点保留独立cold重建。

仍无θF，不启动目标三臂，不把full93的93/96或其提议用途改写成接受。新方向是有限受限族；失败不证明原参数球内无解。

## 8. 成本与接口边界

源码固定评分417792个F64乘项、矩阵39168项、组合816项；48完整F64梯度文件317615232B与八fresh forward29182848B的规模仍须计入父512MiB产物/1GiB内存预算。50次完整native读取为330849200B，不能按仅816支持词宣称整文件读开销消失。

ExactWork中被显式计数的multiply/divide可纸面上界为：

16·15·17消元乘法 +16·17 pivot除法 +17归一化除法
+2·16·17 null残差 +48·33·17 norm项 +48·16·17 列残差
=44897。

这只界定该计数器，不包括Fraction内部GCD/交叉整数乘法、分母归约或其他Python开销。8个fixture另136平方；compose的816个Fraction平方也不经过该计数器，最终WORK须单列。32768bit与200000显式项是失败门，不是执行性能证据。

basis report两组固定hex正文已有626688字符（48×816 doubles）与393216字符（两套12288 slopes），合计1019904；加JSON、48列与精确残差后不能套1MiB文件帽。父完整报告帽需保留足够空间（沿原8MiB报告帽可继续准入，仍需实际输出检查）。所有临时分配、fresh图、唯一LP child和出版都须纳入whole-cgroup预算，不承诺180CPU/240wall一定完成。

gradient_vector使用torch.frombuffer本机F64解释；完整运行合同须继续固定little-endian CPU环境。layout/源闭包/fresh模型和读写callback的完整身份是父责任，不能由本核心单个record的dtype/sha字段替代。

## 9. 后继审阅清单与历史边界

待最终整包重点核：

1. eight quality builds中capture的调用位置和全部48 native记录来自full93；旧forward仅历史资料。
2. proposal/full93、filter/quarter、radius/θ0在所有记录和真实比较中逐项绑定。
3. selected之外包括head3未选词的原字copy；全部827123词实际norm/4保护块。此项为父执行准入的阻断门，必须看见实际实现。
4. 新child schema、矩阵/basis/96 RHS、有限一次LP、原三λ全部实际评估。
5. 不变性报告与科学接受分层；完整public alias/三laws/冷验不被算法bool替代。
6. complete INPUT/PROCESS/work/output caps及whole parent+child成本闭合。

这些是尚未到稿的整链项目，不是当前核心已发现的运行失败。本审阅不修改作者两件，不为其编造执行、额外覆盖或科学成功。

# 研究 typed16 到生产 Q24 Cell：共同 profile、显式 lowering 与可验证误差

状态：纯源码阅读与条件推导；没有修改冻结四臂源，没有运行 AST、模型、算术实验、H 或 Git ref。
本稿给新实施版本的契约，不把候选接口、尚未观察的自然 64 forward 或未训练的头写成生产成功。
固定审计 [A] 的入口范围沿用；本轮另完整重读研究 model 与生产 stem/F32/Cell 四件原文，范围列在末节。

## 1. 结论与应先闭合的路径

**优先路线 A：新训练版本直接使用生产实际的 Q24 投影、missing-mask 和 Cell 状态布局。**
这样先消除表示定义的分歧，再训练适配该输入的实际 policy/value/decoder 头；不继承旧 typed16 的训练结果或最优性声明。
**路线 B：保留旧模型的 tanh、完整权重和历史语义，增加有界 lowering/执行适配。**
这可以研究旧 checkpoint 的数值迁移，但必须证明有效域、激活、离散决策和输出字节的误差，现有 affine stem 本身不够。
两路都缺实际 producer→已准入长期 owner→同输入 value head→NDU→decoder→反馈的完整调用闭环；A 只是先闭合共同输入契约的较短路线。
既有 Cell owner、实际推理端口、数值桥和 signed learner 均真实存在；没有把它们当作不存在或当作本四模态链已接通。
ROOT 正处理自然原件；截至本稿输入，64 次自然 encoder forward 尚未被本任务观察，不能预填兼容率或质量差。

## 2. 原源码的精确差异

| 项目 | 研究冻结源 [R] | 生产冻结源 [S/F/C] |
|---|---|---|
| 塔输入 | 4×768 CPU F32；worker 的固定 bank 要求四个 present | 四个有序原 F32-word slot，可缺失；Raw/Unit 只是声明 |
| 初始投影 | 每模态 768→4 affine 后 tanh，再乘 present-mask，拼 16 | F32→Q24 ties-even；Q24 affine 一次向零除法；16 值后追加 missing4 |
| 范围 | checkpoint 参数有限且绝对值≤4；tanh 前 affine 没有 ±8 门 | 输入、权重、bias 及最终 affine 输出均有 ±8 Q24 门，超出拒绝 |
| policy 输入 | h16 + remaining/2 + (2−remaining)/2 + present4 = 22 | Cell feature 宽度 D≤512，另含真实时间、完整候选 mask、三个有界状态字节字段 |
| 状态更新 | 44→32→16，两层 tanh；只用旧 h、动作、实际 decoded feedback、逻辑预算和 mask | 原 sparse checkpoint/owner 与 inference-control 继续真实消费自己的状态；不是同一个 recurrent module |
| 动作 law | 五个动作，counts≥1、总16；四个 refine＋STOP；至多两次 refine | 固定 ordered candidate ids 与实际 allowed mask；deadline/currentness 另行检查 |
| 输出 | 四个可训练 head→真实 UTF8/PNG/WAV/AVI bytes→decode→feedback | 本层只生成 Cell 输入；不能把其 drive/confidence 当四媒体或 value/uncertainty |
| 身份 | 全 F32 权重＋layout＋static_output_feedback/arm 共同绑定 | projector/profile/generation、原 words、Cell definition、frontier、实际 owner/model tuple 共同绑定 |

原研究共有 827,123 参数：adapter 12,304；flow 1,968；policy 115；四 head 812,736。
adapter shapes 是 (4,4,768)/(4,4)，flow 是 (32,44)/(32) 与 (16,32)/(16)，policy 是 (5,22)/(5)。
四 head 输出维度依次 16,448、3,072、16,000、12,288，每个有16列权重和一列 bias；text 是64×257 logits。
完整 F32 checkpoint 为3,308,492 B；不能只复制12,304个adapter参数并称已导出完整生成模型。
研究 initializer 四臂复制同一模型；static 臂还依赖 layout flag 及 feedback 列置零。新架构须重新冻结共同初值，不借旧初始化身份。
worker 的所有固定 bank mask 都是 [1,1,1,1]；现有自然实验计划不覆盖缺模态分布。

**输出范围反例。** 取一个合法单位 F32 输入，四坐标各为1/2，其余0；对应四个权重各4、bias=4。
研究 preactivation z=12，tanh(z) 合法；同权重投到现生产 stem 会 OutputRangeViolation。参数≤4、输入单位范数都不保证部署可行。
**删除 tanh 反例。** z=1、一个动作相对另一动作的 logit 为 h−7/8：h=z 时为正，h=tanh(z) 时为负。
因为 e<3 给 tanh(1)<4/5<7/8；这是精确偏好翻转，不是一个可忽略的舍入差。
mask 极性可以精确换算 present=1−missing，但该换算不修复激活、时间、菜单、头或 recurrent state 的差异。

## 3. Q24 投影误差：先保证范围，再谈小误差

令 Q=2^24、q=Q^−1。把一个有限 IEEE-F32 word 解释成其**精确二进制有理值** x。
[F] 在 |x|≤8 上实现 nearest-ties-even，不 clamp，故 x̃=q·round_even(Qx) 满足 |x̃−x|≤q/2。
NaN/Inf/越界先拒绝；±0及 subnormal 的数值都映为0，但原 word 仍在私有结果/输入摘要中保留，不能由 Q24 值反推原字。
若同时按此规则导出研究权重 a、bias b，令 ã、b̃ 为 Q24 值，逐元素误差 e_ai、e_b≤q/2；这是一项拟定导出规则，非现代码已导出旧 checkpoint。

旧 [S] 的实际 row 为
\[
 \widehat z=q\,\operatorname{trunc}_0\!\left[
  (\mathsf B Q+\sum_i\mathsf A_i\mathsf X_i)/Q\right],
 \quad \mathsf A=Qã,\;\mathsf X=Qx̃,\;\mathsf B=Qb̃.                 \tag{1}
\]
i128 中完整累加后只除一次；不是逐乘积向零，也不是最终 ties-even。
置 z=a·x+b。在本次计算成功的域内，精确三角不等式给
\[
 |\widehat z-z|
 \le E_z:=q+\tfrac q2\|ã\|_1+\sum_i e_{ai}|x_i|+e_b.             \tag{2}
\]
证明：先比较 z 与 ã·x̃+b̃，按 ã·(x̃−x)+(ã−a)·x+(b̃−b) 分解；最后 trunc 的绝对误差小于 q，用 q 作闭上界。
可用固定输入的逐坐标 |x_i|，或预先证明的全域上界 B_i。仅 Raw/Unit 标签不能提供 B_i 或精确范数界。
若共同训练已经以 ã,b̃ 为真实参数，权重项为零，得到 E_z≤q+(q/2)||ã||₁；这是相对“未量化输入的该共同 affine”，不是相对旧 typed16。
[S] 用 checked 运算；本固定768输入、参数/输入≤8的累加绝对值≤(768·64+8)Q²<2^64，i128 有余量，输出范围门仍独立存在。

要预先保证导出可执行，可逐 row 验证
\[
 M:=|b|+\sum_i|a_i|B_i,\qquad M+E_z\le8.                         \tag{3}
\]
这是充分而非必要条件；更紧的相关输入域/逐输入区间也可用，但必须保存它的覆盖范围。不能让拒绝路径消失在误差平均里。
若只知研究参数≤4、输入≤8，则 M≤24,580，远大于8；(2)很小不能代替(3)。
若范围只对已收 bank 成立，结论只覆盖这些原 words；新输入、缺模态或训练更新须重验。

若后续把 Q24 输出再转 F32，这是**第三处**数值规则：在[-8,8]上正确RN转换误差≤2^−22。
不能把所有27-bit Q24整数默认为F32精确；clock/byte limbs 的整数均<2^24，除Q后则可精确表示为binary32。
F64 能精确表示这里的Q24 row值；TF.linear/tanh/softmax 的实际F32运算误差仍须另界，不能凭 CPU deterministic flag 写成0。

## 4. 路线 B 必须保留激活和每一层

如果新增执行适配计算有界近似 τ(z)≈tanh(z)，且在所用区间上 |τ−tanh|≤ετ，则
\[
 |\widehat h-h|\le E_z+\epsilon_\tau+\epsilon_{\rm read},         \tag{4}
\]
因为 tanh 是1-Lipschitz，present-mask 相同且为0/1。εread含真实转换/算术误差；缺失slot限定有限的规范填充值后归零，生产不加其bias。
(4)是数值界，不是word相等：研究负tanh乘0可产生−0，Q24只有数值0；若要求原public-history字节一致，还须明确signed-zero等逐位语义。
相对实际研究 F32 执行，还要加“研究 affine/tanh 与其精确实数表达”的已证明数值误差 εR；不能把它隐藏成 Torch 版本相同。
当前生产 stem 没有 τ。直接把 z 当 h 的误差另有 sup|z−tanh z|，不随 q→0消失。

若(3)不成立，可考虑明确的新 lowering：逐 row 选 s=2^−k>0，先导出 s·a,s·b，stem 后恢复 ẑrec=2^k ẑs，再执行 τ。
实数恒等式 tanh(2^k(s a·x+s b))=tanh(a·x+b) 保留原非线性；这不是删除 tanh。
范围门改为 sM+Ezs≤8，激活误差界改为 2^k Ezs+ετ+εread+εR；缩放会放大量化损失，不承诺有用精度。
k、逐row范围、恢复算术和激活实现都入新profile；旧profile没有这些字段，不能悄悄改变其含义。

对任一真实 affine 层，可统一用
\[
 e_{\rm out}\le\|\widehat W\|_\infty e_{\rm in}
       +\|\widehat W-W\|_\infty B_{\rm in}
       +\|\widehat b-b\|_\infty+\epsilon_{\rm arithmetic}.        \tag{5}
\]
矩阵∞范数是最大绝对行和；激活tanh再加其实现误差，1-Lipschitz不放大已有误差。
研究 flow 的两层可连续应用(5)；同 action、逻辑remaining、mask 下，44维输入误差由 max(e_h,e_feedback) 控制。
private innovation 的 ±delta 必须用同一实际噪声 law 和坐标配对；tanh(h±delta)仍1-Lipschitz，但不能把该sign直接喂给actor。
static_output_feedback=true 时只有该冻结模型才把feedback置零；完整checkpoint必须绑定flag，不能只核权重字节。
本两步树只需初始h及第一次refine后的h；推广到任意长历史需要真实递推误差累计/稳定性界，不能沿用这个短树上界。

## 5. 小特征误差不自动保留 counts 或媒体字节

实际树 [T] 先将5个F32概率当精确有理数归一化，再分配11个剩余名额、每动作加1，得到分母16的counts。
它含 floor、最大余数排序及最小index并列规则；softmax连续不使这个整数函数连续。
例如完全均匀概率给counts=(4,3,3,3,3)；其连续实数延拓中的任意小相应扰动可给(3,4,3,3,3)，两law的TV已经为1/16。
有限F32词域没有非零扰动趋0的序列；实际F32输入仍须按原words计算counts/margin，不能把连续延拓的任意小扰动写成实际观测。
因此不能以“logit误差很小”直接声称同策略，也不能删除正概率STOP/refine分支使部署看起来一致。

可以给**逐节点可验证的充分门**：对归一化quota 11p_i构造定向区间，证明每个floor固定，并证明分配边界两侧的余数严格分离。
此时原counts完全相同；精确并列须按完整index规则另证明，区间重叠时结论为未知。
同理，text每位置argmax若胜者logit与其他项之差大于两侧误差和，则token/EOS不变；否则极小误差也可改变UTF8有效性或整句评分。
PNG/AVI与PCM须比较真实writer的F64中间区间和ties-even边界；保留原32767、127.5、clamp及字节顺序，不能用理想实数舍入替代实际writer。
所有head生成相同bytes时，decoder和feedback原函数给同结果；只有head数值接近，没有byte或明确评分界时，不能把feedback误差置零。
若只证明有界评分差δR，后续必须传播该差并保留不同bytes；它不等于媒体/自然语义相等。
当前研究surrogate soft_feedback/soft_quality不是实际byte/decode函数的导数；现代码已明确actual_serialized_objective_gradient_claimed=false，迁移不改变这一范围。

在同一有限 action/sign 路径索引上，取有限0≤εt≤1、δR≥0；若能逐匹配历史证明动作law TV≤εt、共同innovation law不变、任一路径的终值评分差≤δR，
则可耦合得路径索引law TV≤εpath:=1−∏t(1−εt)；早STOP用吸收状态补齐，公共可行菜单和费用解释必须相同。
两边生成bytes可以不同，δR须覆盖各自真实bytes的评分/费用；actor只看各自合法观测，匹配索引不向actor泄漏sign。
对固定η>0的root entropic CE，若一侧终值跨度≤W，则
\[
 |CE_{\rm prod}-CE_{\rm ref}|
 \le\delta_R+\frac1\eta\log\!\left(1+\epsilon_{\rm path}
                                  (e^{\eta W}-1)\right).        \tag{6}
\]
证明：先在同一路径law下用CE对终值的1-Lipschitz性，再对正函数e^−ηR用TV和最小值的比值界；对两序交换同样成立。
这要求统一的路径评分/对齐和有限跨度。连续状态的点质量因数值不同可有TV=1，不能把||h−ĥ||直接当εpath。
没有margins时可报告实际counts差或保守TV界；没有有限费用界时(6)不可填一个有限数。
一般g_z并不由终值边际或四模态各自边际决定；(6)限于该entropic law，不能借它撤销共同创新坐标条件。

## 6. 状态布局：能精确保存什么，尚未证明什么

[C] 的真实布局宽度是
\[
 D=20+9+K+\sum_{j=1}^3\left(2+\lceil C_j/3\rceil\right)\le512,
 \quad1\le K\le256,\quad0\le C_j\le1536.                         \tag{7}
\]
顺序固定：stem16；missing4；monotonic/deadline/remaining各3limb；K个allowed位；decoder/context/prefix的presence、length、3-byte limbs。
u64是16/24/24有效位（代码shift48,24,0），limb原整数以Q24坐标存储；byte长度也存原整数，不是“长度×Q”。
presence/mask才是0或Q。三可选字段None、Some(empty)、Some(zero byte)可区分。
固定profile/候选顺序后，这些有限状态字段到其feature子向量是单射：presence/length确定有效原字，big-endian limbs逐段逆出；u64三段唯一。
这只证明**这些字段**的可区分性。F32→Q24和768→4投影仍可能别名；保存原words为事实不意味着policy能从投影恢复它们。
把字节digest当原字或把长度截短会破坏此命题；容量不足必须拒绝/另定有损表示及误差，不能沉默截断。
五动作时 D=40+Σceil(Cj/3)。本writer固定WAV为32,044 B，超过单字段1,536 B；应在真实owner保存原件，输入显式定义的合法决策状态，不能宣称这里容纳全部媒体历史。
若压缩为研究h16作为state，则证明的是该有限actor的状态重现，不是完整历史NDU的充分状态；额外价值信息差另计。

研究remaining∈{0,1,2}是剩余refine次数；生产remaining_micros是deadline−monotonic，不能相互替换或默认除以2。
原10/64、15/64、19/64为声明的有限任务费用，不是生产实际微秒/能耗。需要同时保存逻辑次数、实际期限和真实成本口径。
原counts给所有5动作正概率；真实allowed mask若排除其中一个，旧law不再可行。路线B只能限定全部所需动作合法，或显式承认新策略/菜单误差。
required-completion、停止/强制失败支付、已执行/unknown成本、decoder状态和prefix若影响law或价值，必须由真实owner提供可读状态，不能只绑摘要。
真正缺模态与forward未完成/失败/unknown是不同状态；不得把未收回的结果降格成Missing再令费用为0。

本请求bind证明observed remaining与时间差一致；排队后时间变化不会自动改写已编码feature。
设排队及后续延迟有可信上界Δτ、模型/价值对时间L_t-Lipschitz且仍共同可行，才可另计L_tΔτ；新信息导致菜单跳变时不能用此平滑式。
例如prepared时剩1微秒、动作至少需2微秒；无论Q24数值多精确，都不能使该动作可执行。
真实enter/admission/decide/commit的时钟检查仍须执行；其采样点不保证后续fsync/ACK/effect时刻。过期后应拒绝或作新的已准入查询，不能自动重派原pending。

## 7. 路线 A：共同生产表示的新训练版本

A1. 冻结实际producer原words/预处理/Raw或Unit规范及当前使用来源；新训练读取与部署相同的words，而不是从Q24反造原F32。
A2. 定义共同forward恰为[F]量化+[S]整数投影+[C]有界状态布局；训练评估必须调用同义整数算法，包含所有拒绝/缺失规则。
A3. 为D维输入训练明确的新head/flow；其输入归一化、状态解包、激活、权重格式和运算顺序同部署实现绑定。已有head不能仅改dimension声明。
A4. 若继续用16维生成潜态，应给新D→16模块及真实运行实现，再接四个decoder；它是新架构，不能复用旧policy(5,22)/flow(32,44)而不声明变更。
A5. policy输出、实际scalar value/uncertainty和四decoder各有真实目标/类型。CellDecision drive/confidence不是旧value/uncertainty head，须同feature执行真正的value head再走已有Group converter。
A6. 首个可合入产品增量应包含已准入owner后的真实消费者；原canonical prepare无持久副作用，不能把模型dispatch塞进其超时后仍可能继续的计算。
A7. 接线顺序是实际观察→Cell/value事实→下一决策的NDU及输出→反馈；当前utility→sparse的数值carry不构成同轮回灌，必须显式新增真实决策阶段。

Q24权重/输出量化使实际部署目标通常分段常数或不光滑，普通反传不能被称为其真梯度。
对固定原输入与有限action/sign树，若连续shadow参数在某邻域导出为同一Q24/F32原字，且合法菜单、费用及终结条件不变，则每支forward/counts/bytes相同，实际J在该邻域恒定。
若参数原字未固定，要逐节点用第5节margin证明离散像不变才有同一结论；导出、argmax、counts或byte边界可能跳变。
连续shadow的非零方向不因此成为实际离散目标的非零梯度；固定域连续可微surrogate的近最优方向定理与真实byte接受门应分别绑定。
可用连续shadow模型、STE或其他proposal机制，但必须标为提案；每个候选在**实际共同forward与真实byte评分**上独立验收，所有hold/失败原件保留。
若需一阶变分定理，必须另给可微放松和误差/接受关系；不能把“共享参数”四字当作全参数全局最优。
同一新版本的四臂应从同一共同profile/实际初值开始；冻结旧四臂继续自己的原范围，不能将旧输入/结果静默替换为新版本。
本路线能先消除训练/部署输入定义差，但还要完成producer、长期owner、head执行、decoder和当前权限的实接，才有真实端到端验收。

## 8. 路线 B：旧 checkpoint 的有界 lowering

B1. 固定完整827,123参数、layout/arm/static标志及原model/codec/tree语义；不能只导出adapter。
B2. 每row按(2)–(4)给域/范围/激活界，必要时用显式s=2^−k；全部新增profile/头执行实现与旧checkpoint的关系可追溯。
B3. 44→32→16 flow、private innovation、5-action policy、实际counts和全部输出writer也要实现/界定；现Cell类型不能代替这些计算。
B4. 研究逻辑budget与生产时间同时存在；限定原law所需菜单始终合法，或另给真实STOP/菜单变化误差。不得“为了兼容”删除deadline/mask检查。
B5. 逐节点保存(5)及counts/token/writer margin；有明确不能过门的输入就保留拒绝/不确定，不以平均cosine或平均logit差通过。
B6. 相同原字与完全固定F32运行时可以作为一条执行profile，但仍须证明实际运算/头由该owner执行；同Torch版本不等于跨host全位等价。
B7. 对不能保同bytes的分支，保实际payload、评分差/成本界和合法历史配对，按(6)或下一节组合；不能伪写等价。

路线B保留旧研究函数作为目标，却新增更多数值和执行义务，特别是tanh/完整头/实际字节及clock语义；当前不应作为最短生产闭合路线。
若以后实际checkpoint在小域上有很强margins，它可成为有限输入域迁移方案；先观察再结论，不能预告迁移必成功。

## 9. 接到已审 global 残差界：哪些量能填，哪些仍为 null

用 [G] 的同状态/同创新坐标提升来比较生产与参考；不得直接把一个16维向量和一个D维向量相减当模型误差。
若已证明对固定critic u 及所有相关状态/动作，
|b−b̂|≤εb、||σ−σ̂||F≤εσ、||A−Â||F≤εA、driver同点误差≤εg，
且||Du||≤P1、||D²u||F≤P2，则profile所引起的Hamiltonian差仍按
\[
 e_H\le P1\,\epsilon_b+\tfrac12P2\,\epsilon_A
              +L_zP1\,\epsilon_\sigma+\epsilon_g.               \tag{8}
\]
例如各实际系数头对共同数值状态有已证明常数Kb,Kσ,KA,Kg，可把(2)–(5)的统一E代入这些项；没有这样的头/域/常数就保持未知。
原Q24 limb布局不是平滑物理状态；不能在裸字节或量化阶梯上假装有经典Hessian，再引用连续残差定理。
小checkpoint误差、特征误差或value误差都不自动给Du/D²u；本稿不重做[G]的反例，也不从有限bank补出这些常数。
同一误差若已含在εb等中，不再另加一次“encoder罚项”。真实成本、decoder、STOP边界误差分别进入原β±/κ/reset项。
一般g_z要求σ及driver的创新配对，不只协方差；独立的四模态边际对齐不能给联合递归NDU对齐。

对离散共同任务，可直接给每个真实条件算子与部署算子的统一差κprofile，并代入[G](8)–(9)的2ΣP_kκprofile。
这只对已声明continuation/critic与合法历史成立；finite-tree→continuum仍需原κbridge、边界一致性和策略类差，不因共同profile而归零。
若仅有已收原件上的margins/区间，则只能给这些有限查询的局部事实；原uniform_error_bounds及global conclusion仍为null/false。

**命题：迁移只在同一映射策略类中继承界。**
固定研究类Θ和实际可行的部署映射T:Θ→Πprod，假设有限ε≥0、每个θ同目标有|Jprod(Tθ)−Jref(θ)|≤ε，且同一覆盖事件上同时成立。
若δ≥0且研究θ̂在Θ内满足supθJref(θ)−Jref(θ̂)≤δ，则
\[
 \sup_{\theta\in\Theta}J_{\rm prod}(T\theta)-J_{\rm prod}(T\hat\theta)
 \le\delta+2\epsilon.                                          \tag{9}
\]
证明：对任意θ，先加/减两项研究值，两端各用ε，中间用δ，再取sup；无需最优点存在。
要对所有生产策略比较，还要加Δclass=Vprod−supΘJprod(Tθ)≥0；投影低rank、信息别名、不同head族都可能使它为正。
当前四臂训练只有具体proposal的严格接受，不提供Θ内全局δ。因此实际首先能用的是pairwise门：
\[
 L_{\rm ref,cand}-\epsilon_{\rm cand}
       >U_{\rm ref,base}+\epsilon_{\rm base}.                    \tag{10}
\]
其结论是两个已可行策略之间的改进；不是共享神经参数全局最优。
路线A从新共同forward训练时可省“同一forward内部”的迁移差，但不能省模型误差、未观测成本、状态信息差和策略类差。

## 10. 最小参数／布局／导出契约

下表是新manifest至少应固定的内容；不是让caller填几个hash就取得权限。运行中实际事实仍由原owner验证。
| 组 | 必需内容与拒绝条件 |
|---|---|
| model_scope | route A 或 B、source/checkpoint/layout/arm/static、评价目标/η/费用单位、版本与generation；旧source不覆盖 |
| raw_input | 四modality IDs/顺序、768原words、Raw/Unit规则、真实预处理/model/runtime/执行来源；unknown独立状态 |
| projector | 4×4×768权重与4×4bias的Q24原整数、endianness/摘要、ties-even导出规则、现stem向零规则；无默认权重 |
| range | 输入/参数/每row输出域及范围证明或逐输入门；未证明覆盖不能写all-domain，越界不得clamp |
| activation | A共同head的真实激活规范；B明确tanh实现/区间/每rowpow2恢复及误差；无tanh不得标原模型 |
| features | D公式、clock limb字序/单位、presence/length/bytes容量、missing极性、candidate顺序/allowed、source frontier |
| state_semantics | 逻辑refine次数与真实微秒分开；decoder/context/prefix/required-completion/pending成本解释、合法停止支付 |
| heads | 实际policy/value/uncertainty/四decoder参数shape、格式、运算顺序、校准及对应目标；drive/confidence不替代value/uncertainty |
| action_and_noise | sampler/counts/tie规则、实际允许菜单、innovation law与坐标、公共反馈边界；不暴露私有sign给actor |
| lowering_bounds | 每row/layer算术误差、输出及counts/codec margin、κ/εR/εpath/有效域；缺项null，不能默认0 |
| execution_binding | 实际owner/model/control端口/当前使用授权/原request与readback；manifest只是数据，不新造authority |
| acceptance | local数值/bit一致、可行性、pairwise/global不同结论、未知字段、成本/失败原件与资源计划身份 |

仅adapter的Q24权重/bias以现i64原整数表示为98,432 B；manifest framing另计，整个生成模型还有其余814,819参数及状态。
不能把研究3,308,492 B F32文件直接载入Q24 projector；也不能以98432 B估计完整模型、decoder或owner工作内存。
当前最大512 feature、每字段1536B和候选256上限保持；是否需要更大state/模型是另一个显式版本与资源审查，不在本稿偷偷扩。
对路线B，若使用新tanh adapter，旧F32WordStemProfile仍描述真实affine；新增transform profile必须单独绑定，不能改旧digest含义。
对路线A，训练数据与实际部署都消费相同feature原整数及真实拒绝分支；proposal的连续shadow参数不能代替导出后的实际权重身份。
共用profile不等于共用权限：same-id readback、durable admission、current generation/frontier、cost-unknown及失败禁止自动重派均沿真实owner。

## 11. 必要的下一实验设计：先接数值，再接真实闭环

本节是新版本的待执行设计，不新增请求、不修改即将运行的冻结四臂，也不承诺旧600s/96MiB足够承载新模型。
**E1 数值实现门。** 绑定共同导出实现与独立精确有理参考；核F32半格/负半格/±0/subnormal/NaN/Inf/±8，权重/bias、累加/向零及输出范围。
加入第2节z=12和删除tanh偏好翻转的解析拒绝/不等价例；它们只验实现边界，不算自然任务质量。
核所有15个非空missing组合、all-missing拒绝、unknown不等missing、profile/model/原words更换的拒绝。
时钟含u64跨limb边界、字节None/empty/zero、完整candidate mask；共同forward各字段须与实际Cell消费原值相等。

**E2 原自然bank的配对数值观测。** 必须等待同一真实64forward原words、producer/runtime/输入目标分离原件完整准入。
在固定train/eval参与者隔离下，新A共同模型或B lowering对每个实际节点记录range、逐层区间、counts及所有输出bytes/decoded反馈差。
缺模态扩展只能标为额外构造的消融，不冒称原16自然样本已观测真实missing分布。
保留所有不满足range/margin/UTF8的分支与正概率；不能剔除难例后把“通过子集”当完整law。
数值记录可支持有限bank局部迁移界；自然泛化、uniform状态界、真实critic误差仍另行估计/证明。

**E3 新训练比较。** 明确实际可训练参数与共同forward；若重做四臂，统一新初值、样本、同总预算和外部byte评分，完整保留hold。
proposal梯度来源与真实接受目标分别记录；有门/无门、joint/factorized、反馈/静态的区别不能被新state输入偷偷破坏。
B如只评旧checkpoint，则不称训练；A如采用新heads，则不与旧实验冒称同一个参数类。
报真实pairwise区间或同固定decoder/菜单的有限放松界；不把少量更新的胜者称一般NN全局最优。

**E4 实际owner闭环。** 新产品调用须在真实run/context admission之后，长期Cell owner持有同一feature/profile/head与producer/readback事实。
至少保一次实际producer→Cell→真实value/uncertainty head→NDU数值消费→decoder完整bytes→公共反馈→下一请求。
校验同一原输入/时间/预算在准备、排队、当前admission和最终真实消费中的关系；制造过期/拒绝/unknown时保原错误、已观测工作与成本，禁止补0。
旧canonical的utility→sparse顺序不能冒称同轮反馈；新增决策阶段的费用、currentness和终态必须真实接线。
只有这些原件存在，才可说该版本完成一次端到端执行；资源限额、统计可靠性与全局近优仍各有自己的条件。

建议先做A的共同profile与实际数值消费者小增量，再进入E1/E2；E4必须由真实producer/owner实现和ROOT正常任务共同闭合。
B作为独立兼容研究，先用同一冻结checkpoint检验(2)–(6)的域与margins；失败即如实保留，不修改旧模型来制造通过。

## 12. 固定来源与本轮阅读范围

[A] 生产审计70da67569e17bac9c3069997389063e49533009a，104行全文；计划4373a2d545d9e1c358e224119e70cc64808db2b6，61行全文；其生产固定ref为5fb0eb7c9f749048d5fdaf6ed03cc10f92b88a7d。
[R] 研究model91620b4daa31f7d36a7846b03a01f93424516f66，209行全文；冻结worker f6e0d6c34c785af1c5bcb9ad8aa2d7ff1f9f60cb本轮重读load_bank与初始化/四臂/接受相关段，不冒称全文复读。
[S] codex-rs/hepta-neuron/src/multimodal_stem.rs，624e4fcbd86d3d0b6604015db547d0a416b3afa9，638行全文。
[F] 同目录f32_word_stem.rs，d17d1b8b9fd56cafa92a47bb0c7244530103f4ed，264行全文。
[C] 同目录f32_word_cell.rs，f7ce561a45552df8f075f8ecb0a55ed13b734f96，302行全文；其中旧错误注释不作为后来双错修复的完整现状声明。
[T] tree15d0c6b38aeb922751cbaf5d9e2ab8a167adfa16与codec7f2c83f45169bc53bdc63029402d00bc070f9ceb本轮全文；count/byte/fee与actor信息边界据此。
[G] 已审global残差正文ede6eb63fba6fe03c3bdd53f271d8b64962bb329，209行全文；本稿只补profile→其误差字段的桥，不重证全部Γ/STOP定理。
当前raw来源/类型/权限/调用次序的其余结论按[A]的明确full/partial审计范围引用；没有再称全仓调用图或当前main全面审计。
本稿所有新profile、lowering、实验门均未实现/未执行；没有自然64forward结果、部署兼容率、收益或新的全局最优声明。

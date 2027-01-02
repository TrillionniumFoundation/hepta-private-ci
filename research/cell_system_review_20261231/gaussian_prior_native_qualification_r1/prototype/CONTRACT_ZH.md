# One-edit Gaussian HIA 纯数值迁移原型 R0

## 状态与范围

本交付是新的 source-only 原型。已生成 HIA Core 并做 Python AST、文本再生成、调用/块参数/返回类型的自写静态检查；没有官方 HIA parse/type/effect/loan 验证、编译、VM、native、模型轨迹或 owner 调用。此前完整 prior-frame R0 与 range-control R0 的执行事实及源码保持原样。

原型只计算一个完整数值提案，不持有 journal、writer、pending、时钟权限、选择许可或采用能力。输出具有独立 GPEOUT01 信封；它不是原 GPACKV1 的 Seed/Observe 输出，不能交给旧的 decode_output 冒充原观察回执。未来采用必须有独立版本化 owner 事务。

固定旧数值源：hia/gaussian_pairwise_frame.hepta，Git 4c21386b491a3f01dbed257f515b604cd71a163c，68108 B，SHA256 522c41deeb3846e587ccc004b846cc3a1fcbfd97d794b6d45b45146002c564f4。12 个原函数体逐字复用；不是重新实现 RNE 或 pairwise。

## 一、选择的数值语义

### 1. 固定 rounded-product prior

对静态节点 i=(p_index,h_index)，先计算：

a_i=RN(wp_old[p_index] * wh_old[h_index])
b_i=RN(wp_new[p_index] * wh_new[h_index])
r_i=RN(b_i/a_i)

每一个最终 r_i 的实际 binary64 字必须位于 [1/4,4]。同一 r_i 同时用于该节点的 minus/plus 两个质量，不接受调用者自带 ratio。新旧模型的 p、pneg、h、hn 共1056字节必须逐字相同；固定布局/节点数/64步 horizon 也不变。

a、b 是原 seed 实际采用的 rounded 产品，不是未舍入 wp*wh。所有 prior 字仍在 [2^-20,1]；原产品在 [2^-40,1]，除法正常。旧零支持、零质量、支持扩张到新节点、改变 transition/emission 均被拒绝。本 profile 也不允许把权重改成零。

不另乘共同 S_old/S_new。它在理想归一化下消去；本数值算子的运算顺序则必须固定。全局重缩放超出最终 ratio 范围时可以拒绝，即使它代表同一理想先验。这是明确的窄域。

### 2. 保存字算子

令 mu 为原完整帧的2178个正质量字，以先 minus1089、再 plus1089 的原顺序计算：

tauhat_i=RN(mu_i * r_node(i))
Mhat=original_pairwise(tauhat)
nuhat_i=RN(tauhat_i/Mhat)

先验证原质量范围、原 pairwise 总和1±2^-40；原 frame[144] 必须逐字等于从旧1712B模型重新生成的1089产品原树之和。新 frame[144] 从新模型重新生成，不能复制旧值。

再次验证每个新质量落入原 cursor 的 codec 范围、实际 pairwise 和在1±2^-40内，才允许返回。任意 codec 帧未必具有真实 seed 的可达性；若它归一化后跌出原质量下界，返回拒绝，不放宽 guard。

### 3. 末次 metadata 的三个不同对象

cursor=0 时，128=1、136=1/2。这是 seed 特例；不读取不存在的末次观察。

cursor>0 时，y=(history>>(cursor-1))&1。L1 对 minus 为 pneg、对 plus 为 p；L_y 由实际 y 选择。候选固定计算：

Dhat=pairwise(RN(tauhat_i/L_yi))
Jhat=pairwise(RN(RN(tauhat_i*L1_i)/L_yi))
chat=RN(Mhat/Dhat)
qhat=RN(Jhat/Dhat)

128 是新的末次条件 normalizer，136 是末次观察之前的正观察 forecast；不是累计证据 Z，也不是下一未来 forecast。

独立 exact raw-lift oracle 把输入 mu、实际 r、L1、L_y 视为精确有理数，使用未舍入 tau_i=mu_i*r_i。t=1 时 S_i=1；t>=2 时 S_i=h_i+hn_i（精确保存字之和）：

M=sum(tau)
D_S=sum(tau_i/(L_yi*S_i))
J=sum(tau_i*L1_i/L_yi)
c_raw=M/D_S
q_raw=J/D_S

Dhat 不是精确 D_S。原 RN(h+hn)=1 会抹掉精确和至多2^-54的偏差；候选明确采用 R0 已证明的近似运算，并以 raw-lift 作独立数值验收。其固定输入字局部相对误差界 <2^-48，以原 RNE helpers 正确、正常数范围为前提。root 的唯一有理控制已分别检查 conditional/predictive 上界；本原型不重跑该控制。

该界不包含旧历史累计舍入、ratio 生成对未舍入 wp*wh 的误差、原模型/历史真实性，也不证明 fresh-native 历史逐位重放。rounded-product 基准的全历史 projective 证明是另一个分层结果，不改变本原型 one-edit 范围。

identity prior 也执行固定归一化，可能改变末位；本算子只保证同一输入的确定性，不宣称重复迁移的组合幂等性。所有实际重新计算在未来 owner lineage 中都应计费和计编辑次数。

## 二、完整 HIA ABI

f0(readbuf input, mutbuf output, mutbuf workspace)->u32。
input 恰21072 B，output 恰17648 B，workspace 恰0 B。所有整数/float字为 little-endian u64；无可变长度域。

### 输入

| 偏移 | 长度 | 内容 |
|---|---:|---|
|0|8|GPEDIT01|
|8|8|version=1|
|16|8|原 observation clock 字；仅作为输入数据回显|
|24|8|target generation，必须严格大于原 frame[72]|
|32|8|numeric profile=1|
|40/48/56|各8|必须0|
|64|1712|完整旧 GPMODR00 模型|
|1776|1712|完整新 GPMODR00 模型|
|3488|17584|完整原 GPSTATR0 帧|

模型 tag、p-rule、h-rule 均要求非零；该要求不验证其授权。模型变更不得重用旧 opaque tag。rule claims 可改变，因为 prior 内容可能包含在原 rule digest 内；真实 dynamics 兼容性比较实际128:1184全部字节，不依据 rule tag 猜测。完整 old/new1712B 身份由未来 owner/请求保管另行绑定。

原 frame cursor<=64、history 高位合法、numeric sequence==cursor。这里的 numeric sequence 不是 owner snapshot.revision；Expired/Cancelled 等事件可以增加 owner revision 而不改变 cursor。原 generation 不由时钟、cursor 或 revision 推导。

### 输出

| 偏移 | 长度 | 内容 |
|---|---:|---|
|0|8|GPEOUT01|
|8|8|version=1|
|16|8|逐字回显输入 clock|
|24|8|原 frame generation|
|32|8|target generation|
|40|8|原 cursor|
|48|8|numeric profile=1|
|56|8|publication=1，最后写入|
|64|17584|候选完整 frame|

候选 frame 仅改变 model tag[32:64]、generation[72]、metadata128/136/144、2178质量。cursor、history、numeric sequence、horizon、原 lineage 字[88:120]及其它头字段均保留。原 lineage 字保留的是上次观察链字段，绝不把它改称新迁移 receipt 或本次输入哈希。新的迁移链必须由版本化 owner 提案显式绑定 old complete checkpoint/frame 和本次完整请求/输出。

原17584B frame没有clock字段；本ABI的clock回显只是保管字节，不证明时间真实性、deadline或当前性。cursor64不会因此获得下一次观察槽。

### 返回和拒绝不写

| 返回值 | 含义 |
|---:|---|
|17648|数值成功，完整输出长度|
|0xffffffff|输入/输出/work长度，header、model结构、cursor/history/sequence或seed metadata拒绝|
|0xfffffffd|质量/总和、最终ratio、计算结果或新codec范围拒绝|
|0xfffffffc|旧模型/frame、dynamics、generation、tag复用或prior_sum绑定拒绝|

所有数值运算先写私有 candidate/scratch。f0 内正常拒绝路径不写 caller output；input/work同样不写。分配失败、trap或进程丢失属于未正常返回，不能当作拒绝/退款或允许重试。

既有 BUFFER_PROFILE 原生适配器的64位返回另保留高32位 ABI 状态：extent=1<<32、null=2<<32、address-overflow=3<<32、alias=4<<32；低32位为 f0 返回。未来编译必须使用原有适配器/工具版本，max borrow bytes21073。12个ABI特殊用例验证其真实行为，不能仅凭本HIA源码宣称生成后的指针检查已通过。

## 三、正常数和静态费用

使用原正值证明：真实未迁移t<=64状态每质量>=2^(-52-11t)；一次最终ratio[1/4,4]编辑后>=2^(-57-11t)，高于原codec下界。新总和也落原容差。本原型没有能力认证“未迁移”；来源是未来 owner 的责任，代码始终保留实际post-guard。

即使用原codec允许的最弱t64输入，mu>=2^-960，tau>=2^-962，metadata分子乘法>=2^-973，仍为正常数。真正可达 one-edit 的下界更强。所有和与商的上界远低于binary64溢出。

正常成功路径的顶层原helper调用（不把helper内部子调用重复计入）：

| cursor | add64 | mul64 | gp_div_normal |
|---|---:|---:|---:|
|0|8839|6534|3267|
|1..64|13193|8712|7625|

这包括两个模型的互补验证、两次prior_sum、原/新总和、ratio及质量更新、metadata。它不是VM instruction数、CPU、wall或provider费用。原gp_div_normal每次固定52位长除法；失败路径保留实际尝试成本，不以成功输出数替代。

峰值显式 buffer.new payload=56080B：旧/新模型各1712、原frame17584、header64、私有candidate17584、scratch17424。allocator/运行时栈、ELF映射、Python和内核页缓存另计；workspace=0不代表总内存0。

## 四、未来 owner 提案所需的不变字段

未来适配层至少保管：原 owner/scope、definition/frontier、epoch/revision 的完整 expected snapshot；原 Gaussian Committed receipt 和 current witness；完整旧19512B checkpoint、旧1712B model和17584B frame的身份；原 last-observation clock、cursor/history及实际 edit-count lineage；被授权新模型/selection的完整内容及target generation；本 numeric profile/Core/input/output完整身份。需要prefix时保留其自己的历史身份，不能用当前snapshot替换。

HIA输出只是一条内容提案，不带这些可信能力。现有普通 CellDecisionReceipt lookup、shared genesis >=2、Seed/Observe tag均不因本候选而改变。没有新writer、registry、setter、自动恢复、自动重放或采用API。

## 五、验证边界

VALIDATION_PLAN_R0.json与planned_cases.py固定未来有限用例；当前未运行构造器、Fraction迁移或候选。先准备/冻结完整字节与expected，再独立审查执行封套；未经审核不调用原生。原public model/seed/t1/t64四件逐字读取、SHA及Git blob核对，不重跑旧native轨迹。数值资格仍不会认证历史、选择权或owner采用。

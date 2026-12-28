# MEM–LEARN V1 独立窄审：条件数值与原件生命周期

结论：**GO_STATIC_WITH_LIMITS**。针对15169B规格 `963d5158…`，已完整读原CJ04结果/只读导出、参数reader/head decoder、MEM owner及trace ABI/wire/合同；没有发现必须更换这条单槽direct-write方案的数学或现有API矛盾。新forward、safe trace port、信用伴随owner和head adapter尚未在本审中实现/执行，不能把本结论写成组合资格通过。全部实际读取身份见旁JSON。

本审0模块导入、0 case/Reader/native、0正式数据/E读取；V4正式研究与收集草稿不作任何科学修改。以下是本片实现必须落实的窄合同，不增加新的框架或资格流水线。

## 1. 数值量纲成立，须冻结两次舍入

设整数θ、m、y采用Q=2^24编码。合法θ∈4Z且|θ|≤Q，则新forward得到精确m=θ/4，|m|≤Q/4。以实数参数θ/Q和固定y/Q计算
L=((m−y)/Q)^2，dL/d(m/Q)=2(m−y)/Q，因此Q24编码g=2(m−y)。因为|m−y|≤Q/2，|g|≤Q，恰在旧trace READ输入域中。

零genesis→真实BIRTH(1)→一次ADVANCE(b=Q/4)给E=Q/4，没有本子域的advance舍入误差。固定写时状态以后不再ADVANCE；实际READ输出
C_i=RNE(E*g/Q)=RNE(g/4)。
C_i/Q相对这一固定outcome、固定写入/路由条件下的连续偏导误差≤1/(2Q)。这不是一般整数映射处处导数，也不是policy reward或包含dy/dθ的总导数；y在该条件求导中固定。已有trace合同的5/(2Q)是一般历史界，不必强加到本子域。

RNE须为对称signed nearest-ties-even，而非向零除法或一律远离零。纸面边界：
g=±2→C=0；g=±6→C=±2；g=±10→C=±2；g=±14→C=±4；g=±Q→C=±Q/4。上述只是静态期望，不是新的原生返回记录。

建议把规格的候选公式明确写成：
C=Σ该parent已确认的实际C_i；
d=RNE(η*C/Q)，0≤η≤Q；
z=clip(θ−d,−Q,Q)；
θ′=4*RNE(z/4)。
Q本身可被4整除，因此clip后grid仍在合法域；grid的ties也须nearest-even。不要把两次RNE合并，或每次loss就更新θ而声称等价于对原parent累计一次。

一个合法静态反例：θ=0、η=3Q/4、C=3时，d=RNE(9/4)=2，grid4(−2)=0。若合成−4*RNE(9/16)，会得到−4，改变已声明方法。grid静态ties为−6→−8、−2→0、2→0、6→8。

## 2. 累加上界不是“在途8×8”

每条实际C_i满足|C_i|≤Q/4。对明确的N条已消费loss，|C|≤N*Q/4；与连续条件信用和的误差≤N/(2Q)。但“≤8未释放origin、每origin≤8未结use”只约束同时在途。若已结use释放名额、同parent继续读取，它不限制终生N，不能据此推出永久|C|≤16Q。

现方案使用checked i128可以安全拒绝算术溢出；实现须同时约束保存的已消费loss集合/累计record字节与journal容量，并在消费提交前验证add、η*C、RNE的abs/remainder及θ−d均可表示。i128::MIN的abs也不能unchecked。记录超界或候选无法编码时，要保留已实际产生的credit与pending；不能先把key永久标“已完成”，再发现没有可恢复candidate，也不能丢key后重发READ。

本片可以冻结一个明确的有限loss批上限，或保留checked arithmetic+原字节/record容量而不宣称固定N误差常数。哪一种由实现合同选择；本审没有改名册或替root指定新科学参数。C为sum时对应固定loss和，不可在报告中改称平均梯度。

## 3. 原参数与候选字节的确切边界

S8真实AgentdCellParameterReaderV1持有原parameter/artifact owner、被选receipt、已读三组件和原clock；require_current按固定try_lock顺序，不busy重试。失败会永久invalidated，不reload当前新head。S9 LoadedSequenceHeadV1把同一有界实际bytes验digest后解码；S11原head约束bias为±8Q，所以新direct profile必须另加更窄|θ|≤Q及4格门，不能以旧decoder成功替代。

原代码能提供head_bytes、bundle、scope、definition、compatibility，但没有selected.receipt getter。若新adapter接已经构造好的reader，需要受检查的只读receipt访问；另一条同样窄的方式是在adapter内调用原Reader::load，先保留传入原selected receipt，只有原load验证成功后才把它与reader封装。不能接受另一个未比对的“caller receipt”来补足origin。无需暴露unchecked constructor。

新的composition应绑定完整旧bundle/manifest/compatibility/head字节与新direct profile、bias坐标、MEM scope、三库及量化域；不重解释原Sequence composition。新bias getter保持crate-private。replace-bias要先经原严格decoder接受父文档，再只改bias的语义值，保留cell_id、六编码、modality/attention、shape和其余4*d数值逐项Eq，重新用同decoder解码新bytes。父原bytes始终保留，重序列化后的候选是新artifact，不替换父payload的完整身份。

至少在首次writer准备/绑定时取真实current。建议在OriginReady持久化后、MEM admit前再次require_current；若此时失效，保留已经发生的forward/trace费用，不dispatchMEM。它仍只是时点观测，不宣称跨两owner长期锁或CURRENT在两点之间从未变。迟到credit则使用原parent，不以新CURRENT替代，也不为了“必须current”而把旧信用发给新head。

## 4. 原MEM提交和信用日志不能合并成虚构原子性

实际S3 seal_mem_result要求CJ04当前witness和未完成原pending，并只读产生HPTAMR01；S4 material会复核完整原input、typed table、operation/request以及实际native返回。commit_mem_readback通过同一check_commit，不重建执行token。

S17的exact旧receipt分支确实早于当前snapshot/pending检查，因而在新pending存在时旧duplicate可只读返回旧receipt。新伴随owner必须把它当历史完成，不据此覆盖当前first/latest映射或清除新pending。S5 witnessed_mem_checkpoint反而要求目标无pending且receipt.after恰等当前snapshot，再采独立witness。因此“历史信用恢复”与“当前credited state导出”必须分开：
- 当前READ use只能在实际当前witnessed checkpoint处建立并持久化。
- 后来的W/原生Reset不抹掉既有use；迟到信用消费其原始origin/值，不再次把旧receipt冒称当前。
- owner epoch/frontier reset与原生Reset是不同事件；未被新wrapper记录的owner/别的op推进须fail closed，不能根据两个相等值猜origin。
- 一个origin即使没有未结loss，只要first或latest仍引用它就不能释放。相等数值的不同origin不得互换。

规格的Intent→真实forward/trace完整BEGIN/RETURN→OriginReady fsync→MEM admit→实际MEM→sealed envelope fsync→MEM commit→Bind次序可闭合有材料的恢复。缺少native RETURN或MEM envelope的窗口依旧UNKNOWN，不重发。MEM已提交但Bind未写可用同一原material做exact readback并补Bind，不能声称两个文件一次原子提交。新wrapper应在Bind未闭合时阻止会改变同scope来源映射的新dispatch；旧exact duplicate保持纯读。

初始/冷重开都需实际owner与witness，而不是调用者构造的公开checkpoint字段。原S5对象本身是数据观测，不是持续能力；不得只验它的hash就接受任意caller状态。

## 5. delayed use的时间与幂等

原READ的合法时刻、原deadline/context必须永久记录。后来独立outcome和credit是新结算操作，应有自己的明确预算/clock/deadline，并核原use当时合法；不能把旧READ截止续期，也不能要求历史READ到结算时仍是当前checkpoint。否则“晚到”会被误实现为必须重做原READ或指向新值。

实际trace READ只读冻结576Bstate，b=0、target=1，并完整验state不变/非active槽为0/actualheader绑定。trace版本号1只是该origin内部局部槽；完整parent/WRITE/use身份在宿主绑定，不是通用数值eligibility的替代物。

消费键包含完整scope/use/loss/原parent；exact duplicate须返回原credit/candidate，0新trace调用、0重复累计。同key异y或异outcome来源拒绝。BEGIN持久化至实际RETURN/consume commit之间，冷恢复仅在实际RETURN完整且绑定后作一次结算；不存在RETURN即保留UNKNOWN，不因数学READ“无副作用”而重发并把原执行数清零。

## 6. 必要验收与可声称范围

不在这里添加一层资格或扩大原§8名册。实现现有出口时，下列语义应实际被覆盖：
1. 两个真实合法head bias，经新forward和trace写入，首写first/latest同源、次写first旧源/latest新源；valid zero不可与empty混淆。
2. Hold保值且E冻结；READ选择first或latest后，新的W/原生Reset不改变已存use的原值/parent。
3. 正负g ties、grid ties、上述两次舍入反例、clip边界；全部预期是文字算术直到实际新核执行。
4. 原MEM commit与side Bind间、trace RETURN与consume commit间的冷恢复；有原件0新native，无原件UNKNOWN。旧duplicate/newpending不写当前状态。
5. 同值换origin、同key改y、异parent/核/表/clock、额外未受管writer进展、容量满在dispatch前拒绝；capacity拒绝不能释放尚有slot/use引用的材料。
6. 候选原decoder接受、其它head字段Eq、实际原parent完整bytes保留；不自动publish CURRENT，不借原220+6或MEM旧资格代替这条组合出口。

在这些条件下，最强结论是“原参数→真实持久direct write→确切READ→独立outcome的条件信用→同parent数值候选”具有可核原件和恢复语义。它仍不证明一般recurrent反传、八版本writer、自动参数采用、规则自进化、RSI或净任务收益。旧trace、CJ04、正式HAR/V4均保持原边界。

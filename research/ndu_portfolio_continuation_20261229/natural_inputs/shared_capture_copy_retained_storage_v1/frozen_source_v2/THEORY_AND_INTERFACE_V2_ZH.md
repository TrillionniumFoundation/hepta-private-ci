# Copy15 的 retained 存储闭合：独立新 typed-tree profile V2

状态：SOURCE_ONLY。未执行本候选、Torch、模型、native、资格或 Git。原 Copy15 包和实际结果保持原字节。本稿只解决固定任务中剪枝所需的存储可行性，不是已经部署的 15→5 selector。

## 1. 要证明的对象与旧边界

真实 JointOwner.complete_batch 在同一 SQLite 事务内计
    delta = Σ_member (len(new_snapshot) − len(old_snapshot) + len(new_emission))。
账本是每成员最新 snapshot 加所有未确认 outbox 的实际序列化字节；不是张量 numel、整个 SQLite 文件大小或进程峰值内存。acknowledge 只减少这一账本。restore_portfolio 改全部 epoch，不减少保留字节或恢复费用余额。

已读的旧 encode 调 clone_tree、torch.save(BytesIO)，再检查单 blob≤4 MiB。已安装 Torch2.9.1 的 storage_alignment 是可变配置。旧“单 blob 上限”不能推出四 snapshot 加五 outbox 的总量上界；也不能把发生超限后的失败当作 copy 成功可行。本版本不推断未读取的 C++ writer 实现。

采用一个独立有界格式，明确变更序列化身份，保留原 payload 值、原 owner、原模型数学、8 槽、费用及四轴限额。旧 ZIP 不改名、不重新解释，旧 Binding 不可进入新 bridge。新 profile 必须另经源码和资格审查。

## 2. 适用范围

固定 batch1 图像28×28、视频3×32×32、原 image 两层 width32、原 video 两层64patch×width16；仅原始 CPU F32 模型状态。text/speech、训练图、任意 Tensor 子类、任意形状、int64/uint8 Tensor、隐藏 Python Tensor 属性、非有限状态均不支持。本轮真实 image/video 原生产者均使用这个形状与元数据域。

作用点是实际同一 owner 的第一次付费 plan：setup 已提交，controller+decision 两张零四轴费用票据已 pending；四个 owner 成员中的 image/video 尚未生成，decision 尚未使用；used_operations=3。初始和剩余四轴均为 (2506240,10,476,52288)，最大管理操作32，retained上限4 MiB。这里只证明这一冻结 full-capacity profile。更小 output/storage 预算或中途重新规划明确 unsupported；不能据此删除任意其他预算的 absent。

所有15个原计划的动作顺序和费用由原 all_plans 读取并核源码身份；不重新解释为任意调度最优。新五计划算法、真实 native 工作、完整 setup 净收益仍待实施及实际资格。

## 3. 编码与严格长度界

格式头8字节 HCSCF32 加版本。只支持 None、bool、signed64整数、UTF-8字符串、原 list/tuple、string-key dict，以及上述四种 shape 的普通 F32 Tensor。保留 list/tuple 区别、字典插入顺序、键、形状及每个 F32 原始位。每次 Tensor 出现均独立编码，和旧 clone_tree 每次复制、消除隐藏 backing 的语义一致。

普通节点：None/bool占1字节；整数为tag+8字节；字符串tag+u32长度+原UTF8；容器tag+u16项数。Tensor为tag+rank+4×rank形状字节+u32数据长度+数据，rank≤4，非数据开销≤22字节。没有 pickle、ZIP、压缩、可变 alignment 或外部引用。

令 N 为全部节点出现数（包括 dict key），U 为全部字符串出现的 UTF8字节和，K 为 Tensor 出现数，D 为它们的总 F32 原字节。对树作结构归纳得：
    serialized_length ≤ 8 + 9(N−K) + 22K + U + D
                      ≤ 16 + 16N + 32K + U + D = B。
memoization、storage共享和对象别名均未用于减小界。算法对满足域的树按定长格式构造，因此 B 是成功编码的结构性上界，末尾检查 B 只是自检，绝非用“超限即失败”代替证明。

本版本各状态取 N≤1024；controller/image/video 取 U≤8192；decision 取 U≤98304。原 decision.value_json 仍≤65536，新增独立 storage_proof_json≤16384；其余键、摘要和字段留出超过8192字节，不挤占旧 value 上限。controller 只需保留证明摘要，禁止把一套未计量的完整表放到其他持久位置。

原固定 schema 的结构可直接逐项计数：video 实际8个顶层字段（按至多9字段放宽）、state 的2字段、2层各2个快状态及≤4 history，其节点数最多39；image的9字段、inner至多11字段与两处≤1 history，其节点数最多50。controller使用原固定8个初始字段，最多另4个字段；conditional_members恰3个64字节摘要，总节点≤31。新decision为6个原字段加独立证明字符串；实际7字段，按8字段放宽，节点≤17。它们均小于1024；其余所有键、phase和固定profile字符串及64字节摘要之和逐字段界小于8192。decision额外的65536+16384字符串与这些metadata总计小于98304。

新 bridge 对 controller 的实际固定字段集另行验证；capture_joint 同时读取实际 ImageChoiceAdapter/DeferredVideoAdapter 及其原 delegate、HCSNImage/HCSNPatches/HCSNStem 的 source、类型、两层和projection/head形状、CPU F32/eval参数及完整Binding。这些检查不运行forward。实际有限输入和原冻结模型成功生成合法状态是原模型域前提；本定理证明该状态一定可成功编码，不保证磁盘、硬件或神经求值绝无异常。任意未来schema、可变callback新增字段、模型形状变化或另存proof均属unsupported，不能继承本界。受信冻结模块/参数不被任意篡改的原条件保留；不是恶意Python代码沙箱。

wire解码先检查长度、深度、容器数、固定shape和有限F32位，再构造 Tensor。相同格式重新编码逐字一致。typed_wire.tree_identity 按原 state_codec.tree_digest 的tag/长度/键序/shape元数据和F32字节计算，因此限定域内原状态摘要保持；新的 blob SHA 自然不同。资格包含与未修改原 tree_digest 的实际 bit 回读，但尚未运行。

## 4. 各成员及 emission 上界

|对象|最大Tensor出现数|最大Tensor原字节|严格序列化上界|
|---|---:|---:|---:|
|controller（含摘要）|0|0|24592|
|decision（原value加独立证明）|0|0|114704|
|copy image完成|2|6272|30928|
|learned image初始化|4|512|25232|
|learned image完成|6|6784|31568|
|未初始化/absent image|0|0|24592|
|video初始化|5|28672|53424|
|video readout1，保留pending|7|53248|78064|
|video advance1|6|40960|65744|
|video readout2，保留pending|8|65536|90384|
|video advance2|7|53248|78064|
|video readout3，保留pending|9|77824|102704|
|video advance3|8|65536|90384|
|video readout4|9|77824|102704|
|单个image emission|1|3136|3200|
|单个video emission|1|12288|12352|

copy image 的 inner.history 与 outer.history 不能只数一次；旧 clone_tree 和新格式均保留两次出现。video 的 neural 四Tensor、last、pending、history 全部纳入，不把相同内容当成共享 storage。停止清掉 pending，但保留原 state/history；末次 readout4 没有 pending。新格式不把模型参数、raw四帧、运行时 factory/history 偷放进 payload。

上表非当前实测字节，只是逐字段形式界；真实既存 snapshot 的长度仍从 owner 读取。

## 5. 全部前缀与既存账本

在 actual planning pending 原子读回时，记 s_j 为四个已提交 snapshot 的实际长度，O 为所有现有 outbox 的实际长度和。先核 Σs_j+O=owner.retained_bytes，并核每个 raw blob SHA、原 state_digest、新wire解析和真实 pending 前驱。此冻结起点只有 setup 的空 coordinator emission；读回必须确认其真实行、digest及已确认状态，不能直接假定 O=0 而不读表。

计划提交后的界为 B_controller+B_decision+s_image+s_video+O。之后每一个 WAIT/service 槽、cleanup、close 都列一行：
    R_upper(t) = B_controller + B_decision
                 + current_image_bound(t) + current_video_bound(t)
                 + O + n_image(t)·3200 + n_video(t)·12352。
某成员尚未被更新时用真实 s_j，已经更新则用相应阶段的结构界；即使 cleanup 只是停止未初始化成员，也要把新 TERMINAL snapshot 计入。全部历史 emission 不假设提前 ACK。替换 snapshot 只保留最新一份；这正对应 complete_batch 的原 delta，非把所有快照累加或漏算 outbox。

每计划12行：pending原锚点、计划提交、8槽、cleanup、close。15计划180行。仅copy五条的统一峰值上界依次为198016、263840、288512、313184、325536字节；learned-video4为全15计划最大326176字节。初始4snapshot的统一界188480，小于上述最大。4 MiB−326176=3868128字节余量。这不是4 MiB的物理数据库文件或峰值RAM保证。

## 6. ProofScope 与真实 owner

capture_pending 使用原 JointOwner._connect 的一个 BEGIN 只读事务，调用真实 _pending_batch，然后读取同 run 的 run/成员/操作/整批/snapshot/outbox。它核：

- 原 nominal Owner/Binding/Ticket 类、原 owner源身份和真实文件inode；
- 四个完整 Binding，包含本新 wire/source generation 对原 resource profile 的显式包装；
- 全四个 epoch、revision、state_digest、status，以及两个 pending operation；
- 实际 snapshot前驱 revision/digest、全blob哈希、解码后的原tree摘要；
- 一次 setup+两张pending票据、全部成员初态、当前剩余预算、retained总和；
- 原 catalog 三份源码、15计划动作序列、费用四轴与32操作上限。

ProofScope 内部保存不可变 canonical bytes，record() 每次返回新解析对象，避免前后观察共享可变 list。它不是可用执行票据，所有结果 authority=DENY_ALL。调用方不能通过 proof=true 或预测字节参数获得可行性。prove_for_joint 只接受本新 bridge 的真实 pending对象，核本地adapter/payload与owner前驱；计算后再次读回实际生产者metadata与原子owner快照，任何 epoch变化（即便revision相同）或Binding/batch/outbox改变均拒绝旧 scope。

初始规划后 scope 是历史事实而非未来操作许可。恢复仍必须通过原 restore_portfolio 对全四成员加epoch，且每次动作仍经原整批admission/版本检查。不能重用旧scope绕过恢复或据旧receipt声称新执行。SQLite一致性和controller pending阻止正常API并发开始另一批；不声称防恶意直接SQL写入、任意模块篡改或跨主机共识。

## 7. 证明本身也计入存储

完整 scope 与15个计划最大上界、计划SHA、全表SHA存入独立 storage_proof_json。SOURCE_ONLY_FORMAT_MAJORANT.json 按实际字段枚举长度：所有可变identifier取96安全ASCII，所有hash64ASCII，所有整数甚至以带引号20位字符串作更大的长度替身，得到scope≤11454、完整紧凑证明≤14008字节，严格小于16384。该对象是格式上界构造，不是实际owner记录或新实验。

因此新decision的原65536字节value与完整证明可以同时容纳，不需要借用未计量文件才能恢复。可将完整180行表另作审阅材料，但执行所依赖的证明记录必须在上述owner payload中。controller只存其摘要，已含于24592上界。

## 8. 接线与未完成项

storage_joint_bridge.py 是原12425字节桥的独立副本，改用新encode/decode，限定controller字段，并在register/restore/verify_local中核新BindingScope；原admit→真实执行→complete_batch、失败不退费、close规则不改。不修改旧bridge，不monkeypatch模块，不把旧ZIP当新格式读取。

未来 pruning paid member 还须：在两票实际pending之后调用 prove_for_joint；按独立支配证明决定是否省略10计划；用真实copy5 native输出产生新value，不伪造被省略GroupValue；把storage_proof_json放入新decision schema并完整持久；所有raw、费用、计数仍走原admission。此候选没有实现该selector，也没有新的W或质量结果。

编码、schema检查、source读回、table构造、owner读回和证明生成均有实际host开销；原四轴与native W不等同这些CPU工作。新bridge保留serialization_seconds，codec累计attempt/complete/bytes/host_ns。后续净效用/成本比较必须测量；这里不宣称剪枝或新codec已经更快。

## 9. 固定资格范围

独立入口210条：150个双成员阶段shape往返、3个最大metadata/emission例、3个实际原Owner只读正例、6个Torch F32 bit往返、1个attempt账、3个实际方法来源正例、44个拒绝（16wire、20owner、8个方法来源）。三个owner例分别初始、setup outbox已确认、setup后全四成员真实restore；每例核完整180行和原账不变。拒绝覆盖旧wire/旧Binding、同revision旧epoch、不同owner、部分/调序票据、变费、已失败批次、账本不一致等。

capture_pending/prove_for_owner 只确认实际Owner及新wire；它们不检查原模型实例，结果明确标为owner-and-wire-only。capture_joint/prove_for_joint才额外绑定真实冻结生产者。不能把前者的合成fixture通过报告作为后者或剪枝的通过。

全部modelstate是明确的schema fixture；Torch只做有限buffer/clone/hash，不创建原decoder、不读媒体/权重、不执行forward/backward、native或数值根。资格通过也不能替代真实新codec+pruned selector的后续端到端门。原Copy15 actual通过不能自动变成本候选通过。

## 10. V2 来源与初态修订

V1 原目录及其冻结文件完整保留。V1 producer_guard 对所有方法直接要求 co_filename 为 adapter 文件，会误拒绝原 NeuralAdapter.execute_admitted 和 VideoAdapter.execute_admitted：二者实际声明 @torch.no_grad()，外层函数属于已安装 torch/utils/_contextlib.py。该缺陷由静态源码确认；V1 从未做资格运行，不能把它称为曾经通过。

V2 只允许以上两个确切类/方法的一层装饰器。method_origin 逐字核原 adapter 与 Torch2.9.1+cpu 两个实现文件、Python3.12.3/optimize0；将完整原源编译成 CodeType 用于比较，绝不 exec。核实已加载 wrapper 的代码结构、真实 globals、源路径、恰两个 closure 字段、closure.func 与 __wrapped__ 同一对象、原 no_grad.clone 的 bound instance/type/function，以及内部未包装方法的原 code/globals/source。仅用 __wrapped__、复制 filename、增加第二层装饰器或换 context factory 均不足以通过。其余方法仍拒绝任何包装。类和每实例方法替换门保持。

该检查属于冻结受信模块的来源准入，不承诺防任意恶意 Python 全局篡改。新预声明资格只 import 原类并检查方法对象，不实例化原模型，不调用任何原方法；它不等于完整 observe_producers 或新 bridge 的实际模型资格。

capture_pending 现在对 controller/decision/image/video 初态逐项检查完整字段集，拒绝额外metadata；索引必须 exact int0，状态必须NEW（controller为READY），摘要必须64位小写hex，所有原值/证明/branch/pending/history必须处于原初态。这使 owner-and-wire-only 的范围本身清楚封闭；它依然不假装已检查真实生产者。

codec、180阶段表、326176字节峰值与14008字节证明格式界原数值不变。_source返回的生产者metadata字段不变；新方法来源记录只属于资格报告，不额外偷偷放进 owner payload。新的 executable source generation 因来源门与初态门变更而改变；旧 Binding 不可冒充 V2。

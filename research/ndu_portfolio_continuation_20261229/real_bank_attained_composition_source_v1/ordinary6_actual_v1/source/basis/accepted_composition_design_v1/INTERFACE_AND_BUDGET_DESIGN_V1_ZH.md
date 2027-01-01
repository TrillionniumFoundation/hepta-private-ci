# 真实 I/S bank → family → H36 选择 → F32 renderer：组合接口与预算 V1
状态：SOURCE_ONLY / CONTRACT_AND_PROOF；生产接线尚未实现，旧 bank161、shared241、envelope595、renderer152 均不改。
本轮只读源、已有回执、精确文本和身份；0 AST/import/fixture/数值实验/模型/owner/provider/test/ref。
本文给出可以实施的新版本合同；不把字符串、名义类或已关闭银行当作未来 owner 权限。

## 1. 结论和原源

当前四层不能直接组成真实端到端成功：存在成员证据类型、目标与 owner 生命周期、累计 Work 三个独立阻塞。
已冻结最坏逻辑账相加为 93,248,532 + 87,699,697 + 5,645,504 = 186,593,733。
这不是实际耗费测量，也不推出每个输入都超过100M；它不能作为全链100M成功保证。
选择段 87,699,697 已含 family 与 N32 构表，不能再加一次，也不能将三段分别 new Work 后称总链通过。
现有真实单次消费、物理费用、时钟与自然共同输入并未由这些 source-only 包验证。

| 原件 | 不可变身份 | 本轮使用范围 |
| --- | --- | --- |
| bank161 | 1ee5e2046a9b93a58d1593be7041e8f03eace800 | 全部 bank API、准入/实际调用/收取与费用路径 |
| bank ROOT | 140a02f4f2171a3e9fca75b22870dd2e98525786 | 原 source 接受；非银行 actual |
| shared241 | e5883374fb17e9ef47afd569a09973c156ef2673 | 原 family、单表、point、保存与 Work |
| envelope595 | c22b1441a455f8a36a1313dc0ccd2990bce752d5 | 六生产原文 |
| envelope275 | c7dd3b495c3ba305e45361c27150634a2ff86785 | 完整新闭包；六生产和全部 shared241 精确保留 |
| envelope 方法/账 | 059695910d467739931043cdaf94fe4a50c25136 / ae0ca577fb61155cbbd6fd373fcfa05af9274d97 | 两扫描 87,699,697 的来源 |
| renderer152 | 3afd2c013a8c0dd6036b0890da0deede7f178dbe | ROOT 修正 render cc47caef…、精确 Q/RNE 和同 Work |
| 旧真实输入回执 | 97d4e57c732b6453f43fa3902cc4a810592bc3dc | input_before 的8个既有 bytes/SHA；不是当前文件存在证明 |

## 2. 精确接口和不可混同的字段

银行入口为 acquire_bank(owner, request, work=work, trace=private_trace)。
BankRequest 为 run_id / repo / private_inputs / expected_source_generation；成功返回 SealedBank(bank_raw, edit_raw, receipt_raw)。
SealedBank 构造本身只核三个 bytes/cap，绝不能据其 nominal type 信任实际 owner 来源。
银行实际成员是 image0、speech0、image1、speech1；readout 操作为 is-bank.readout:member，四批最后 is-bank.close。
bank_raw 绑定 schema hepta.real-is-output-bank.v1、run/objective/bank_generation/source_generation、完整参数树和编辑原字。
targets[kind] 含 words_hex、bytes、sha256、input_digest、valid_count。
components[index].outputs[kind] 含 member、words_hex、bytes、sha256、parameter_tree_digest、outbox_sha256、operation_id。
edit_raw 保留两个 decoder.2.bias 的原前后 F32 字、父 checkpoint 与 CPU F32 加 1/16 规则。
receipt_raw 独立绑定真实 postclose snapshot/payload、全12票、38事件、五bindings及全部未ack outbox。
preclose bank 仅含真实前沿和 close 意图，不能循环嵌套尚未产生的最终 snapshot digest。
same_context_multimodal=False、physical_joint_law=None、full_monetary_fee=None、future_h36_admission=None 必须原样保留。

旧 prepare_recorded_family(binding_raw, member_records, expected_binding_sha256=..., work=..., trace=...) 并不接受上述记录。
它逐项调用原 read_evidence：必须为 hepta.h36-is-recorded-quality.v1 / OFFLINE_REPLAY_SUPERVISION_ONLY；
scope 要四种 text/image/speech/video 的 parameter_digests 和真实 native_identity 五字段；
每 row 要 four-ndu-slot-XX:kind、process_id=kind、原读出票/收费/状态/outbox/tree digest。
银行没有这些旧事实。不能伪造旧 native seal、ticket、成员名、历史回放标志或覆盖原 scope。
新桥必须拥有明确新 schema 和真实 bank 读取/同调用私有交接路径，保留原 bank/edit/receipt 原字。
旧 reader 与旧 PreparedFamily public admission 不作全局放宽。

算术 family 仍必须保存 K=2、两个完整组件、相同 image/speech target字和 speech valid_count；
绑定还须包括 task、目标版本、图/费用/clock、源 generation、原 bank receipt、模型/decoder参数版本、
owner run/epoch/revision/snapshot、acquisition 资源和已花成本、当前真实剩余 slot/progress/tail 状态。
paid=(True,True) 只能是该冻结面中两个输出已取得且其真实费用已记录的事实；不是旧 bank cost 被免除。
旧 Binding 允许 PROVIDED_RECORDS_UNAUTHENTICATED/SYNTHETIC_ORDINARY，不能让一个新 True 标志升级为真实 owner 认证。
最小做法是在新 namespace 内由实际 acquire 成功上下文直接生成新 BankFamilyEvidence；外部恢复须走真实只读 owner 收取。
同调用内可复用私有的已验证 doc/word 引用；公开入口不能接受 caller 自填 checked=True 或假的 PreparedFamily。

shared 入口 prepare_shared_table(family, expected_family_digest=..., work=..., trace=...) 只接原私有 family/同 Work。
SharedTableSession 保存 family、原 Work 三元组、原 N32 Grid、完整33次h1、fee原字和唯一 intent。
新 bank family 的消费需要显式新版本适配：保留相同数值数据布局及域，不能通过私造旧 token 绕过名义接口。
数学核可复用，但新 shared/selection wrapper 必须明确新来源类和 generation；不能将旧宣告 source ID 当 runtime 文件认证。
原 solve_joint 接 SharedTableSession，先四 mask 选择，再一次 envelope，再一次完整 fixed point。
它返回 JointEvidence(session,envelope,point,weights,lower/upper/gap,width,record,digest,originals,work_snapshot)。
这些都是条件算术证据，当前 actual_owner_admission、physical_bank_cost、true_policy_regret 仍为 None。

## 3. renderer 的精确权重和原字映射

renderer 接 render_pair(kind, left_raw, right_raw, numerator0, work=work, trace=...)。
顺序必须来自 components[0/1].outputs[kind] 的完整不可变 words，image 784、speech 4096；保留 speech 填充后缀。
Q=2^127；取 selected MaskChoice.k，或严格验证 Q % weights[0].denominator == 0 后作精确整数换算。
不能把 point.integer_weights[0] 直接当 numerator0：Fraction 约分后 midpoint 可能保存1/2，而 renderer 要 Q/2。
必须核 weights[1]=1-weights[0]、同一 mask/point/session/bank/face、相同生成来源与组件顺序。
renderer 的返回只证明输入已保存 F32 字的单次精确 RNE 混合；不证明模型版本、目标、owner、已支付费或实际交付。
两个渲染调用的完整新输出为19,520 B；原 bank 四份39,040 B仍需保留，不能将复用读出当新NN生产。
renderer 不计算 target/loss/tick；其每词误差≤2^-25只在它严格准入的保存字域成立。
以原目标0.3 image+0.4 speech，raw误差κ≤0.6δI+0.4δS；仅最终实现的mask相应取项。
交付 tick 必须用已审 raw/tick V2：不能把 raw 连续界直接冒作 floor 后误差。
若仅有理想 raw gap γ，交付 tick 界为 γ+2 C^n κ+C^n/T；范围仍要求同一完整目录/费用/时钟/剩余 n。
若已经取得 tick gap，改用 κ_T=ceil(Tκ)/T；不能对同一转移重复加误差。

## 4. owner/任务/费用是真正的剩余输入义务

银行 close 后 controller 和四模型都 stopped，剩余四轴为0，used_operations=12。
原 JointOwner.restore_portfolio 要 controller active，恢复只改行政 epoch，不能把已关闭run恢复成未来H36 READY。
原 JointForward.register 最多四model成员；旧H36为 text/image/speech/video，而银行为两组I/S。
不能在同一旧五进程profile里添加两套I/S再加T/V，也不能以复制/退款/另开无费用Work代替真实准入。
旧 FULL_PHYSICAL_COST=(4726272,28,619,68688)、80ops、H36 slot费用并未包括银行的两版本获取。
银行实际四轴=(2477056,8,184,39040)，12票/4批；它的RESOURCE_PRICE=278009600 ticks只是声明资源价格，不是已知full monetary fee。
二者机械相加也不是合法新profile：必须先定义获取前缀、当前slot、成员生命周期、复用还是再执行服务以及真实收费时点。
银行两次多模型dispatch不是旧H36单动作时隙；不能直接声称已消耗4个或8个旧slot。
银行目标明确 future_h36_objective=None。新目标必须在获取前绑定；关闭后事后换 objective digest 不成立。
当前可以建立的是同一实际银行的受限离线重建算术；真实H36执行/最终交付还需版本化owner资源和目标合同。
不能因有两个模态目标就称存在同场景自然paired law；已知输入声明恰为独立请求。
输入/标签可见性继续为原观察重建任务，不推广开放生成质量或未见标签。

## 5. 最短算法修订：第一全图不删，第二全图改完整路径

固定同一确定成功图、费用/clock/合法集合均与w无关，且每条政策恰有一个终止mask。
原 envelope 为各mask独立最优终值的完整上包络，2478节点/7844 service/2415 TAIL一项不删。
回溯其实际取得lower的完整路径 π，取最终mask的原精确 w*；整条路径在w*的真实终值/费用完全相同。
因此 envelope.lo 已是这一个w*、这条政策的可行lower。第二完整 fixed graph 只可能改善lower，不是证明可行性所必需。
可另以同一N32表沿至多36个真实slot反向包围该路径，逐步保存rhs/fee/query/result/完整政策字；不新调h1。
新结果必须叫 attainable-policy/path evidence，不能伪作全2478个fixed-weight节点的 PointEvidence。
完整动作策略可引用 envelope 的所有合法选择作离路径扩展，但离路径数值不能贴上w*标签。
保留旧单次两图87,699,697及所有普通测试；新namespace/源码/理论与普通范围需另审。
本修订不承诺优于旧第二全图得到的gap；它只保留同域合法全局upper和同(w*,π)的lower。
详见配套 PATH_LOWER_AND_BUDGET_PROOF_V1_ZH.md。

## 6. 源码支持的银行预算修订候选

A. 原8 private字节在旧回执中总计1,446,115；实际新运行前仍须逐件完整字节/sha/manifest准入。
原read_file按cap预扣，两个parent各按4MiB；新限定输入版本可先用已冻结精确length做fstat门再预扣2*length+256。
不改变内容校验/稳定fd/O_NOFOLLOW/完整失败保留；不同length先拒绝，不把旧未知文件填成已存在。
B. 原13own文件85,180 B；68父源403,114 B。新source读取可逐件用冻结长度预扣，新的修改/附加源差额必须另计。
三次都仍按完整原85,180字节基准时，每次997,324，而不是2,530,900；变化后的source长度不得冒称仍是旧数。
C. 原setup与close没有模型forward。源码上的两次Registry.check可在新非干扰合同中删除，
保留加载/编辑前后、initialize/readout之后的完整参数核；节约2*(2,894,464+65,536)=5,920,000。
前提是原私有callback/adapter/source不变、单线程且没有外部参数或输入变更；这不是可对任意插件使用的优化。
D. 中间source pass可只验证新加载的两HCSN模块和已有module对象/路径绑定；首尾仍读完整源。
原显式两upstream共17,866B，2*17,866+2*256+65,536=101,780作为中间版本的预留候选；
若实际出现更多新模块必须照冻结集合加收/拒绝，不能免费省略。
E. 同调用成功银行已核完整owner两事务和原字，family桥可引用这些原字及私有已验证doc，
不能再调用公开 read_sealed_bank 造成最多18,716,620的重复，也不能为省这笔让外部SealedBank免验。
F. 暂不给两次torch.load去重、shared stem、模型深拷贝或postclose SQL缓存记节约：
这些需要新的模型/owner/序列化/别名证明，不能凭“看似相同”扣除现费用。
同样不删成功/失败原件、不用摘要代替字节、不把哈希记录字段当真实性证明。

## 7. 可证明的全链成功预算接口，未满足时不得执行完成宣称

令S_pre/S_post为两次原owner观测全部snapshot+非空emission实际字节和。
既有源码两次相关块均为5*S加固定费用；旧S各≤2,359,296。
仅实施上节A–D、原输入长度全部匹配时，新银行的参考常数为37,089,969 +5*(S_pre+S_post)。
这不是旧bank161的收费；额外新源/新绑定/新policy材料全部纳入 B_new，不可隐去。
K=2原prepare的纸面上界9,884,090；单表10,858,893；完整envelope32,372,672；
为保守保留旧协调器863,232；两renderer5,645,504。
所以新链成功总上界为 W_before +96,714,360 +5*(S_pre+S_post)+B_new。
B_new必须包含新path evaluator/所有转换及新接口source delta、计量、最后检查和新结果保存；不是可填0的unknown。
9,884,090仅为原K2 family的参考分配；新schema的BankFamily须逐调用证明自己的工作不超过此分配加B_new中的专属差额，不能仅凭复用Gram宣称已收费完整。
严格准入条件为上述总数≤原work.limit≤100,000,000，且同started_ns/deadline_ns贯穿。
若W_before=0，则owner两次字节和与所有新逻辑仅余3,285,640单位空间；这揭示现门仍紧，不宣称已经可运行。
应在任何owner副作用前冻结版本化S上限和B_new账；超出时按原Work拒绝、完整保留首错及已发生工作。
S尚未实际产生不等于0，预声明cap不保证实际序列化一定满足。不能在失败后增cap/重试以保持成功。
预算预检不是一次额外take总数后再双重扣子调用；每实际子调用仍只按自身声明take，已有支出绝不退。
该公式提供有限、可审、可实现的成功条件，不保证所有旧输入/环境均完成，也不是物理CPU/墙钟/货币上界。
当前尚无经过审阅的B_new实现或新owner版本；完整链状态必须保持 NOT_COMPOSABLE_AS_FROZEN。

## 8. 最小新版本边界

建议新源只分：bank_handoff（同调用/真实恢复读回）、bank_family（新类型和精确Gram）、
attained_path（完整政策路径及同表）、compose（同Work及保留），另有必要的bank节费精确差分。
它们全部以原件为输入，不制造production bank、不调用旧quality reader改名、不接caller假Grid/假token。
新的owner目标/获取时间/实际renderer提交未定义之前，compose只允许OFFLINE_VERIFIED_BANK_ARITHMETIC，dispatch权限仍无。
完整真实生命周期要另有具体owner绑定方法和实际费用字段；不能用始终拒绝的stub自称已完成接入。
ROOT可据本合同先审新接口/预算；本包没有运行器，没有新的科学调用，没有改变历史结果。

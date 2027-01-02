# 同目标双版本真实 I/S 输出银行：最小接口与费用合同 V1

状态：实现前 SOURCE_ONLY 合同，供 ROOT 快审。没有加载 checkpoint、构造模型、forward、训练、测试、AST、H/provider 或 ref 操作。
目标：产生两个真实模型/编辑版本对同一 image/speech 目标 tuple 的完整输出字，闭合 K=2 数据生产入口；不修改旧167、129、96或历史实际。
本版只做真实银行生产与可核收取，不把新银行伪装成旧 H36 replay，也不声称新的动态政策/自然联合条件律已经接通。

## 1. 已读源码与确定接点

| 原接口 | 不可变 blob | 本次核到的事实 |
| --- | --- | --- |
| OfflineContentController | 71bbe986d2bff0aae986513ef9d80653464c619e | exact FourRegistry/JointOwner/native 类型；新 run 仍按原 FULL、80、64MiB创建；quality 是历史离线监督，不接受任意新银行 |
| FourRegistry | 9a0a37ad226ed153bc03d7cb0ae30e12bb890e8e | hard pin 单一 three/video generation与manifest；adapters固定text/image/speech/video，不可直接换第二模型 |
| JointOwner | e6dc8832cf47b1f58c2be869885d9b3fad0cedd3 | 每批最多5票，首票coordinator；所有状态/输出同事务提交；admission先扣预算，失败不退 |
| JointForward | 93227e72aece62a0e3883d71bf9c361b71cd80d0 | register允许1..4个不同成员名，名称不必等于adapter.kind；execute仍调用真实原adapter |
| NeuralAdapter | 5db4303f4a4475ebd7cb170c9026f4e59738c055 | I/S初始化调用真实stem，readout从自己的真实状态调用decoder；实际hook计数必须等于quote |
| 原 ModelStore | dceafae45a8136cd715796bcfe855c5c3490e163 | 每模态一个固定selected_step=100 checkpoint；没有第二版本入口 |
| 原 quality reader/capture | 7bd4067acf361a981ece677491c2d522682333d4 / be8387cf5a45b4d2fb676c7e87240407b2e51540 | 硬锁four-ndu-slot、单I/S进程名、两票batch、四模型参数及native身份，不适合新bank伪装 |
| 旧167 family reader | 2d4c6f3360ba0121dbcd7716c63414371ddd6464 | 只接上述历史QualityEvidence；evidence_kind仍UNAUTHENTICATED/SYNTHETIC，没有本新真实bank schema |

原“5进程”是一个coordinator加四个逻辑模型成员，不是声称启动五个OS进程。
最小路线：新版本银行恰为K=2，每个component有image和speech，共image0/speech0/image1/speech1四个真实模型成员；仍复用原JointOwner和JointForward，成员与每批票数均不扩。
本版不在同一银行run额外注册text/video；不宣称它已执行完整四模态H36任务。新K>2明确拒绝，不暗中扩大成员数。

## 2. 输入与两个真实版本

原checkpoint身份继续固定：
image SHA256=d15731bcec16ef98f802b2a0f996966b5b7064917d1a5113c723ac5710c73185；
speech SHA256=3ec3adad97fc8c462ba53115d631481f27079d483b7c2a8a9ef5589d4deee018。
只从caller已持有的原private input目录读取，原INPUT_MANIFEST SHA256=b6d2861c39b179be92944c1842d0c64b5b23891ef7f0e81fa43b5845c487b998；本版不下载、不搜索或重选checkpoint。
必须以完整实际manifest确定文件名/长度/SHA与configuration，不能仅按文件名推断真实来源。当前只是源级pins，现时私有文件存在性仍未观测。

版本0：严格加载原 image/speech trained parent，保持参数字不变。
版本1：严格加载相同两个parent到独立实例，再执行预声明的CPU float32编辑：仅decoder.2.bias逐元素加1/16；image784、speech4096，共4880个bias元素。
该编辑由原HCSNImage/HCSNSpeech的decoder定义确定准确层名；不是替换模型输出，也不是伪造银行/新训练或已证质量提升。
记录实际编辑前后完整bias字、所有参数tree digest、编辑代码身份、父checkpoint及操作环境；只允许这两个tensor变化。
F32加法的实际结果字才是版本1身份，不声称每个实数差恰等于1/16。若非有限、目标tensor不符、其他参数变化、版本digest未变或storage别名，则在任何forward前拒绝。
两版都直接实例化原HCSNImage/HCSNSpeech；共享上游类型只载入一次，严格原source/module pins，独立参数storage，eval且requires_grad=False。
这是固定编辑条件，不依test/输出挑选改动；不新增训练、梯度或挑最佳版本过程。两个模型输出即使相同也如实保留，不能补造差异。

输入只读原image.pixels.u8、speech.pcm.s16le、speech.valid.u32le。
image统一转换为原(1,28,28) CPU F32 /255；speech为原(1,4096) /32768及相同valid_count，原适配器仍重验输入tree digest。
两个component的完整target字与valid_count必须逐字相同，分别绑定原I/S input tree digests及raw文件SHA。
每个模型initialize都吃自己的完整已绑定输入；readout不再接受目标/长度/外部输出，不共享第一版的state冒充第二版初始化。
原请求tuple中的I/S本来是独立重建请求；“同目标tuple”不是已识别的自然同场景联合概率样本，保留same_context_multimodal=False。

## 3. 新注册与同一个真实 owner

入口只接受caller提供的真正JointOwner；内部不创建第二个owner、不镜像余额。fresh run ID在实际调用前冻结，已有run拒绝而不自动换key。
新run是明确的新bank acquisition任务，不迁移旧H36 run、frontier、plan、参数绑定或已花额度。
新objective绑定完整目标tuple、两版本定义、原source与checkpoint、固定资源报价和本bank schema；四模型binding共享此objective，model/support身份各自包含component/version/参数字。
新registry/profile单独命名；不冒充FourRegistry、OfflineContentController或旧quality scope，不以subclass伪装通过旧exact类型门。
原owner数据库schema已经能表达四成员新run与原子输出，无须改SQL表、5票门或membership冻结规则。
原源码和原80/64MiB/FULL常量保持；本新run的明确硬限见下一节。

正常生命周期只有四批：
1. setup：一票coordinator，NEW→READY；没有native planner/model forward。
2. initialize：coordinator＋四个真实模型，共5票；每个model一次原initialize。
3. readout：coordinator＋四个真实模型，共5票；四个完整输出在同一completion事务内提交，四model均TERMINAL/stopped。
4. close：一票coordinator；在关闭前完成原outbox读回、目标/参数/source复核和新bank canonical记录，close事务将完整bank记录存入coordinator snapshot并关闭run。
总owner操作为1+5+5+1=12。register_state的五次注册、create_run及观察是另外的管理事件，不能混入“12次模型调用”或省略其CPU/I/O观测。
所有批次ID、操作ID及允许phase固定。没有H36 WAIT/TAIL、无native求解、无重开已完成状态，不把元数据close冒称某个H36时间槽。

## 4. 精确四轴报价与观察

| 阶段/成员 | dense MAC | neural calls | events | logical output bytes |
| --- | ---: | ---: | ---: | ---: |
| 单image initialize | 254464 | 1 | 28 | 0 |
| 单image readout | 58368 | 1 | 0 | 3136 |
| 单speech initialize | 655360 | 1 | 64 | 0 |
| 单speech readout | 270336 | 1 | 0 | 16384 |
| 两组initialize批 | 1819648 | 4 | 184 | 0 |
| 两组readout批 | 657408 | 4 | 0 | 39040 |
| 新run总硬限/预定成功值 | 2477056 | 8 | 184 | 39040 |

以上来自原NeuralAdapter.quote及真实linear/root/sequence hooks，权重编辑不改变原架构的线性尺寸。
新run明确maximum_operations=12，maximum_retained_bytes=64MiB，四轴initial限为表末行；不得默认用老run剩余额度或把原FULL当已支付。
表末行逐轴低于原FULL=(4726272,28,619,68688)，但这是新run的显式新预留，不能抵扣旧实际。
每次成功原adapter observed_cost必须等于quote；记录admitted、attempted、returned、committed分别的状态。失败时未知的完整物理费用保持未知，不以reserve替代观测。

可另保存按原RESOURCE_PRICE_TICKS=(100,1000000,100000,100)计算的声明资源价格投影278009600 ticks。
这个投影不是已测完整经济/物理成本；新bank不偷偷套用旧H36的slot holding、setup native work或偏好费用。
加载、hash、bias编辑4880元素、状态复制、验证、序列化、SQLite与CPU/wall/peak-memory分别记录；它们本来不属于原dense MAC定义。
full_monetary_fee和后续H36费用接入在没有额外可靠合同前为None，不能在NDU目标中当0。成功bank证明已发生的四轴扣账，不自动证明所有上游费用已完成定价。

## 5. 输出字、身份与收取

新BankEvidence schema保存恰两个component，每个恰image/speech。
完整输出是原owner已经committed且未ack的outbox bytes解码得到的CPU F32 tensor；重新核encoded bytes SHA、tree digest、shape/dtype、有限性/域及actual ticket。
保存共同target原F32字、有效speech长度、四个完整output原F32字和实际binding/frontier/operation/batch/参数/source身份。
不得仅保存loss或摘要代替完整输出，不把old replay、provisional emission或未确认commit作为新bank成员。
参数在加载/编辑后、模型批前后和最终封存重核；目标、源文件和注册版本保持不变。
调用原score_pair仅作为原已定义重建损失的核验，不把它当在线可见reward，也不增加模型forward。

close前生成bank raw，close原子snapshot内保留其全文与摘要；close成功后再确认原owner状态/12次票/完整四输出，最后checkpoint通过才返回。
若最后checkpoint或外部留存失败，bank原字留在trace/owner，returned=False；不能因为本地已有数字就宣称成功。
另需一个新、有限、只读snapshot观察接口：原公共inspect/read_committed不返回closed coordinator snapshot全文，restore_portfolio又正确拒绝closed。
新read_sealed_bank只读同一owner既有run及实际snapshot，核binding、revision/state/payload digest、close batch/outcome和四outbox；不restore、不递增epoch、不ack、不dispatch，也不改变原owner方法。
这是受信任原件收取接口，不是用可伪造Prepared标志赋予执行权限。若只读恢复仍不能确认原commit，保持UNKNOWN，禁止替代run重算。

## 6. 失败、回滚与持久状态

admit_batch先原子扣资源；complete_batch再一次原子提交coordinator、模型状态和outbox。
“回滚失败”只指未完成的状态/输出事务不能变成成功bank；已admit/执行的资源不退款，不删除失败历史、不归零Work或预算。
模型/序列化失败沿原JointForward.fail_batch保留failed；原bridge completed_records、physical_calls差分及异常cause/context链完整保留。
commit返回异常可能已提交；不得补complete、fail或重新forward。仅按同原run/batch进行只读观察；无法确认则UNKNOWN。
注册中途失败可能留下partial membership，本版不自动补注册或改run ID；保存前缀并拒绝acquire。
本版不引入任意阶段重启runner。未来若要恢复，只能依据原完整committed phase恢复，不能把行政epoch变化当重新执行理由。
新层保存首个可观察异常和traceback；后续close/保存/诊断异常作为secondary，不覆盖原primary。原依赖内部异常上下文一并记录，不伪称已改写原依赖清理语义。
同一个caller Work和绝对deadline贯穿准入、加载/编辑、观察、四批与留存；每个可能昂贵调用前后checkpoint，所有尝试累计。原100M上限不放宽。
具体逻辑Work账将在实现逐调用后冻结；没有“所有输入都必在300s成功”或Work等于物理CPU价格的保证。

## 7. 有限原件容量

原codec和owner单blob硬限4MiB保持；五snapshot最多20MiB，四个非空readout outbox最多16MiB，共36MiB，低于原64MiB逻辑retention门。
这只是原件逻辑上界，不是SQLite/WAL/allocator/OS磁盘配额；实际serialized bytes与owner.storage_receipt仍逐次核对。
新bank canonical raw≤256KiB：target字19520B、输出字39040B，十六进制共117120字符，其余元数据另有有限帽。
编辑before/after bias字另存≤128KiB记录并由bank摘要引用；不重复塞入每个输出行。最终coordinator包含两个记录，仍需原4MiB硬门。
输入checkpoint沿原每件4MiB门，manifest32KiB；原目标文件长度严格固定。权重文件与source原件不被算作已产生输出字节。
外层运输、实际Torch环境、wall/CPU/AS与私有文件收取由Runtime具体RUN绑定；本合同不新增执行器，也不因private材料不可得制造替身。

## 8. 最小新源码切分与尚缺接线

新namespace建议real_is_output_bank_v1：
- contract.py：固定K2/成员轴、原字pins、请求/资源/证据schema、首错与有限trace。
- registry.py：原manifest/源/两checkpoint准入，四真实实例及唯一固定编辑，真实参数与输入身份。
- controller.py：复用原JointForward/JointOwner的四批生命周期、同Work、完整失败前缀。
- evidence.py：从实际committed outputs构造/核验新bank字与目标/费用身份。
- owner_readback.py：只读closed snapshot与原outbox的同事务身份观察，无owner schema迁移。
模块按完整逻辑分组≤500行，不把new registry当旧FourRegistry，不改任何原模型/kernel或原owner代码。

旧167 family.py直接调用旧read_evidence，且old quality scope带历史native/four-slot字段。因此它不能直接吞入新BankEvidence。
后续应增具名真实bank→terminal family准入：读取真实BankEvidence、验证四条owner收费/同target/完整原字，再复用已审Gram/一次floor数学；不伪造旧QualityEvidence。
旧167“无owner authority”的范围保持。新bank acquisition闭合不等于新H36 controller已获新目标准入，更不等于bank成本可从后续全任务目标省略。
当前最小交付先闭合真实K2生产与收取；完整H36 acquisition决策/新目标owner生命周期另行明确，不用一个布尔标志越过该缺口。

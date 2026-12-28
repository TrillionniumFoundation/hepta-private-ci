# H2 分片保存数据读回器：独立源码审阅 V1

## 1. 结论与精确范围

结论为 **ADMIT_SOURCE_ONLY_CONDITIONAL**：本次完整审阅范围内，未发现要求修改冻结包的确定执行阻断。这个结论允许根继续检查真实主机、权限、固定路径、容量及输入原件后，安排明确授权的 saved-data 作业；它不表示 planner、任何 worker 或 global join 已执行或已经通过。

所审作者包是 `runtime_hia_h2_sharded_saved_reader_v1`，SOURCE_MANIFEST 为 `76f262d003368e3ab505dd75877e0c23c00f28bfb2200970cea8caa08be39b7e`。完整 ZIP 为 `781e2afe384e42e494331aed360259d334ea4a7edcdfce869d994574c1cc4502`。本审阅不修改作者原件。

独立静态核对覆盖 61 个 payload、62 个 ZIP 成员、18 个活跃 Python 模块、1 个安装器及 4 个非活跃 provenance Python 文件。23 个 AST/compile-only 单元通过；六件完整继承源与旧 reader 原字相同，十二个 inert 函数/方法 AST 与原 producer 的 `mm4_typed.py` 相同。另核了七件用于语义关联的原 H2 源、四件原 execution/retention/readback 源和九件固定历史控制原件。242 项记录是一次静态元数据核对中的字段/文件检查，不是 242 次科学实验。

没有导入任何候选模块，没有调用 GraphView、planner、reader、native、codec、模型、FD 或 CE 函数。没有读取新目标，没有 H 调用，没有 Git tree/ref 操作。旧数学实际的结论只从原件身份与已保存结果读取，未重新求值。

## 2. 历史状态及来源准入

固定旧 producer MF 是 `63655600cbde49eb77501c241a1fb0d355ff549d0c9678634b17171001ee23dc`；旧 normal 为 `1a2ba68ebc1-49c7-29a2`。原数学成功，原独立 reader 在 1800 秒 wall 门终止、exit −9，原 outer 因而 FAILED/exit 1。新包保留这三个不同状态，不以新的分片结果改写原 outer。

`h2_saved_admission.historical` 从原 START 的 canonical `job.id` 取身份，逐项匹配 request 中的 executable、args、cwd、host、key，并核原 source/run、7500 秒 normal 与原 memory cap。它不把 START 当执行成功：后续完整 STATUS、原双流页、stdout 所绑定 receipt、旧 control/math process 仍须逐级核对。

固定旧 INDEX 是 59,241,043 B，SHA `a291b22a751d57c3f4aa080643170cf3e57defaaab2d90782020dcce3aa36b41`。旧数学保存 47,363 个逻辑记录；INDEX 前 195,073 个文件、2,538,887,203 B 磁盘字节和 11,910,106,725 B 唯一原始 blob 字节。上述值是旧实际原件声明并被新入口绑定的身份，不是本审阅重新遍历旧 evidence 得到的库存。

来源门还完整遍历旧 CONTROL ZIP 的每个成员，核 SHA/EOF/CRC、固定成员集合及其中的完整源前后快照。新 planner 和 join 另读当前原 source closure，与旧快照逐字核对；普通 worker 只接固定 PLAN、INDEX 和同一数学 controls。原 source/actual/control 与新 reader 的版本身份分开，不把旧 A 专用 restore 门或别的正常作业作为这次读回准入。

本次自行用标准库解包已复制的旧 NORMAL_LOGS，确认 stdout `bytes_hex` 所指 142 B 与 `text.encode('utf8')` 精确一致，stderr 为 0 B；该检查没有调用作者 normal reader。原封套中多层转义的显示文本不是新的 ABI 问题。

## 3. 固定分片与不遗漏、不重复

`h2_saved_plan.make_plan` 先读完整固定 INDEX。CAS 按 digest 排序；graph 按原 sequence；comparison 按原 INDEX 列表。每类任务采用固定累计预算分组，结果为连续半开区间 `[begin,end)`，并使用按类别递增的 task id。不会根据模型值、FD 结果或 target 质量更换分片。

`read_plan` 检查 reader MF、完整 binding、INDEX、资源表和 shard limits；每类起点必须接前一个终点，最终终点必须等于完整原列表长度。`root_plan` 只生成正常请求或绑定已经存在的正常原件，不调用 H，也没有自动重试循环。全部任务数量上限为 8192；单个完整 graph 可以超过某个任务的目标分组量，但仍保留原单图 nodes/visits/parts 的硬门，不拆成无法再验证的局部图。

`join_completed` 要求 completions 的 task 键集合与 PLAN 完全相同，逐项按 PLAN 原序处理。每个 worker journal 必须是 request、完整 validation return、projection return 的确定顺序；ordinal 必须连续，EOF 必须在该片 end 之后，没有 pending request 或未消费的 validation。CAS digest、comparison 名称不得重复；graph 在全局还须 sequence 恰为上一件加一。

同一 CAS 原字可能在验证不同图时通过缓存再次访问。这是数据访问复用，不是“每个物理读取系统调用恰好一次”的声明。全量 CAS 库存计数只在 CAS 任务中加一次；图验证、其 projection、预规划 probe 图读取则分别有明确作用和原件，不混称新增科学调用。预规划固定 probe 的额外一次图读也被文档单列。

## 4. 完整 typed 图、数组与别名

`h2_saved_cas` 只接受 INDEX 中登记的完整 descriptor。压缩文件先核完整字节身份；zlib 必须完整 EOF，无额外尾数据或未消费数据；展开长度和 SHA 必须匹配。数组由保存的 dtype、shape 和完整原字建立不可写 view，拒绝 object/structured/metadata dtype，保留原数组字节。

继承的 `inert_graph.GraphView` 用 token 和 offset 索引完整图，检查全部节点的可达性、循环、重复编号、引用、精确 class 字段、映射键、全部 array/byte pool slot、各数组 raw words、C/F snapshot order，以及完整 stats。重复 logical ref 与独立 logical node 由原 token 表区分；不通过调用 owner/tape constructor 来重建活模型，也不调用 seal、forward 或 validation 型科学接口。

每图的完整 validation 在小 projection 之前，完整 return 先进入 worker journal。projection 只用于后续跨图语义拼接，不替代图本体的全字验证。全图通过不会被写成所有语义关系都自动成立；后续还有明确 parent、receipt、native、费用、CE、NPZ 关联检查。

selected materialization 有 32,768-node 限额，单图仍有原 1,000,000 nodes、16,000,000 visits、depth 128、512 parts 门。两片缓存和 128 MiB raw LRU 是有限缓存策略，不是所有输入下峰值内存已测保证。超过任一门将失败，不能通过删 tape、删数组、改 alias 或只读摘要来成功。

## 5. 全局因果关联

### Recorder 与完整行

`Joined.accept_graph` 逐 phase 检查请求 id、18 维 work/reserved 累计、嵌套 request/return 栈和原 durable receipts。`ledger_joins` 将实际请求/返回记录逐行对齐原 ledger，要求预声明 limits、reserved、returned_work 相同，并保留 inputs 的 8 次 decode。checkpoint 的 61 对、每行完整生成账及所有 phase 由固定 count 表再核。

### 物理状态与 raw carry

每行 73 状态、9 decision、全部 current raw/output 与 row index 的 source identity 都显式拼接。每条边从原 parent400 开始，16-step trace 的 terminal 与 child400 相同；encoded、body、实际 held input 原字相同。当前 state 与一次 learned readout 内保存的 state 对齐；原 kernel 参考 depth 与 mode/sign 被检查。

当前 candidate 的 modality、owner、packet、composed source、固定 positions，与 blend 的 parent raw、candidate raw、selected raw 和 activated output 原字连接。全部非 selected 坐标及其它模态的完整数组必须不变。raw 的 text 全字与 output text 全字相同；数值 raw/output 分开检查，未重复执行 tanh 或 blend。

中心两行必须保存各 73 个 hard bundle，共 146 bundle/584 payload；四个方向端点不得补 hard emission。每个 bundle 的 current output、packet、path、无 target access 与无 hard gradient 声明被原 receipt 连接。这里仅核旧已保存 codec 字节，不重新调用 codec，也不作新 hard quality 评分。

### Native、C0、费用和 CE

新 `h2_native_saved` 是旧独立 native reader 的显式 H2 计数适配。它核 434 对命令：1 HELLO、360 LINEARIZE、72 VJP、1 QUIT；1735 个非 stderr callback 分别为 2 start、868 wire、720 scalar、144 reverse、1 terminal。13 个 primal 字与 8 个 native cotangent 字通过原 wire 和 request digest、handle、law/estimate digest、conditioning 连接，不启动 native worker。

每个 C0 request 的实际 current400、两 child words、kernel p word、owner/input/output/fee/path/action 身份，均与该处原节点及同一次 native scalar record 对齐。中心的 72 个 reverse 还对齐原 primal、seed 和已返回 state/feature/child/p/current-fee bars；没有重新计算 ψ、native VJP 或 cubic。

费用保持原明确 H2 位置：child 减 modal P；C0 后减 refine 与仅根层 entry；action CE 后减 critic；最外层减 root preparation。全部旧 16 static 费用及新 explicit fee record 的 Fraction 身份被检查。源中的 float 减法检查只验证保存值如何连接，不构造 IEEE 全图误差界。

96 个 normalized CE group 每个保存两次 raw CE 的完整 request/return 和 normalized return。新 reader 验证同一 log law、真正全零 value reference、返回 cotangent 来源字及 scalar subtraction；不重算 exp/log/posterior，不将 F64 相减声称严格实数区间。5 个完整 H2 forward 的 action/context 源与静态中心诊断保持各自原义，后置费没有移入 inverse。

### 参数、梯度和 FD

4 个原 NPZ 的 request、原文件 return、完整 readback 声明必须相同；NPZ 不允许 pickle，逐数组 dtype/shape/raw bytes 与 retained graph descriptor 相等。保存的 FD inputs 必须对应原 plus/minus scalar 和原 analytic dot return；这里只拼接历史经验检查，不再次做点积、方向差分或导数验证。

完整 typed `H2.COMPLETE_RESULT` 还要与旧 RESULT public 投影相同。该 public 投影不代替 typed return；两者均有独立原件。读回通过也不扩张原两个方向的误差门，不推导共享神经模型全局最优或训练收益。

## 6. 正常作业与最后合并门

每个 completed stage 的准入需要实际 request/start/status/full logs/receipt。新 normal request 固定 source、binding、plan、task、output、资源和 key；START 仍用 `job.id`，允许取得同 key 已完成作业的真实 reused 观察，但不据此跳过终态和全流证据。

成功 stdout 必须绑定同一完整 receipt 的 SHA；receipt 必须绑定同一 reader MF 和 output。各 stage ZIP 的完整成员集合、SHA/CRC/EOF、archived argv、source before/after、PROCESS 和 loose controls 均一致。join 不接受单独 `passed=true` 摘要作为完整分片成功。

最终原文件 inventory 覆盖所有 evidence 与 side files，没有额外文件或符号链接；跨片检查固定 stat tuple，并与已覆盖原件的 SHA 对齐。源码诚实限定为根所有、无并发写入的 immutable originals，不宣称对恶意并发文件系统取得原子 snapshot。根必须维持该不并发前提。

## 7. 资源与不可延长的截止

plan/CAS/comparison 为 work 300 秒、closing 60 秒；graph/join 为 work 600 秒、closing 60 秒。对应 normal 多留 60 秒用于外部控制。单 stage AS 2 GiB，metadata helper 1 GiB，installer 256 MiB；仅一个 stage 同时执行，由 owned output 根上的 flock 约束。

`Budget.begin_close` 只产生一个 `min(entry+work+close, close_start+close)` 绝对截止。进入 closing 后不再允许 work；截止 signal 直接 `os._exit(124)`，绕过 `ZipFile.__exit__` 等隐式重 I/O，不会在捕获异常后再获一段 60 秒。所有重阶段前后均检查同一 deadline。SIGXCPU 的 hard 门保持独立，未提升原 CPU 上限。

输出有 stage 128 MiB、单 ZIP 160 MiB、完整多阶段 4 GiB、join 所消费 stage archives 2 GiB 的不同限制。Writer 在新文件前累计 stage/global 字节；归档先按 ZIP 上限 reserve，再减为真实大小。超过门是失败，不以旧 1800 秒耗时外推新成功，也没有引用未知压缩率来放宽界限。

这些是确定硬门和失败语义。当前实际 partition_count、graph totals、内存峰值、完成时间仍未知。尤其最终 join 只有一个固定 600 秒 work 入口：它可能受 I/O 或实际数据规模限制而失败。本审阅未运行它，不能以静态准入代替运行完成。根应先核当前环境、原文件可用性、磁盘以及源请求后再安排首次执行。

## 8. 安装器与保全边界

安装器限定新 owned namespace，create-only 写源码与安装报告；完整 ZIP 成员、SHA/EOF/CRC、installer 自身身份、写后全字和 AST/compile 均检查，再将源置只读。新 output parent 在安装时建立；重用旧失败目录被拒绝。安装器既不导入候选，也不生成成功正常回执。

stage 原件按 journal 的 128 行/1 MiB 分段 fsync 并在成功 close 做完整持久化。它不是每行当场 durable 的声称；若截止中止，可保留已落盘 prefix，缺失完整 journal/receipt/ZIP 即不能通过 completion 门。旧原件始终只读，新的失败不触发数学或 reader 自动重跑。

## 9. 待实际完成的工作与不作的扩展

后续真实步骤仍是：根 source-only 安装与输入准入；唯一 planner；按原 PLAN 顺序的固定 workers；完整 normal/archives 输入；唯一 global join；最后再由根核输出原件。任何缺片、未知作业状态、超时、内存/磁盘失败都必须保留，不新造成功字段。

本包没有补做旧 native/模型/目标/FD；不把 H2 目标无关 probe 变为训练或泛化；不证明完整 IEEE 梯度；不把已保存正常日志的解析当执行原函数。本次源码结论不能追认原失败 reader，也不能预报新分片通过。

完整独立 metadata 入口、请求和原返回位于本 peer 的 `source/static_review.py` 与 `metadata/`。作者完整冻结 ZIP/MF/HANDOFF 原字另存于 `inputs/`，足以复核本报告绑定的所有源。所有源和历史失败身份保持不变。

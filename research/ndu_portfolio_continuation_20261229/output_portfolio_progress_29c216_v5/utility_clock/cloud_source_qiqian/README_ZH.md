# Utility-clock：正式 Colab private CPU600 适配

状态为 SOURCE_ONLY_UNEXECUTED。作者未运行 utility、保存数学 reader、云任务或 allocation。未来 actual 为 null；根审阅模板的 approved 与四个 flags 都是 false。

## 本版本做什么

唯一数学父源是 MF 57fb325547853e7ff9ea599191bbdf6c3c6fcc56cbb54a943928efbb3481ffa1。provenance/UTILITY_SOURCE.zip 是完整原 17 件，123891 B / 686636fadef5f523d2d6290ecf0ad754d0df2fc07d8221cbeda6520502e52c5b；展开总字节121931，已经包含2677 B MF。六个数学/角色源、14正例、16完整变异、全部计数与帽均原字保留。

COLAB_ENTRY.py 使用两个新的独立 Python 进程，先运行原 run_reference.py，再运行原 read_saved.py。每个仍受原 work10/close5/absolute15、CPU10/15、AS128MiB、单CPU、nice15、每角色8MiB/16件门约束。外层为每进程另保留20秒TERM再2秒KILL的启动及退出观察，完整stdout/stderr各2MiB。原独立 reader 不导入 producer，不重求根。

新适配不含 H、Colab SDK、网络或云资源管理调用。它由正式 hepta-compute 所属 CPU600 进程运行，资源分配/owned runtime/collect/release完全由正式 router 执行；本适配不自行占用或释放外部 runtime。

## 明确的 root 门变化

原 README 的本地流程要求 root 在 producer 结束后人工填 reader 的实际 INDEX/RECEIPT。新版本由 root 事前审阅并批准固定机械规则；approved=false 的模板不能执行。

新程序仅在完整 producer exit0、两流 EOF、11件原件、每条 INDEX pin、receipt/stdout/result/input/source-before/after 全部连接后，生成精确 reader 绑定。两份 *.derived.json 中的 approved 表示执行这条已事前授权规则；不表示 root 已人工观察尚未发生的实际结果。MECHANICAL_READER_BINDING.json 明示这一边界，并连接原 ROOT_PLAN、实际 gate 与派生 reader review 原字。最终 root_actual_admission 始终 null。

这是显式新 runtime 合同。旧父包不改；原数学 reader 所有字段、检查、原字 source 与 inode/token同一性门仍执行。两个进程共享这一轮唯一新展开 source 目录，因而无需放宽跨 runtime token门。

## 云源、输入与产物

正式账号固定 colab/qiqian，CPU，profile private-ml-cpu600-as16g-art96m-v1，timeout固定600。公开协议1c300b275fdf0d75d5e25fb012caa829a3979dddd90ba6cee50cc8f4fc5f94c9规定私有输入至多16件、每件4MiB、合8MiB，工作单文件4MiB。此包只登记两私有输入：CARRIER_SOURCE.zip 与 ROOT_PLAN.json。完整源ZIP先核全部MF/成员/CRC/字节，才展开原utility17件。

原件raw可能超过4MiB。适配使用单盘ZIP_STORED逻辑流、12个固定3MiB物理分片，最大36MiB；尾空分片也真实存在并保存空SHA/EOF。没有第三份完整ZIP工作文件；收尾仅在受界内存中拼接一次以核完整CRC和所有成员。成功/失败原始前缀都纳入同一有界收尾。

正式请求只显式列14个自有artifact；router自动加两份平台attestation，总16件。utility原输出、四完整子流、source/input全字、所有角色normal/lifecycle、派生review与机械门均在分片归档中。平台input attestation的after=true由官方父进程在本carrier退出后生成；归档中保留before原文，最终独立连接两者。

## 只读回收器

READ_COLLECTED.py只使用stdlib读完整16产物、router-receipt和两条原云输出流，核完整逻辑ZIP/源码/角色/lifecycle/机械绑定、单次owned allocation和同key release、官方before/after attestation。它不导入本carrier或原数学，不重新验证Fraction关系；这些数学关系由云内原独立read_saved.py检查，相关完整RESULT必须存在且与producer一致。

回收器的 passed 只表示保存字节和来源连接通过；H原始normal/start/status/完整日志与任务审批仍由root独立保全和审阅。root_actual_admission与root_h_process_admission均不代填。

## 执行入口

交付 INSTALL_SOURCE.py/NORMAL_INSTALL_REQUEST.json 仅安装、AST和逐字核验，禁止项目import。PREPARE_INPUTS.py只复制root批准原件和完整源，生成正式private manifest及plan/execute/inspect/collect/readback normals，不发任何云调用。完整步骤在REMOTE_SEQUENCE_ZH.md。

所有写入O_EXCL；先发布非退款预算，失败不删输出，不覆盖源。工作/关闭钟使用同一started，关闭反复调用不延长首次截止；注册信号发布状态时短暂屏蔽并安装硬关闭。外层硬退出前杀本轮唯一子进程组。不可捕获SIGKILL、断电、失效文件系统或外部服务失联不能保证新写失败原件；缺失或不完整保持FAIL/UNKNOWN，不反复启动原请求。

这些资源帽不证明能按时完成，更不证明真实媒体、Q4训练或一般NDU最优。有限算术实际只有root真实执行和完整回收后才能判定。


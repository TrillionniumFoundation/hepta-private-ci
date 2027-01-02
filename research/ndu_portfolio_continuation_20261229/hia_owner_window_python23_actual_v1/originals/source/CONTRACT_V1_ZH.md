# HIA evaluate 原 owner 截止与有界前缀留存 V1

状态 SOURCE_ONLY_REVIEW_REQUIRED：0 AST/import/test/VM/native/reference/provider/部署/Git ref。
Hepta 基点 f9d9ed74298cf323c15df3371d5f89642c371c27；Runtime 基点9af04654e504c6b8a7887eff1b2e27c5378aa547。
ROOT finding 8c2b5dbef1976e66fb8d863e6a22ed5248ea85b7。
不重放serial2。其原evaluate x230/1a2d0cb508c-5600-347 timed_out/124、两流0 B且完整，VM/native前缀次数仍UNKNOWN，安装身份不能由本源码反推。

## 1. 明确可选范围

新增administrator字段evaluation_window_profile仅接受枚举linux-original-owner-window-v1。
None默认且省略序列化，旧profile/request形状、原owner key与argv不自动变化，未选flag的原env也不改；旧workload不自动受到新6000事件门限制。
validate_profile显式核host.platform=Linux，排除Mac、execution_mode、complete-pipeline、selfhost/scalar-call execution和Worker release。
只有显式选择且本次工具为hia_evaluate才加--hia-evaluate-window-v1。
实际worker如已有selected report owner，拒绝把本方案当其资格；新runner选项也拒绝非ordinary Linux reference/native mode。
直接旧Service不带window/progress时不获得本截止与留存声明。共有cleanup首错修复不增加科学预算或扩大输入域。
新增代码实际开销仍须计费，不宣称未选择路径的时间成本逐字相同。
不改ACL、审批、MCP输入schema、数值/VMstep/内存/CPU门、幂等键或UNKNOWN/reconcile，不启用checked-release/adopt。

## 2. 同主机原owner的保守截止

只能由执行主机原supervisor在Popen前生成，不是控制端MCP时钟，也不是Rust Instant内部值。
仅允许同内核、继承同time namespace的Linux clock_gettime(CLOCK_MONOTONIC)，以Python monotonic_ns表示。
原Popen不改变time namespace；未来若改变必须重证。worker不以自身启动时刻再加120秒。
owner覆盖同名caller/inherited env；绑定schema/clock/deadline/job_id/supervisor PID，worker核原job_id与实际PPID。
这些比较不声称认证恶意同UID/内核写者。

令Popen前ns读数为t、原timeout整数T∈[1,3600]，要求t+10^9T≤2^63−1。
传递D0=t+10^9T−10^6。原普通owner在Popen及log-reader建立后才计算monotonic()+float(T)，位置不动。
该域秒数小于2^34，两次binary64舍入总误差小于2微秒；减1毫秒确保D0不晚于原owner截止。
若后一个采样已远超该域，其时间本身已晚于D0，也不能使D0延后。
这是保守界，不声称两个计时器相同。selected Worker的已有deadline不由本版替代。

旧context wall截止C=created_ns+max_total_wall_ms·10^6保留。
先取m=monotonic_ns，再取w=time_ns，冻结D=min(D0,m+max(0,C−w))，context只绑定一次。
后续同时检查旧wall截止与冻结monotonic界：wall倒退不延长D，前跳仍使其失效。
最终check先读wall、最后读monotonic，避免慢wall读取后使用过早样本。
现有native claim及started/remaining/used不清零，不退款未知成本。

子批界Dchild=D−5秒原cleanup−5秒明确finalization预留。
runner再取min(原relative timeout原起点截止,Dchild)；EntryProgress继承最终min，在同一stderr账写HIAE1_cap。
原native claim的now在进度I/O后、真正调用原budget.run时读取，不让新增日志隐含延长remaining。
传child的是同一次准备的绝对值，不是在child启动时加新relative时间。
序列化、源读取/hash、快照/mmap、Popen消耗同一界；entry intent写入后也检查同一截止；该协作式门不声称是原子实时调度保证。
profile120秒、5秒kill/drain、内存/CPU/VM步数不提高，预留不足拒绝下一批。
5秒finalization不是调度/文件系统必能完成的证明；原owner仍可能终止阻塞进程。
post-exit快照/report校验后再次核同一界，晚返回不能成为returned。
原Worker完整write/flush之后再核同一末门；已写的success形状不能覆盖非零原进程退出。

## 3. 原stderr有限前缀

复用原Worker stderr pipe，不开新日志路径，不读私有registry，不建第二owner/runner。
父Progress写原request SHA/job/PID/D0/帽；同一evaluation仅一个账。
每批在任何entry前预留全部intent/return槽，失败与未执行部分不退还，Batch仅消费一次。
child仅继承原stderr一个dup，fd/inode/device/原parent PID/范围/原case index/warmup/repetition/D最终min均绑定。
实际先后由同一原流字节顺序保留；sequence是预留槽号，空洞不能补造成调用。
父批串行，仅沿原termination-confirmed路径继续；终止unknown不启动后续。

ASCII NDJSON闭字段：
- HIAE1_header：原请求/时钟身份和帽。
- HIAE1_batch：预留起点、stage、原case index列、warmup、repetitions、window子界。
- HIAE1_cap：同范围起点/stage与runner收紧的entry截止。
- HIAE1：[标记,sequence,stage,kind,original_case,iteration,monotonic_ns]。
- kind0/1/2为阶段intent/普通返回/异常，kind3/4为entry边界intent/普通返回。
- stage0整体evaluate；1/2 baseline/candidate VM；3/4 baseline/candidate native；
  5/6/7 measurements/cost-ledger/evaluation-receipt；8最终Worker report。
- HIAE1_artifact：三个已完成final artifact原id/SHA/URI；即使晚门失败仍先保留已完成引用。

VM边界是原_vm_observation，native边界是原fn(*arguments)，包括warmup和repetitions。
kind1仅说明Python阶段返回，其结果可为budget_exceeded/trapped/invalid_report，不能当科学通过。
kind4证明entry普通返回，不证明业务正确。只有intent可尚未入entry，也可已执行后中断，保持unknown。
SIGABRT无普通返回仍留outstanding intent；没有本版前缀不能证明旧版未执行。
本版不逐entry追加完整结果/buffer字节，原批与最终原件仍负责完整输出。
硬杀批中只能主张确有前缀的边界事实，不能称未收取结果/完整buffer已归档。
pipe write不是fsync；原job output_complete/durable及全原字收取共同确认后才闭合。
不补不完整末行，不换key，不自动重跑。闭字段不含命令/输入内容/env/路径/launch nonce，artifact URI沿原公开引用合同。

## 4. 有限资源和首错

最多6000个预留槽；原stderr本模块记录≤448 KiB。
entry行≤80 B，单个batch/header/ref/cap行≤4096 B，每次先预留再write。
每批1..512原case index，各0..511且不重复；warmup0..100、repetitions1..10000，超余量在entry前拒绝。
这是明确新增的retention门，不声称旧workload所有最大重复数均可通过。
512个全部正常非trap case且warmup0/repetitions1的四批需4096entry行，最坏327680 B；四个≤4096 B批头、cap、阶段和三refs仍在448 KiB内。
trap拆批的额外batch/cap/stage行也逐项收费，可更早触发同一6000/448KiB门；不承诺任意512-case混合均可通过。
所有child使用同一父账，未执行预留不退款；原数值、案例顺序、VM步数和双标签比较不删改，不把同artifact比较当优化收益。

原native observer的512 KiB是stdout+stderr合计。新report硬门32 KiB；主worker最后错误≤4096字符即UTF-8≤16384 B加换行。
448 KiB+32 KiB+16385 B<512 KiB。此界不覆盖另一个任意stderr producer或selected owner。
其它未知输出仍可触发原observer拒绝，保留同一job而不截短后谎称完整。
final write须实际完整长度，flush后才接受末门；原exit/status仍是成功必需条件。

编码、pipe I/O、继承/close、hash/快照、原artifact store fsync均消耗原wall/CPU预算。
原native wall继续统计runner started至最后校验；父prefix不伪装成Core计算或零成本。
全evaluate cost仍含原elapsed；生成full_cost_ledger之后的写回不由较早快照凭空涵盖，应共同保留原owner wall与完整费用原件。
原异常先保留，error-prefix/descriptor-close/kill-drain失败仅附为最多4个secondary对象。
无法附带字段时不替换primary；未能保留secondary仍是限制，不宣称全信息已持久。
不可捕获终止只依原owner与已捕获前缀；不保证终结代码运行，收取失败不授权新科学调用。

## 5. 新旧源码身份和必须重验的边界

这是一对固定提交上的可审补丁，不是已安装 worker 的归因报告。
Hepta 的两个新模块和 service/runner/worker 修改会改变安装 source inventory、worker/backend 身份。
Runtime 的管理员 profile 选择会改变该 profile 的 canonical identity；None 仍省略，原默认序列化合同保留。
实际启用前必须由原配置/安装资格绑定新字节；本包不改用户配置、不写 ref、不部署服务。

START_CODE 原字节 SHA256=62836c4de2095ee9e0a42ff8dd8c21b6547807c6f9bea1bd22ec8b3dc2c535a2。
新 literal SHA256=0bd9197b3ebf185364b42fe4c84f7c0b1685caf865ff3c38fb57539fd5828f52，55196 B。
原 PRIVATE_DIRECTORY_CODE 仍为0444e9700e0bb9e44b8cd1e1b904e27a78c6b1f7008924e4080b99ebc7e81964。
旧 RETIREMENT_CURRENT_START_SHA256/CLOSURE_SHA256、历史各代资格 pins 和判定函数全部不改。
因此修改后的 START_CODE 不能通过原“current compiled closure qualified”门；这是已知未闭合的部署资格，不是允许跳过的测试。
旧九源 closure 的 capture/custody/directory/native/protocol/start/terminal/worker_entry/worker_terminal 完整身份列于 qualification 文档。
原 jobs_retirement_tests 的当前closure、历史fence及launcher兼容入口必须随新exact源联合重验。
原 connected-worker/profile closure 也引用start；旧PASS不能迁移。新综合closure SHA在原资格流程独立形成，本包不自行改pin解锁。
现有jobs output durability/owner metadata/start I/O和provider请求绑定回归也受影响，确切固定文件在清单中。
本包不能作为已有retirement、selected Worker或checked-release合格声明。

## 6. 有限普通源码与执行资格

仅提供五个普通测试文件，共27方法：window8、progress7、runner4、Runtime owner helper4、Rust provider4。
前19项复用现有Python unittest；Runtime helper4从实际jobs.rs精确提取新marker区段再调用该小函数。
该提取/compile只写在未来普通测试源码内，本次没有执行它、AST、import或fixture构造。
runner4使用明确的fake Popen边界，未加载或执行原artifact；不是VM/native、真进程终止或设备测试。
progress7用实际pipe验证预留/identity/首错/未返回intent，不能被重标为original owner durable收据。
provider4验证实际serde/config/process_params字符串绑定，不启动process/provider。
所有旧测试原文保留，不写新科学runner，不把mock边界包装成HIA实现实跑。

SOURCE_ONLY之后的次序为：ROOT源审；受权的格式/编译/27普通和指定原回归；原START资格；具体安装身份/管理员opt-in；再另立一次有限实际请求。
这些步骤都尚未执行，本包不提供新科学AUTH，不提高旧profile120s、VM10M或内存门。
现有含VM/native/实际launch的资格应按它们原有限协议单独授权，不能因为清单列名而自动运行。
原serial2失败、前四effect费用、所有原件与VM/native次数UNKNOWN永久保留。
本补丁修复源码可独立成立，但不能由它推断旧worker timeout的实际内部位置或未记录调用次数。

## 7. 版本历史与审阅性质

原七件preview packet9565942351ac8ac46c99314b43c28bcc81782f64保留。
ROOT R1指出隐式flag会影响未选择路径/Mac和普通workload域；最终源改成显式Linux管理员enum。
ROOT R2指出child原继承window截止晚于runner预算min；最终源将同一最终min写入同一账并给child。
作者另补：wall末门采样顺序、native claim在进度I/O后读now、entry intent写后同一截止门。
这些都是源码修正，不冒称已执行验证；进度测试也同步核cap行收费，不把新日志当免费。
所有旧before、完整after、精确patch、普通源码和关键固定依赖均在包内；长原文件沿原模块边界，不靠压行伪装新模块大小。
所有新实际调用和Git ref写入为0。作者静态核对不是独立peer，最终接受以ROOT另行原文为准。

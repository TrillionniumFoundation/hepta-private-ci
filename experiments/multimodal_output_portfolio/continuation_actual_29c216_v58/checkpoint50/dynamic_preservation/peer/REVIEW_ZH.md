# DS deadline-preservation 控制修复独立同行审阅

## 1. 结论

对 frozen MF `6a35228de9839b1cf51a2bf506cbd58ad11b2a3908bcd3ecdefd7600aba6a460`（10535 B）完成八份活跃源 **80964 B** 全文审阅、完整四文件差分及新 Lifetime 审阅后，结论为 **ADMIT_CONDITIONAL_CONTROL_SOURCE_ONLY**。在声明的主线程、同步原调用和注册请求 ABI 范围内，没有发现新的确定必须修复项。

这批准的是可继续独立组装和资格验证的控制源码。它不是完整 DS 后继，不是旧失败变为成功，也不证明新的 DS 图可在原四小时工作和半小时关闭预算内完成。十二例、三十四事件仍是虚拟时钟；源码本身不能关闭真实 signal/I/O、Store typed graph 或完整科学执行的资格缺口。

本审阅未 import/call Lifetime、fixture、checker、Store、项目/helper、模型或 native；未调用 H、Git。执行的只有本地文件、JSON、AST、SHA 与 ZIP 元数据核验。全文原读本、完整冻结 source ZIP 和两 normal/input/review 模板保存在本同行包；旧 source、旧 job 和冻结6a352源码均未修改。

## 2. 范围、身份与证据层次

原 source ZIP 为 193916 B / `e3289fd3a2f7dee73cc20fa9027eb4964b9efc1260672f0c8be12fbe98b12326`，58 payload/59成员全部独立核 local 原字、长度、SHA、CRC、EOF。完整补丁14557 B / `f7cef5ca901b0db15a23fed8f4d5928ec9a1925ec6c95037f79e1db0123005e8`。

全文范围：`source/ds_lifetime.py`、`ds_run.py`、`ds_retention.py`、`ds_resources.py`、`ds_storage_contract.py`，`diagnostic/control_scenarios.py`、`check_control.py`，`controls/RUN_DIAGNOSTIC.py`；全文读取 README、REVIEW、CONTROL_PROOF、FAULT_INJECTION_PLAN、资源合同和四文件 patch。

另外全文读原 H2 keep/call、modal Recorder/codec hooks、gc Capture、NativeClient、DS Recorder 子类、ds_generate、ds_endpoint，以确认原 request→ACK→call 和失败释放顺序。`am_step.release`、`jw_generate.Row.close`、`RetainedView.raw/load_part` 只作明确段落接口审阅，整份原字保全但未将余段算作此次全文科学审核。旧历史原封套作为冻结来源保存；本次未新增远端观察，也没有独立重新获取旧终态。

`METADATA_VERIFICATION.json` 给162项实际元数据关系；包括两个资源/path文件只换任务名字、原 Store 未改方法 AST 相同、CASE_SPEC 与12个 source literal 完全对应、saved checker 只 import json、两normal角色与MF和资源相等。关系数量仅是可复核库存，不是控制正确性的替代论证。

## 3. 请求、耐久 ACK、计算的原顺序

### 3.1 H2 与 Recorder

原 `h2_calls.call` 先 `keep(label+'.request', args/kwargs)`，keep 检查真正 durable/sequence/SHA ACK 后才调用 fn。原 `modal_recording.Recorder.call` 先非退款资源预留，再保存 `label+':request'`，收到 ACK 后才将 operator_entered 置真并调用 fn。失败行、returned 与 retained 计数本来就分离，新补丁没有替换这些原方法。

新 `is_compute_request` 准确涵盖 `.request`、`:request`。Store.snapshot 先经过 preservation 门，注册请求另经过工作门；完整 typed编码、原字写入、readback/compare、comparison记录完成后，在返回 ACK 前再次经过工作门。因此请求保存若跨过 W，第二门先发布关闭状态再抛 WorkExpired，已写 request 仍保留且预算不退款，调用者没有取得计算许可。既有成功 request 的字节存在不等于其科学操作已经进入或完成。

### 3.2 NativeClient

原 worker-start 是 `gc.native_callback`、phase=request、operation=native_worker_start；原命令为 operation=native_numeric。新分类精确接这两个 envelope。原 NativeClient 构造器保持 retain(start request)→before_compute→Popen；命令保持 before_compute→retain(numeric request)→实际IO。慢保存后的 Store 第二门补住原前置 before_compute 与真正发送之间的窗口。

工作关闭后不会新增 QUIT 计算请求。失败清理由原 `abort`→kill/communicate→terminal返回保全完成；它与正常 native 数学命令区分。已开始的 native 操作或 Python/C调用不由标签机制倒退取消，其超时/终止仍依赖原客户端及外层。

### 3.3 失败与释放

`.failure`、`:failed_prefix`、`.return`、`active.release` 和 native returned/failure/terminal envelope 不被误识别为新 request，允许在关闭期限内保留。原 Row.close 对持有的 handle 逐个 release，失败保留且不转为成功；这不是公开服务租约操作。新分类仅覆盖已读原 ABI，并非任意代码的能力沙箱；任何未来无该 request envelope 的直调科学入口仍需独立工作门和源码审阅。

## 4. 一个时钟对象、两个不可混用的门

Lifetime 保存一次 `_close=(D,t,reason)`，D=min(entry+16200,t+1800)。时间与 reason 同一 tuple 发布，后续 begin_close 不重写；`_expired` 仅从false变true。Store 和 ds_run 持有同一对象，不再等最外层 finally 才把 Store 私有 deadline 从 W 改成 D。

工作门的允许域是尚未进入 preservation 且 now<W。关闭门在 WORK 内同样检查 W，首次跨W时先转换再抛错，使当前工作栈展开；后续 preservation 在now<D继续允许已有材料保全，而 work 始终拒绝。`set_phase`、Capture.gate、NativeClient.before_compute 仍是工作门，未被一并放宽为关闭门。

Store.raw、blob、_write、close、完整readback循环改用 preservation；旧 graph、stencil、dense tuple、alias、原词比较和 CAS读回均保留。_write先预留完整名字、文件数、字节，失败不返还。close依然要求完整readback再写INDEX；保留失败的 INCOMPLETE_INDEX 不会制造成功ACK。

这一结构消除了原“外层 signal 已进入关闭期，但内层失败保全仍读旧工作deadline”的因果缺口。它没有减掉完整保全工作；关闭期仍可能不足以读完累计重复图。

## 5. 信号、重入与绝对截止

ds_run.timeout 先设置expired，再 `begin_close(signal_work_limit, work_expired=True)`，安装硬退出handler后才抛 WorkExpired。普通 outer except 在 message/traceback格式化前也先转换。finally只调用同一个begin_close；不能获得新的1800秒。

在声明的主线程模型内，若工作信号在普通begin_close检查和tuple发布之间打断，信号路径发布自己的tuple并在arm之后抛WorkExpired，原被打断路径会展开，不能继续覆盖tuple。若tuple已经发布，重入只重装同一绝对D。关闭handler是os._exit(124)，不可由BaseException吞掉后重启工作。两种信号handler切换和剩余时间重算都在同一主线程，不存在所声明范围之外的后台写线程。

上述论证不适用于未来多线程同时begin_close、吞掉并继续科学计算的自定义signalhandler，或未经审阅的其他调用入口。Python信号处理被长C调用、调度和内核IO延迟时，静态代码不能给硬实时上界；原CPU和外部normal仍是额外有限保护，实际终态必须采集。首次进入关闭后，D固定不代表所有失败原件都必定完成。

`hard_exit` 保留原 owned client kill行为，然后os._exit124。没有启动新进程、跨任务杀进程或租约变化。真实测试还应观察重入和硬退出，而不能只比较虚拟arm列表。

## 6. 外层成功门与原件边界

新增 `CLOSING_CONTROL.json` 明确位置为外层finally、full_readback_completed=false、scientific_success_claimed=false。它能标记控制阶段和当前预算，不能证明原typed图或archive已闭合。

原passed仍要求没有error、work_expired和secondary，完整科学result、typed close、source-after、storage-after和native complete均通过。archive/receipt失败还会压回false。发生工作超时后成功写完失败前缀，不会变成科学成功。旧 job exit124、日志完整和未形成完整科学交付这些状态保持不变。

5个source文件中的ds_resources仅换KEY，ds_storage_contract仅换该KEY的路径；原14400+1800/16200、CPU15300/16200、AS8GiB、evidence48GiB/raw44GiB、所有graph/file帽未增。新增关闭marker使用原metadata预算。

完整DS科学包尚未装配：新Lifetime模块及source inventory/loaded-module allowlist、binding、reader来源、normal namespace、当前505/环境/资源和新增PROCESS字段必须在完整后继中闭合。这个overlay的59成员不能冒充原765件完整科学source。两条delivery normal只针对小控制诊断，不能用于直接启动DS。

## 7. 虚拟诊断与独立保存检查

`control_scenarios.calculate` 用固定整数时钟和未执行的stub计数，覆盖12例34事件、7类保全标签。其signal是函数调用模拟，不是OS发信号；marker明示不是fsync或durableACK。

`check_control.verify` 不导入Lifetime或producer，用独立整数分段关系核每个before/after、首次reason、每次arm、过期后stub零新增、慢请求跨期、exact inventory及明确范围字段。JSON规范比较保留bool/int差异。错误消息只核原类型和有限字符串，不声称逐字可预测OS错误内容。CASE_SPEC全字受MF约束，不能由输入自行替换期望。

诊断外层先全源核，再root审阅和input pin；两个role新目录create-only；文件fsync、目录fsync、全字readback后才记written；ZIP完整CRC/member pin验证。工作30、关闭15、绝对45，normal60，CPU30/40、AS128MiB、一CPU/nice15；raw2MiB、单件1MiB、archive4MiB、总文件16。异常先arm关闭再格式化，未见同类AS-B01窗口。

诊断parse拒显式NaN/Infinity，但没有通用parse_float溢出拒绝器；因此不能称通用finite-JSON验证。当前完整固定fixture、精确clock比较、source/input/root审阅和allow_nan=False结果编码不依赖任意浮点输入，这一范围限制不构成当前12例的必修阻断。

完整H normal/start/status/logs、root review实际字节、source install和两独立进程实际均待根完成。源码计划中的保存结果变异反例尚未运行，也不因checker存在计为已拒绝。

## 8. 后续真实有限控制stub的退出条件

最多8例，每例独立进程且小于45秒，只用冻结Lifetime、真实SIGALRM/SIGXCPU和任务自有小目录。工作/关闭的固定常量保持；可将entry放在真实monotonic的既定过去位置，观察靠近W或T的边界，不能把虚拟时钟加速结果称为实际四小时运行。

至少观察：信号先转换再展开；慢请求在ACK前跨W；普通错误的保全阻塞在同一D硬退出；内层捕获异常不能吞掉关闭；真实文件/目录fsync与整字节回读；注入I/O错误不发ACK、预留不退款；entry已写comparison缺失不升级成功；重复begin_close和信号重入不延长D。保留每个case的完整事件、文件、stdout/stderr、预期与实际exit、source-before/after及失败前缀。

控制stub不得导入Store、NumPy、模型、target、codec或native，不得声称真实DS retained图通过。其独立源码和可执行normal由后续另包给root审，不运行本轮冻结科学包，不改旧失败。

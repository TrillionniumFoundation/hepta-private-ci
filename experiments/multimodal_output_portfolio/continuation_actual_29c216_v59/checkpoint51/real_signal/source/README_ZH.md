# DS 真实信号控制 stub：严格保存关系 v1r1

本包是独立源码后继，所有安装、capture、saved actual 均为 null，root flags 仍为 false。旧 4a09 原版因 RS-B01 / RS-B02 保持 HOLD；该 HOLD 是静态审查结论，不是曾执行本包或原 DS 后得到的失败。旧完整源码 ZIP 和完整同行包在 delivery 保全，旧改动文件前像和原 MF 在本包 provenance 保全。

## 1. 不变的被测问题

`subject/ds_lifetime.py` 完整 5,971 B / `80f8af4766e3dc09358f1a31a20fa2cfa1c86b80c99aa367179ff30b087e9e7f`，`case_child.py`、CASE_SPEC 和 RESOURCE_CONTRACT 全部逐字继承。八个案例、真实 signal/小文件调用、trace 行 90、原 14400 / 1800 / 16200 秒时钟，以及原资源上限均不变。

八个案例依次为：正常请求耐久 ACK 后进入唯一无计算 stub；实际工作信号先 arm 再 unwind；慢请求已保存但跨工作门后拒绝 ACK；普通错误关闭中阻塞导致硬退出；BaseException 循环中的不可捕获硬退出；关闭 fd 后真实 fsync/EBADF；ENTRY 已写而 comparison 对无效 fd 写失败；精确发布行被真实信号打断后重复 arm 保持第一 deadline/reason。

这里没有原 DS Store、typed encoder、模型、native worker、target、codec 或训练调用。过去 entry 配合真实 monotonic 使固定边界在约一秒到达；它不证明四小时性能或大图保全。硬退出只能保留此前已 fsync 的前缀，不保证任何外层硬截止后还有最终 ZIP 或 receipt。手工未 ACK 文件即使后来能读全，也不被解释为已完成当时的耐久屏障。

## 2. 两组修复

### RS-B01：严格类型和完整 schema

新增 `stub_io.exact` 只作 JSON 类型保持比较：字典完整键集、列表完整长度、标量原类型均须一致。布尔值不得与 0 / 1 互换，unsupported 类型拒绝。原 duplicate-key、NaN / Infinity、1e999 有限解析门不变。

capture 的 root review 改用该比较；review 路径和实际 `sys.executable` 固定到新 normal 中的路径与 `/usr/bin/python3`。当前源码前后比较也按同类型完整对象处理。

saved 对所有 review/admission/receipt 布尔标志、零调用数、exit、PID、sequence、errno、reservation/ACK/stub 计数、pin bytes、八字段 token 和资源整数分别作严格类型与范围检查。时间只在声明的 clock 字段允许有限 int/float，排除 bool。root actual admission 是由根另行完整核过实际 H 生命周期后提供的原件，本 checker 不代根生成批准，也不称自己读取了 H 全部日志页。

### RS-B02：完整保存原件关系

读取器按独立固定清单核成功 capture 的全部 67 个 ZIP 成员及 66 条 FILE_INDEX。标准库写出的 STORED、单盘普通 ZIP 的 local/central 长度、CRC、成员顺序、EOCD 末尾及完整 EOF 都核对；有缺件、额外失败件、重复成员、未知事件或额外成功前缀即拒绝。两个预注册 exit 124 的有限前缀有自己的精确文件集合，不是放行外层失败的例外。

原 ROOT_REVIEW 全字 SHA 接回外层 REQUEST.review_sha；完整外层请求路径、source identity 与正常请求固定值相等。八份 child REQUEST 的 case、argv、解释器、选项、source/output、subject SHA、25 秒 parent deadline 和 2 秒 kill/reap 全部逐项相等。

SOURCE_BEFORE、SOURCE_AFTER 的每个字段、文件集合、完整 pin、八字段 token 同时接当前完整 source_snapshot 和 frozen MF；原 MF、subject、CASE_SPEC 原字单独核。保留源码当前 before/after 门，不用两份相同但不完整的保存摘要替代完整源码。

每一 request_durable、entry_durable、preserved 事件中的 pin 直接接对应原字 body。REQUEST、ENTRY、UNACKED_REQUEST 的完整字节常量逐字核；NORMAL、FAILURE、ERROR_HEADER、REENTRANT 的完整 JSON 字段和类型核固定语义；finish / CASE_RESULT / 所有保存 state 完整相等。按原案例核恰好这些事件、顺序与字段，不只搜索某个成功标签。

全部 stdout/stderr 原字和 pin 均读取。六个 exit 0 案例必须且仅有一条对应 case 的完成 JSON，stderr 为空；两个 exit 124 案例两流按原 source 均为空。八个 PID 独立、真实 exit 和完整捕获范围核过后，才形成 saved 控制关系结论。

## 3. 完整八案集合

| 例 | `files/` 内恰好这些原件 | 结束边界 |
|---|---|---|
| 0 | EVENTS、REQUEST.bytes、NORMAL、CASE_RESULT | ACK=1、stub=1、reservation=1，exit 0 |
| 1 | EVENTS、FAILURE、CASE_RESULT | WorkExpired、ACK/stub/reservation 均 0，exit 0 |
| 2 | EVENTS、REQUEST.bytes、FAILURE、CASE_RESULT | reservation=1、ACK/stub=0，exit 0 |
| 3 | EVENTS、ERROR_HEADER | OSError/EIO 原 header 后阻塞，exit 124 |
| 4 | EVENTS | 进入捕获循环的原前缀，exit 124 |
| 5 | EVENTS、UNACKED_REQUEST.bytes、FAILURE、CASE_RESULT | EBADF=9、未 ACK、reservation 不退款，exit 0 |
| 6 | EVENTS、ENTRY.bytes、FAILURE、CASE_RESULT | comparison reserved=1、无 comparison 原件、无 ACK，exit 0 |
| 7 | EVENTS、REENTRANT、CASE_RESULT | 两次 arm 同 end，首 signal reason，exit 0 |

表中 JSON 名称的完整 `.json` 后缀及精确事件序列在 `CHECK_SAVED.py::CASES` 与保存的独立同行 SUCCESSOR_CHECKLIST 中。每个 case 根还必须且仅有 REQUEST、CAPTURE 和两份完整流。成功集合不含 FAILED_PREFIX 或 UNEXPECTED_FAILURE；真实失败仍由父控制器保留已有原件，不会被新 checker 改写成通过。

## 4. 正式入口与实际边界

新 task/root/key：`ndu-ds-real-signal-control-29c21622-v1r1`，位于 ROG `/home/qian-qi/HeptaRuntimeTasks/`。外部 installer 只新建该根；原完整 4a09 根不改、不覆写。

`NORMAL_INSTALL_SOURCE.future.json` 是源码安装。capture normal 只待根补 root review 的原字 SHA；saved normal 只待根补 SAVED_INPUT 的原字 SHA。源内三模板 MF 为 null，delivery 模板填本次 MF；root source flags 和 actual flags 保持 false。所有 raw descriptors 的 actual bytes/SHA 仍由未来真实收集填写。

saved 不 import subject、不启动 child、不发信号、不重演 fsync，也不运行项目 helper。它核保存的原件关系；过去真正调用过哪些 OS 操作，仍依赖完整源码、actual request/start/status/full logs 和根签署的独立 lifecycle 准入。完整 receipt 放在 capture ZIP 之外，避免自摘要；根必须单独保存原字并接 stdout。

## 5. 资源与失败

资源合同原字不变。安装 work 60 + close 15 / absolute 75，normal 90；capture work 225 + close 15 / absolute 240，normal 270，CPU 30/45、AS 256 MiB；八个 child 顺序执行，每个 parent deadline 25、kill/reap 2、CPU 3/5、AS 128 MiB，实际完整 capture elapsed 必须小于 45。saved work 30 + close 15 / absolute 45，normal 60、CPU 25/35、AS 256 MiB。全部单 CPU / nice 15。

非退款 raw Writer 规划仍为 44,597,248 B；唯一 capture ZIP 上限 10 MiB，source 展开最多 1 MiB / 32 payload，saved 输出最多 4 MiB。总逻辑规划仍低于 64 MiB；不声称物理 blocks、外部 H 日志或额外运输副本自动计入。成功 capture 的 raw 输入最多 8 MiB，FILE_INDEX 额外最多 1 MiB。新来源文稿只增加 source 内字节，source 仍完整处于原 1 MiB 帽内。

信号超时先装原 hard-close 再 raise，普通异常先 close 再格式化，原硬截止不因新检查延长。所有未知/超帽/不完整原件仍为失败，已有 prefix 保留。固定 67 成员是本注册成功 fixture 的计数，不是任意系统失败后能完整归档的保证。

## 6. 本次验证状态

完成本地纯元数据 AST、完整 source/delivery ZIP、原件 pin/CRC/EOF、独立同行清单对照与精确差分。没有运行任何候选/subject/case/saved function，没有 H、科学、云或 Git 调用。负例修复覆盖表为静态可读的代码对应，不写已运行拒绝结果。新版本仍等待独立后继 peer、根全文审查和分别真实执行。

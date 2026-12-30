# DS real-signal control stub：独立源码同行审阅

## 结论

**HOLD_RS_B01_RS_B02；冻结 4a09 不准入本轮 H 执行。** 五个 active、完整外部安装器、全部三份 future normal 已全文审阅。确定缺口为严格类型门及完整保存关系联接；未发现必须改动原 Lifetime、八个受控案例含义或资源常量的问题。修复须使用独立 v1r1 namespace，并保留旧源和本报告。

本轮没有运行 subject、case、capture、saved checker、安装器、项目、H 或 Git。完成的是源码阅读与125项纯字节／AST／JSON／ZIP／normal／资源整数元数据关系。source admission 与 actual 完全分开。

## 1. 精确身份及覆盖

源：runtime_hia/dynamic_share_real_signal_stub_v1。

- MF：2065 B / 4a09a20255045fe90fd7ce18ff9b9569b3c35cff67d34d9bb8ae9f257f3d1b5c。
- SOURCE_ORIGINALS.zip：58814 B / 7ddf90c5f4e556f962bdf4b5d422f9ab19c39a47dff7a21233595ebec5638469，12 payload＋MF，共13成员，展开57306 B。
- 作者完整delivery ZIP：72202 B / 8991af73de9f05b5c3f77a06894e606f13be4d736f5c3ce462da24c88aa471a5，共14成员。这不是上面的源码ZIP。

| 全文实现 | bytes | SHA256 |
|---|---:|---|
| RUN_STUBS.py | 10355 | 0471acf906f6fee129af47797eebc2619b60bee029c68420de7681cef21278b8 |
| case_child.py | 9660 | 1bb343c1b51ccc8f8d5ea5b7a3f806cde542a284ee024d417e855ffa5097a0e0 |
| CHECK_SAVED.py | 14163 | 47c38b1e1b8a43ae428c57bbc16fdb9b001d20b3de7798c523fff6244db801fb |
| stub_io.py | 4331 | bbc2e8c2e8f024030884afdfd5ec8a72041215228656ad5d68b84695db424d72 |
| subject/ds_lifetime.py | 5971 | 80f8af4766e3dc09358f1a31a20fa2cfa1c86b80c99aa367179ff30b087e9e7f |
| 外部 INSTALL_SOURCE.py | 6061 | 56890e334814c6596689a860c56173c2a6a6bda4d4b524eef17c23a2a40afb7b |

五active合44480 B，另加6061 B安装器。ACTIVE_SOURCE_VIEW的44586 B含拼接标记，不混作代码长度。README、CASE_SPEC、RESOURCE_CONTRACT、manifest、三个normal及root/input模板均已读；normal内inline code和base64 stdin逐字接回原安装器与源码ZIP。全部原件已复制并逐项稳定token/SHA核验；完整ZIP所有成员CRC/EOF/SHA均核同。

subject与已保存6a35228父MF中source/ds_lifetime.py项及全文原字相等。父MF10535 B / 6a35228de9839b1cf51a2bf506cbd58ad11b2a3908bcd3ecdefd7600aba6a460。本轮仅核该成员的来源和完整subject，不把父整包算作重新全文审阅。

## 2. RS-B01：严格类型门缺失

RUN_STUBS.py:45–47以普通dict不等核root review；CHECK_SAVED.py:132以普通dict相等核root actual admission。Python普通相等会接受JSON整数1/0替代True/False，因此这不是声明的exact root flag门。

CHECK_SAVED.py:38、74、85、89等还对DS零调用、acks、stub_entries、reserved等使用裸数值相等，没有先要求type is int。部分exit/PID/sequence已有严格类型，不意味着其余字段也已覆盖。

最小后继须统一以下有限schema：

1. 所有bool字段必须type is bool，再核对应True/False；root flags不允许truthiness、0/1替代。
2. count、bytes、exit、PID、errno、sequence、token整数、资源整数先type is int、排除bool，再核注册有限范围和值。
3. 时间允许声明的int/float时仍排除bool并核finite；不能把时间规则复制给计数。原parser已拒绝重复键、非有限常量和1e999溢出，应原样保留。
4. 精确字典键集、容器类型、字符串和null分支一起核。不要使用default=str、int()强转或仅数值相等掩盖问题。
5. root review和actual模板仍保持false/null；peer不代root批准。

这是静读已确定的类型漏洞；没有执行候选或变异。

## 3. RS-B02：完整ZIP不能替代缺少的语义联接

### 3.1 root review与八份REQUEST

capture保存了ROOT_REVIEW.original.json和八份cases/xx/REQUEST.json，但verify完全不读取它们。外层REQUEST只核source_sha，没有接review原字／review_sha、固定output和case真实argv。因此归档虽完整，却缺少独立来源关系。

后继必须：

- 原字保留root review，并将其全SHA接回外层REQUEST.review_sha；完整schema、strict flags、source、review/output路径与已注册normal接合。
- 八份child REQUEST按固定顺序、唯一case、原argv全部参数、解释器/source/output路径、subject SHA、25秒deadline及2秒kill/reap逐项严格比较。
- 外层H的normal/start/status/full logs仍由单独root actual admission准入；不能把新增request检查冒称直接核过H全页。

### 3.2 source snapshot

verify:31–36只比SOURCE_BEFORE与AFTER相同及MF SHA、保存的MF/subject/spec原字。before.files完整键集／每项pin没有接frozen MF.files和当前source_snapshot；manifest完整pin/token也未逐项对应。

后继必须核before/after所有结构与字段严格相等、files恰为MF.files、每项bytes/SHA同时接MF与当前source、manifest完整pin、全部token的真实类型及固定对象身份。当前source自身before/after门保留。不能仅核subject/spec而遗漏capture、child、saved与I/O源码。

### 3.3 event与实际body

request_durable、entry_durable、preserved事件的pin/name未联接对应完整body。FAILURE.json、ERROR_HEADER.json、NORMAL.json、REENTRANT.json中的多个原件未被读取；UNACKED_REQUEST.bytes也没有要求存在。

例如在一个ZIP/FILE_INDEX自洽的假设输入中，删除例1/2/5/6的FAILURE.json或例3的ERROR_HEADER.json后，现有对应分支仍只看事件名和少数字段，不会独立发现缺件。这是源码路径结论，不是声称实际发生过，也未运行这样的变异。

后继须将每个pin-bearing event接到固定合法name及完整body的bytes/SHA；固定request/ENTRY原字须相等；preserved JSON须核完整schema、类型、case特定值及其与finish/CASE_RESULT关系。全ZIP SHA/CRC说明字节完整，不等于这些关系正确。

saved不能重新测量过去的fsync；它核保存关系，真实操作解释依赖被审源和实际lifecycle。这一范围应保留。

## 4. 完整v1r1逐例检查清单

每个cases/xx根必须且仅有REQUEST.json、CAPTURE.json、stdout.original.bin、stderr.original.bin和files/内注册文件；以下为files/准确集合。

| 例 | 必需且仅允许的files | 关系 |
|---|---|---|
| 0 normal_ack_then_stub | EVENTS.jsonl, REQUEST.bytes, NORMAL.json, CASE_RESULT.json | reserve→durable→ACK→唯一stub；NORMAL/finish/result的1/1完整相等 |
| 1 signal_before_unwind | EVENTS.jsonl, FAILURE.json, CASE_RESULT.json | close arm先于caught signal；WorkExpired原件、保全与work_denied |
| 2 slow_request_cooperative | EVENTS.jsonl, REQUEST.bytes, FAILURE.json, CASE_RESULT.json | 原请求完整，reserved1/ACK0/stub0，cooperative reason与失败原件 |
| 3 ordinary_error_blocked_close | EVENTS.jsonl, ERROR_HEADER.json | OSError/EIO完整header及durable事件先于blocking；exit124，无finish/result |
| 4 hard_close_not_catchable | EVENTS.jsonl | catch-loop前缀、exit124，无catch-observed/finish/result |
| 5 file_fsync_failure | EVENTS.jsonl, UNACKED_REQUEST.bytes, FAILURE.json, CASE_RESULT.json | 完整手工原件，EBADF9，reserved1/ACK0，durable_ACK=false、reservation_refunded=false |
| 6 entry_without_comparison | EVENTS.jsonl, ENTRY.bytes, FAILURE.json, CASE_RESULT.json | ENTRY原字与eventpin，comparison_reserved1、EBADF，禁止COMPARISON，失败记录全联接 |
| 7 signal_during_close_publication | EVENTS.jsonl, REENTRANT.json, CASE_RESULT.json | 固定trace行signal，至少原两arm同end，首reason=signal_work_limit，三个state全相等 |

事件序列应按实际原源有限顺序核，包含所有事件字段；不能接受未知事件替代、错序或任意重复。正常child stdout的唯一完成JSON必须接同case，stderr保持原合同空流；hard-exit两例完整实际空流／前缀保留。流首先核全bytes/SHA，不只看解析摘要。

成功saved应拒绝FAILED_PREFIX、UNEXPECTED_FAILURE、额外case、缺原件及不一致文件集。capture失败的原始prefix仍全保留，但不按成功集合授予资格。两hard-close例的注册前缀不是外层capture/saved timeout的通行证。

完整机器清单另存SUCCESSOR_CHECKLIST.json。它只是待实现要求，不含actual或已运行负例。

## 5. 已读信号、时钟、所有权

原14400/1800/16200不改；真实monotonic配过去entry使工作边界约1秒、硬关闭约1.5秒。这不是4小时性能资格。

work_signal先begin_close／arm，再抛WorkExpired；arm注册SIGALRM/SIGXCPU的os._exit(124)硬handler，timer使用原绝对end。subject首次_close tuple不允许后续延长；例7在精确原第90行发送真实SIGALRM，并在异常回到外层后核首reason/end。这里只覆盖一个固定调度点，不覆盖任意信号交错。

例3阻塞是明示sleep；例5真正写入小文件后关fd再fsync形成EBADF；例6对-1执行write。这些是受控系统调用故障，不是自然磁盘失败、真实Store/CAS或大图保全资格。未ACK文件不会因为后来能读回就被称已耐久。

父顺序创建八个新session child，stdin DEVNULL，持有具体Popen后仅kill该owned process group；没有扫描/终止外部进程。parent SIGKILL的-9不能等于预期124。硬close只能保证此前已fsync前缀，最终receipt/ZIP不保证存在；源码对此有明确限制。

## 6. 资源、失败与安装

| 阶段 | work+close/absolute秒 | CPU软/硬秒 | AS | H封套 |
|---|---|---|---|---|
| installer | 60+15/75 | 30/45 | 128MiB | 90秒/256MiB |
| capture父 | 225+15/240 | 30/45 | 256MiB | 270秒/512MiB |
| 每child | parent25，kill/reap2 | 3/5 | 128MiB | 无单独H |
| saved | 30+15/45 | 25/35 | 256MiB | 60秒/512MiB |

全部一CPU、nice至少15。父/saved/installer的work signal先arm原close再raise，外层普通异常先arm再format；没有重现一次性alarm耗尽后无限unwind的已知模式。子进程计时／前缀和源门仍要实际执行后才可资格。

Writer在写前消耗名字/byte预算，失败不退款；O_EXCL、owned regular单链接、完整EOF和token读回存在。失败raw逻辑总帽=32MiB+8MiB+8×(256+64+4)KiB=44,597,248B。再加10MiB ZIP、1MiB source、4MiB saved，低于64MiB逻辑规划。不是物理块/配额充分性；外部H日志和运输副本另计。

成功ZIP要求raw≤8MiB/400文件、FILE_INDEX≤1MiB、STORED；文件先读全pin/token，写档时再次核同，完成后fsync和所有member CRC/EOF/SHA。RLIMIT_FSIZE10MiB同样约束异常close写同一fd；不丢原件把超帽假成成功。receipt在档外避免自摘要，root须原字另外收集并接stdout。

installer固定13-member完整ZIP/MF，全部解码后AST、不import候选；新canonical task root，已有对象拒绝；O_EXCL、0444、fsync目录、完整readback及终末名集/owner/nlink/mode。完整inline6061B和stdin78486B已核，不存在超过1MiB输入问题。安装成功仍不等于控制或saved通过。

三normal固定rog、/usr/bin/python3、-I/-B/-u、精确root/cwd及不同install/capture/saved key；capture/saved未知review/input SHA保持null。源模板MF为null，delivery模板填最终MF，flags全部false；不是已批准可直接派发的actual请求。

## 7. 允许的最小后继和未执行边界

最小v1r1只应加入RS-B01严格schema、RS-B02完整来源/事件/文件联接，以及自己的新root/key/MF/normal/文稿。保留5971B subject、八case含义、注入点、原请求常量、全部时间/CPU/AS/磁盘帽。任何额外行为修改必须明确列差分与理由；不能藏在namespace替换。

保存4a09完整源、此HOLD、完整exact diff、新改动全文和所有新pin；flags不代填。无需新造复杂宿主、扩大H reader范围或重做旧DS。

125项metadata检查结果在METADATA_VERIFICATION.json；它们不是case或信号测试。首次父MF元数据读取曾误按dict读取实际list并以AttributeError结束，随后按真实schema完整更正；未把该失败算通过，未调用项目函数。当前source实际未运行、actual=null、root_review=null。完整原读集归档可复核，等待新版本后独立增量同行。


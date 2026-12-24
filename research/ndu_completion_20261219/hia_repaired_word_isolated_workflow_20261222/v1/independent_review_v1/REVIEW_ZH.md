# HIA 隔离 word 流程：独立静态审阅

## 结论与绑定

本轮完整审阅冻结 workflow 的 19 件文件，含 6 个 Python 模块、固定 35 步 FLOW、全部请求模板和说明。未发现需要修改该版本的确定阻断问题。此结论允许 Root 继续其既定的实际 metadata 与 12＋4 流程；它不是这些流程已经通过的证明。

审阅根为 /home/qian-qi/.cache/ndu-hia-repaired-word-isolated-workflow-282018167c22-v1。
SOURCE_MANIFEST.json 为 4,273 B，SHA256 b731e7e2ed92112298687affec08817c3f250c746c7cc9ba4ba2fde1501df629。
SOURCE_BINDINGS.json 为 2,361 B，SHA256 13e735c811fc548e766881aef3d73993c3f2fb470e49fe0900d2eadbe1666d37。

19 件共 103,138 B，首末两次完整 UTF-8 读回逐字相等，且与各 SHA256 相等；不是只看文件名或 Git HEAD。另读取 17 件继承/helper/固定 Hepta 支持源共 601,994 B；这些支持文件的最后完整文件 SHA 与已读全文一致。其范围有别：2 个 helper 全文审阅，其余较大的父模块核了下文明确列出的完整相关函数，不声称逐行审过整个 4453 件父树。完整路径、字节、SHA 和读取版本见 READ_IDENTITIES.json。

本轮没有导入候选、执行 AST、probe、worker、测试、VM、Native、SMT、模型、梯度、LP、云任务或 Git。报告写入只保存已形成的文字和身份，不运行被审程序。原 x230 UNKNOWN 和旧 negative_u64 失败均不变。

## 一、真实接口与依赖身份

1. run_once.py、worker_entry.py、runtime_probe.py 的源目录成员门一致，恰为 FLOW 和 6 个 Python；拒绝额外源/缓存成员和直接符号链接。start() 先核 Root 绑定的 SOURCE_BINDINGS 全字节，再核其 10 个直接输入及 V3 原 20 项输入/工具，后续 source_after() 使用 V3 单链接普通文件完整读取门。[source_v1/{run_once,worker_entry,runtime_probe,entry_common}.py；V3 preparation_v1/byte_inputs.py]

2. worker_entry 只选择固定树中的 hepta.hia_agent_worker 普通 manifest/request 两个模式；实际普通 worker 的 _reference_run 使用完整 request、profile、catalog 关联和期望 worker/backend/catalog 身份。环境只放 PATH、LC_ALL 和独立 TMPDIR，不选择原 native-helper/selfhost/worker-report/request/journal 等管理员 owner。正例 profile 由实际 describe 的 manifest 取得，并要求 direct-linux-x86_64、v8、self_hosted=false。没有沿用旧 x230 的实例、operation 或 context。[worker_entry.py；run_once.py Driver/main；固定树 hepta/hia_agent_worker.py _run/_reference_run]

3. probe 从 sysconfig site 和最多一个 Root 预先明确的既存 site 读取 metadata。它不导入 Z3；同 site 的重复 z3-solver distribution 不被字典折叠，必须唯一且为 4.15.4.0。随后完整枚举并绑定包、dist-info、已有 pyc、唯一 libz3.so、Python 与 /usr/bin/ld 的实际解析文件。普通文件、单硬链接、目录链接、文件数/大小和时限均有门。[runtime_probe.py；entry_common.py dependency_files；byte_inputs.py file_identity]

4. probe 的 Python binding hash 字节拼接与固定 hepta/hia_safe_core.py _solver_identity 一致：按顶层 *.py 名字排序，文件名、NUL、原字节、NUL。实际 proof 时还要求 solver.version=4.15.4、binding_sha256 和 library_sha256 与 probe 相等；没有用 distribution metadata 冒充真实 solver 运行身份。[runtime_probe.py；run_once.py actual_machine；固定树 hepta/hia_safe_core.py _solver_identity]

5. actual linker 的 mode/path/SHA 和每 build 的 2 条命令在 build_identity 检查；服务 _compile 明确 linker="ld" 并打开 parent_death_guard。固定 GNU ld 路径下确为 --version 和一次 link。编码重构取得的 native_build 同样计入第 6 份 build，不把 deterministic bytes equality 当作 lowering refinement。[run_once.py build_identity；固定 service _compile；hia_program_native.py compile_program_machine]

6. 普通 runner 仍以 -B -E -s -m 启动，而非 -S；Python startup/stdlib、ELF loader、libc、内核为已声明宿主假设。当前 probe 原件和真实 H 终态尚待 Root 绑定，不能从本审阅推定依赖已取得，亦不把实际安装身份称为官方 wheel 来源认证。[PROTOCOL §2–3；runtime_probe.py 输出范围]

## 二、进程归属、失败与输出保留

7. 外层 Driver 的 pid 由当前 Popen 产生，start_new_session=True；流使用非阻塞读取，并分别记 observed/retained bytes 和完整 SHA。失败路径保留 first_error、cleanup_error、原 argv/stdin、已留 stdout/stderr 及 receipt；仅 child0、双 EOF、wait 返回、leader ECHILD、group absence、无首错/清理错才能返回通过。失败的 command 即使未进入 Driver.commands，独立 .receipt.json 和原流仍留在新 run 目录，最终库存会包含它们。[V3 preparation_v1/owned_command.py run；run_once.py Driver.child/收尾]

8. 内层普通 runner 独立建立 session，Linux prctl 设置父死亡 SIGKILL 并立即核 PPID，设置 AS/CPU/core/file 大小限制。stdout/stderr 由真实 communicate 取得，之后记录 group absence，供 ProcessOutputJournal 保存。四份最终输出 receipt 还要求 pipes_drained=true、returncode=0、timed_out=false、first_error=null。[固定树 hepta/hia_agent_runner.py _child_setup/_run_native_batch；hia_agent_process_output.py]

9. 外层 leader ECHILD 与 process-group absent 只覆盖该外层实际 worker 的有限归属观察；它不证明服务在未知终态前启动的所有后继已完成。源码不会在这样的失败后自动重试、adopt、release、rollback 或换 key。成功还须四份真实内层 receipt；报告明确保留这个范围，不能以外层 H0 单独宣称 Native 完成。[PROTOCOL §5；run_once.py；flowlib.py positive_measurements]

10. positive_measurements 要求每个 baseline/candidate × reference/native 的 report、12 条 observation、warmup=0、repetitions=1；Native 各 12 measured_calls，零计划 trap，逐行 exact word 值一致。4 个 capture ordinal 必须是 0..3 内的不同整数，receipt 绑定同一 context、baseline、candidate 及实际 phase/subject；8 份原流逐件长度和 SHA 与 receipt、run 字段一致。空 stderr 也是完整原件，不回填旧缺失流。[flowlib.py positive_measurements]

11. artifact 只经正常 hia_read，响应关联工具、request/profile/catalog/worker/backend；每页匹配完整 artifact ref，cursor 不循环，最终完整 SHA 匹配。支持 UTF-8 页边界和 base64，不通过局部内容拼出缺失原件。保存的实际 SQLite 仍完整留存，额外导出 costs/requests/budgets。[flowlib.py envelope/report；run_once.py Driver.read_bytes；固定 service _hia_read]

12. 普通 journal 在每次 worker service.close 后关闭。末尾观察要求不存在非空 WAL/journal、只读 immutable SQLite、读前后 db SHA 相等。请求数 36 来自 35 个固定有 key effect 加 1 个 describe；hia_read 无 key 但仍各记一条 cost，因此 costs = actual_worker_commands - 1（扣唯一 installation manifest）。5 个 context、5 个 owner 已关闭 budget、0 slot/version/lease 保持一致。[store_observation.py；固定 service _reference_call；固定 store close]

## 三、四个负例的精确性

本轮已把 FLOW 内五份 workload 的完整 UTF-8 字符串与 V3 原 fixtures 逐字比较，全部相等；没有经 JavaScript Number 重新编码大 u64。

| fixture | 值与来源 | 为什么能通过 workload 形状、却必须被 ABI 门拒绝 |
| --- | --- | --- |
| negative_u64 | 原字面量 -1 | 无界 schema integer 可进入，u64 合法范围排除负数 |
| above_u64_max | 原字面量 18446744073709551616 | schema 没有 u64 范围收窄，真实 u64 上界为 2^64-1 |
| floating_number | 原字面量 0.0 | 当前 JSON-Schema validator 的 integer 接受有限整值 float；不转换原类型。scalar_value_valid 必须 type(value) is int，因此实际 ABI 拒绝 |
| boolean_as_integer | 原字面量 true | workload 明确允许 boolean；u64 不能借 bool 的 int 子类关系通过 type(value) is int |

依据为固定 hepta/hia_agent_contract.py validate 与 SCALAR_WORKLOAD_SCHEMA、hia_opcodes.py scalar_value_valid、hia_agent_buffers.py validate_arguments/validate_cases。这里特别核了 0.0，不能误读 schema 的 integer 形状为 Python 严格 int。

13. 固定修复 service _hia_evaluate 在读取两个真实 native artifact/build/所需 core receipt 和 workload 后，先对 baseline/candidate 的真实 signatures 调用 validate_cases；这位于 ProcessOutputJournal 创建、reference 批次以及 native budget claim 之前。因而这四个负例预期的 E_HIA_ARGUMENTS 来自正确位置，不是编译/上下文/模型错误。[固定 service 3066 起完整 evaluate 前置块]

14. flowlib.step_result 对每个负例逐字要求 rejected、E_HIA_ARGUMENTS、admission、原 message、retry_action=correct_input、details_artifact=None 且没有 result。此前 context/core/emit 仍须完成；结束后四负 context used_native_ns="0"。不把 earlier schema rejection、completed/incorrect、timeout 或 UNKNOWN 记为 PASS。[FLOW；flowlib.py step_result；store_observation.py]

15. 零 native budget 仅是 journal 观察；没有把它单独用作所有进程都没启动的通用监视证明。前置拒绝结论同时依赖被冻结并核读的 service 调用顺序。[PROTOCOL §4–5；store_observation.py interpretation]

## 四、资源与科学范围

16. metadata 请求固定 90 s / 512 MiB / CPU100，内部 60 s；workflow 请求固定 660 s / 1 GiB / CPU200，内部 600 s。每个 worker 上限 min(剩余总限,180 s)，原 owner 清理另有 5 s；所有这些为已有请求/合作检查与外层 H 限额，不能称单次 OS I/O 的实时硬截止。[请求模板；runtime_probe.py；run_once.py；owned_command.py]

17. workflow 起始要求 1 GiB 可用空间。输出 256 MiB 是每秒、每步骤和终态的实际字节采样门；stdout/stderr 为每 worker 2 MiB/1 MiB 留存限额。内层 operation 的 stdout 2 MiB/stderr 65,536 B 同样只是 cumulative retained bytes，不控制 communicate() 峰值内存；外层 H 的 1 GiB 仍独立限制进程组。[PROTOCOL §3/5；owned_command.py；hia_agent_process_output.py]

18. 正常 artifact 读取至多 256 refs、2048 pages、单件 32 MiB、累计 128 MiB。完整计划最多 1 manifest + 1 describe + 35 effect + 2048 read = 2085 worker；代码的 2086 admission cap 为保守上限，不增加计划 effect。超过任何实际门必须失败保留，不能假设预算必足够。[run_once.py Driver]

19. 固定语义工作量为 12 个 logical word cases，成功时 24 reference observations +24 Native measured_calls，5 个 supplied-native SMT obligations，6 份 build/12 条 GNU ld 命令。不是浮点 continuation 运算、共享内存硬件 CAS 或跨 64 word 原子更新；本回归无 Linear MAC 定义，也不能以同一程序 unchanged 的结果声称 NDU 优化收益。[FLOW.planned；flowlib.py；PROTOCOL §4–5]

20. 所有 late source/dependency/whole-tree/disk/deadline 门失败均使实际进程非0或 passed=false。RESULT 是先于完整 OUTPUT_MANIFEST 和最终 stdout/deadline 写入的快照；Root 仍须联合最终 H0、完整持久终态、双 EOF、完整库存与各 receipt 采纳，不能只取 RESULT.passed。[run_once.py main 收尾；DISPATCH_ZH.md]

21. root 既有 materialization RESULT 6,412 B / 764b7787… 和 31 方法 RESULT 7,636 B / 2009421b… 已在本轮实际全文读取；parent_gate 的字段名、source binding、树路径、patched_files 和原子结果结构与这些已保存文件相符。31 方法依然是 Fake 过程/真实临时 store 的资格，不替代本次 Native。原 H 终态由 Root 已报告，本审阅未重复查询该 H。[READ_IDENTITIES.json actual_parent_results_and_fixture_bytes]

## 发布与剩余责任

原 PUBLISH_GROUPS 三组实际文本行数为 A257、B297、C348，均低于500；其计数包括冻结 manifest，未擅自拆改候选。没有为本审阅写新运行系统或更换请求 key。

本轮可交给 Root 的判断是：在完整19件冻结版本、实际既有安装依赖尚待绑定以及声明的宿主信任边界内，未见确定的接口/否定用例/完整流/归属/预算逻辑阻断。metadata 不成功则保持失败；真实12＋4不成功则保持原新失败，绝不以本静审或旧31方法代替。

Root 下一步仍独占真实 probe、actual admission、普通 workflow 与 Git 发布；本代理只提交本报告和可核读取身份。

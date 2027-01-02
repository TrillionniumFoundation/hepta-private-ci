# TRAIN 三臂 guard 消融：独立有界 owner v2

## 1. 目标和冻结身份

本包为新研究任务 wsp-bd719729-guard-relax22-train-v2。原 same12 v5/v6 及其实际成功、失败或不完整结果保持原字，不重放旧身份。本包不使用 Shadow 的后续 warm working-set 加速。

科学核心来自 CI 未挂树 4ad65ac71e579641fe05e1088ac2c416e89ce474，core_v1/ 下保留全部 39 个原交付文件。source/ 的 18 个科学 Python 文件与该树逐字一致；新增 science.py 只转接 run_draft.run。原核心文件名和内部 v1 schema 保留，v2 仅是新的控制与运行身份。

三个固定 arm 顺序为 ORIGINAL379、WRONG22_RELAX、CORRECT22_RELAX。选择规则、22+22 精确 row id、family、完整镜像 pair、原约束行映射、共同目标、所有费用和计数的数学定义见 core_v1/；本 owner 不选择、修改或删除这些原定义。只删除声明的保护约束，384 个 TRAIN 目标和评价行全部保留；不读取 heldout 或 exposed64 数据包。

## 2. 源、输入与实际许可

仅 ROOT 可以实际启动。此源包、任何模板及源码独审都不是 scientific admission。

正常顺序：
1. 从最终源码 ZIP create-only 物化，核 SOURCE_FREEZE 的每个长度和 SHA256、正规相对路径、普通文件模式和完整成员集合。
2. 以新进程调用 source/entry.py --mode metadata，绑定实际 control 和 freeze SHA。该阶段只导入控制器与 stdlib，预载 encodings.cp437 及实际运行所需标准库，不导入 guard_relax22pkg，不调用科学函数。
3. ROOT 核真实外部退出、metadata RESULT、完整 RUNTIME_BEFORE/AFTER/DIFF 与源码后核。由实际模板生成 RUNTIME_EXPECTED.json，只有 ROOT 可将 qualified_by_root 置 true。typing.io/re 只接受原 v6 已固定 CPython typing 源/类/元类/导出身份；不泛化未知模块。
4. ROOT 单独冻结 final source review、真实 metadata SHA、真实 runtime、精确 entry 和外部 timeout 二进制身份，写新 admission。先有这些原件，prepare_local.py 才能 create-only 复制五输入并生成 EXECUTION_CONFIG.json。
5. ROOT 在自己的完整保存外部 stdout/stderr 的有界进程中调用 entry --mode science；新的 config SHA 通过 argv 传入。原 input root、actual_once、artifact root 不得存在；失败不以相同 key 重入。
6. 外部原始工具观察和实际 argv 是执行后独立原件。ROOT_EXTERNAL_REQUEST.json 是事前外层资源/二进制/身份合同，不伪称包含一个自引用的未来 config SHA。实际 argv 必须由 ROOT 在生成 config 后冻结、核对、保全。

精确五输入为 ORIGINAL_STAGE_A.zip、SOURCE_PACKAGE.zip、RUNTIME_EXPECTED.json、FINAL_SOURCE_REVIEW.json、ROOT_ADMISSION.json，总和不超过 4 MiB。原 Stage A ZIP 为 748086 B / 6c747e1ead028d99149c8f07c973f98a334c51864f9c63efcbbf62f9bc74935e。它是已暴露 TRAIN 来源，绝不称独立盲测。SOURCE_PACKAGE.zip 的全部成员必须恰等于新 freeze.files 加 SOURCE_FREEZE.json，单包不超过 1 MiB、解压不超过 3 MiB、普通文件 S_IFREG|0600。五输入逐字前后核；没有 baseline-score 或 exposed 输入。

## 3. 完整科学成本与可比较条件

共同构造一次。三个 arm 各新起原 a0、空 working set，精确 QP 各最多 64 轮，总最多 192 轮；最多三份独立 KKT/LDL 检验。每臂使用原相同 63 个正 tau 加一次原字 fallback 的 F32 链，不能据质量改字段。先封存三个字段和全部 arm 状态，再计算 anchor+3 fields 共 1536 个 TRAIN 条件精确分数区间；该工作不是 C.score，C.score=0 不表示无计算。原核心的所有细分计数与 300000000 次 tracked rational operation 总门保持。

独立 KKT 证明的是该臂连续供给域上的唯一 QP 最小值，不是 F32 全局最优、分类最优或金融效用最优。原379控制的三个新求解是本实验的明确新增费用，不冒复用旧 DIRECT 结果。保留所有原379的端点与最终字段 slack，用于说明究竟改了哪个合同。

若一臂触发有限迭代、循环、时间或有理位宽门，保存真实不完整状态和原 current 字节 fallback，继续原声明的其他臂仅在同一总预算内。科学结果若三臂未全部完成为 INCOMPLETE_NOT_COMPARABLE。worker 先保存 RESULT，再要求 all_three_optimizer_paths_completed=true 和 comparison_status=COMPLETED_TRAIN_ONLY；否则整体退出非0。不能用 fallback 冒作该臂优化结果。

Root 已报告原 same12 DIRECT 一次 26.3424 秒/28 轮、BP 达240秒门且不完整；这只是资源设计的历史上下文，非本作者重测，也不保证新三臂能完成。此包不扩大旧 owner 的总上限。

## 4. 资源与生命周期

| 范围 | 固定门 |
| --- | --- |
| 真实外部 owner | GNU timeout 成功上限 600 秒，额外 1 秒强制清理；二进制实际 SHA 单独绑定 |
| 内部 owner | 成功 540 秒，570 秒直接退出触发；CPU 20/22 秒，AS 256 MiB |
| 唯一 fresh worker | 工作 515 秒，首次退出观察 525 秒；CPU 480/488 秒，AS 512 MiB |
| CPU/优先级 | 继承允许集合中固定一个 CPU，nice 至少15；单 Python thread |
| 共享构造 | 30 wall / 30 CPU 秒 / 20000000 tracked rational operations |
| 每臂 | 150 wall / 140 CPU 秒 / 90000000 tracked rational operations |
| 共同最终读数 | 30 wall / 20 CPU 秒 / 10000000 tracked rational operations |
| 日志/文件 | 每 stdout、stderr 1 MiB；普通单文件4 MiB、科学文件3 MiB |
| 科学原件 | 20 MiB / 480 files / 20000 journal events |
| 完整 run | 23 MiB / 512 files，含其 manifest 复核 |
| 归档 | 原始来源27 MiB，8个 ZIP_STORED 分片各最多3932160 B，summary最多1 MiB，总32 MiB |

阶段配额不互借；逐式 tracked operations 有界并不声称覆盖全部解释器指令。CPU 是各新进程的 RLIMIT，不冒容器 aggregate cgroup 实测。外部预算包含入口、控制与收尾；worker 计时包含它自己的绑定、输入核对、runtime核对与任务 import。若资源门发生，保留失败，不自动续期。

父进程在 Popen 至 CHILD 登记期间屏蔽 ALRM/XCPU/TERM；worker 启动后先装直接退出处理器和资源限制再解屏蔽。父进程只在新 child 已 fork/登记后降低自身 CPU/AS，因此不会把 owner 的20秒上限误传给480秒 worker。首次 WNOWAIT 保持 leader/PID，killpg 后 waitpid/reap；退出后再核日志大小。发生异常或信号时清理同一个持有进程组，不查询或终止别的任务。

科学 worker 的 audit hook 禁网络、额外 fork/subprocess/exec，写仅限实际 actual_once。TaskLoader 只装新 freeze 对应 source/ 文件，history/review 同名复制件不能替代被导入模块。source 与输入前后全字核；runtime AFTER/diff 与 entry AFTER 在身份比较之前持久化。runtime 是有界已观察 Python/stdLib/mapped-file 集合，不声称完整宿主 ABI 闭包。

metadata 独立 Root 外部上限25秒；内部成功18秒、ALRM20秒、CPU10/12、AS256 MiB。该阶段本身没有 science admission，也不会创建 actual_once。

## 5. 归档与失败前缀

每科学记录 create-only、fsync；journal按3 MiB轮换。父进程保全 worker 退出、首 WNOWAIT、日志、输入/源码/runtime后核和完整 run manifest。正常 packager 只搬字节、hash、CRC，不导入数学模块；纳入 metadata_once 全部原件、五输入、配置、入口源码、freeze及事前外层合同。源码全体在五输入的 SOURCE_PACKAGE.zip 内原字保留。

新增 metadata 包含在原27 MiB来源与32 MiB输出上限内；没有增预算或删 trace来腾空间。来源计数原门 run_files+12 亦保持，极限内容填满不保证能完成打包；如超限，实际退出失败，所有前缀文件保留。成功 ZIP 分片包含连续 offset 和每片 SHA，可无损重组每个原件。硬信号/外层 KILL 可能来不及写终态或完整 ZIP，不能只收 summary 便称完整；ROOT必须保存 entire actual_once、已经存在的分片、metadata 和外部日志/原观察，保留缺件事实。

归档产生后实际外部工具记录不可能被预先封入内层包，须追加独立 custody 索引，不能伪造先前未保留的网络 wire。仅当权威外部 exit0、child已reap、全部计数/身份/时间/输出门与真实结果通过，才可说此新数学实验成功。

## 6. 接口模板与非混淆

模板中的所有资格位均为 false。占位 SHA、路径、环境、review 不允许用于执行。SOURCE_FREEZE 固定模板原字；ROOT写新的实际文件而不覆盖模板/历史freeze。META_DATA和science为独立身份，原same12的metadata或执行许可不能替代本任务。

固定 relaxed field 不再满足原379合同的完整保护要求，不能自动部署。条件正确数上界 ORIGINAL379≤362、WRONG22_RELAX≤384、CORRECT22_RELAX≤362 是合同能力界，不是保证优化获得的准确率。matched family/pair/count 不等于 matched difficulty；不因当前 exposed64 结果或 margin 重新选控制样本。新的合成盲测若未来需要，必须另封协议，在字段/规则固定后生成，仍不等于 Pocket金融泛化。

本次作者准备只允许源文本、hash/ZIP/AST/compile metadata；所有科学函数、QP、RNE、分数/模型、HIA、H进程和生产采用均0。实际 metadata、三臂数学、独立结果审计由 ROOT 后续唯一派发。

## 7. 冻结前传递导入补充

第一次纯字节/AST封包检查在 original/independent_input_check.py 的顶层相对导入处真实退出1；当时未生成新 freeze/源码ZIP，科学调用0。缺件为同一原 v5 已列明的 source/original/independent_kkt_check.py，5771 B / 8e783139578f29797bc6e40f10fe84a0f52e16c3fcb62addd28f94a554967ba1，Git blob14487fd09e1bc9b82b2e6d58294a9f52b587a9d5。

最终 v2 只追加该原字叶闭合导入。原18科学文件仍逐字一致，core_v1/历史不补写；新增叶属于原输入构造检查所用的固定 stdlib helper，未改算法、预算或调用规划。IMPORT_CLOSURE_SUPPLEMENT.json 保留遗漏和静态失败，最终全模块相对导入闭包重新以 AST 静核，不能把第一次失败改写为通过。

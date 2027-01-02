# HIA 固定 MM 门 GitHub CI 独立源码审查

## 结论与本次身份

**最终 V4 在本次已审的固定入口与普通 GitHub 托管 Linux 环境合同下，未发现新的确定成功路径阻断。可以由根代理据此进行一次新的独立 CI 原生功能资格；本报告本身没有执行或触发该资格。**

此前两个实际会阻断运行的缺失依赖已经修复：四份 ABI JSON，以及决定源码资源目录的根 `pyproject.toml`。V4 相对 V3 仅各增加一处 `pyproject.toml` 路径，未更改 HIA 编译器、Core 或 12 项 workload。本次审查也没有更改任何候选源码。

| 对象 | 不可变身份 |
| --- | --- |
| 公共编译器与独立消费者 | `TrillionniumFoundation/Hepta@5685e385c87f603c2c4459b4642c40b9243ffe36` |
| 最终 owner V4 | private-ci blob `93d7b7dd121a652e60423252de6b18ebd8e7d359`；12,025 B；SHA256 `566679ef543a87e3b2bba90e13ec8ff919b9018be9505abb5c55e00a4b955813` |
| 最终 workflow V4 | private-ci blob `f6edfec4fdcde4410e7b97833f5d1050b5d3cfd4`；2,996 B；SHA256 `5af4aeac96f7d86a8d4cff40cd099882d15fe1b2b62f1873836da1fa6f8ef640` |
| 原 Core 与 workload 封包 | private-ci blob `0a3b8581ec17c4a7e66af8eabda2248ccb17994c`；5,176 B；SHA256 `b87833615d2f073377fe64cf79e30a53edf12dbba6c6ca76b68cdd900ffce400` |
| 原 Core | SHA256 `8d2ac633211124ca17dacc10998923307cc201dbd653c1c1f8dc380bae874850` |
| 原 workload | SHA256 `77f48d05dfe5877f6d4a6bedfcc711ef5191ef851104605b199b120781d475ce` |
| 本次保存文本核对 | 389 项 PASS；51 个保存成员；37 份 Python 仅 AST 解析；0 候选导入、0 原生调用、0 H 调用、0 CI 派发、0 普通 ref 更新 |

**原四个 x230 artifact 操作仍为 UNKNOWN。** 新 CI 即使以后通过，也不能用来补写它们的终态、停止记录、产物身份或原调用结果。

## 1. 审查范围和证据精度

完整阅读了候选 owner 各版、最终工作流、关键修改差分，以及原生 runner、linker 捕获/清理、parent-death 入口等完整文件。完整读取并审查了 `verify_program`、`emit_program_machine`、`compile_program_machine`、`validate_safe_core_artifact` 的实际入口和直接相关资源、错误、选择器、身份函数；其他较大模块仅按实际调用链读取相关完整函数和导入/资源段。没有声称人工逐行审完 Hepta 的全部 362 个 Python 文件。

完整固定 Git tree 元数据核对显示：`hepta/` 中有 362 个 Python 普通文件，共 5,931,781 B；最大为 `hia_agent_service.py` 的 286,031 B。加上四份 ABI 与 `pyproject.toml`，本 owner 的固定快照集合为 **367 文件、5,938,178 B**，满足 4,096 文件、单件 8 MiB、总计 128 MiB 的合同。tree 响应明确未截断。此项是固定 tree 的完整元数据观察，不能替代未来 CI 的实际 checkout 全字读取。

保存包保留原 Git 响应、全部已取源码、动作 `action.yml`、固定输入、两次静态核对源码/回执及完整报告。对象 SHA1 仅用于核 Git blob 身份，SHA256 用于完整文本针脚；均不是执行授权或语义证明。

## 2. 已关闭的两处依赖阻断

### 2.1 四份 ABI 是普通路径的必要输入

`hia_program_native._implementation_hash()` 无条件读取：

- `docs/HIA_CORE_LOWERING_ABI.json`
- `docs/HIA_CORE_EMITTER_ABI.json`
- `docs/HIA_BYTE_WRAPPER_ABI.json`
- `docs/HIA_MACHINE_OBJECT_ABI.json`

因此只稀疏 checkout `hepta/` 会在普通 emit 的身份构造中失败，不能把这些文件当作只有显式 selfhost 选择器才需要的输入。V3 已把四文件加入 checkout 和前后快照，V4 保持这一修复。

### 2.2 根 pyproject 决定资源根

`hia_native_admission_io.source_resource_path` 以包源码的上级根是否存在 `pyproject.toml` 区分源码 checkout 与安装包资源。没有该文件时，查找会落到 `hepta/_data`，即使根 `docs/` 已存在也不满足普通源码路径。

V4 同时加入 checkout 与 snapshot。最终精确 diff 已核：owner 仅新增 `paths.append(source / "pyproject.toml")`；workflow 仅新增 `/pyproject.toml`。

### 2.3 其他资源路径的实际范围

本入口拒绝所有 `HEPTA_*` 环境选择器；新进程的选择器作用域从默认未选状态开始。已审普通 lowering/emitter/machine-plan/byte-wrapper/object/wrapper 的未选分支不加载 `examples/*.hepta` 安装候选。selfhost 模块中的示例清单是选择器实例化时使用的元数据，普通 runner 使用的 sealed-file helper 不实例化 selfhost 编译器。

`hepta/` 另有两份 binary64 `.hepta` 数据文件；本次只含 u64/bool/checked-add/compare 的 Core 没有选择相应 binary64 研究 profile。没有据此扩张到其他 profile 的资源闭包接受。

源依据：[普通编译入口](https://github.com/TrillionniumFoundation/Hepta/blob/5685e385c87f603c2c4459b4642c40b9243ffe36/hepta/hia_program_native.py)、[资源路径实现](https://github.com/TrillionniumFoundation/Hepta/blob/5685e385c87f603c2c4459b4642c40b9243ffe36/hepta/hia_native_admission_io.py)、[selfhost 选择与 sealed helper](https://github.com/TrillionniumFoundation/Hepta/blob/5685e385c87f603c2c4459b4642c40b9243ffe36/hepta/hia_program_selfhost.py)。

## 3. 固定 Core、输入和 API 接合

Core 是 primitive v8，单函数 `ndu_mm_accept`，五个 u64 参数、一个 bool 返回和 trap effect；单块含 17 次 checked addition 与一次 strict compare.gt，未使用循环、借用指针、浮点或外部模型。

在未溢出的输入域中，其关系为：

`15·old_m_lower + 2·old_q_lower > 15·new_m_upper + 2·new_q_upper + deduction_upper`。

所有系数非负，中间加法值不大于对应最终总量；固定测试中的四个越界输入分别触发旧 m、旧 q、新 m、最终扣减相加的溢出。静态分析采用独立整数公式检查原工作表，没有调用 HIA 解释器或编译器。

| 固定部分 | 接合结果 |
| --- | --- |
| 正常返回 | 8 项，包含严格正、严格负、相等应拒绝、全零应拒绝 |
| 溢出 | 4 项，预期 native `SIGABRT`；不声称能区分细粒度 trap code |
| 原第一项 | 精确 margin = 2,825,674,077，应返回 true |
| 原第二项 | 精确 margin = −14,354,195,107，应返回 false |
| warmup / repetition | 0 / 1；每项单独一个 native child |
| 理论最大完成菜单 | 12 次 native runner 入口；8 返回观测与 4 abort 观测 |

实际 API 的参数与调用关键字均静态吻合。owner 没有传 `_mode="reference"`；`run_native_batch` 使用默认 `native`。标准 `verify_program` 会重新解析和验证提交 Core，既有 `VerifiedProgram` 字节并不自带信任；emit 与 compile 也重新接合 Core/生成对象。

源依据：[Core 验证器](https://github.com/TrillionniumFoundation/Hepta/blob/5685e385c87f603c2c4459b4642c40b9243ffe36/hepta/hia_program.py)、[原生 runner](https://github.com/TrillionniumFoundation/Hepta/blob/5685e385c87f603c2c4459b4642c40b9243ffe36/hepta/hia_agent_runner.py)。

## 4. 为什么这是原生功能验证

这条路径会由普通 Python HIA producer 生成 x86-64 对象，使用真实 GNU `ld` 链接共享 ELF；随后独立消费者核对同一 Core、对象与最终 ELF。最后 runner 启动真实受限 Python 子进程，将最终 ELF 写入 sealed memfd、验证符号实际落在该 sealed 文件的非可写执行映射，并经 `ctypes.CDLL` 解析和调用真正函数地址。

正常返回路径还核对完整 loaded-image 的前后观察、实际 measured call、返回值及 mismatch；abort 路径要求真实负 `SIGABRT` 退出码。它不是仅导入 HIA、只跑解释器、只检查预先存下的 receipt，或通过伪造观察代替机器调用。

准确称谓应为：

**“固定 Python producer / 独立有限模型消费者 / Linux x86-64 native payload 的功能资格”。**

不能据此声称 compiler 本身已 selfhost、全 HIA 语言已硬件精化证明、所有 native profile 均可运行，或者 NDU 学习目标/全模态模型已获验证。仅该固定门及当前 CI 环境的实际结果可被证明。

源依据：[sealed memfd helper](https://github.com/TrillionniumFoundation/Hepta/blob/5685e385c87f603c2c4459b4642c40b9243ffe36/hepta/hia_program_selfhost.py)、[实际映射身份](https://github.com/TrillionniumFoundation/Hepta/blob/5685e385c87f603c2c4459b4642c40b9243ffe36/hepta/native_mapping_identity.py)、[完整 loaded-image 观察](https://github.com/TrillionniumFoundation/Hepta/blob/5685e385c87f603c2c4459b4642c40b9243ffe36/hepta/native_elf_loaded.py)。

## 5. 独立有限模型的实际覆盖

`validate_safe_core_artifact` 使用 profile 1；本 Core 的一函数、一块、18 操作、五个 ABI 参数，落在该 profile 的 1 函数 / 16 块 / 64 操作 / 6 参数上限内。45,000 ms 是各 solver query 共用的剩余 deadline，不是每个 query 各有 45 秒。模型初始化、输入验证与身份读取也由外层 owner/CI 时间预算约束。

owner 要求五项原顺序结果：

1. caller contract nonvacuous：sat；
2. machine memory access bounds：unsat；
3. SysV stack alignment and preservation：unsat；
4. all inputs reach a terminal model outcome：unsat；
5. Core-to-final-image return / abort / caller bytes：unsat。

消费者接合实际 object / final-image 字节与重定位，保存 SMT/query 及 solver 版本/代码/库身份；不是把 producer hash 当正确性证明。其显式未证明项仍成立：Python checker/model 的 soundness、完整硬件 ISA 精化、全语言、任意外部调用者/指针来源、并发/信号/时序/侧信道。当前 scalar 门没有外部借用参数，但仍信任正常 SysV 调用栈、loader、libc abort 与操作系统。

源依据：[Safe Core 的 profile、实际消费者、assumptions 与 unproved obligations](https://github.com/TrillionniumFoundation/Hepta/blob/5685e385c87f603c2c4459b4642c40b9243ffe36/hepta/hia_safe_core.py)。

## 6. 子进程所有权、预算与失败记录

### 6.1 链接过程

compile 的 30 秒期限涵盖正常 linker 观察与链接；使用真实 `ld` 身份和版本，输出到 owner 独占的新 artifact 路径。linker 由 parent-death 入口 exec，保持原 PID，设置 PDEATHSIG 并复核父 PID。捕获器保留原 leader 所有权，通过 waitid/WNOWAIT 判断而不先回收 leader，再进行对应 process-group kill/reap；cleanup 有独立短等待。

标准 linker 捕获会保留完整正常 stdout/stderr，或明确带捕获上限/失败标记的前缀。泛化的突然中断不保证获得全部原始字节。本审查没有把所有 cleanup 都描述成一般恶意 fork/session 逃逸沙箱；这里运行的是固定可信 linker。

### 6.2 Native child

每项 2 秒、512 MiB；child 在 exec 后建立 PDEATHSIG 与 PPID 检查，CPU 约束由该 2 秒合同导出，禁 core dump。正常 owner 观察 timeout 或异常会 kill group、回收并检查 group absence。若终止不能确认，API 可抛 `E_HIA_TERMINATION_UNKNOWN`，不能把“未返回一个成功结构”解释成“没有启动过”。

V2 后的 `native_runner_entries` 在调用前增加，`native_children_started_confirmed` 只有在保存返回及确认 started/termination 后才增加。两个值的差异是正确的未完成观察范围，不是可以重派的豁免。

### 6.3 资源边界需要准确表述

- owner 地址空间 1 GiB；CPU soft/hard 120/150 秒；单文件 FSIZE 64 MiB；core dump 为零。
- 每个 native child 另有 512 MiB 与 2 秒合同。这些是按进程约束，不能称整 job 的总 RSS 恒小于 1 GiB。
- 180 秒主阶段 alarm；finally 重新设 20 秒留证 alarm。
- **20 秒是可捕获的软留证 grace，不是包括 RESULT 写入在内的硬实时总上限。** finally 内捕获该 alarm 后，尾部 RESULT 写入仍可能继续。实际外界是 workflow 资格 step 的 4 分钟及整个 job 的 10 分钟；不把平台 timeout 称为精确物理停机证明。
- 快照单件 size 检查在读取之前；固定 tree 的实际大小已核。该实现仍是 pathname + 前后 hash 的观察，不是对恶意同 UID 并发修改的原子快照。Git stdout 和 runner stdout 大小门部分在捕获之后检查，也不能宣称所有 stream 都有独立增量内存硬上限。固定可信输入、OS 地址空间与有限 API 时间共同构成这里的执行合同。

### 6.4 证据保留的真实范围

owner 在 admission、emit、build、proof、每项 case 之前保存 intent；API 完整返回先保存再断言。proof 异常带的 `validation` 另存原部分报告；linker command log 在 finally 保存；源快照前后核同；主异常记录类型、消息、traceback，留证异常归 secondary。

正常 native runner API **只返回原 stdout/stderr SHA 与解析后的 report**，并不返回完整 child raw streams。owner 已显式设置 `native_runner_returns_full_raw_streams=false`；完整 API 返回只能称完整 API 观察。CI step 日志也不会自动补齐未返回的子进程 raw 字节。

存在通常无法由本 owner 保证最终 RESULT 的情况：输出根或首 INTENT 写入失败、SIGKILL/CPU硬限、最终 keep 失败、runner 或 host 丢失等。GitHub `always()` 上传已存在目录是尽力留证，不能保证失联主机完成上传。文件前缀和原 step failure 应保留，缺 RESULT 不可当成零执行。

此外 `build_returned` / `proof_returned` 是在对应 keep 成功后置 true；因此 false 只能作“该保存阶段未确认完成”的下界，**不能**反推底层 API 从未返回。本审查不把此失败分支可观测性局限升级为固定成功路径的阻断。

源依据：[完整捕获与回收](https://github.com/TrillionniumFoundation/Hepta/blob/5685e385c87f603c2c4459b4642c40b9243ffe36/hepta/clang_capture.py)、[exec 后父死亡保护](https://github.com/TrillionniumFoundation/Hepta/blob/5685e385c87f603c2c4459b4642c40b9243ffe36/hepta/hia_agent_exec.py)、[runner](https://github.com/TrillionniumFoundation/Hepta/blob/5685e385c87f603c2c4459b4642c40b9243ffe36/hepta/hia_agent_runner.py)。

## 7. 最终 workflow 与授权范围

workflow 只有一个 job、固定 research branch 的四条 path-trigger；没有额外凭据、部署、普通写权限或远程 H 操作。两次 checkout 分别绑定本次 `github.sha` 与公共 Hepta 固定提交，均 `persist-credentials: false`、fetch-depth 1、非 cone 稀疏路径。只读 `contents: read` 权限可支撑 checkout。

三项 actions 均用完整 commit 固定，已经读取其实际 `action.yml` 核参数。Python 选择 3.12 patch 系列而非某一固定可执行文件；owner 在实际前快照记录其版本、绝对解释器路径与完整 binary SHA。Z3 package 固定为 `4.15.4.0`，消费者要求运行库版本 4.15.4 并记录真实代码/库身份。ubuntu-24.04 标签与系统 linker/loader 仍是该新 CI 的运行依赖，不冒称与原 x230 环境完全同字。

qualification 使用 `python -I -B`；`--expected-head` 来自 job 环境绑定的 `github.sha`，不是拼入不受控表达式。owner 只接受 CI run_attempt 1，避免把普通重试当第一次资格。产物按 run_id / run_attempt 命名并保留 30 天，上传缺文件时失败。

成功接纳仍须下一实际阶段得到真实 workflow/job 终态、完整 artifact、原 12 项 API 观察、五项 proof、source before/after 与 linker身份；本报告只具备源码接受作用。

## 8. 本次静态核对的首失败与修正

`CHECK_STATIC_SAVED.py` 第一次只读执行（chunk `7600a7`）在审查辅助断言 `private_paths_complete` 失败。原因是辅助检查错误地把 trigger paths 的顺序和不带根斜杠的拼写，直接要求为 non-cone sparse checkout 列表。实际候选正确采用根锚定路径，并把 workflow 条目放在三输入之后。

保留了原辅助源码及完整错误回包。V2 辅助只修此比较为四个实际根锚定路径及正确顺序，同时使用独立结果名；候选 owner/workflow 完全未变。第二次 saved-data 执行（chunk `9f5a20`）389 项 PASS，结果 38,951 B、SHA256 `2faac45bb6690dde5c92ccb460473da1a1e8d1bb050f987e393322bdaaed9760`。这不是 HIA 或 CI 的失败重跑，也没有原生执行。

## 9. 此次真正关闭与仍未关闭的事项

此次关闭的是：最终固定输入与 API 接合、两个确定源码依赖缺失、默认 native 模式识别、普通 linker/native 所有权路径审查、准确资源边界和保留范围、GitHub 最小读权限/固定路径工作流的源码接受。

仍未关闭的是：**本次 CI 的实际执行与 artifact 接合**；原四个 x230 UNKNOWN；Machine32 原 collector UNKNOWN；Hepta 全语言/硬件证明；此门以外的 NDU、模型训练或现主仓全部 Rust gates。任何后续真实失败都必须保留原 run/attempt，不能凭这份 SOURCE_ONLY 审查补写成功。

本包不含伪造的 native 输出、CI 成功回执或原远端终态。根代理可以据此推进已授权的新固定资格，并在实际完成后作独立保存数据接合。

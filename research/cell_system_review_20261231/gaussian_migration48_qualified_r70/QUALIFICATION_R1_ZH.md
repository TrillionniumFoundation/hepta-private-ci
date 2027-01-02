# Gaussian migration48 R1：原始结构资格与独立保存件验收

本轮固定 48 件 Neuron 源码的 **featureless Rust 结构资格通过**。原 GitHub 首次任务的 13 条命令全部退出 0；52 个指定用例各执行一次并通过。独立保存件读者另以单次调用核对完整原工件，外层退出 0，未重新运行 Cargo、测试、HIA 或 native kernel。

这项资格覆盖完整状态与谱系的格式、原 File/witness 的持久化和冷恢复、源冻结、只读来源导出，以及明确处于 **Unissued** 状态的目标 genesis。它不授予数值 prior migration、选择/时钟签发、业务采用或可写目标激活资格。

## 原始身份与实际结果

| 项目 | 原始结果 |
|---|---|
| 固定生产父提交 | `dcf5832b31b24b0d8463a5d5b29901f5515d0f44` |
| 执行控制提交 | `6b310df5e36154146468d0ee2351ad34fa7842e6` |
| 唯一 run / job / attempt | `53312152658` / `165101523880` / `1` |
| 原 artifact | `18472237350`，28,738,558 B，SHA256 `9e528381f312e18de950ce6843a3f07349dd031d4405c19d53bcb10594f6d53c` |
| 原工件集合 | 125 个成员，展开 108,358,219 B，全部完整读取并通过 CRC、SHA 核对 |
| 原 GitHub 步骤 | 17 项全部成功，包含原始证据上传 |
| 原限定命令 | 13 项全部退出 0 |
| 原测试 | 52 PASS、0 FAIL、0 selected skip、0 retry |
| 完整库清单 | 611 项＝52 个指定用例＋558 个过滤项＋1 个原 ignored 项 |
| 实际用时 | qualifier 370.858769608 s；outer 372.693531573 s；JUnit 0.621 s |

52 项由原协议的 **27 项新结构用例＋25 项保留兼容用例**组成。完整名字和分组见 `ACTUAL_TEST_RESULTS_52_R1.json`；完整清单的过滤、忽略身份另见 `ACTUAL_FULL_TEST_INVENTORY_R1.json`。本轮没有把未选的 559 项计为执行通过，也没有把 611 项全部重跑。

原 R0 失败任务 `53306869735` 和 artifact `18471100916` 保持其失败记录。R1 是保留原部分 rustfix 后的独立修订与首次任务，并非重放或改写 R0。

## 实际源码末态

输入和各阶段实际保存的 48 件源码均完整核算长度、SHA256 和 Git blob；26 份父文件也完整核算。48 件由 15 个修改生产文件、22 个新增文件和 11 件不变上下文组成。实际末态源码总计 **388,089 B**。

唯一的本轮 fmt/fix 改动是测试 `derived_migration_checks_overflow_without_mutating_retained_state` 中把 `let mut altered = state.clone();` 改为 `let mut altered = state;`。此局部值之后不再通过 `state` 使用；后续独立保存的 `original = altered.clone()`、容量错误预期和不变性断言均保留。原精确补丁 422 B，SHA256 `2307d854a1a7e4a68d526069decb9591f2017dc8f6f484df77376792e73b0e68`。`fmt_initial` 和 `fmt_final` 的源差分均为空。没有额外生产算法改动。

最终胶囊 `ACTUAL_FINAL_SOURCE_CAPSULE_R1.json` 来自原 `fmt_final`，不是用输入胶囊代替：680,622 B，SHA256 `6a526fc88c77892003966b4c9078ffd540cae0ec026e5bf841e4f0a2a75fe503`，Git blob `666f2e07f826bc6a7e480a03bbf62499ca569343`。它含全部 48 件末态与全部 26 份原父文件。`ACTUAL_SOURCE_INDEX_R1.json` 逐路径标记修改、新增和不变上下文；`ACTUAL_PRODUCTION_DELTA_R1.patch` 是相对固定生产父像的完整差分。

独立读者另将原 **58,632** 项 baseline 路径、mode、blob 重新组装为 Git tree，得到固定根 `847949d1b1242a374ba4ef707adc2629b7770a42` 和 codex tree `ba2c908a3895ad835326007b50756eba099f0f2f`。加入 22 件后为 **58,654** 项。原 `120000` 链接 `codex-rs/vendor/bubblewrap/LICENSE` 以其自身 `COPYING` 七字节保留，没有跟随或遗漏。37 件允许修改范围外，包括 11 件上下文、manifest、lock、toolchain，所有阶段的身份均不变。

原九份 complete-source 守卫记录分别与保存的完整清单一致。候选与父文件的完整内容由独立读者重新核算；其余 baseline 文件依靠原 CI 的完整 checkout 读回守卫，并辅以独立 Git tree 重建，**不宣称另下载并重读了整棵 1.5 GB checkout**。

## 命令、产品和终态

13 条原 argv、工作目录、期限、stdout/stderr 全字节及其回执逐一对应冻结协议。每条原命令都持有原 leader，并在 reap 前保存两次同一 PID/start-ticks 的 zombie 及无其他组成员观察；原外层 unit 为 inactive/dead，`Result=success`，原 cgroup 已闭合并观察为空。没有自动重试。该证据不证明任意逃逸后代都受原进程组约束。

普通 featureless library 的原 Cargo JSON 完整保存；记录为无 features、非 test 的 Neuron library build，没有 `codex_utils_hia_native` 编译产物。rlib/rmeta 的原阶段身份保存为记录；本报告不把它们称作完整已归档正文。实际被列出、保管并消费的测试 ELF 则全字节保管并重新校验：**24,080,192 B / SHA256 `2877336cacb2df6b4f85eb750bf24a0b41da634cdbeec0e2cc4cd412a6064ef0`**。其原 6,008,039 B ZIP 的完整两成员与 CRC 全部核验。

原 `systemctl` 结果中的 `CPUUsageNSec` 和 `MemoryPeak` 均为 `[not set]`。保留原 stderr 中的服务文本，但不将其中数值升级成整个后代树的 CPU/RSS 测量。

## 独立保存件读者

`read_migration48_original_r0.py` 与 `invoke_saved_reader_r0.py` 只读取已保存的原输入，不导入保存代码，不启动候选或任何 Cargo/HIA 命令。冻结绑定含原工件、控制、API 和日志的完整长度/SHA；输入在读取前后均再次校验。实际解除 SIGALRM/SIGXCPU 的继承屏蔽，SIGXCPU 为默认处置；CPU 60/65 s、AS 1.5 GiB、内层 90 s、外层 100 s。

首次执行通过：reader 29.523189904 s、whole invocation 29.928464107 s；stdout 200 B、stderr 0 B。1,344,044 项是保存件的结构断言，1,745,972 项是严格 JSON 键检查，二者都不是新增测试或统计样本。完整原结果是 `ORIGINAL_SAVED_REVIEW_RESULT_R0.json`，SHA256 `efab5608dec98c46815fb41cd6790923ee58d37ad47dd6db7100f40a26cd822d`。

完整原工件、API、原日志、读者源码/绑定/命令、INTENT、stdout/stderr、外层回执、实际全部源码和结果均已分别保管到 Library。生产晋升须由根代理核对当前父像并提交；本次读者没有更新任何 ref 或部署任何服务。

# CI JUnit 原件保全修补：独立交付

## 最终候选

最终完整文件为 `fixed_v2/ci-control/.github/scripts/hepta_cell_invocation_222d.py`，31,246 B，SHA256 `8ce06739e44c1710ee3d81c43a03f0891fdf3bbb430c15510275c67c094cf9c1`。相对固定 main 所附原 driver 的最小补丁为 `MINIMAL_V2.patch`。`fixed/` 和 `MINIMAL.patch` 是已测初稿，因下面的 pending 状态细节而被独立 V2 取代；原件未覆盖。

这里只改变 CI artifact-tool 的 JUnit 保全。原 driver 来自 main `7719608ac61ad748381e56485fe8544000b9e02e` 所附 CI 源档，原 SHA256 `e17397138967732bbb0245e73e5359d4fcbe28cd4fec442f5732452472a4eef7`。原本要求的 331 个唯一测试、9 个 required、6 个原 ignored、失败/error/skipped 拒绝、多个报告一致性、source/owner/控制身份、Rust 命令均保留。没有改变研究/生产源码，也没有改 Git refs/index。

## 先复现原缺陷

`actual_baseline_reproducer` 是一次已完成的本地隔离复现。首个合成 JUnit 32 B，XML 不闭合；后面是合法 331-case 合成报告 18,634 B。原 `capture_junit` 抛出 `ParseError: unclosed token: line 1, column 23`；`test-0.junit.xml` 已复制，而后件原字没有进入 `test-1.junit.xml`。全部输入、异常、复制状态和 stdout/stderr 保留。复现程序 exit0 的含义是“原缺陷被观察到”，不是 CI gate 通过。

## 两阶段保全合同

第一遍只处理固定三个候选路径，按原 `junit_paths()` 顺序将槽编号固定为 0、1、2。不存在的槽不算报告；非普通文件、symlink、发现/读取错误会形成明确失败行，不能被静默忽略。

每报告最多 16 MiB，每次收集最多三个报告、48 MiB 候选原件；按 1 MiB 块读取。正常文件核 lstat/fstat 的 device/inode/size/mtime/ctime 前后相同，核实际读取字节数；写入 create-only `.partial`，flush/fsync 后完整读回身份。用不覆盖的 hard-link 发布，再核完整身份、删除已验证的重复临时链接，并 fsync 目录。该实现针对原 Ubuntu/Linux CI 环境，不声称 Windows 文件语义兼容。

所有已发现槽都先尝试保全，单个复制、读回或同步错误不会跳过后面的槽。完整保全结果及 SHA256/Git blob identity 写入并同步 RESULT 后，第二遍才解析 XML。每个解析错误独立保留，不阻止下一份已保存报告被解析。`retention_phase_complete` 表示该遍已走完；只有 `all_discovered_bytes_retained=true` 才表示每份已发现原件都得到确认，前者不会冒充后者。

既有 `junit_reports` 的 `original_path/copy/identity/valid` 消费方式保留，新增 `junit_captures` 保存每次收集历史和阶段状态。`test-N` 的 N 现在绑定固定路径槽，而非“当前发现列表的压缩序号”；下游应读取 `copy` 字段，不能凭文件名猜来自哪个路径。

## 多份损坏、冲突和 I/O 失败

| 情况 | 明确行为 |
|---|---|
| 两份 malformed，第三份合法 | 三份原字先全部保全；两处 ParseError 都保留，第三份仍解析；整体 failed |
| 同槽再次收集且原字相同 | 核原保存身份，复用同一原件，保留新收集历史，不覆盖 |
| 同槽原字改变 | 保留旧 `test-N`；新字另存带完整 SHA256 的文件；记录 collision，整体 failed |
| 内容地址备用名也冲突或不是合格普通文件 | 不覆盖，保留已写 `.partial` 和错误，整体 failed |
| 文件/目录同步失败 | 不标记该槽 retained，即使磁盘可见完整文件；保留实际路径/错误并处理后件 |
| 超限、symlink、源在复制中变化 | 明确拒绝，不把未完整保存的原件计为成功；后件继续 |
| 多份 XML 各自合格但整文件身份冲突 | 保留全部，仍按原一致性门拒绝 |
| 没有报告 | prepare 可以仍为 prepared；已有 passed 结果的最终收集不能保持 passed |
| RESULT 自身无法保存/同步 | 抛出并使外层失败；不能保证不可写文件系统的完整元数据，不能据旧文件宣称本次成功 |

只有已确认副本进入 XML 解析。失败状态不被正常报告覆盖；既有 errors 不清空。无法保证保存的 I/O 原件会明确标失败，未伪称“任何错误下都已完整保全”。

## 为什么另留 V2

初稿已解决原两遍顺序问题，12 个新回归和原 8 个控制均通过。封存前进一步静审发现：若从旧 `status=passed` 开始 collect，在解析未完成时仍把顶层 passed 写入 RESULT，会留下误导性的中间状态。

最终 V2 在读取本次报告前保存 `prior_status`，将旧 passed 明确置为 `junit_capture_pending` 并同步。全部保全、解析、有效性和同身份条件完成后才恢复该旧 passed。解析若被未捕获中断终止，持久结果保持 pending。原 run/final capture 的 source/protected-input 门仍原字保留，pending 本身不能通过 main 的成功判定。

两项额外回归直接观察了第一次 XML parse 前磁盘上的 pending 状态，以及中断 parse 后全部副本已保留但 RESULT 不成功。初稿和实际通过记录另存，没有修改为“当时未运行”。

## 实际本地测试

五个本地有界进程各仅启动一次，全部保留 REQUEST、START、PROCESS、完整 stdout/stderr；CPU 50/51 秒、wall 55 秒、地址空间 512 MiB，无自动重试。

| 原件目录 | 范围 | 实际结果 | wall 秒 |
|---|---|---|---:|
| actual_baseline_reproducer | 观察原缺陷 | 原 ParseError 与缺失后件复现，复现器 exit0 | 0.119327115 |
| actual_fixed_regressions | 初稿 12 项 | 12/12、exit0 | 1.581576595 |
| actual_original_eight_compatibility | 初稿配原样 8 项 | 8/8、exit0 | 1.109249031 |
| actual_fixed_v2_regressions | 最终 V2 14 项 | 14/14、exit0 | 1.878086359 |
| actual_original_eight_v2_compatibility | 最终 V2 配原样 8 项 | 8/8、exit0 | 1.713030952 |

最终来源是 **14 个保全回归 + 8 个原样控制**。初稿测试历史不能算成额外独立覆盖：累计 42 次 unit-method 执行，外加一次基线复现，不是 43 个研究实验。原八项的源码、workflow V2 和两份绑定 JSON 原字未变。

新测试保留每案合成输入、原始 XML、副本、失败标志、RESULT 和 CASE 元数据。原八项按原测试行为清理其临时夹具，完整原始 stdout/stderr/进程结果保留；未冒称这些旧夹具目录也持久保存。两个 symlink 夹具在独立清单中记录目标和类型，压缩交付不跟随 symlink 读外部内容。

测试只导入被授权的 CI artifact-tool，调用合成 XML/文件系统/本地 Python 错误夹具；没有运行研究候选、模型、Rust、H、CI workflow、网络或 Git 命令。不存在将此工具测试替代标准 Rust gate 的结论。

## 主审和应用边界

作者已全文复核原 driver/callers/原八案、新 helper/状态机、最终差分与全部实际两流。`SOURCE_INVARIANTS.json` 核原 run/capture/main 等未修改 AST，原 required tests 和 native命令合同不变。runtime_hia 明确没有空档承接本片 peer，不记为通过；根将独立审阅后决定复制/发布。

最终文件只是独立候选，原 main 文件和原 CI owner/source lock 未改。新 driver identity 与旧 OWNER 不相等，不能把它注入一个已经开始的旧 CI output；未来使用需要新固定 driver/owner 对应的正常准备，未知旧 job 不得因此重放。

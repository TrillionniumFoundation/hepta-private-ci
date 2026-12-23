# H0 三缓冲区 HIA host consumer：已执行范围与原始证据

本片完成一个真实、独立配置的 HIA 数值消费链：公开 `HIAAgentService` 执行 `describe → artifact → context → candidate → verify → emit → evaluate → adopt`，随后产品模块 `scripts/hepta_cells/hia_moment_h0_consumer.py` 通过公开 `acquire_slot / invoke_lease / release_slot` 取得并消费实际原生结果。成功轮次为 **5,108 次确认的 f0 调用、5 次实际 adopt、10 次 consumer lease**。它没有连接 Agentd、CellPopulation commit、MEM 执行或产品 scorer，也没有训练或新 D/E 数据。

## 身份与部署边界

科学执行绑定 `SOURCE_MANIFEST_V2.json`，SHA256 为 `92137c70607a1e573d17a92a6bcba2f73ce79385fdad1f54ae19e04f34f963de`。10 个新源、18 个旧参考和 431 个编译器文件的 459 项执行前后身份完全相同。原 H0 科学源没有修改。

独立安装来自 `TrillionniumFoundation/Hepta@ef784f65c50bcc3c72ffffbb715caadcf0f96b44`：241 个 Python 文件与该 Git ref 的 blob 一一核对，原导出共 254 文件，再补齐同版本 177 项 docs/catalog/构建资源。使用普通 venv 和 `pip --no-index --no-deps --no-build-isolation --editable` 安装到本任务目录。发现非空 `HEPTA_HIA_*` 选择时会停止，不会清除选择或改写共享安装。

此处实际运行的是 **HIA direct 机器码后端与 GNU ld**：未使用 LLVM codegen、外部 assembler，`self_hosted=false`。原先 H0 的 B3 image 与旧 `.so` 没有在本轮调用。新候选 catalog 是 `ecbaecaa9cf622ce7a0c3513a8da9861998176f55c9c45a6bb82b7ff9c22cf29`；已观测的默认 catalog `61325aadc2fa6740c84037227c9410f5e299267d908cfbbd0be6b05eedfbfbf8` 仍是另一个 scalar profile。本片没有升级默认 HIA 工具投影，也不能将独立配置的成功写成默认 Agent 已部署。

实际 f0 ABI 为 `readbuf, mutbuf, mutbuf → u32`，输入 120 B、输出 64 B、工作区 0 B。公开 wrapper 的单缓冲区上限固定为 128 B，让原有 121 B 输入、65 B 输出等非法帧到达 Core 的零写出拒绝路径；这只是本片声明的新 wrapper profile。外层 packed-u64 ABI 状态先由固定版本 worker 处理，consumer 仍严格检查终止确认、Core 状态、generation、artifact 身份及全部三个缓冲区。零质量只保留形式 HOLD 的数值结果，返回的可执行 `action` 为 `None`。

## 实际资格结果

| 项目 | 成功轮次实际结果 |
| --- | ---: |
| 原冻结帧，顺序不变 | 2,549 |
| 五个 workload | 512 / 512 / 512 / 512 / 501 |
| baseline / candidate 两臂原生 f0 | 5,098 |
| 实际 consumer lease f0 | 10 |
| 确认 f0 合计 | 5,108 |
| 正质量 / 零质量 / Core 拒绝 | 4,810 / 181 / 117 |
| host/API 拒绝 | 8，其中 5 次公开 invoke 在 admission 拒绝 |
| 保留回执的故障检查 | 6，新增原生调用 0 |
| adopt / 终态活跃 lease | 5 / 0 |
| D / E / 新训练 / MEM 实际执行 | 0 / 0 / 0 / 0 |

原帧仍为 1,620 个 L=1 穷举、600 个边界、256 个预定 LCG、16 个分数均值凸包端点与 57 个拒绝。两臂 warmup 为 0、repetition 为 1。10 个 lease 覆盖三种实际动作、合法零值、零质量、最大域、两种 Core 拒绝与服务冷重开后的两个新调用。冷重开的两次仍计实际调用，不是免费重放或 owner journal 恢复。

成功 job 为 `1a2a2cdc1fe-d253-12d61`，权威终态 `succeeded / exit 0`，日志完整且无 stderr。整轮 wall 为 105.972374175 s，父进程 CPU 为 30.065448912 s，子进程 user/system 为 71.759833/0.692596 s。批量报告的 ctypes 调用计时合计 4,578,320 ns；该窄计时不含快照、哈希、worker 启动、验证或发射成本，不能替代整轮成本，也不用于性能优势结论。

baseline 与 candidate 为相同 Core，生成的机器码字节也相同。只有本任务的独立研究 objective 允许 `unchanged` 且不要求净收益；没有放宽共享 production policy。**优化收益结论为零**。本片验证的是公开 HIA 发射、评估、adopt 与实际 host consumer 的可用链路及数值/拒绝语义。

## 首次超时与证据粒度

V1 仅静态审查，未执行。V2 首次资格因外层 operator job 上限误设为 30 s 超时：job `1a2a2ca4ebe-d253-12d0f`，权威 `timed_out / exit 124`。首批两臂已确认 1,024 次 f0；第二 workload 的请求已有记录，返回缺失，其实际调用次数保持 **未知**。进程在 Python 收尾前被终止，因此原现场没有 `RESULT.json`，不能补写成原 runner 的失败回执。

封存现场并确认本任务父/worker 进程均已退出后，经明确批准，仅将外层上限改为 3,600 s，以新 result/state/context 身份执行一次新 attempt。10 源、内部预算、案例、顺序与重复数均未改。两轮确认调用下界为 6,132；含未知第二批的全部成本仍未知。没有重用旧 journal、伪造未知返回或自动释放未知调用。

批量 5,098 条原生观测保存每个外部缓冲区全部字节的长度与 SHA，并和冻结帧的完整预期字节核对；公开 batch API 没有为每帧返回独立的原始输出 artifact。10 次 lease 则保存了全部 30 个实际缓冲区 artifact，合计 1,840 B，逐字节核对。6 个故障检查修改的是这些已保留返回，不是再次执行原生代码，也不是未知进程恢复实验。

完整成功包有 1,776 个成员，含 1,775 个原文件；完整首败包有 558 个成员，含 557 个原文件。回收时逐项检查大小、SHA 与成员闭包。独立只读 checker 不导入候选、VM、原 oracle 或库，核对了 180 个 artifact 引用、152 个唯一内容、696 个真实公开请求、两臂 5,098 条原生报告、10 个 lease 全缓冲区及终态 slot。原失败与成功轮次的源码 guard 和 `FRAMES.json` 完全相同。证据包装、回收和只读检查新增科学执行数均为 0。

## 文件与后续边界

`SUMMARY.json` 给出机器可读结果，`EVIDENCE_MANIFEST.json` 固定完整交付身份，`evidence.tar.gz` 保留两份原始证据包、执行回执、V1/V2 冻结来源、只读 checker 及其结果。源资格仍绑定上述 V2 字节；最后仓库 formatter 的结果须另外留痕，不能静默改变已执行源身份。

可继续研究的下一片是固定有限标签、dyadic 概率与明确 i64 拒绝域的 h=1/2 七矩核。本片本身仅 h=0，不证明一般规划、一般训练、模型正确性、生产事务、默认部署或 RSI。

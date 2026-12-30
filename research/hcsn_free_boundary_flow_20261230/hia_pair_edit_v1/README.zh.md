# HIA 两字位型替换：冻结输入与唯一原生功能资格

2026-12-30。本目录实现并实际执行了一个小型 HIA Core v9 原语：在独占、同步借用的 16 字节缓冲区中，先比较两个原 u64 字，再决定是否写入两个替换字。一次 `hia_evaluate` 完成了冻结的 16 个案例；按预先规定的双臂接口，每臂执行同一个原生产物一次，共 32 次原生调用。另有 32 个 VM 参考案例。全部返回值和全缓冲区长度/SHA256 观测匹配冻结预期。

这项结果证明本任务的小型整数/字节原语确实进入 HIA 直接机器码路径并完成固定工作负载。它没有进行 F64 算术、神经网络前向、训练、实际 checkpoint 编辑或生产激活；也没有建立该新程序的普遍 Core→机器语义精化证明。

## 1. 先冻结的合同

原始输入为 [pair_edit.core.json](pair_edit.core.json)、[WORKLOAD.json](WORKLOAD.json)、[EXPECTED_BYTES.json](EXPECTED_BYTES.json)、[OBJECTIVE.json](OBJECTIVE.json)、[COST_POLICY.json](COST_POLICY.json) 和 [DISCOVERY.json](DISCOVERY.json)。[PROTOCOL.json](PROTOCOL.json) 在准入和原生执行前冻结，SHA256 为 `25aca069ee2dc9ffa4672567082cb4340b0c18e968e1cada8ec9fb33481c29c6`；这六件输入此后没有修改。

外部调用形状对应：

```c
uint32_t replace_pair(uint8_t *buffer, size_t length,
                      uint64_t expected0, uint64_t expected1,
                      uint64_t replacement0, uint64_t replacement1);
```

Core 参数是一个 `mutbuf` 和四个 `u64`；借用缓冲区在 SysV AMD64 ABI 展开成 pointer、length 两字，共六个 ABI 字。按 little-endian 解释偏移 0 和 8 处的字，替换字也按 little-endian 存储。

| 返回码 | 条件 | 对调用者缓冲区的规定 |
| --- | --- | --- |
| 0 | 长度恰为 16，且两个原字均匹配 | 写入两个给定替换字；允许完全相同的 no-op 值 |
| 1 | 长度恰为 16，但至少一个原字不匹配 | 全部字节保持不变 |
| 2 | 长度不等于 16 | 全部字节保持不变，不进入两个 load |

调用者必须提供声明长度内存活、初始化的缓冲区；可变范围在整个同步调用期间独占，与活动栈、可执行映像不重叠，并满足指定 ABI/loader 合同。这里没有锁或原子 compare-and-swap 指令，也没有文件提交、掉电恢复或信号/硬件故障下的一致性合同。两个 store 不能被称作并发原子事务。

Core 有 5 个 block、17 个 operation。长度判断支配两个 load；两个原值比较及其逻辑与完成后才进入 commit 分支；两个拒绝分支均无 store。独立代理只读复核了 SSA 实参/形参、资源流、0/8 偏移覆盖、六字 ABI，以及预期字节表与工作负载的一致性，没有发现必改项。该代理没有调用准入、发射或 native 工具；这份静态复核没有替代后端资源检查。

## 2. 唯一原生评估与逐项核对

16 个唯一案例由 5 个 commit 案例、3 个原值不匹配案例，以及长度 0、1、7、8、15、17、24、32 的 8 个拒绝案例组成。提交案例包括不对称字、全 1、精确 no-op 和高位位型。每个案例的完整初始/预期字节在执行前的 `EXPECTED_BYTES.json` 中冻结。

双臂使用**完全相同的 Core 和 ELF**。这是为满足 HIA 评估接口进行的两次功能观测，不能把一臂称为独立算法、优化基线或另一个后端。返回 `unchanged` 符合预先设置的 `allow_unchanged=true` 和 `artifact_bytes` 目标：两臂均为 13,720 字节，改善比例为 0。

[MEASUREMENTS.json](MEASUREMENTS.json) 是完整原件，95,765 字节，SHA256 `618134986e1368535310569ee6b5c762838919441d20a94410ff9d4d7f8478cf`。[EVALUATION_RECEIPT.json](EVALUATION_RECEIPT.json) 记录 `planned_workload_complete=true`、`report_complete=true`、`termination_confirmed=true`、`adopted=false`。

[inspect_retained_result.py](inspect_retained_result.py) 是收取结果后写的标准库核对器，不伪称为事前冻结的资格器。它按原合同重新从整数和 little-endian 字节构造预期，逐项校验原件 SHA、顺序、实参、返回码、完整缓冲区长度和摘要，并核对各子进程报告、终止状态与计数。它没有加载 ELF、调用 HIA、运行模型或改变阈值。唯一一次核对输出为 [RESULT_SUMMARY.json](RESULT_SUMMARY.json)：

| 观测 | 实际结果 |
| --- | ---: |
| 唯一工作负载案例 | 16 |
| 原生调用 | 32：每臂 16，warmup 0，repetition 1 |
| VM 参考案例 | 32：每臂 16 |
| 每臂返回 0 / 1 / 2 | 5 / 3 / 8 |
| 原生拒绝调用、全范围摘要不变 | 22 / 22 |
| 全部四组逐案返回和缓冲区观测匹配 | 64 / 64 |
| 原生 trap / 非正常退出 / 观测 mismatch | 0 / 0 / 0 |
| 核对器新增原生调用 / 模型前向 | 0 / 0 |

**观测精度边界：**工具在调用结束后对完整声明范围计算长度和 SHA256，并返回这些观测；公开报告不回传调用后的原始缓冲区字节。因此独立核对是“冻结完整预期字节→摘要”与“原生完整缓冲区摘要”的一致性，使用通常的字节身份假设；没有声称我们又直接读取了每个调用后的 raw byte。长度为 16 的成功及 mismatch 案例覆盖全部 16 字节；其他拒绝案例覆盖各自全部 0–32 字节范围。

## 3. 机器产物与验证边界

[ADMITTED_CORE.json](ADMITTED_CORE.json) 为准入后的规范 Core，SHA256 `5938e1907aec881ef96d7086d0ebe5aab3d88196dab5b439b48ff2a5f113d967`。它与原始 Core 的 JSON 结构相同，字节差异来自规范序列化；[ADMISSION_DIAGNOSTICS.json](ADMISSION_DIAGNOSTICS.json) 保留准入诊断。

[pair_edit.so.base64](pair_edit.so.base64) 保存实际 ELF 的 base64 字节。解码结果为 ELF64 / ET_DYN / Linux x86-64，13,720 字节，SHA256：

`88336b8b505219feb498f0f7d08d9eefd6e9f7a19a922a0957571bc4ca0055cd`

后端报告机器 text 1,422 字节，唯一动态导出 `replace_pair`，未解析运行时导入为 `abort`，函数 frame 384 字节。该 frame 是发射器记录，不扩大为整个进程/调用者栈的证明。后端直接生成机器码，用 GNU ld 2.42 链接；未使用 C、Rust、LLVM codegen、外部 assembler 或 fallback。编排、检查器和部分运行设施仍由宿主 Python 提供，未宣称整体 self-hosted。

[BUILD_EVIDENCE.json](BUILD_EVIDENCE.json) 是原构建回执的最小公开投影；[TOOL_CHAIN.json](TOOL_CHAIN.json) 保存以下已完成步骤的结果及原回执身份：

| 步骤 | 实际结果 | 仅覆盖的属性 |
| --- | --- | --- |
| Core verification | `core_admission: proved` | 指定整程序检查器接受这些规范 Core 字节 |
| Canonical emit | 已生成并链接实际 ELF | 发射当时仍记录 `native_emitted_not_executed` |
| Encoding verification | `encoding_check: proved` | 同一已识别实现重新发射/链接后的完整字节及 ABI inventory 一致 |
| 唯一 evaluate | `unchanged`，工作负载完成 | 指定案例的真实原生返回/全缓冲区观测匹配 |

同实现重发射可能保留共同实现缺陷，不能代替独立 ISA/decoder 语义证明。当前发现的 Agent borrowed-buffer 执行 profile 明确没有独立 native refinement 支持；本轮没有把适用于其他标量 profile 或另一固定 ELF 的证明套到此 v9 word-memory 程序。工具原结果里的未证明义务原样保留在公开 tool chain。

## 4. 实际成本口径

| 项目 | baseline 标签 | candidate 标签 |
| --- | ---: | ---: |
| 16 次调用的内层合计，ns | 81,801 | 81,928 |
| 原生子进程 wall，ns | 219,918,634 | 225,056,792 |
| VM 子进程 wall，ns | 538,861,565 | 529,486,310 |

内层计时包含 ctypes FFI，不含快照复位和完整字节哈希；这些费用包含在原生子进程 wall 中。两臂原生子进程 wall 合计为 444,975,426 ns。它们是同一函数的两次执行观测，不是性能对照研究。

[COST_EVIDENCE.json](COST_EVIDENCE.json) 绑定完整原始账本 SHA256 `56b207bff50f1429546acf6461090cad4f74f6b901900bcc9eda33c7cd8a7695`。原账本 1,675,576 字节、7,556 条历史记录已经完整读回并核对 SHA；公开只保留本任务 context 的 4 条评估前记录。它们的 wall 合计 3,164,132,684 ns；评估到报告阶段为 1,660,413,075 ns。两者可归属合计为 4,824,545,759 ns，**不是端到端总成本**：发现、通信、模型推理、报告下载和后处理未全部计入。无 context 的历史费用没有归算给本次任务。外部模型 wall/tokens、发现费用保持未知，`full_search_cost_complete=false`、`net_optimization_benefit_proved=false`。

## 5. 原件、失败历史和发布范围

原构建回执含私人安装/构建绝对路径；运输回执含机器/作业元数据。它们与完整历史成本账本原字节保留在任务私有位置，公开使用 `HIA_PAIR_EDIT_PRIVATE` 别名；[PRIVATE_RETENTION.json](PRIVATE_RETENTION.json) 给出每件字节数和 SHA，公开投影不覆盖原件。公开 measurements、evaluation receipt、规范 Core 和 ELF 内容不含私人源路径或 checkpoint 数据。

HIA 准入、发射、编码检查及唯一评估均没有失败。读取控制阶段曾把异步 accepted 回执当成同步完成而出现包装器异常，随后观察原作业完成，没有更换请求身份重启原生评估。发布准备阶段两次在复制前因 scratch 父路径为悬空链接而失败；使用新的任务私有目录后保存原件，没有修改已有链接或冻结输入。这些编排问题与原生功能结果分开记录。

本任务未调用 adopt、未替换现用工具、未读写实际 checkpoint。若要把两个字用于一个已批准候选的局部参数位型，数值是否合法、候选是否改善原目标、完整模型身份是否一致、何时激活，都仍须由外层合同提供。本原语只负责规定缓冲区中的匹配后替换。

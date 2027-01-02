# HIA 全成本接受门：原产物资格与保存件读回

日期：2027-01-01（America/New_York）。基线：`8403ecd72bcc57559ac3b1a6cea24184d46dd1c1`。

**原 measurement 完整取回；四路各 295 个实际返回结果均与固定 workload 一致，Core/build/ELF/receipt 身份链一致。baseline 与 candidate 是同一产物，结果为 `unchanged`，没有 adoption，没有净优化收益声明。**

本次保存件审阅核对字节 SHA、静态 ELF 元数据和返回值，未新增 native 执行、evaluation 或求解器运行。原执行与本次只读核验的产物由主任务统一提交。

## 1. 原件完整性

- 原件：[HIA_MEASUREMENTS_R0.json](HIA_MEASUREMENTS_R0.json)，共 **1,097,469 bytes、17 页**，最后 `next_cursor=null`。
- 整件 SHA256：`54fc3ea21fa5dd73e8f32ad69073e7bd8294b786830eb00e49fcc1c1976c058b`，与服务签发 artifact ref 完全一致。
- 接手时已有前 4 页及第 5 页原作业 `x230 / 1a2d3f42cc8-5600-329f`；观察原身份至 terminal 后按字节区间读取，随后仅沿返回的 cursor 顺序取回剩余页。
- 用 Python 拼接原 `content` 字节、解析整数；未通过 JavaScript Number 重序列化 measurement。295×6 个输入 word 中有 **425 个位置超过 JavaScript 安全整数上界**，均保持精确 u64。
- 逐项结果、原件 SHA 清单、证明范围和 assumptions 见 [HIA_SAVED_REVIEW_R0.json](HIA_SAVED_REVIEW_R0.json)。measurement 文件保留原 artifact 字节，未重新排版。

## 2. 实际返回值

输入来自 [HIA_WORKLOAD_R0.json](HIA_WORKLOAD_R0.json)，包含 295 个唯一 `(function, arguments)` 项。逐项核对 measurement 的 index、函数、六个精确 u64 参数、实际 `status` 和 `values`；native 同时要求 `mismatch=false`。

| 原始记录流 | 实际结果数 | `returned` | 值符合 workload | 返回 0 | 返回 1 | 不匹配 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| baseline native | 295 | 295 | 295 | 265 | 30 | 0 |
| candidate native | 295 | 295 | 295 | 265 | 30 | 0 |
| baseline VM/reference | 295 | 295 | 295 | 265 | 30 | 0 |
| candidate VM/reference | 295 | 295 | 295 | 265 | 30 | 0 |

原记录合计 **590 次 native 调用、590 个 VM/reference 执行结果**。顶层 295 行 observations 的四路结果已与各 run 的 observations 全量交叉核对；这些重复视图不计为更多独立运行。

四路 run 均 `started=true`、`status=returned`、`returncode=0`、`termination_confirmed=true`；planned/completed/observations 数均为 295，`repetitions=1`、`warmup=0`。两侧 native trap 列表为空。VM report 明确 `native_code_executed=false`，每条 ledger 的 Core SHA、函数、状态和返回值均匹配。

## 3. 精确身份链

| 保存原件 | SHA256 | 绑定核对 |
| --- | --- | --- |
| canonical Core | `e4684623b03b31b1af8aee2721d0d9ef063f899edf80c1ce915641f11db85d44` | candidate、build、verification、两侧 evaluation Core、全部 VM ledger |
| object ELF | `9aa4f15288df70ad69a1b6060ac19ede7dff834ee6c458bb5ffaa7db7549d1ca` | 保存 base64 解码字节与 build object ref；1,408 bytes |
| 最终 shared ELF | `e871bfdf3729ba394a5b124220660e019a1dd45ab0ffeb9ed87f8d552d370282` | 保存 base64 解码字节、build、两侧 native report、measurement、evaluation、证明 subject；13,720 bytes |
| build receipt | `020cfaabbb6291700980b80ca9bf550e8a67123cd747c6c46f089b2a9620d93a` | 原文件字节、evaluation 与 native verification 的 build ref |
| native verification receipt | `1fe9d51e49dbf82cc964920e116c84c3e0ab7a1b17e636a7ace7f30826fd5ab8` | 原文件字节、worker 返回 ref、evaluation verification refs |
| evaluation receipt | `10c3fe1d7249c4f6bc4a229cf81f4887e44b6ee31e1deb25cf5b7f4dda6a2a30` | 原文件字节与 evaluate worker 返回 ref |

workload/objective 文件 SHA 与 measurement 中原 ref 相同；build、verification、evaluation 的 context 与 installation 身份相同。Core admission receipt 引用在原 worker report、build 与 evaluation 之间一致。

静态 ELF 检查确认 object 为 ELF64 little-endian ET_REL、最终产物为 ET_DYN，均为 x86-64。最终 ELF 唯一已定义动态导出为 `accept_net_gain`，未解析动态导入为 `abort`，符合 build inventory。object 与最终 ELF 的 `.text` 分别记录其实际 SHA，未用链接前 text digest 替代最终产物身份。

## 4. 形式化声明范围

原 receipts 的三项 claim 均为 `proved`，但含义不同：

- **`core_admission`**：标识的 checker 接受精确 canonical Core；这是准入谓词，不是语言 soundness 定理。
- **`encoding_check`**：同一标识实现重新生成、链接得到匹配字节与符号/ABI inventory；共同实现缺陷仍可能保留，不能单独构成独立语义精化证明。
- **`lowering_refinement`**：独立 `hepta.hia_safe_core.validate_safe_core_artifact` 对精确 Core/object/最终 ELF 报告 `proved`，域为 `hia.agent.safe-core.scalar-supplied-elf.x86_64.v1`。

最后一项的 **all-input property 仅适用于一个无环、无 borrowed/foreign entry 的 unsigned scalar 函数**：在明确 caller/loader/solver 假设下，独立 Core/x86/ELF 模型建立所有输入的 return/abort refinement、模型内存边界、SysV 保存寄存器/栈保持及模型终止。此函数接收六个 u64、返回一个 u64、无声明 effects。

模型、Python checker 与 Z3 4.15.4 属于信任假设；调用者须遵守 SysV AMD64，提供有效且不回绕、RSP 下方至少 16 KiB 可用的栈及正确返回地址；loader 须映射被检查字节并正确解析不返回的 `abort`。完整硬件 ISA 的内核级精化、任意调用者安全、并发/信号、硬件故障、实际资源耗尽、时间/侧信道和不同 HIA trap code 的 native 区分不在声明内。完整 assumptions 与 unproved obligations 保存在机器可读审阅中。

所有 checks 仍为 `execution_authority_granted=false`、`global_safety_proved=false`。有限 measurement 自身的 `universal_equivalence_or_native_refinement_proved=false` 原样保留；295 个样例的匹配不能替代独立、限定域的 all-input receipt。该性质也不证明上游收益/成本输入真实完整，不证明完整 HIA 语言、Hepta 全系统、在线学习收益或 RSI。

## 5. unchanged、成本与提交边界

baseline/candidate 的 artifact ID、URI、SHA 完全相同。目标 `artifact_bytes` 两侧都是 **13,720 bytes**，`improvement_ratio=0`、`outcome=unchanged`、`adopted=false`。一次 repetition、无 warmup 的调用时间也不能升级成稳定性能优势声明。

[HIA_COST_POLICY_R0.json](HIA_COST_POLICY_R0.json) 中 discovery wall、model tokens、model wall 的外部成本均为 null，`external_costs_complete=false`；evaluation 明确 `net_optimization_benefit_proved=false`。**外部成本仍为 unknown，不宣称全成本回本或净收益为正。**

已遍历整个 measurement：没有 service 历史成本记录、cost/history 字段或全局 cost-ledger 的 ID/URI/SHA。其中 **1,180 个 ledger** 都位于本任务四组重复 VM 视图中，schema 为 `hepta.hia.program-execution.v1`，绑定同一 Core；它们不是服务级成本总账。本保存件审阅只引用全局 cost ledger 的原 artifact reference，未另行取回其历史条目；提交不包含该服务总账，也不将全账归到本任务。

交付包含原 measurement、本说明和机器可读审阅，不包含全局 cost-ledger 内容。本说明未执行 adoption，也未授予生产运行权限。

## 6. 保存件复核入口

[verify_hia_saved.py](verify_hia_saved.py) 是实际一次性审阅脚本的可移植派生入口，保留逐值比较、SHA与静态ELF检查算法，以自身目录读取已交付原件；历史分页事实和原artifact refs从保存的审阅记录读取。原实际脚本SHA256为 `10a02db2f385d726f308ac7b8a400dda68e635a58516cf7b6e6d6da1bf11a210`，派生脚本为 `fdf630d3458b1a9e77938d0cd34ca34ffbe11cddfbda7920cc26da1b246d96a7`。

派生入口在本轮未另行执行，不增加已报告运行数；未来显式执行时输出单独的 `HIA_SAVED_REVIEW_REPRODUCED_R0.json`，不覆盖原审阅。它核对保存件一致性，不重新下载、运行native/solver或建立新的外部信任来源。

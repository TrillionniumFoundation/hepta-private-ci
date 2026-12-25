# HIA 预算内核：首次真实原生执行

源代码与 480 个工作负载用例先冻结于 `3a2c269d7321d23e2a5d05676e97f9e636ea2a5f`。
随后使用实际发现的 hepta-runtime HIA 契约完成 Core admission、直接机器码生成、
encoding check、独立 Core/ELF/x86 模型 refinement 和原生执行。没有改动冻结用例，
没有把参考 Python 的返回值当作机器执行结果，也没有生产 adopt。

## 已取得的证据

| 项目 | 首次实际结果 |
|---|---:|
| 冻结用例 | 480 |
| candidate 原生正常返回 | 480 |
| 其中返回拒绝码 UINT32_MAX | 240 |
| baseline/candidate 与各自 VM 返回不一致 | 0 |
| baseline/candidate ELF | 同一 SHA，13,728 bytes |
| 机器正文 | 2,276 bytes |
| 独立模型解码指令 | 364 |
| Core / machine 终端路径 | 6 / 41 |
| 模型中最大观察 stack 占用 | 728 bytes |
| 五个求解义务 | 非空前提 SAT；其余四项 UNSAT |

四项 UNSAT 对应模型中的内存范围、SysV 保存状态、终止覆盖与 Core-to-final-image
return/abort/caller-bytes refinement。所有五份 SMT 查询实际取回并校验原始 SHA。
`encoding_check` 的重发字节相等与独立 `lowering_refinement` 分别记录，前者不替代后者。

最终 ELF SHA256：`eb552ed77389de7c7258df948f460a843e450d350b4b0e9b7e35deeb9f2d1a6f`。
Core SHA256：`f590142a3caa6bdea292c4ed7b7330910a95f85f82c6f2d8b32a727a83cde61b`。
原始执行记录 SHA256：`f87238946d8a0c23d2c2d63eab4f16ee6c248c4147e02119f7d03dc56446f91a`。
`results/native_v1/original.zip` 保留机器码、目标文件、Core、原始 build/proof/evaluation、
480 条逐项测量、五个查询、完整返回的成本账本及请求生命周期；逐文件 SHA 在其 manifest 中。

## 功能与证明的边界

预算不变量的归纳论证见 DESIGN。这里的原生 refinement 把这个精确 Core 与精确保留
ELF 在声明的独立模型内联系起来，适用单 unsigned scalar、无循环的有限 Safe Core
profile。Python checker、Core/x86/ELF 模型和 Z3 是可信基础；真实调用者的 SysV ABI、
有效 stack、loader 映射、abort 解析与底层硬件仍是假设。它没有证明整个 HIA 语言、
浮点神经元、并发、旁路、现实资源耗尽或任意调用者安全。完整原始 proof 保留每项
assumption 与 unproved obligation。

## 测量与成本

本轮是同一产物 baseline/candidate 的资格执行，预设指标 artifact_bytes 均为 13,728，
返回 `outcome=unchanged`。每边 480 次 ctypes 调用总计约 1.083 / 1.101 毫秒，
包括 FFI 开销、没有 warmup、不是性能比较。native child wall 合计约 0.282 秒，
evaluation-through-report 约 10.503 秒，reference VM wall 约 9.044 秒。
这些分项可能包含或重叠，不能相加编造总时间。

成本账本包含服务观察到的请求前缀；无 context 的 discovery/read 不能唯一归因，
外部模型成本未计量。因此 `full_search_cost_complete=false`、
`external_costs_complete=false`，没有净优化收益声明。原始上下文的执行预算、
profile 与 request key 保持不变，已取得 planned-workload/report/termination 完成状态。

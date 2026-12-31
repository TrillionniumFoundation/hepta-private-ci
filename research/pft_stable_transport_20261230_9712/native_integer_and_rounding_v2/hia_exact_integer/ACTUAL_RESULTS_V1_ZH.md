# HIA 精确整数原语：已完成一次真实原生链

## 结果

四个 `u32` 输入的完整乘积比较已完成实际 `admission → direct shared emit → lowering_refinement → evaluate`。`compare_u32_products(a,b,c,d)` 对实整数乘积 `a*b` 与 `c*d` 分别返回 0、1、2，表示小于、相等、大于。服务接纳的 canonical Core 与冻结 source JSON 逐字段完全相等；差异只有文本末尾换行。

本次只有一个 candidate、一个实际 build、一项独立 native refinement 和一次 evaluate。baseline 与 candidate 使用同一 ELF。两侧各实际调用 96 次，全部正常返回并与冻结期望相等；两侧 VM 参考观察也各有 96 条。只读汇总逐条核对了 384 个返回值，没有重新执行模型、HIA 源、ELF 或求解器。evaluate 的 `planned_workload_complete`、`report_complete`、`termination_confirmed` 均为 true，outcome 为 `unchanged`，没有 adoption。

这是一个可用且受明确范围约束的精确算术底座。四 `u64` 输入的 128 位乘积比较仍未闭合：其数学方案与本地有限控制已经完成，但所用右移不在当前两个独立机器核验配置的操作范围内。它没有提交 admission/build/proof/evaluate，更没有被改名成 `u32` 成果。

## 五项独立机器证明的含义

这五项查询共有 **1 项 SAT、4 项 UNSAT**，不能读成五项 SAT 或五份独立等价性证明。

| 查询 | 实际结果 | 排除或建立的内容 |
| --- | --- | --- |
| caller_contract_nonvacuous | sat | 存在满足 caller/stack 前提的状态，避免空前提下的真命题 |
| machine_memory_access_bounds | unsat | 没有符合前提却越过模型内存边界的机器执行 |
| sysv_stack_alignment_and_preservation | unsat | 没有破坏模型内 SysV 对齐或应保存状态的执行 |
| all_inputs_reach_a_terminal_model_outcome | unsat | 没有符合前提却缺少 Core 或机器模型终态的输入 |
| core_to_final_image_return_abort_and_caller_bytes | unsat | 没有 Core 与最终机器图像在返回、abort 或 caller bytes 上不一致的输入 |

方法为 `independent_scalar_call_supplied_elf_validation`，使用保留的实际 object/最终 ELF，没有用重新发射的字节代替输入。Z3 版本为 4.15.4，原始 checker、binding、library SHA 与五份 `.smt2` 均保留。五份查询的字节长度分别为 237、243、2,347、1,218、2,154，逐份 SHA 与原报告和 artifact 引用一致。

最后一份原始查询声明四个任意 64 位 `abi_word_i`，并分别提取 `31:0`，没有把入口寄存器高 32 位限定为零。因此脏高位属于本次独立模型下的 ABI 核验范围。96 条实际 ctypes 调用本身不构成这个全输入结论，也没有另做脏高位硬件注入测试。

服务实际计数为 12 个静态操作、13 个展开标量操作、2 个 helper 调用、2 个源 call site。模型有 1 条 Core 终态路径、4 条机器终态路径、126 条解码指令、183 个符号机器步；模型观察的最大栈占用为 408 字节。408 字节不是实测进程 RSS。

核验本身报告耗时约 0.272436868 秒。它建立的是给定 Core/x86/ELF 模型和 caller/loader/Z3 假设下的性质；Python checker 的形式可靠性、完整硬件 ISA、真实栈耗尽、并发、信号与侧信道仍不在该结论中。

## 原生工件与费用

object 为 1,640 字节，最终共享 ELF 为 13,768 字节。direct build 使用 GNU ld 链接其已生成 object；报告明确 `llvm_codegen_used=false`、`external_assembler_used=false`、`fallback_used=false`。只有 `compare_u32_products` 被动态导出。

| 已唯一归属的服务步骤 | wall 秒 |
| --- | ---: |
| 四份 artifact 保留合计 | 2.741137489 |
| context 建立 | 0.704736806 |
| candidate admission | 0.693524019 |
| 单独 Core admission 核验 | 0.691930219 |
| direct shared emit | 0.851692346 |
| 独立 native refinement | 1.272312341 |
| evaluate 至报告 | 2.499272131 |
| 上述相互不重复的服务片段合计 | **9.454605351** |

完整原始成本账为 1,756,956 字节，SHA 已核对，含 7,922 条记录。仅 4 条有本次 context，合计 3.509458925 秒；通过本次唯一请求 ID，另外明确归属了四份 artifact 与 context 建立的 5 条记录，共 3.445874295 秒。其余 7,913 条未按本次成本归属；原始 7,918 条 unscoped 记录中只有这 5 条有本次唯一请求身份。

原账的全局未归属 discovery/artifact/read 耗时 3,407.016316781 秒并不是本次实验费用，故没有加入 9.454605351。模型成本、完整发现成本和 evaluate 之后的证据读取/恢复/打包成本也不在这个已归属片段合计中；它不是全研究成本、端到端用户等待时间或净收益。原账保留 `full_search_cost_complete=false`、外部成本 null、`external_costs_complete=false`。

两侧 native 子进程 wall 分别为 0.223877474 和 0.227038298 秒，总计 0.450915772 秒；VM 参考 wall 总计 1.613234464 秒。它们已经包含在 evaluate 的 2.499272131 秒中，不能重复相加。独立 proof 内部的 0.272436868 秒也已经包含在对应 verify 步骤中。

两侧 96 次 ctypes 调用计时总和为 209,050 和 212,429 ns，中位数分别为 2,058.5 与 2,110 ns。该数值含 FFI 开销，来自同一个 ELF 的两个顺序运行，不是优化速度比较。native CPU 与峰值 RSS 未独立计量；512 MiB、120 秒 native、900 秒 context 是请求上界，不称独立观察到的 cgroup 上限。

实际报告属于先独立 proof、后普通 evaluate 的链。它没有发行 `scalar_call_execution_profile` 标记，因此不宣称另一个需要管理员选择的同 child 重复证明、完整 live RX 前后观测执行模式已启用。

## 关键身份

| 对象 | SHA-256 |
| --- | --- |
| 冻结 source 文本 | f60991c05edb13695f8440b658a12f025afeb248984072c97ae8e3e04be9cd33 |
| canonical Core | f73694fffacbc1bac26346d191bb21822395977d97b326732a67d10168508714 |
| object | 7cf0d21957176559dd299715fa3c545f942f41bdea855f6c9a33ff2387e95b9c |
| 最终 ELF | 8e36bd70ddb4000e9e0efeb47dce57bf763e9d47f9dee7a4842d24bff8774fdd |
| 完整 native proof 原件 | a925b3fd4938a2a1fca3beb9c74dc27903796ee18fa39b8126b30f9436759c5b |
| native proof receipt | 953833e522252ba7fdb54c3ef9edf02502cb4bda8ee1bcbc9589a3259af968bd |
| measurement 原件 | eb8f6bd410351e279442b2681e4d57ef4a7797de7c032ed8f6ac5f56bdc776fc |
| evaluate receipt | 33a76c123864f4418404a2b4b20d3bc137eeb0120bb69ebf37da31ad1d65c147 |
| 完整费用账 | a2ac2af8ff7fd25ae448931cda8b7f2dbbcd85783bc83642e7c72515441a08f8 |

## 重连与证据恢复

在 native proof 完成、沿原上下文进行 evaluate 的阶段，环境重连清除了 tmpfs。远端 HIA 服务任务未重提；同一 accepted job 取得 completed 终态。输入 source/workload/objective/cost-policy 的原文本、每一步实际请求与返回保存在会话 store，随后恢复。

作者源码、理论、协议和原始本地控制 stdout 从本轮已公开的工具文本恢复，并逐 SHA 对上重连前观察的值。没有重跑本地控制或 native 实验。object、ELF、proof、measurement 和成本原件从原发行 artifact 只读取回并逐 SHA 核对。

原始 55 文件 source freeze 的字节未恢复，只保留重连前观察到的 SHA `f0d8cd83933ef15860fba1a3bf8cee232c2ee34539159c31ecc15f89558a3f6d`，也没有把新的交付清单伪装成它。该证据保管缺口明确保留。恢复后的作者文件、实际执行输入和全部关键远端结果已有新的交付身份和持久检查点。

完整 raw 成本与 build 内容含服务历史、远端路径，归入 private 包；公开包只有作者源码、证明解释、五份针对本原语的 SMT、脱敏汇总与身份。没有实际模型/NPZ/权重/训练/多节点运行，完整 8192 位有理数求解器也未迁移。

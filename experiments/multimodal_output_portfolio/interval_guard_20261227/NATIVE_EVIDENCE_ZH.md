# HIA 三动作区间控制器：最终原件与证据边界

## 已经完成什么

本轮实现并核验的是一个六个 `u64` 输入、一个 `u8` 输出的三动作选择器。动作 0 是既有策略；只有候选动作的矩上界严格低于动作 0 的矩下界，才切换至候选中上界最小者。候选并列时优先动作 1。任意区间下界大于上界会触发 trap。它为已获有效矩区间的控制决策提供一个可核验执行环节；区间本身的有效性、神经网络前向、指数/对数运算和模型训练不由这个函数证明。

完整 `measurements.json` 为 1,188,344 字节，SHA256 为 `7b1f3ba0bee28064a24aea0225c674d8173a39603d96db6a03c81eddad967814`。完整 `cost.json` 为 1,005,339 字节，SHA256 为 `6612025c5e7d903365952c6a0d82ff7f538aab62e1dcc4355113630592e35aad`。二者均按服务器给出的原 artifact 引用和连续游标读取，原始页内容拼接后整体摘要命中；没有截断重写为摘要。[原件验收回执](review/NATIVE_ARTIFACT_REVIEW.json)

Python 原生整数解析后，368 个输入与冻结 workload 逐行、逐参数完全一致。365 个有效案例的 Python 参考值、两侧 native 返回值及两侧 VM 返回值均一致；3 个无效区间案例的两侧 native 均以 `-6` 返回码终止，VM 均记录 trap。303 个案例含大于 `2^53` 的参数，共 1,316 次出现，最大参数精确保留为 `18446744073709551615`。这次复核没有再次运行 evaluate、native 二进制或 SMT 求解器。[逐例复核源与结果](review/review_native_artifacts.py)

## 五项证明义务的具体含义

独立验证器针对固定 Core、目标 ELF、object 和链接关系给出五项结果。不能把五项查询都写成 UNSAT：第一项检查调用者假设是否可满足，其预期结果是 SAT。

| 义务 | 记录结果 | 具体范围 |
|---|---|---|
| caller_contract_nonvacuous | SAT | 调用者合同并非矛盾条件，证明没有靠空输入域成立。 |
| machine_memory_access_bounds | UNSAT | 在声明的调用者与内存模型下，找不到越过模型允许边界的机器内存访问。 |
| sysv_stack_alignment_and_preservation | UNSAT | 在模型允许的返回路径上，找不到违反 SysV 栈对齐、保存寄存器与栈恢复要求的行为。 |
| all_inputs_reach_a_terminal_model_outcome | UNSAT | 在这个无环模型域中，找不到不能到达返回或终止结果的输入。 |
| core_to_final_image_return_abort_and_caller_bytes | UNSAT | 找不到固定 Core 与固定最终映像之间的返回值、abort 行为或所建模调用者字节效果差异。 |

全部义务均绑定各自的完整 SMT 查询摘要；回执同时绑定 Core `14e8002a45dfae59dc3a193b852fe12b46ea82f1eaeda407ac1c735754c9fdc8`、ELF `fd88f493d76bfcf04c2b9bbf220be62a3e1f961e1f4ac1b236a51cf1e75e7954`、object `5c541286808aabc967e61cdd60a06174e1a12460a8c5dd383ec4ca715cc25c2d`。复核确认了这三件完整原字节及 build receipt 的身份。[独立 native 证明原件](native/native_evidence.json)

## 调用者合同及未证明部分

被验证的是单个无环、无符号标量函数，参数和返回类型固定，foreign/borrowed entry 不在该 Agent 暴露的入口范围。调用者须遵守 SysV AMD64 ABI，提供有效返回地址和至少 16 KiB 可用、不会回绕的栈空间。模型要求加载器映射被检查的同一份 ELF 字节、立即绑定 abort 槽至不返回的 libc abort。恶意符号替换不在合同内。验证器记录的最大模型栈占用为 400 字节，不能据此删除合同要求的 16 KiB 调用者空间。

Python Core/x86/ELF 模型、规范检查器和指定 Z3 实现属于受信任基础；不存在对这些实现和完整硬件 ISA 的机器检查式健全性证明。native trap 只承诺不返回的 abort 行为，不承诺区分每一种 HIA trap 代码。不包括并发、信号、硬件故障、栈耗尽、计时/侧信道、任意 native 调用者安全或完整 HIA 语言健全性。[原件中的 assumptions 与 unproved obligations](native/native_evidence.json)

数学上的正核有限时域策略改进结论还要求：每个相关状态上提供的 Q 区间确实包含目标策略的真实条件矩，且改进残差满足规定条件。这个区间选择器没有从神经预测值自动推出这样的全状态区间。不能把 guard 的整数域精确性替换成真实生成器的区间有效性或四模态全局最优性。

## 成本归属与数值范围

成本原件包含 4,536 条服务记录，其中只有 4 条明确属于本 context。其余 4,532 条 `context_id=null` 的历史请求共计 470,560,877,171 ns，不能计为这次 guard 的成本。独立审阅使用 Python 整数计算，确认下面四项之和恰好等于原件记录的 context 前置工具时间。[成本独立复核](review/COST_REVIEW.json)

| 记录阶段 | ns | 秒 |
|---|---:|---:|
| candidate | 62,945,992 | 0.062945992 |
| 第一次 verify | 107,855,821 | 0.107855821 |
| emit | 251,623,621 | 0.251623621 |
| 第二次 verify | 933,166,030 | 0.933166030 |
| 上述四项合计，evaluation 之前 | 1,355,591,464 | 1.355591464 |
| evaluation 至原件生成 | 11,473,554,057 | 11.473554057 |
| evaluation 内 native child 时间 | 7,750,274,225 | 7.750274225 |

最后一行属于 evaluation 的组成部分，不能再加到 evaluation 时间上。measurement 中的 reference VM 时间为 3,014,533,968 ns，也是此次 evaluation 的内部记录。365 个正常调用各自的 native 时间另有逐条记录，包含 ctypes FFI 开销；它不是整个编译、验证、子进程启动、调度或神经生成过程的总时间。[evaluation 原件](native/evaluation.json)

模型推理 tokens、模型耗时和无归属发现操作没有完整独立计量；`external_costs_complete`、`full_search_cost_complete`、`net_optimization_benefit_proved` 均保持 false。因此不能把局部服务时长写成全部研究成本，不能据此声称推理加速、能耗节约或净优化收益。

这次 native evaluation 的比较两侧使用同一原件，指标为 artifact bytes，两侧均为 13,712 字节，结论是 `unchanged`，未 adopt。这是一条已经执行且有证据的正确性链，不是一次得到加速结果的编译器优化实验。[构建原件](native/build_receipt.json)

## 发布约定

小型证明、构建、evaluation、ELF、object、审阅源及回执可作为普通 Git 文件。完整 measurements 与 cost 超过仓库 512,000 字节单 blob 限制，应作为经授权的完整 release assets 发布，保留各自字节数、SHA256 和真实下载 URL。不得把它们切成多个 Git blob、修改仓库门禁或用压缩摘要冒充原件。中间分页 hex 和重复累计前缀只用于恢复，不是面向用户的交付物。[发布清单](PUBLICATION_MANIFEST_V2.json)

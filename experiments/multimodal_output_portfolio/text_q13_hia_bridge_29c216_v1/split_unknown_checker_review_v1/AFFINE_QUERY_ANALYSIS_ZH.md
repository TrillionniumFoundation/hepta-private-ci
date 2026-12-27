# 第五义务 UNKNOWN 的具体静态结论

## 已读证据

两份 split 官方 evidence 都完整且状态为 UNKNOWN：sum 共 60.228416097 秒、177 decoded instructions、16 machine terminal paths、1,193 symbolic steps；affine 共 60.048594858 秒、112 instructions、2 paths、131 steps。双方前四义务均达到预期，最后 return/abort/caller-bytes 等价查询超时。没有 native evaluate，也没有反例。

已完整读 affine 的第五 SMT：1,555 B / `cbe8f81dbe9fb4c0b3e70d8814c29ee0050b64153abd740354677ec5338899d2`。sum 第五 SMT 在本记录形成时尚未取得，不能把 affine 的具体表达式结论直接追认给 sum。

部署身份已核：`hia_safe_core.py` 为 fbe0eaaf…，`hia_safe_core_x64.py` 为 dc28de7f…，`hia_safe_core_partitions.py` 为 402e96f8…。后两份官方 GitHub 读取响应的完整 structuredContent.content 已保存，正文 hash 与两份 evidence 中的 checker source 身份一致。未把本地旧 7daf8c6f… 的 x64 overlay 当作部署源。

## affine 原式

令 p=(abi_word_1==21203)，A=21203*abi_word_0，B=32768*abi_word_0，C=8192*abi_word_2，环宽 64。去掉原式中的真值/假值外壳后，返回否等价是：

`ite(p,A,B)+C != ite(p,A+C,ite(!p,B+C,0))`。

双方 abort 恒 false。caller-memory 比较只是同一初始数组的 ITE，没有 Store。p 真时两边同为 A+C；p 假时同为 B+C。该公式在位向量语义下为假，不依赖 α 只取两词的外部调用域；当前 Core 在其它 α 上也按 p 假分支定义。

这是原查询的手工语义分析，不是新 SMT 结果或官方完成证明。源码所见的默认 `merge` 不在最终 return/memory ITE 上做 canonical simplification；`prove_query` 直接将 assumptions 与 violation 放进普通 `z.Solver`。因此机器路径少、符号步数少并不自动让合并式的位向量证明容易。不能据此断言 solver 内部唯一耗时来自乘法、数组、某种具体 tactic 或某条 ISA 指令；没有做 profiler 或新运行。

## 机器模型边界

x64 源逐指令解释确切 ELF text，并做完整 decode inventory、call relocation 对照、有限路径/步数、stack 与 SysV 返回检查。IMUL 保留 signed-extended 乘积的低 64 位；CF 按 signed truncation 建模，ZF 用独立不定 Bool，而非伪造旧值。内存 stack-word cache 的每次重叠写先失效，普通 caller-memory 是独立数组。

本案原 SMT 中没有未消除的 IMUL flag、stack byte 或 native-register 符号进入最终不等式；只剩三个 ABI word、RSP assumptions 和同一 caller array。这支持“最终表达式结构待规范化”的具体诊断，不能泛化为全部机器模型正确性证明。

## 既有 terminal-cross-product 路径

已部署源码支持显式 `terminal-cross-product.v1` 的可选 final_refinement_strategy。它不是只选容易的分支，也没有只核保存病例：

- 从实际 Core/machine 完整 outcome 清单构造全部 Cartesian product；abort 也保留。
- 除每格返回/abort/整个 caller-memory 比较，还另证 cross-product coverage、Core 路径互斥和 machine 路径互斥。
- 32×32 路径门、总格上限 256、每 query 16 MiB、总 query 64 MiB，超界拒绝；cells_pruned=0。
- 第一至第四义务与原五个主义务名不改。每格带真实 guard；所有计划构造、结构查询、单格查询、原件保存与源后验共用原一个 deadline，没有每格 60 秒重置。
- query 原字与 solver result 先保存；unknown 不被 aggregate 改为完成，全部 subquery 达成才 complete=true。

在 coverage 和两侧互斥成立时，每个 ABI 输入恰好落到一对 terminal outcomes。该格的 kind、非 abort 返回值及 caller memory 相等即推出原 merge 观察相等。互斥要求比允许重叠且偶然同值的原 merge 更强，可能增加拒绝，不会因省略重叠格而弱化成功含义。

此源码说明不能代替正式服务 route/profile/replay 消费合同。原 scalar-call 指南没有暴露可任意传入该字段的 wire 承诺。根正在取得更新的正式 manifest；作者没有自行使用新字段、改部署配置或运行它。只有官方当前合同明确支持并完整接回 evidence 消费时，才可作为真实服务路径。

## 两个最小可审方案

首选排查边界是正式合同是否已有完整分区策略；若已有，保持全部义务、输入、native 产物和原总时限，根可按正式合同办理独立新 proof。此审阅不授权重放旧请求，也不保证成功。

另已制作独立表示候选 `runtime_hia_q13_affine_terminal_alignment_v3`：helper 接 x,z,small，先算两套完整 affine，再 select；导出只 compare/call/ret。该变更对当前 affine Core 全 u64 输入等价，在原封闭调用域与最早 generic mixed Core 等价，未改变任何 expected。它不改 checker，且只针对已实际读到的 affine query 结构。sum 保持原字，不能承诺也被解决。

本轮不新造更小批次、不加 timeout、不删 memory/abort/ABI/coverage 义务、不添加量化值 assumptions、不将 workload expected 编入 Core，也不以本地 ctypes 或数学解析替代官方 proof。

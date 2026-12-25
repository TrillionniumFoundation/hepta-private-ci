# HIA 完成约束核：实际原生执行与独立语义检查

源已先发布于 `803caeafbbe7ff034661baa99e6c0c4e84817596`；冻结 SHA 为 `640c4c60d2312564c6a7fa2946c8955b53f09bcd6407b60ae1142d4502a4386b`。本次将输出组合的可完成性约束做成 HIA 原生无符号整数核，完成实际编译、独立模型检查及两组各512案例的原生执行。

## 1. 核承担的职责

`completion_admit(action:u32, missing:u32, ready:u32, steps:u32, budget:u64, reserve:u64) -> u32` 返回0或1。action/missing为四位模态掩码，ready的三位分别绑定提交能力、实际候选动作后端能力与一次联合后继完成所有尾部的能力。非法编码直接拒绝。

当所有必需输出已完成时，可在提交就绪且预算覆盖完整预留时提交。否则候选动作必须非空、只包含未完成模态、后端就绪且至少有一步；仍有尾部时要求至少两步并存在一次联合尾部完成能力。reserve由调用者提供同单位、无溢出、与实际服务和状态版本绑定的保守完整费用界。

因此，本核对“当前动作加至多一次联合后继”的完成类实施必要且充分的布尔判定；步数大于2也不自动扩展为任意长后继搜索。它不计算质量、NDU续值、最优组合权重或生成模型。真实后端能力、完整费用界和版本一致性仍由调用者履行。

## 2. 实际生成和验证

候选是40操作、一个无环块、六个无符号ABI参数的Core v6。原始工作负载的u64最大值保留原JSON整数文本，未经过JavaScript数值重序列化。安装身份、Core规范化摘要、机器码和链接产物均保存在原件中。

实际最终ELF为13,720 B，SHA `9339414ed2681cc2d996f7d83641c1a49d8f9c6ad27371980f306a19c4edb76d`。HIA后端生成机器码，实际GNU ld 2.42链接；未使用外部汇编器或LLVM代码生成。工具编排仍运行在Python环境，不能把这个整数核描述成整套Python或大模型已被HIA重写。

三项检查实际通过：Core准入、同实现重生成的encoding_check、独立Core/x86/ELF模型的lowering_refinement。后者使用Z3 4.15.4；五项查询依次为调用前提SAT、内存访问界UNSAT、SysV保存状态/栈对齐UNSAT、全输入终止模型义务UNSAT、Core至最终ELF返回/abort/调用者字节一致性UNSAT。五份原始SMT及查询摘要均保留。

独立检查实际0.18844568904023618秒，解码244条指令、252符号步骤，Core终端路径1、机器终端路径2，观察到的模型最大栈占用568 B。模型假设调用者遵守SysV并有16 KiB有效栈，加载器映射精确文件、abort按合同解析；Python检查器、独立ISA模型与求解器属于信任基础。此结果覆盖该精确标量无环入口，不外推整个HIA语言、完整硬件ISA、并发、信号、故障、侧信道或实际资源耗尽。

## 3. 两组原生执行

512个预先固定案例包含全部256个action/missing组合、128个就绪组合、64个步数/u64边界、32个预算不足、16个非法编码、16个部分尾部组合。期望值由独立Python集合语义产生。

| 原生组 | 计划/完成案例 | 返回值不符 | 实际退出 | native计时合计ns |
| --- | ---: | ---: | ---: | ---: |
| baseline | 512/512 | 0 | 0 | 1,396,083 |
| candidate | 512/512 | 0 | 0 | 1,362,311 |

两组各重复一次、无warmup，共1,024次实际测量调用；所有观察均returned，进程结束已确认。计时包括ctypes标量FFI开销，两个组使用同一个ELF。目标artifact_bytes均为13,720，差为0，正式结果为unchanged；这不是速度收益或净收益实验。没有模型调用、训练更新或生产slot采用。

context、candidate、Core检查、emit、native检查和evaluate六个原H任务均实际succeeded/0，完整持久输出、终态发布与双EOF已确认。独立检查器的proved与原生512案例是两个不同层面的证据，不能互相替代。

## 4. 完整测量归档与成本读取状态

原 measurement 的26页现已完整采回，共1,640,766 B；完整 SHA256 与工件声明一致：`17bdeb503ef9b98741e0a94063c00adce443377797061abee2fe2956d5d1cad6`。本次只恢复既有工件，没有新增原生调用、模型调用或科学实验。

EVIDENCE.tar.gz保存八份冻结源、六份工具报告、实际ELF/object、构建/两份验证/评价收据、完整独立模型证据、五份SMT、两组完整native_runs、原measurement全文及完整采回收据。保留的native_runs仍是原JSON第884至75,987字节的精确子串；同时保留此前131,072 B前缀，便于核对旧投影。

完整measurement还包含两组各512例的参考VM执行及512条原生/VM成对观察。两组参考运行均实际退出0、完成512/512且结束已确认；每例baseline native、baseline VM、candidate native、candidate VM四者返回值一致。reference_wall_ns为6,558,991,141；它属于原evaluate记录，并非这次采回重新运行的计时。结构中重复引用的观察不重复计作新调用。

full_cost_ledger仍仅取得前327,680 B，原第6页读取身份为unknown；没有换读取身份绕开该状态。它是科学完成后的工件读取问题，不改变原evaluate已经确认的终态。此前不完整measurement归档保留在旧提交和ROG public_results_v1，本次完整版本位于public_results_v2。

成本工件含context_id=null的全局历史，不能将其全部归入本核。仅已知其开头字段context_tool_wall_ns_before_evaluation=1,373,631,379；未取得完整成本账本，外部成本仍不完整，正式net_optimization_benefit_proved=false。不公开无关全局历史。

机器可读SUMMARY.json、ACTUAL_RECEIPTS.json和逐成员EVIDENCE_MANIFEST.json给出各项范围。仍需将该入口接到真实版本化生成动作、实际费用预留和产品提交路径，并验证整条执行链；本结果关闭的是这一固定完成约束核的原生正确性验证阶段。

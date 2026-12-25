# HIA 整数参数场单步：原生验收与未闭合回收项

本目录冻结并执行的是 Q24 输入上的独立整数系数单步 \(y=2x+1/4\)：原始整数输出为 \(2X+2^{22}\)，合法范围 \(0\le X\le3\cdot2^{24}\)，越界进入 trap。它包含比较、常量、两次 checked add 与终止分支。它没有执行小数乘法或 Q24 除法。

## 实际链路

已从本目录 Core 经 hia-direct 生成原生 ELF。构建回执注明未用 LLVM codegen、未用外部 assembler、使用 linker。构建时的 native_execution_observed=false 仅表示该阶段未执行；后续独立 evaluation 已实际运行。

固定原生 artifact 的 SHA-256：

`1e3edacc4bcf972818c3a02abe3314cf97396cdd2e73f16f91f157286c221b7c`

三个冻结必需检查 core_admission、lowering_refinement、encoding_check 均返回 proved。lowering_refinement 使用实际 Z3 4.15.4 和独立 Core/x86/ELF 模型，范围是一条 unsigned scalar acyclic 函数，且依赖声明的 SysV caller、16KiB活栈、loader与abort解析、checker/solver正确性等条件。它不是完整HIA语言、任意硬件、并发或资源耗尽的安全性定理。[原验证结果](NATIVE_VERIFICATION_RESULT.json)完整保留所有假设与未证明项。

原正式 evaluation job 为1a287a7f5a0-774e-45ce，request摘要a917a5e7df4a33719b7523d900232f2ef30221a761e93ff12e191ad9b59429bc。原worker最终返回 completed、planned_workload_complete、report_complete及termination_confirmed。两臂使用完全相同的原生artifact。

| 原生观察 | baseline | candidate |
|---|---:|---:|
| 正常输入数 | 301 | 301 |
| 与冻结原始整数公式不一致 | 0 | 0 |
| 越界输入按预期abort | 3 | 3 |
| 正常调用FFI计时总和，ns | 409455 | 427224 |
| normal子进程wall时间，ns | 105716151 | 124144243 |
| artifact字节 | 13720 | 13720 |

每臂仅一次、无warmup。三个trap分别在独立进程观察，returncode均为-6，每个进程wall时间约1.23–1.24秒。正常FFI时间不包含这些进程启动、控制或全部验证成本。选定的正式优化指标是artifact_bytes，结果unchanged、adopted=false；上表不支持速度提升。

根读回脚本对每个正常输出重新计算 \(2X+2^{22}\)，同时核对冻结workload、所有abort位置、native摘要、完成位、重复数和计时求和。它只读取已有执行结果，不重跑eval。[读回回执](ROOT_NATIVE_READBACK.json)与[完整native_runs片段](NATIVE_RUNS_EXTRACT.json)均保存。

## 小数profile的原始失败

原先 \(y=1.5x+1/4\) 的冻结profile在checked multiplication处超出已安装SafeCore支持范围。其native验证没有提供proved lowering_refinement，正式evaluation按原门槛返回E_HIA_CLAIM_REQUIRED。原件保存在[小数版拒绝结果](../hia_scalar/EVALUATION_REJECTION_ORIGINAL.json)。该版本的304案例没有被记为实际原生通过。整数profile另行冻结，没有把更换系数伪装成原小数profile修复。

## 完整artifact回收尚未结束

原evaluation状态完成与全部附件已完整取回是两个不同事实。native_runs完整JSON位于最初prefix内，已可逐项审阅；measurements与cost附件仍只取回连续前缀，尚未取得EOF并验证完整artifact的声明SHA-256：

| 附件 | 已取回连续字节 | 完整artifact SHA验证 |
|---|---:|---|
| measurements | 260608 | 未完成 |
| cost | 163072 | 未完成 |

[回收manifest](recovery/PARTIAL_MANIFEST.json)、[原读取身份与错误](recovery/PARTIAL_RECEIPT.json)及[原始前缀包](recovery/hia_partial_recovery_bundle.tar.gz)保存已有数据。后继原读取操作仍返回unknown，operator读取出现原job目录FileNotFoundError；这不能推出历史未执行，也不能用新的请求身份消除该不确定性。没有重做evaluation。

状态回写循环、多Cell物理执行、任意矩阵场的特殊函数编译、小数定点误差、模型owner采用与训练完整成本仍是后续义务。

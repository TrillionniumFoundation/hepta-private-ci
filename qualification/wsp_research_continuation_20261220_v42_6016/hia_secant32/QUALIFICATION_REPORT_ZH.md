# 有限 DAG F64 成对支配门：实际 32 项资格结果

## 实际结论

唯一已准入请求完成，真实外层终态 exit 0。32/32 项均符合冻结预期：11 项充分条件成立、7 项数学拒绝、14 项输入预检拒绝。全部返回按完整 u64 检查，高32位均为0；两份输入只读、canary、完整输出和拒绝哨兵全部通过。32项独立 Python 无界整数 reference 各执行一次，没有重复先前资格或实际模型计算。

新 ELF 为141784 B，SHA256 `0ab339892ac547a26ec9482aa831ccb11453d765b4adff9b463701639d24d52a`。唯一准入目标为 `hia_finite_dag_secant_pair_v1`；实际公开符号另有 `secant_compare_f64_bits`，外部调用次数为0。执行一次 assembly、两次实际 emit（包含 compile wrapper 内重发射）、一次共享链接和一次目标 ELF 装载。

结果只闭合固定 F64_PAIR_DOMINANCE 的计算功能门。它没有验证真实 checkpoint、hybrid来源、NDU收益或生产部署。原177世界/76984状态的一般 Fraction 值没有被这个F64接口验收；冻结方法中的“177状态”措辞错误已由root准入明确纠正，不修改原执行源。

## 资源和分项成本

| 观察范围 | CPU | Wall |
|---|---:|---:|
| 父层 wait4 完整子进程观察 | 1.230460 s | 1.270256276 s |
| worker自身 | 1.142534 s | 见原RESULT |
| worker已回收编译子进程 | 0.067945 s | 包含在编译区间 |
| parse/emit/link及回执，自身+子进程 | 0.703256 s | 0.715158472 s |
| 32次独立参考 | 0.056427 s | 0.056396409 s |
| 32次目标调用区间 | 0.031995350 s | 0.033328686 s |

分项存在包含关系：reference与native在“所有case及I/O”区间内，不能重复相加。目标调用区间包含FFI与计时边界，不是硬件指令剖析。wait4 maxrss为53588 KiB；父层自身CPU为0.178653 s。没有声称cgroup总峰值。实际结果满足CPU30秒、wall45秒、outer55秒及固定内存/输出封套。

97次fegetenv、33次fesetenv、64次只读mprotect、96个独立mmap均按合同发生。正最小subnormal例确实安装hostile MXCSR；每次目标均保存前后环境并恢复原MXCSR。仅承诺MXCSR相同，完整32B快照保留用于审阅。

## 固定32项原结果

| 序号 | 固定样本 | Core返回 | 数学或预检预期 | 实际输出 |
|---:|---|---:|---|---|
| 0 | weak_leaf_equal | 0 | 成立 | 完整同字 |
| 1 | strict_leaf_positive | 0 | 成立 | 完整同字 |
| 2 | strict_leaf_equal_refused | 0 | 数学拒绝 | 完整同字 |
| 3 | negative_forcing | 0 | 数学拒绝 | 完整同字 |
| 4 | complete_residual_cancellation | 0 | 成立 | 完整同字 |
| 5 | positive_secant_strict_path | 0 | 成立 | 完整同字 |
| 6 | zero_secant_blocks_strict_root | 0 | 数学拒绝 | 完整同字 |
| 7 | opposite_secant_sign | 0 | 数学拒绝 | 完整同字 |
| 8 | zero_denominator_nonzero_numerator | 0 | 数学拒绝 | 完整同字 |
| 9 | signed_zero_child_and_hybrid | 0 | 成立 | 完整同字 |
| 10 | two_successors_strict | 0 | 成立 | 完整同字 |
| 11 | positive_min_subnormal | 0 | 成立 | 完整同字 |
| 12 | negative_min_subnormal | 0 | 数学拒绝 | 完整同字 |
| 13 | four_maximum_magnitude_forcing | 0 | 数学拒绝 | 完整同字 |
| 14 | maxfinite_intermediate_cancellation | 0 | 成立 | 完整同字 |
| 15 | no_designated_roots | 0 | 成立 | 完整同字 |
| 16 | multiple_weak_roots | 0 | 成立 | 完整同字 |
| 17 | max_n4096_E16384 | 0 | 成立 | 完整同字 |
| 18 | bad_magic | 1 | 拒绝前不写输出 | 完整同字 |
| 19 | unsupported_numeric_mode | 1 | 拒绝前不写输出 | 完整同字 |
| 20 | nonfinite_node | 4 | 拒绝前不写输出 | 完整同字 |
| 21 | nonfinite_edge | 4 | 拒绝前不写输出 | 完整同字 |
| 22 | excess_state_count | 2 | 拒绝前不写输出 | 完整同字 |
| 23 | excess_edge_count | 2 | 拒绝前不写输出 | 完整同字 |
| 24 | truncated_node | 2 | 拒绝前不写输出 | 完整同字 |
| 25 | short_expected_header | 2 | 拒绝前不写输出 | 完整同字 |
| 26 | wrong_output_extent | 2 | 拒绝前不写输出 | 完整同字 |
| 27 | independent_header_mismatch | 3 | 拒绝前不写输出 | 完整同字 |
| 28 | not_a_strict_DAG | 5 | 拒绝前不写输出 | 完整同字 |
| 29 | nonconsecutive_edge_ordinal | 5 | 拒绝前不写输出 | 完整同字 |
| 30 | broken_raw_hybrid_chain | 5 | 拒绝前不写输出 | 完整同字 |
| 31 | root_count_mismatch | 5 | 拒绝前不写输出 | 完整同字 |

极限样本完整包含4096节点和16384边。最大有限值、四项forcing、subnormal与±0案例只是本有限套件的一部分，不替代全语言或硬件正确性的形式化证明。输出source_qualified、NDU_admitted、production全部保持0。

## 完整来源与保全

科学key：`wsp601614-finite-dag-secants-functional32-20261220-v1`。
协议SHA256：`f08a956108fddceb8613d9f52171dfb9633ec31fc584e96a171dddab8720abe0`。
请求SHA256：`b58552ce7d85f441fd46934eae5c5ef85b8aa9bc0394b601ef1c06114d191107`。
根准入SHA256：`d4b41a8b8ed351acb9075aac4118e5e242b99e6dcf410a3c526c336b408291ec`。

原工具dispatch为aea365（session80150），终态147873为exit0。全163成员私有ZIP含162份manifest原字、实际所有fixture/output/ELF、进程记录、claim、根准入、原请求及嵌套完整96成员准备包。完整153项completion inventory与32份实际输出已逐SHA核对，检查没有重新调用reference、编译器或native。

完整包641773 B，SHA256 `34c08093b62556ca52785a28991822d6b57d610d88f91d21b6fda29e1e9cabc0`。
Library：`libfile_fde3_f-90a4b8354dd48191bbb9b4781306b1bb_8da960a3c0b48191a74898256d846263`（file_0000000005308212bd66d17413c92ffb/v0）。

新增模型、Actor、DP、RN32、solver、训练、MCP、owner修改均为0。全部负样本保留。后续真实来源绑定或typed消费需要独立合同，不能从本功能通过直接授予NDU质量准入。

# NDU v2：四项通过，第五项 UNKNOWN

冻结协议 `54456033b10d6ed56f0767fe736a3b174aa11dd8606fac44912bebb8d63bf723` 经审查后只执行一次。实际工具会话 84850、exit 1；runner 状态 `NO_COMPLETED_PROOF`，validation 状态 `UNKNOWN`，`ok=false`、`complete=false`。

| 原义务 | 期望 | 实际 |
| --- | --- | --- |
| caller_contract_nonvacuous | SAT | SAT |
| machine_memory_access_bounds | UNSAT | UNSAT |
| sysv_stack_alignment_and_preservation | UNSAT | UNSAT |
| all_inputs_reach_a_terminal_model_outcome | UNSAT | UNSAT |
| core_to_final_image_return_abort_and_caller_bytes | UNSAT | UNKNOWN，`out of memory` |

五次 Solver.check 返回不等于五项证明通过。第五项耗时 3.016898574998777 秒，剩余 timeout 为 59289 ms；checker 总耗时 3.7297184730014123 秒，未耗尽共享期限。它不是超时或 SAT 反例。完整 return/abort/caller-byte 精化仍未建立；第四项的终态包括 abort，不等于正常返回。

原 RESULT 为 49796 B，SHA `43ee3326597576cf2ae0ff2c7d5aee3a9bb30f3034a3f4e2dc57eeb1d8978839`；原 VALIDATION 为 13384 B，SHA `e7ea1d6877f1a26fd2f3b9eaf268096f490a3cadcb69e24061c178d29dc2e8ed`。五份 SMT2 共 68261 B，全部原查询及实际返回保留。

模型计数为261条指令、279符号步、双方各17终态、最大栈560 B。主进程 wall 5.4596077899986994 s、CPU 5.356476289000001 s、RSS峰289776 KiB；512 MiB地址空间、单CPU、nice10。RSS和虚拟地址空间不同；未读取cgroup OOM计数，不将solver报错当作OS OOM实测。

solver库实际打开1次，87项输入前后全部不变，被审ELF/ABI、重编译、旧corpus、模型和训练调用为0。字段 `original_checker_and_solver_unchanged_at_success=false` 表示成功分支未到达，并不表示发现变更；runner另有完整87项前后身份核对。

v1导入失败原件独立保留。v2首次只读空间预检因40951808 B低于128 MiB门拒绝，未启动runner或solver；root迁移本任务Git pack缓存后，派发前空间为652570624 B。原拒绝另存，未降门、加内存、分区、调参或自动再试。该结果不改变旧9380次有限资格，也不扩大为完整HIA、真实硬件ISA、NDU收益或生产晋级。

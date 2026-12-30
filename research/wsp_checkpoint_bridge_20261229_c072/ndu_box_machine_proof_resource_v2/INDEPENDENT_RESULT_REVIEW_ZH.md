# NDU 全输入精化 v2：原始执行结果独立复核

本次实际结果是 **NO_COMPLETED_PROOF / UNKNOWN**。五项查询均真实执行；前四项达到预先声明的期望，第五项返回 `unknown`，原因为 `out of memory`。这不是反例，也不是完整精化成功。不得把它写成“已证明 320 位全输入上的 Core→最终 ELF 等价”。原来的 9,380 次有限 ABI 资格保持独立，不由本次结果升级。

## 固定身份与复核方式

只读复核对象为 sibling `ndu_box_machine_proof_resource_v2`，协议 SHA-256 为 `54456033b10d6ed56f0767fe736a3b174aa11dd8606fac44912bebb8d63bf723`。本审查没有导入研究源码、Z3 或 checker，没有调用 solver、oracle、ABI 或模型，没有重编译/重链接，没有修改原资格输入和结果。

已完整读取原 `RESULT.json`、`VALIDATION.json`、`PROGRESS.jsonl`、终态回执及五份逐查询结果，并逐字节核验五份 SMT 文件。13 项输出清单共 135,876 字节，长度与 SHA 全部一致。另以普通文件读取重新核验协议全部 87 个输入；其当前身份、原执行前身份和原执行后身份完全相同。

关键原件：

| 原件 | 字节数 | SHA-256 |
|---|---:|---|
| qualification/RESULT.json | 49,796 | `43ee3326597576cf2ae0ff2c7d5aee3a9bb30f3034a3f4e2dc57eeb1d8978839` |
| qualification/VALIDATION.json | 13,384 | `e7ea1d6877f1a26fd2f3b9eaf268096f490a3cadcb69e24061c178d29dc2e8ed` |
| qualification/PROGRESS.jsonl | 2,579 | `66e8c6a7320b5d5a9fb243ab28d31d6a464b46cecc669ba61f84ce9e5e1f57d0` |
| EXECUTION_TERMINAL.json | 239 | `e19d1d0c018c07ea91566c91c11123eeddc959d5e286e3684e36e706c5617fa6` |

## 五项原查询的准确含义

| 项目 | 预声明期望 | 实际 | 限定 |
|---|---|---|---|
| caller_contract_nonvacuous | SAT | SAT | 原 SysV 调用者前提可满足，排除空前提导致的平凡结论。 |
| machine_memory_access_bounds | UNSAT | UNSAT | 在该调用者合同与机器模型内，没有越界访问反例。 |
| sysv_stack_alignment_and_preservation | UNSAT | UNSAT | 在该模型内，没有栈对齐/保留状态反例。 |
| all_inputs_reach_a_terminal_model_outcome | UNSAT | UNSAT | 在该有界展开模型内，没有未到终态的输入；不宣称任意真实硬件时序性质。 |
| core_to_final_image_return_abort_and_caller_bytes | UNSAT | UNKNOWN | `reason_unknown = out of memory`；返回值、abort 与调用者字节的完整联合精化仍未证成。 |

五个查询文件依次为 237、243、17,099、22,916、27,766 字节，总计 **68,261 字节**，均与进度和结果中的 SHA 一致。各条 `query_completed` 与 `VALIDATION.obligations` 在名称、期望、实际、query SHA、字节数及原因上逐项一致。最后一条的 solver 时间为 3.016898574998777 秒，剩余超时配置 59,289 ms；整体记录 `finished_before_shared_deadline=true`。因此本原件不能解释为触及 60 秒 solver 超时。

查询面向五个完整 u64 参数，共 320 位，没有把合法数值域作为 solver 假设。非法数值域的返回行为仍属于待比较语义。记录中 Core 终态路径 17、机器终态路径 17、261 条解码指令、279 个符号机器步骤、最大观察栈 560 字节。它们是本次模型展开计数，不是 ABI 执行次数或完整硬件证明。

## 实际资源与执行身份

唯一原进程 session 84850 的回执为 `exit_code=1`，stdout 明确为 `NO_COMPLETED_PROOF`、`ok=false`、五项 query、subject native calls 0。原执行报告 wall 5.4596077899986994 秒、CPU 5.356476289000001 秒、最大 RSS 289,776 KiB；AS soft/hard 均为 536,870,912 字节，CPU 90/95 秒，affinity 单 CPU，nice 10。重试计数为 0。

精确 pin 的 solver 库实际打开一次，库 SHA 为 `56d9977b9276bcb8cda9973a14058fcaa9f3bfee14ed57408b9faacd76d4d8f3`；solver 记录版本 4.15.4。v1 的资源读取接口失败在本轮不再阻止源码导入和五次查询。这不能抹掉 v1 的零查询失败，也不能把 v2 接口修复成功写成精化通过。

`out of memory` 是本次 Z3 返回的原因。原回执没有采集 cgroup OOM 计数，也没有观察进程被 OOM killer 杀死；不能据此声称宿主发生 OOM kill。RSS 和地址空间限额是不同量，本审查不以 RSS 小于 AS 上限为由否定该原始返回。

被验证的原 ELF SHA 为 `8e1e89768c968ba059f74ba1a28a82ddb440da7820cc6673c07376d5aeb6929f`，object 为 `7980636ffc14726efc0be157e217e121ca1c497aa1facd3945c6d77ffaa345ce`，canonical Core 为 `a15cd2d2fe1d4b1fa14ba081d813b76e1d987eff89ac3ed725e0d10381c6dbb9`。原 subject 未重建、未重链接、未加载执行；原有限 corpus 未重放，模型/训练调用 0。

## 可发布结论与仍未闭合处

可以发布“既定资源内完成五项查询，四项达到期望，核心等价项因 solver 内存原因 UNKNOWN”。没有发现结果身份错绑或把 UNKNOWN 提升为 PASS 的问题。`claims` 为空、`complete=false`、`ok=false` 与原 exit 1 一致，应原样保留。

即使未来补齐第五项，原 Python Core/x86/ELF 模型、Z3 和 loader 合同仍是信任前提；并发、信号、硬件故障、任意指针来源和完整 ISA 的证明仍不在范围。本次也不证明真实模型的概率/值域、权重编辑质量、NDU 收益、MCP 来源认证或生产恢复。

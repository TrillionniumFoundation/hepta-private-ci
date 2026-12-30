# HIA 小增益核：原生执行接缝与回执核对

日期：2026-12-30。对象：`cell_small_gain_guard_q24(u64,u64,u64,u64)->u64`，参数顺序为 `(q_raw,p_raw,alpha_raw,beta_raw)`。本文记录回放器的资格绑定、进程边界、实际调用与失败保留；整数规格的独立静态审阅见 [REVIEW.md](REVIEW.md)。本文件的作者也是回放器作者及执行者，不将本次执行记录称为第三方证明。

## 1. 结论与实际执行数

**已对本次 HIA 服务实际生成并通过资格检查的 shared ELF 完成一次 448 案例原生回放，448/448 与冻结 expected 一致。** 实际 guard 调用总数为 448，返回码 0 为 168 次、1 为 271 次、2 为 9 次；子进程退出码 0，没有 timeout，没有 mismatch。

通过回执：[native_execution_run_02/RESULT.json](native_execution_run_02/RESULT.json)。逐例原始记录：[CALLS.jsonl](native_execution_run_02/CALLS.jsonl)。进程身份、实际资源上限与分项墙钟：[CHILD_SUMMARY.json](native_execution_run_02/CHILD_SUMMARY.json)。该调用数属于本小增益判别核，不与此前标量图核的 53,760 次调用混为同一种实验。

之前有一个在 `dlopen` 之前发生的宿主兼容性失败，guard 调用数为 0，完整记录保留在 [native_execution_run_01/RESULT.json](native_execution_run_01/RESULT.json) 及 [CHILD_STDERR.log](native_execution_run_01/CHILD_STDERR.log)。因此本任务没有先运行一批未留档 native 案例后再只保存通过的一批；两次父程序尝试合计只有 448 次实际 guard 调用。

## 2. 冻结对象及原字节身份

回放器：[run_native_guard.py](run_native_guard.py)。最终脚本 SHA-256 为 `e273ecbda0d2ec51df87a81f47fea3a52ad73932d820c2676c96ec068101e6a3`；成功运行使用的脚本原字节亦冻结在该运行的 `inputs/` 中，已经回读比对一致。

| 对象 | SHA-256 |
|---|---|
| 原始 source.core.json | `588cfcad44fec646ad901f1b1e07ee54b1b078ed8112d32d6a2f95172d4a3ceb` |
| canonical.core.json | `2309ff15d767ef8ab873c0520f601f908ed191ce2f6bc8eb8678b6cef5b386f5` |
| WORKLOAD.json | `3c4dda2d9d6d0ced4057a4d7d183c9971f59ec4041466b6eb13d04b5c8a707df` |
| CONTEXT_MANIFEST.json | `4932bbdfe6eaf60ec9ff986bd75f16f5d1281606aa8ae4caa454f9dd962f9154` |
| BUILD_RECEIPT.json | `5c3efc6828e70143c2447bc55aaef9372c37f8b5216d2abb9d5bd0e884e84277` |
| CORE_VERIFICATION_RECEIPT.json | `5d1be54c184aa52fb7e9b27047dfb97c4d9da81da0a22e8d798dcdf4a5c92a2e` |
| NATIVE_VERIFICATION_RECEIPT.json | `b4ddbfa206382a173347202157027a87c11bc99ad301971113abd31e1a5efcda` |
| native.o | `1bbd5a3eec6e79bea54163e5cb724a8191c16e23f03e3c7c68f049af48e59e09` |
| native.so，13,736 字节 | `7c9bf66e0c061124534d6a618d0b2798f45c4522fb00dac108da1cfdf7913463` |
| ENCODING_EVIDENCE.json | `9025727006476f4080233de6fe911373d8165da2890464b5f4999b20ef6562fd` |
| LOWERING_EVIDENCE.json | `9ca27b928a6ffb7584ea00f0a86c3600163dac98ad9b8d3dbe197d0f305d9df6` |

原始 source 文件含末尾换行；服务 canonical Core 不含该换行。脚本使用确定性的 Python JSON 规范化核对二者关系，同时分别核对两个原字节摘要，不改写任一历史材料。

调用方必须显式提供 `--expected-native-sha256`，且必须等于脚本已审阅的固定 ELF pin；不能从待执行文件现算摘要后自动当成期望值。未知版本、不同 context/Core、未通过的 native proof 或缺少独立 lowering evidence 都会在载入前拒绝。

## 3. 请求、回执和证明的绑定

父程序读取一次完整原字节集合，拒绝符号链接目标、非普通文件、超出大小上限、读取中发生变化、重复 JSON key 和非有限 JSON 常量。所有冻结输入写入新输出目录的 `inputs/`，父子两侧均核对摘要，子进程只从该快照读取。

实际准入检查形成以下关系：

1. `ARTIFACT_REQUESTS` 的文件声明、catalog 与 `ARTIFACTS` 完成回执逐项对应；source、workload、objective、cost policy 的服务摘要及 byte length 与本地原字节相同。
2. `CONTEXT_REQUEST` 的 compiler/target、budget、workload、objective、baseline 与精确原字节 `CONTEXT_MANIFEST` 对应；所有后续请求和 proof subject 使用同一个 context。context 的“非执行授权”声明保持原样。
3. `CANDIDATE_REQUEST` 引用该 source artifact；完成回执明确 Core admitted 且未 adopted。规范化 source 的摘要与 candidate Core、build input 和每项 proof subject 一致。
4. Core verification 的请求明确只要求 `core_admission`；保存的 check 必须与不可变原字节 verification receipt 完全相同，状态必须为 `proved`，profile、checker installation、context、candidate、target 均相同。
5. `EMIT_REQUEST` 引用这一 Core proof，要求 canonical/shared 输出；实际 build receipt 引用相同 Core/context/backend，签名必须恰为四个 u64 参数与一个 u64 返回值，没有 foreign-buffer export 或另选 machine plan。
6. native verification 请求必须同时要求 `encoding_check` 与 `lowering_refinement`，subject 严格绑定实际 emitted native artifact、build receipt 和 backend。两项结果必须明确 `proved`，并与原字节 native verification receipt 相等。
7. Encoding evidence 必须确认 actual/rederived ELF 字节摘要相同，object identity 相同。Lowering evidence 必须使用 `independent_safe_core_machine_validation`，service profile 为 `hia.agent.safe-core.scalar-supplied-elf.x86_64.v1`，outcome=proved、deadline_met=true、validation ok/complete；其中的 Core、final image、object、入口和 build/native artifact 都与本次对象相同。
8. 检查 ELF 真实头部为 little-endian ELF64、ET_DYN、machine=62；build 的唯一 export 是本入口，未解析 import 列表只有 `abort`，外部 ABI 为 SysV AMD64 scalar C。

这些检查防止保存材料之间的错配和运行对象替换。它们不是一个额外的身份授权系统：原 HIA 回执来自 root 已执行的服务调用，摘要固定具体材料；执行授权来自既有用户任务。Core admission、同实现重发射一致性和独立 lowering refinement 的证明范围与假设都保留在 [ADMISSION.json](native_execution_run_02/ADMISSION.json) 中。

## 4. 448 个整数输入的精度与记录

WORKLOAD 从原始 UTF-8 字节经 Python `json.loads` 读取，未经过 JavaScript Number 往返。每个参数必须 `type(value) is int`，且位于 `[0,2^64-1]`，因此 bool、负数、float 或超出 u64 的值都会被拒绝。仅接受指定入口、四参数、一次 repetition、零 warmup 和恰好 448 个冻结案例。

在加载 ELF 前，脚本还使用 Python 任意精度整数重算：域外返回 2；域内计算 `(2^24-q)*(2^24-p)>alpha*beta`。结果必须与冻结 expected 以及 168/271/9 的类别数相同。这个参考没有调用 HIA 解释器或 native 核。

真实调用使用 `ctypes.c_uint64` 的四参数与返回类型。case 413 至 417 中的 `18446744073709551615` 均在保存的调用日志中保持精确整数，并实际返回 2；不存在先舍入成 2^64 再隐式截断的传输路径。

每例先以 `invocation_intent` 保存 index、四参数和 expected，并 fsync；返回后以 `returned` 保存同一 index/参数、actual、matched 和 FFI elapsed ns，再 fsync。成功日志有 **896 条记录、448 个 returned、index 0 至 447 完整且有序**，大小 104,833 字节，SHA-256：

`9d16a083ace33a09907fbc192d054c7aae5f592c227fd5c22914e63b535ce9ac`

若子进程中断，最后一个只有 intent 的条目不会被伪称已经完成：结果区分 confirmed returns 与最多一个 possible additional call。成功运行的调用数区间为 `[448,448]`。父程序重新读取日志，与 child summary 的调用数、类别数和对象摘要比对，之后才发布 passed。

## 5. 独立进程、受限资源和 ELF 加载

父程序使用 `sys.executable -I -B` 创建新进程、关闭继承文件描述符、清空 stdin，并仅传入 PATH/LANG/LC_ALL。子进程使用成功快照中的同一份脚本，重新检查 runner、ADMISSION 和全部输入摘要。

子进程先设置自己的资源上限，再执行载入。实际软/硬限额均为：

| 资源 | 观测限额 |
|---|---:|
| CPU 时间 | 5 秒 |
| 虚拟地址空间 | 134,217,728 字节 |
| 单文件大小 | 4,194,304 字节 |
| 打开文件数 | 64 |
| 栈 | 8,388,608 字节 |
| Core dump | 0 字节 |

父程序有 20 秒 wall timeout，子进程另有同样的 `ITIMER_REAL` deadline。父进程超时或等待过程异常时，对自己创建的进程组发出终止并等待；没有修改宿主系统配置、其他进程或任何权限策略。此机制是有资源边界的子进程执行，不是对任意恶意 native 的通用安全沙箱。

通过检查的 ELF 原字节被写入新建 Linux memfd，加入 WRITE/GROW/SHRINK/SEAL 四个 seal，并读取 seal 状态与 memfd 内容摘要再次确认。随后以 `/proc/self/fd/...` 和 `RTLD_NOW|RTLD_LOCAL` 加载该固定对象，避免“验摘要的路径”和“实际映射的可变文件”不同。实际运行记录为 Linux x86_64、Python 3.12.16、glibc 2.41；独立子进程 PID 与父 PID 在该执行命名空间中分别为 5 和 2。

原 proof 的 caller/loader/libc/硬件假设仍然存在。这里没有宣称 ctypes、动态加载器或完整硬件 ISA 已被本脚本证明；所有未证明义务与 assumptions 保留供核查。

## 6. 准入负检与首次失败

两次父程序尝试都执行以下四项仅在内存中构造的准入负检；它们均在 `dlopen` 之前拒绝，native guard 调用为 0：

| 负检 | 实际拒绝原因 |
|---|---|
| 错误的显式 expected native SHA | 不是冻结 qualified ELF pin |
| 改变 ELF 的一个字节 | native.so 原字节身份不匹配 |
| 把 lowering 状态改为 unsupported | 保存 check 与不可变 verification receipt 不同 |
| 候选请求改用另一个 context SHA | candidate context 不同 |

初次受限子进程的失败原因是本机 CPython `fcntl` 没有导出 `F_SEAL_WRITE` 常量名。异常发生在设置 seal 时，早于 `ctypes.CDLL` 和任何 guard 调用。run_01 保存旧脚本、全部输入、准入结果、stderr 和失败 RESULT；没有覆盖这些原字节。

随后只在回放器中增加 Linux UAPI 常量的同义兼容定义，值经本机 `/usr/include/linux/fcntl.h` 与 `/usr/include/asm-generic/fcntl.h` 只读核对：F_ADD_SEALS=1033、F_GET_SEALS=1034，SEAL/SHRINK/GROW/WRITE 分别为 1/2/4/8。既有 Python 名称若存在但数值不同仍拒绝；系统调用失败、seal 读回不足或 ELF 摘要不符也仍拒绝。没有跳过 seal，也没有调整资格证明或系统策略。修复后在新目录 run_02 执行了唯一一次完整 448 调用回放。

## 7. 成本与声明边界

成功运行记录的时间为：

| 范围 | 秒 |
|---|---:|
| 所有 ctypes 调用窗口之和 | 0.011195616 |
| 子进程内部墙钟，含重验、载入与逐例日志 | 2.2775786410056753 |
| 父进程观测到的子进程墙钟 | 2.469542183003796 |
| 成功父程序总墙钟，含准入和快照 | 2.6101816980008152 |

首次失败的父程序墙钟为 0.504942890998791 秒，另有只读 preflight 和诊断成本。上述不是整个 HIA 编译/证明/模型/发现成本，也不是性能基准：只有一次 repetition，没有 warmup，持久记录包含在墙钟中，没有相同成本基线或速度比较。没有推导更快、更小、净收益或优化采用结论。

这次结果新增的是：在已保留的 HIA qualification 条件下，具体 shared ELF 在所记录的 Python/ctypes/Linux 环境中，实际返回了这 448 个冻结案例的正确结果。独立 lowering 服务回执的全输入模型命题与本次有限执行证据分开保留；有限案例没有被冒充成全称证明。

它仍然不提供真实 HCSN 的 q/alpha/beta/p 测量，不实现实数上界的可靠 outward rounding，不检查任务来源/generation/采用授权，也没有把核安装到默认运行路径或采用任何参数候选。`PREPARATION.json` 的 `native_calls=0` 是历史准备阶段记录，保持原样；本次实际执行计数在新的 RESULT 中。

## 8. 复现与交付核对

以下命令会新增一次 448 调用回放，输出目录必须不存在；本轮交付后没有为重复展示而再次执行。

```sh
python3 -B research/cell_system_review_20261230/hia_small_gain/run_native_guard.py \
  --expected-native-sha256 7c9bf66e0c061124534d6a618d0b2798f45c4522fb00dac108da1cfdf7913463 \
  --output /tmp/hepta-cell-small-gain-native-replay
```

输出包含原字节 inputs、ADMISSION、LAUNCH、逐例 CALLS、child stdout/stderr、child summary 和最终 RESULT。交付只读核对已确认：成功运行的脚本与当前脚本原字节相同；全部冻结输入与 RESULT 的 SHA 映射相同；896 条日志顺序完整、448 个实测返回与记录计数一致；原始 proof、Core、workload、README 和准备清单未因本次回放改写。

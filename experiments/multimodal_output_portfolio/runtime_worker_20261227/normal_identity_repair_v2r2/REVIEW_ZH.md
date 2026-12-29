# 正常父作业身份传播修复：V2r2 完整交接

**修复的纯接口资格与实际 N2 原件准入已通过；修正后的 NDU 科学调用尚未启动。** 原科学 V1 和第一次准备作业仍分别保持 FAILED。这里没有把环境传播成功解释为模型、原生 C0 或反向传播成功。

## 已确认的根因与最小修订

Stage 454 的原科学作业 `1a2b5e7d892-d253-39ed2` 在 `natural400_runtime.bind_job` 前置身份门失败。外层 `run_dispatch.py` 重新构造子进程环境时没有带上正常运行入口实际设置的 `HEPTA_RUNTIME_JOB_ID`。原 Rust `BoundedNumericWorker` 已有显式转发该变量的代码，因此修复不需要更改 Rust 生产 adapter 或放宽 `bind_job`。

新 host 只从自己的实际环境读取该值，使用原准入同一格式验证后放入固定环境允许集。缺失、空串和格式错误都在 dispatch 前拒绝；没有默认值，也不从请求、协议模板或历史记录生成当前 job id。Python worker 增加 `RUNTIME_PARENT.original.json`，先保存收到的原值，再执行已有准入。成功时还要求外层、worker 及科学环境前后记录的实际 job id 一致。这是来源身份，不授予任何额外能力，`DENY_ALL` 保持。

Worker V5 的 225 个非 self 成员中仅 `python/worker_driver.py` 和追加一个测试的 `rust/tests/worker_integration.rs` 改变；其余 223 个原字一致，其中包括全部 57 个固定 main 文件、136 个科学文件、原数组域修复、原 `bind_job` 和 Rust 生产实现。旧源码和失败目录均未覆盖。

## 两次准备作业的实际结果分别记账

| 原正常作业 | 实际执行内容 | 终态与解释 |
|---|---|---|
| `1a2b5f2e2f9-d253-3a15d` | 4 个纯环境案例；编译真实固定 `hepta-types` 并运行 1 个新 Rust→Python 身份传播测试；随后尝试 N2 artifact-only 准入 | 整体 FAILED。前 4＋1 项完整返回并通过；末项在 `preexec_fn` 失败，尚未执行 dispatcher。完整 stdout/stderr 为 1490/0 字节。 |
| `1a2b5f87867-d253-3a27b` | 完整读取并核验前一作业 441 成员原 ZIP 与实际终态；继承已完成 4＋1 项原结果；仅新增 1 次修正后的 N2 artifact-only 准入 | succeeded / exit 0；complete、durable、无自动重试或超时；完整 stdout/stderr 为 532/0 字节。没有重新编译或重跑 4＋1 项。 |

第一作业的具体准备错误是父进程 `RLIMIT_CPU=(260,260)`，而当时 validate-only 复用了科学 supervisor 的 `(60,450)`。普通子进程不能把继承的硬上限 260 提高到 450。V2r2 新增 validate-only 专用 `(60,60)`，实际记录父 `(260,260)` 与子 `(60,60)` 的兼容关系；科学 execute 的 `(60,450)` 函数 AST 完全不变。原 preexec 失败及其 67 成员内部归档永久保留。

4 个纯案例是：当前真实正常作业值接受，missing、empty、malformed 三种输入拒绝。真实 Rust 测试只选择 `normal_runtime_identity_crosses_registered_worker_env_clear`，Cargo 完整输出为 **1 passed、17 filtered out**。它使用真实固定 main 类型和原生产 adapter，实际父正常作业、Rust 环境与 Python worker 保存的 job id 完全相同；inspect body 明确所有 model/native/codec/FD/target 调用为 0。该测试的合成 transport 原件与下述真实 N2 原件分别标识，不将其混作同一数据。

V2r2 的实际 artifact-only 返回核验了原 N2 的 **835,449 tensor words、84 leaf words、36 个内容原件、6,780,109 字节**，验证 native intent 与 artifact body。返回明确 `execution_authorized=false`、`new_python_child_calls=0`、`new_scientific_calls=0`。因此当前只闭合参数原件与执行入口准入，不声称科学结果。

## 精确源码与结果身份

- Worker V5 MF：34,500 B，`b05b2fa288605d4cecb64fe4111d9785408d603c0a45ef1f036b2e3a0d4adef7`。
- 最终 host V2r2 MF：1,083 B，`7bcb4c5e65a18f75f196ae2c654e594238f3a3834d50070d7daaff29d912cb07`。
- 原科学 MF 不变：`6262ff524b5c577965022d7f040ec6099f4015262bab3a17720dd4020da3a375`。
- V2r2 RESULT：2,134 B，`597056ae5e70d571200586126d68364ae15dfc45be3d45cdf935bed47fc7d014`。
- V2r2 正常 status 原字：730 B，`1f6ebe70b25fd81df666ed3f3747fd2df2e61660648e994226ab80cb3acc80bb`。
- V2r2 正常 logs 原字：1,957 B，`fb2b24af6522cfaff28bfc84815d344d4cb1dc612417d8696134b6d0a49b0042`。

所有小原件保存在 `actual_v2r2/originals/`，完整路径、版本、大小、SHA 和来源工具原文见 `actual_v2r2/ORIGINALS_INDEX.complete.json`。正常 API 原文字节不补换行；stdout/stderr 由完整 `bytes_hex` 恢复，逐项匹配 offset、EOF、size、normal 的 seen/stored、synced 与错误字段。

## 保全与独立核验范围

| 完整远端归档 | 大小 | SHA-256 | 成员 |
|---|---:|---|---:|
| 原准备失败 ZIP | 21,689,264 B | `942b3ba6bd40e999bd667ba5a73f943fae280b8f427b50c235631a68d06a48e7` | 441 |
| V2r2 完整资格 ZIP | 17,911,128 B | `bfdecf5470fbca7b20686ed4d99a83f4e88eb5f9027f41f07d0177189f0b73f9` | 119 |
| V2r2 N2 artifact-only 内部 ZIP | 9,094,495 B | `2479c5ae38e39292180485f2f1738fe3e1b94d56c0e1bf9db6a805e5d84f3bcb` | 73 |

固定正常脚本对全部成员实际做 SHA、CRC 与 EOF 核验；我另通过正常 `h_file_info` 独立核三个 ZIP 的完整大小、SHA 和单链接状态。受本地空间限制，没有再次下载并展开这三个二进制 ZIP。旧 441 成员 ZIP 在 V2r2 准入中还实际完整复核一次。该保全范围与本地已逐字取得的小控制/源码分开陈述，不将远端检查称为本地二次全档下载。

保存数审计还逐字检查全部当前 worker、host、R2 preparation 清单，原 238 个准备 payload 的 source-after，实际4个请求/返回、Rust编译两流、父/子原记录和原件索引。审计脚本仅用标准库处理已保存原件、AST 与本地源码 ZIP，不导入候选、不启动任何子进程。

## 保持不变的科学与资源合同

待根发布并授权的唯一科学 key 是 `ndu-numeric-worker-N2-first-29c21622-20261226-v2`。它保持原 operation id，以显式 generation 2 对原 Failed receipt 做 reconcile；不会换 operation 或自动重试。

原 N2 动态 21 节点、20 边、320 次 q_step、20 个实际 q_pullback、1 次完整反向、22 参数块以及 native 原语调用合同均不改变。没有新增目标读取、encoder、FD 或 hard-quality 评分。下一次实际仍须独立核 RuntimeReceipt、20 个 q_pullback 返回、完整 typed/数组原件、source-after 与两层归档，不能凭本资格结果预判成功。

normal 900 s、1 CPU、4 GiB，dispatcher 等待 780 s，worker 600 s、3 GiB、6 GiB retained 与磁盘门 13 GiB/归档上限 12 GiB 都不变。worker 数值 CPU 450 s 是 Python 425 s＋native 25 s；Rust supervisor 的 soft 60 / hard 450 s 和外层 Python 开销**另记**，没有合并声称一个 450 s 总预算。V2r2 的 60/60 只适用于无科学调用的 validate-only 子进程。

实际新增 N2 artifact-only 子阶段 wall 0.9202526722 s，user 0.529733 s、sys 0.091074 s；V2r2 资格 body 在归档前 wall 1.2502698461 s。这些是嵌套阶段计时，不能相加解释为独立任务总时长。真实 Rust编译＋单测试 wall 6.0327664409 s，user 3.318714 s、sys 0.497885 s；其原任务整体失败仍保持。

## 下一步边界

`metadata_v2r2/` 原模板保留；`proposed/` 只把本次已验证资格的真实 job/result 填入新建议文件，发布 commit、publication/authorization SHA 和科学执行授权仍由根最终写入。没有操作 main/ref，也没有宣称最新 main CI 通过。先前修复前源码、原科学失败、第一次准备失败和每次实际请求/终态都在交接中保留。

# 三偏置精确距离：编译与数值入口准备

本增量只准备驱动、协议草案和来源身份。原 `FREEZE.json` 的 34 项、原 `PROTOCOL.json`、五函数 HIA、32 例菜单及 Fraction 参考均不修改。没有执行菜单构造、oracle、Hepta import/verify/emit、Core、native、实际模型、NPZ 或阈值搜索。

## 1. 固定实现与新的半径合同

`COMPILE.py` 与 `QUALIFY.py` 从已通过的 norm159 驱动逐字派生，完整差异分别保存在同名 `.source_derivation.diff`。原 norm159 驱动另存 `reference/`，不更改它们。

新接口是 `exact_bias3_distance_ball`，56 B 输入按 `old0,new0,old1,new1,old2,new2,R` 排列，3168 B workspace 最终为 `[D,N,R²]`，8 B 输出是精确球判定。驱动、协议与原参考共同绑定同一完整合同：

- extent 错误状态 3 最先；七字任何非有限值状态 1 次之；有限 R 的符号位为 1 时状态 4。
- R 的 canonical `+0` 合法；`−0` 与负有限 R 拒绝。旧/新参数的两种零符号都合法且表示同一实数。
- 合法输入状态 0 还须读取输出字：球内或边界为 1，球外为 0。状态 0 不是模型质量通过。
- 状态 1/3/4 保持三个输入/输出缓冲区的原身份；状态 2 只属于已证明不可达的内部不变量失败，不能当合法参考结果。

资格驱动额外检查五个 canonical `+0` 半径例实际由参考判为合法，以及两个负半径例仍为状态 4。没有将 old/new 的精确差先舍入到 F64，也没有用旧 norm159 的非正半径门替代新合同。

## 2. 环境和执行目标

当前只给出 **ROG 的固定环境候选协议**。它复用原 norm159 已通过的 Hepta 311 文件研究包、204 项 support、121 项活跃依赖、原 `/usr/bin/python3` 3.14.4 与 GNU ld 身份，实际每次入口仍须全部 before/after 核对。期望 package 为 `5985f8a03adccd43b755f5e5b187b2aaa30f9d03b50be07b58adfc5179da8203`。backend/catalog/worker 身份不更改，不切换到后续故障可观测性分支。

云端 CPU 可能可用不代表这些源、解释器、扩展 ABI 与 linker 的身份已在云端成立。本准备没有查询或安装云环境。root 先选择目标，再冻结正式协议；如需迁移，只能另列路径映射和来源/环境证明、保留本草案，不能把不同字节或不同后端说成同一次旧资格。当前两个正式文件名 `COMPILE_PROTOCOL.json`、`QUALIFICATION_PROTOCOL.json` 均不由本准备生成，草案状态不能通过驱动前门。模板批准也保持 `approved=false`。

## 3. 分阶段身份门

第一阶段编译只创建 typed ABI context，描述符零长度且从不 evaluate；一次 import、一次 Core 准入、一次 emit、一次 encoding 重派生，数值调用为 0。成功结果、真实 Core hash、native image 的 bytes/hash、源码前后门、原 trusted terminal 与完整目录 gate 必须全部取得。

只有该阶段完成，才允许从原编译工件填写资格草案的 `expected_compiled_kernel` 和 `actual_compile_binding`。`QUALIFY.py` 在 oracle 前再次读取 pinned 原编译协议、RESULT、BUILD_RECEIPT、native image、生产者 terminal 和最终目录 gate，并核相同 source、installation、native image、Core identity、0 数值编译计数与完全可信终态。格式为 RESULT 的 JSON 不能自行替代外部 producer 身份。

资格阶段在新 service 中再做一次同源码 import/verify/emit/encoding，将真实内核 identity 与前阶段相等后才 evaluate。这是固定实现的重派生，不是两种独立算法。官方 workload 走已通过的 path-artifact handoff；oracle 预期不进入 workload，保留真实不匹配的完整测量。

正式资格固定：一次菜单构造、32 次独立 Fraction 参考；同一内核 baseline/candidate 两角色各运行全部 32 例，即 64 Core、64 native。无 warmup、一次 repetition、0 owned 调用、0 RN 浮点原语、0 LDL、0模型/梯度/优化。完整成功才填写最终调用总数；失败时保留已完成 oracle 前缀与真实测量前缀，未知执行数不填 0。

## 4. 静态预算与资源

每例 Core 固定 10,000,000，源码可达静态上界 268,787；不要求试跑后调预算。64 次完整 Core 的这个源级合计上界为 17,202,368，不能当实际 wall 时间。管理员 research profile 的 100M 上限不等于本任务请求，context、child report 与每例 ledger 都须绑定实际 10M。

| 阶段 | 父 CPU soft/hard | alarm / H outer | cgroup / AS | CPU / nice |
|---|---:|---:|---:|---:|
| 编译候选 | 45/65 s | 60/75 s | 512 MiB / 1 GiB | 1 CPU / 19 |
| 数值资格候选 | 60/65 s | 90/105 s | 512 MiB / 1 GiB | 1 CPU / 19 |
| 独立最终目录门 | 15/20 s | 30/40 s | 512 MiB / 128 MiB | 1 CPU / 19 |

资格保留原 context：Core reference child 最多 60 s，native child 最多 10 s，child AS 256 MiB、FSIZE 8 MiB。父 hard 65 s 允许原 child setup 的 60/60；父 CPU 并不单独限制全进程树累计 CPU。实际 getrlimit、cgroup 请求、trusted terminal、父 CPU、结束子 CPU 分开保存。失败不增加资源、不换案例、不重试科学入口。

## 5. 完整目录包含 RESULT 的输出门

驱动中的 `artifact_bytes_before_result` 只保留为先行检查，不能作为最终 32 MiB 声明。`FINAL_ARTIFACT_GATE.py` 从已资格的 norm159 元数据门派生；数值 snapshot 实现不改，只适配本组件 schema/固定操作键和已 pin 的 manifest 计数。

每个 producer 获得 trusted 完成终态后，独立 metadata request 才运行最终 gate。它核原请求/批准/协议/所有 bundle 来源/最终 RESULT，拒绝 symlink、hardlink、特殊文件；两次完整稳定扫描必须一致。每文件 ≤8 MiB，**整个已关闭输出目录含最终 RESULT ≤32 MiB**。gate receipt 在被测目录之外，每份自身 ≤8 MiB，绝不从被测目录删文件来通过。

编译的最终 gate 是后续资格的前门；资格的最终 gate 是本组件“完整通过”的必要组成。单独 producer `passed=true` 或 `outcome=unchanged` 不足以替代最终目录、独立参考和 trusted terminal。失败可能仅保留不完整 prefix；不能据缺少 RESULT 宣称没有执行过数值。

## 6. 冻结和允许的后续填写

两个 `.draft.json` 及原 source freeze 永久保留。目标确定后可在新的正式文件中改变状态为 `frozen_not_run`；所有算术、菜单、资源、source 身份均不变。资格另允许从真实编译证据填写 kernel、actual compile binding，并把精确原件追加到 `original_evidence`。每阶段均需 root 再读最终字节并创建独立 approved 记录；本文件不是执行批准。

新预算检查器只给实际三偏置参数的精确距离结论，仍不是完整 λ 控制器、原生 WSP 自主优化、状态表征修复或模型端到端收益证据。

# 量化稳健 Q147 固定点：13,452 状态原生策略迁移通过

## 已完成结论

唯一事件 `wsp601614-quantized13452-native-policy-transfer-20261220-v1` 已正常退出 0。复用两个已有合格 ELF，实际执行 7 次顺序 head 和 7 次 first-legal argmax；全部 13,452 个动作与原候选保存动作逐字相同，33 个世界均为零动作差异。Launcher 的资源、源身份与持久终态门全部通过，`saved_policy_transfer_admitted=true`。

在 40,356 个重新计算的 Q1..Q3 分数字中，有 **30,254 个字与原 BLAS 结果不同**，但全部动作保持相同。另有 40,356 个固定 STOP/Call/Put 分数字逐字相同。这为实际浮点实现迁移提供了直接的全状态策略证据，而无须把全部分数位相同作为通过条件。

完整原件、全部输入/源/ELF、14 条调用记录、原生输出和真实资源成本已保存在 [HeptaRuntime_Quantized13452_Native_Policy_Transfer_Full_Evidence_20261220_v1.private.zip](https://chatgpt.com/library?file_id=libfile_fde3_f-c23aa39c440881918c622b20e5e703bb_8da960a3c0b48191a74898256d846263&account_id=personal)。归档 38,485,472 B，SHA-256 `5b3cca8b198536d5688c5f85d619a701c9c4e125147e71bf70e706d527889fe2`；200 个清单文件、201 个 ZIP 成员均完整字节核验，Library v0 返回元数据与本地 xattrs 已核对。

## 模型与来源

本事件使用原提交 `87928fb77bf39317b7ffb37c2059b89ae47bed71` 的事先冻结量化稳健候选。完整 gzip 为 162,025 B / `57645267cdc92df5504804a9bfde44fe4debc46688fd70a45c58b8c591624156`。147 个 Q 参数的已有 F32 字精确扩大后等于该候选的 F64 参数字，没有再次舍入、搜索或创建候选。其完整 196 字 head SHA 为 `a8ea22b21edc866747443fa306e9a33d458e90480b804e53e3b6598531ee1fd2`。

49 个 Belief 参数和所有非 Q 字段保持原候选身份；Belief、logit、mass、bank 共 591,888 个已保存 F64 输出字与原来源相同。本事件没有把 B49 降为 F32，也没有运行 Belief 或 body 前向。

13,452 行保存 H、完整 mask 与 33 世界顺序继承原 R3 来源审计。H 的原字 SHA 是 `1ad85edbb4a1d95df1403a6e61a6b7eecdfe0d0d77631ea01b92c46ea1747df4`，bool mask 的原字 SHA 是 `c4f5e07760b75f8178f0d810290e09ce68c12b56e3fdab7bd737265ff9b777f2`。原 8,202 分组审计没有重做。

原候选和来源的完整实验保存在 [Hepta_Q147_Quantization_Robust_LP_20261220_R1_Private_Result.zip](https://chatgpt.com/library?file_id=libfile_fde3_f-e4f406a3b67c81918843ef5a7273e634_8da960a3c0b48191a74898256d846263&account_id=personal)。本事件的有限集合、模型身份与 BP4 固定 2,288 状态问题分别保留。

## 实际原生工作量

| 项目 | 实际完成 |
|---|---:|
| 既有 head ELF 加载 | 1 |
| 既有 argmax ELF 加载 | 1 |
| Head target 调用 | 7 |
| Argmax target 调用 | 7 |
| 每一角色覆盖状态 | 13,452 |
| 动作差异 | 0 |
| 逐世界策略相同 | 33 / 33 |
| 原生返回 0、只读输入和 canary 通过 | 14 / 14 |
| fegetenv / fesetenv | 42 / 14 |
| 新参数舍入、新候选 | 0 / 0 |
| 新 compiler、body、H、Actor、host argmax、DP、optimizer、training | 全部 0 |
| 实际 typed patch / owner 或 MCP 发布 | 0 |

批次是固定六批 2,048 行和一批 1,164 行。Head 按 48 次分开的 F64 乘法、48 次从 +0 开始的顺序加法及单独 bias 加法计算；输入 Q147 为零扩展存于 uint64 的原 F32 位字。Argmax 按有限 F64 数值次序比较，-0 与 +0 相等，tie 取最早合法动作索引。

两个 ELF 原字完全复用：

- Head：34,384 B / `a91b8a073120cb9f650c7bde48736e57bb7149586bd3ad3b68a88c9f4191c76d`。
- Argmax：26,152 B / `d101fb3671fbdf609d25273d485c649a41e88a01b97887c79644e1fb83d4bd24`。

没有重复原 24、27、59 功能门或 684 源构建。源码定义的算术数为 3,914,532 次 F64 mul/add 与 1,977,444 次 F32 widening，属于源码计数，不能解释为硬件 trace。

## 价值为何能够继承

原 `frozen_value_core` 和 `replay_value_candidate` 的数据依赖已由独立静审确认：同一世界、同一 law 的递推只依赖固定输入、当前动作与后继值。现在完整策略在全部保存状态上相同，同时 world、mask、H、固定 law 输出、terminal 和非 Q 参数的完整字节身份保持。

从相同 terminal 沿有限 DAG 的反向拓扑序归纳，每一状态调用相同的递推、选择相同动作并接收相同后继值，因此得到相同价值。这允许承接原 **33 世界 × 2 law = 66 个价值结果**，本事件实际 DP 调用为 0。接受条件已同时落实到 worker 与 launcher，资源或 custody 门失败时不能承接价值。

这个结论使用完整动作身份。对分数的 30,254 个不同字没有进行新的误差界计算，也没有把 LP slack 当作 argmax winner margin。

## 实际成本

| 观察量 | 实际值 | 范围 |
|---|---:|---|
| Worker 自身 CPU | 1.845412 s | 包含该进程启动以来 CPU |
| wait4 子进程 CPU | 1.865972 s | 完整子进程生命周期观察 |
| 子进程 wall | 1.870138 s | Launcher 从唯一 fork 到 wait4 终态 |
| Worker 内部 wall | 1.686242 s | 模块内 START 到结果写入前；不含之前 import 时间 |
| Launcher 自身 CPU | 1.609336 s | 独立于 worker 的监督与文件核验 |
| Launcher 内部 wall | 3.352328 s | 该脚本计时域 |
| Worker / wait4 max RSS | 60,328 KiB | 进程实际峰值 |
| 采样进程树 RSS 峰值 | 61,775,872 B | 采样观察，不是 cgroup peak |
| Worker 已回收子进程 CPU | 0 s | 没有新增子进程 |

Worker CPU 与 wait4 CPU 是对同一进程的重叠观察，不能相加。实际通过原 CPU 30 s、wall 45 s、outer 55 s、AS 512 MiB、CPU 8/nice 15 的合同。调用记录的 wall 包含浮点环境、输出与 I/O 记录，不作为纯内核 microbenchmark。

输入准备 CPU 1.14737209 s /wall 1.435406045 s，后续协议冻结仅做文件字节工作。实际完整归档 CPU 3.288765016 s /wall 3.301950459 s 单独记录，没有重复任何科学计算。

## 关键回执

| 文件 | 字节 | SHA-256 |
|---|---:|---|
| WORKER_RESULT.json | 4,213 | `2063fb7bf086cdeb03c2dc222cf7c6912da8afe46ed3334338af3bc4c44dc94e` |
| LAUNCH_RESULT.json | 3,049 | `568f78b3fdb671db2fd2ca95ceadbe285f98f806ea6a406dbf0825da7f7b51ab` |
| CALL_RESULTS.json | 10,428 | `272df369e2b45756b4f85c2ba8e9aeb77059f775f8d5ddb3ce3d18609e91351b` |
| BATCH_RESULTS.json | 2,052 | `53cde4cd1e1d9a828d84acd21df8db6bb33cdb289faee9a783b14837d7d69cf7` |
| WORLD_POLICY_RESULTS.json | 25,411 | `99e5e7557b5c953b9db397dc336e85adecbfae81855e2007b888ad895b5cb0e8` |
| 完整原生动作字节 | 13,452 | `1bab49165725e4283170b6727dadda918b99769ca78a5f3892676528933c0a71` |

执行工具会话为 8539，初始 chunk `da6b4c`、终态 chunk `1adc60`，真实退出码 0。父审阅绑定协议 SHA `e4bc7052dc5476f71cde0009cf03abed937e41b3f7af510e80776828d158d568` 与请求 SHA `227addd8b9280524396656e3a44b8aa9b3ddcf39237fa01a5732055a816def4a`；没有改 key 或重复执行。

准备完整包也已保存：[HeptaRuntime_Quantized13452_Native_Policy_Transfer_Preparation_20261220_v1.private.zip](https://chatgpt.com/library?file_id=libfile_fde3_f-07f895dab02481919808c0a97537c550_8da960a3c0b48191a74898256d846263&account_id=personal)，38,152,345 B / `597fd38dd7e5f24dbbffbe1ac62220b3dda671d0ce9e4c0695e04a3fa067f4f7`。

## 准入边界与下一步

本门关闭了该固定候选从保存 H 到原生 Q/argmax 的有限策略迁移缺口。当前平台完整 body 再运行的字节身份、真实权重事务的 owner/MCP 集成、Fresh/OOS 和全局 NDU 优化仍需各自证据；本事件中的 `NDU_quality_admission`、`production_admission`、`owner_MCP_publication_qualified` 均保持 false。

完整私有数据与模型保留在上述 Library 包；Git 提交保留源码、协议、准确摘要和可核对回执。后续按独立的实际 artifact patch＋原 owner inverse 合同推进，不以本次全动作一致代替交易性编辑或生产准入。


# 025fa5bb 新 NDU/HIA 与共同捕获恢复证据：对 WSP 结论的只读影响审计

## 结论

固定读取 Hepta private CI commit `025fa5bb456847487f68eaa66f745c7c33a9aa93` 后，**完整 native NDU、可信外部质量回执接入、正式 MCP PRICE gate 和生产 WSP 恢复仍不能据此宣布闭合**。新增材料确实提供了限定场景的功能恢复证据，综述应准确补入这一进展，不能继续笼统写成“没有任何恢复验证”。

两组新增材料性质不同。`continuous_ndu_portfolio_v2/hia_contract_snapshot/` 是本次服务选择与接口的只读观察，编译和 native 执行数为 0。`natural_inputs/shared_capture_joint_v1/` 是 Python/Torch 的共同来源图像/视频功能过程、预算记录以及一次提交后崩溃和 fresh 进程恢复的实际资格；它明确没有 NDU 数值求根、native solver 或新训练。后者使用既有图像/视频模型，不是 pocket4 Laya child/direct adapter 的模型质量试验。

本审计未重跑模型、求根、原资格或原独立 auditor，没有反序列化私有 Tensor，没有改动别人源码或结果。只解析既有 JSON、核文件身份、重算已记录数量的加总与布尔计数。所有原始读取路径和完整摘要见 `READ_SOURCE_IDENTITIES.json`、`IMPLEMENTATION_IDENTITIES.json` 与 `REVIEW_SOURCE_IDENTITIES.json`，归纳结果见 `RESULT.json`。

## HIA 契约只读观察

原 `MANIFEST_RAW.json` 的文件 SHA-256 为 `e9525cc95adda2b6a3600f56c1f710dad75708733dfd114104622cf754a68e53`；`OBSERVATION.json` 为 `bc609bbb2aa8b6a14c17b20bb47ec232a4ffc734c3daa6e5f591d503cc1b800c`。两者的 `selected_capabilities` 一致，观察明确记录 `compiler_or_native_executions=0`。固定来源：[HIA 接口说明](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/025fa5bb456847487f68eaa66f745c7c33a9aa93/research/ndu_portfolio_continuation_20261229/continuous_ndu_portfolio_v2/hia_contract_snapshot/HIA_NDU_INTERFACE_ZH.md)。

选定服务支持 hia-direct、x86-64、object/shared 和 Core v1–v9，worker/frontend 仍为 hosted Python；`whole_worker_self_hosted=false`、`whole_native_delivery_qualified=false`、`universal_refinement_proved=false`。后端实现摘要 `b657c65d…f52e98` 与我们已执行的 PRICE 数值核后端相同，但 manifest 观察不会自动产生一个新的执行资格。

其独立机器检查合同限定于无符号、无环标量 profile：单函数范围为 16 blocks、64 operations、6 ABI argument words；另一 profile 为 2–4 个可达直线函数、无环调用图、最多 128 个展开调用和 256 个展开操作。这些是已声明 checker 的作用域，不能外推为完整浮点 NDU 求根、矩阵过程、整网训练或自举 worker 的机器精化证明。另一方面，它也不否认已经单独完成的、有明确身份的 HCSN/PRICE 原生组件资格。

## 实际共同捕获过程与准确计数

读取的完整原 `QUALIFICATION.json` 为 424,534 B，SHA-256 `9fc64f56373a96540e4202776e989d2a16d8584abe337aa664df9e2f17c7bf7d`。科学 source freeze 为 `71fdcdf9fd2271e6bd8c0810cb8403aa2dc44fef4bf56eb6bf3cd552eea63ec9`，原科学 job 为 `1a2c4f5c71a-49c7-1c890`。固定来源：[完整结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/025fa5bb456847487f68eaa66f745c7c33a9aa93/research/ndu_portfolio_continuation_20261229/natural_inputs/shared_capture_joint_v1/actual/results/QUALIFICATION.json)。

| 路径 | 模型前向调用 | Dense MAC | HCSN 事件 | Owner 操作 |
| --- | ---: | ---: | ---: | ---: |
| 直接原模型参考 | 10 | 2,506,240 | 476 | 0 |
| 正常 joint | 10 | 2,506,240 | 476 | 20 |
| 提交后崩溃前缀 | 4 | 1,271,296 | 284 | 7 |
| fresh 恢复后缀 | 6 | 1,234,944 | 192 | 13 |
| 合计 | 30 | 7,518,720 | 1,428 | 40 |

这张表按原 meter 重新加总，与原 `combined_physical_work` 完全一致。恢复后缀只加新增 13 次 owner 操作，不能把恢复后 owner 的累计 20 次再次加上崩溃前 7 次而重复计费。逻辑输出总计 156,864 B。记录中的“NN 根调用”是模型前向入口，不是 NDU 标量求根：本包 NDU 标量根为 0，`native_invocations=0`、`training_updates=0`，目标计划明确 `solver="none"`、`native_solver_used=false`、`ndu_optimality_claim=false`。

正常路径的 8 个协调 round 包含 10 个模型动作、20 个 owner 操作，其中有 round 同时容纳多个模型动作；源码和结果均明确其不等同于单动作 NDU 的 8 个时隙。定向读取的 `functional_capture.py` 与 `joint_owner.py` 摘要分别匹配结果中对应的 composition/import pins；这不冒称重新核验了所有 41 件科学源或执行了新的 qualifier。

## 已经成立的限定恢复事实

原资格在 `capture-round-01` 的 `complete_batch` 提交后、bridge 返回前通过真实 `os._exit(76)` 结束崩溃子进程。数据库已经提交到下一 round，而进程内 controller 仍有 pending；没有外部 Tensor snapshot。fresh 进程读取已提交 DB 和九份非 raw 文件，在原始 image/video 输入缺席时继续执行，raw loader attempts/returns 均为 0。

controller/image/video 的 epoch 一起变成 1，恢复后新增 13 次 owner 操作；原资格报告两个模型 payload 与恢复后 emission 的 bitwise 相等，五项直接参考误差均为 0。公开规范化 controller 字段相等，原始 controller 序列化字节没有相等主张。重复读取 outbox 没有新增模型/预算费用，本地 ack 释放 18,578 B 序列化 outbox，67,543 B snapshot 保留；`external_delivery_acknowledged=false`。

这些是实际且有用的受控工程证据，但故障点固定在提交之后，不涵盖任意硬杀时尚未记账的物理工作、外部 exactly-once 交付或完整生产恢复。它们也没有调用我们 Runtime 的候选权重编辑质量 gate，因此不能被当作 Laya 权重修复后生产回滚已经闭合。固定来源：[原资格说明](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/025fa5bb456847487f68eaa66f745c7c33a9aa93/research/ndu_portfolio_continuation_20261229/natural_inputs/shared_capture_joint_v1/README_ZH.md)。

## 质量与语义边界

输入来自 DAVIS train/bear frames 0–3。图像是 frame 3 的固定灰度裁剪，视频输入是同一 capture 的四帧；图像输出对应 time 3，视频预测对应 times 4–7。text/speech 不可用，没有独立传感器配对，也没有四模态共同语义训练。

`NORMAL_RESULT.json`（SHA-256 `35a35bcf83e90dc915ca6f6bda6fa2cb0cf5a47f8f1ed424c0024daa2f09586a`）明确把质量统计设为描述性，`quality_pass_gate=false`。当前 OOD 图像重建 MSE 为 0.033012849243057585，直接复制输入为 0；未来视频没有目标分数，语义对齐分数为 null。故功能与恢复通过不能转述成模型质量、共同语义效用或 NDU 最优性提升。

## 既有独立审查及不继承的范围

原 `ACTUAL_PUBLIC_AUDIT.json` 为 835,712 B，SHA-256 `0fb2e69d398de71754c493985159e4e39722651d69152b4f2dd84470e824c9b8`；它有实际 1,869 条 check 记录，记录的失败数和 `passed=false` 条目数均为 0。我们只核对这些已记录计数，没有第二次运行原 auditor 或私有 Tensor 重算。原独审 V1、collector 分类错误及后续精确修订仍保留。固定来源：[原独立读审](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/025fa5bb456847487f68eaa66f745c7c33a9aa93/research/ndu_portfolio_continuation_20261229/natural_inputs/shared_capture_joint_v1/independent_review/audit_v2/READOUT_ZH.md)。

原资源记录区分逐进程 16 GiB AS、请求/观察到的 2 GiB cgroup 和 `aggregate_enforcement_established=false`；其内核入口、supervisor 与 driver 时间口径也分别保留。不能把这些有限观察补写成完整进程树的资源证明。

对 WSP 综述的正确更新是：已有独立 HIA 数值组件和受控 Python/Torch 状态恢复进展；完整 NDU 原生执行、真实模型质量门的可信结果绑定、正式 MCP 路由和生产恢复仍需要各自的实际实现与资格。这份新增材料不会把旧训练样本的负质量结果变成收益证据，也不会完成持续研究时长的证明。

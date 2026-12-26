# 唯一实际角色与准入

## 固定角色

先由 root 发布完整 source 并逐字核验，补齐 INPUT_BINDING_TEMPLATE.json 中明确缺失的真实 encoder/owner 身份。模板里的 null、REQUIRED_* 与 false 都不可通过准入；不得用计划成功替代原件。

实际入口是 source/execute_range_generate_score.py，参数为 --source-manifest、--commit、--authorization、--inputs、--inputs-sha256。normal 请求模板放在源码包顶层，source MF 在成包时填入；只有 commit 与实际授权/输入 SHA 等明确字段在 root 准入后填定。正常 key、输出目录与资源不可就地更换。原输出已存在时拒绝，首失败保留。

实际 root 授权 schema 为 natural400.ranged-generate-score.authorization.v1，须明确 all_source_bytes_verified、execution_authorized、actual_encoder_and_all_producers_accepted、original_accepted_owner_export_verified 均为 true，且无 source_only_template=true。

## 真实上游尚须完成的绑定

1. 独立成功 Range encoder：正常 exit0、全 stdout/stderr、实际源码全部成员、完整原归档、257 个原返回读回及 64 对原 F32 文件。当前模型/窗口下载候选不等于已完成 encoder。本阶段不会启动或补跑它。
2. 首窗口成功 saved-admission v2 与其余 15 个成功 DNS-v3 producer：固定原 SELECTED_METADATA 顺序，不替换失败窗口。当前 remaining-v3 MF c36ab08a… 是明确源 pin；实际 commit/发布/输入/正常作业与所有归档事实从 encoder 原 INPUT_BINDING 和 COHORT_SOURCE_MANIFEST 对齐。
3. 原文本接受 owner d891bc… 的 17 块原值导出：来源必须是 e7106124 的 snapshot_001114_selected_complete_owner_after_cohort_gate。可用原 fresh_owner.export_original 仅导出已认证 owner；不能初始化、按 code 重建或用后续 combined/shared owner 替换。NPY 新头只是运输，完整原 F64 词与 owner seal 必须一致。
4. 实际 V4 desktop 解释器、39 包、10 transformers 源仍逐字/逐版本检查。本角色不 import foundation model、不调用新 encoder。

## 一次运行的保全与 root 终态门

两份实际 JSON（授权、输入）先 create-only 保存并读回，然后把精确 normal 请求保存为 OPERATOR_REQUEST.actual.json 后只启动一次。原 OPERATOR_START、最终 STATUS、完整 LOGS 都保存为原 SDK 文本。子执行器自身保全失败前缀；root 还须直接核正常 exit0/complete/durable、RECEIPT PASSED、完整 ZIP SHA/CRC/EOF、全部实际 counts。

结果成功不等于采用某臂。不能用部分失败分数挑选算法、重跑欠缺部分、放宽阈值或事后扩菜单。48 完整生成和192硬payload先封口，80个私有原件随后单向开放，原目标文件只读。公开发布时仅用独立公开摘要，完整 target frame 与私有 ZIP 留在原 owned host。

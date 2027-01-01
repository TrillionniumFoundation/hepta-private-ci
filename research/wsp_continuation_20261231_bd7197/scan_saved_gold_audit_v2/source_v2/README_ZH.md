# SCAN 已保存预测的独立数据审计源包（r2）

当前状态：源码/协议冻结，尚未运行数据 builder、RNG、预测解码或评分。Root 是唯一元数据与实际数据审计派发者。

目标为既有 10 臂 × new/old 共 20 个预测数组补充独立金标与整数评分证据。运行成功才会关闭旧 actual review 中“没有取得 test gold，未独立重算 EM”的缺口；旧报告原字不变。此包不把缺少 gold 误报成既有分数错误。

## 文件

- source/audit_once.py：唯一数据审计入口，固定一次、45 秒/CPU30/AS512MiB。
- source/audit_common.py：只读身份、输出上限、独立整数评分、数据访问审计。
- source/builder_bridge.py：只执行原 data/scan.py 和单独 test_rows AST，记录一次 PCG64 和两次排列。
- source/METADATA_STAGER.py：仅静态解析/输入哈希/create-only 源物化，0 NumPy/数据构造。
- INPUT_BINDINGS.json：20 原文件与运行时关系。
- PROTOCOL_ZH.md：完整计账、失败、比较与解释界限。
- reference_sources/：MIT 许可的固定官方语义来源原字，仅数据模块在远端原路径被执行；其余作为审阅锚。
- SOURCE_FREEZE.json：本包不可变源身份，不自行授权执行。

两份待 Root/独审生成的准入文件位于根：INDEPENDENT_SOURCE_REVIEW.json 与 ROOT_ADMISSION.json。独审 schema 为 hepta.scan-gold-audit.source-review.v1，必需 review_pass、source_freeze_sha256、input_bindings_sha256；Root admission 的 execute_data_audit=true 必须绑定这三个原字 SHA 和唯一 key，model_forward_or_training_admitted=false。包内的模板保留 false，不是通行凭据。

## 固定官方来源

[Weight-Intelligence commit 401fe225](https://github.com/Gen-Verse/Weight-Intelligence/tree/401fe225f9553156a6f34bfa723dc965ee33a096) 的 data/scan.py、examples/scan.py、common/identity.py、evalkit/metrics.py、evalkit/scanskill.py。五源码与原 INPUT_FREEZE 均逐字一致；许可证一并保留。

原始数据系 [SCAN commit c4b756cb](https://github.com/brendenlake/SCAN/tree/c4b756cbc010d75c912f16c42c8f15dc6b7e6c8f)。新任务不下载或修改它们，直接核已保存文件的原 SHA。

## 科学结论边界

只有固定公开实例的一次事后数据核验。原测试输入暴露、两个依赖 Adam 轨迹、算力/信息不完全匹配的限制全部保留；不据此选择新权重或作一般 BP、真实金融收益、NDU 或未见泛化结论。没有访问 Pocket checkpoint 或标签。

失败的原始数据访问/RNG/整数评分可能有前缀成本；计数依照实际完成快照，不能从无成功结果推出零工作。需要外部 authoritative exit0 与 complete/durable 才能验收，文件状态不能代替外部终态。

## r2 修订

标准库 urllib.parse 与网络访问导入已分开，原失败与唯一诊断见 [PATCH_R2_ZH.md](PATCH_R2_ZH.md)。固定输入、数据构造和评分方法未改变；新 root/key 使用 v2，仍须新 metadata 与实际完成证据。

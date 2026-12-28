# 原生 1024 元素子集编辑与完整逆工件：实际结果

## 已完成的机制验证

在既有隔离 Runtime 中，实际完成一次布局检查、一次 F32 权重工件补丁及一次原生逆操作。选取的是新 rank4 基线中 model.scorer.1.A 的前 1024 个元素，原张量为 [4,768]，全部 3072 元素更新没有执行。两个原生工件与 manifest 均从实际 native store 再次读取，31 件原始证据和全部传输块已逐件核字节数与 SHA，ZIP CRC 也通过。

| 项目 | 实际结果 |
|---|---|
| 正式模型工具调用 | inspect 1，patch 1，restore 1 |
| 完整工件大小 | 16364 字节 |
| 子集变化 | 1024 个不同 F32 词，实际改变 4083 字节 |
| 选定文件区间 | [936,5032)，其余全部字节保持原基线 |
| 原生恢复 | 完整 16364 字节与 rank4 基线逐字相等 |
| 普通控制进程与 Runtime | 均 exit 0，stdout 完整，未发送强制信号 |
| 客户端耗时 | CPU 0.351062172 秒，wall 1.154151225 秒；不等于全部 native CPU 成本 |
| 前向 / 训练 / HIA evaluate | 全部 0 |
| 生产模型指针、配置、源和候选 | 无生产采用或 active CAS；原配置、源与候选保持原字 |

基线及恢复 SHA 为 4b519b1bd8c4939810ddf75eab341f0b9c61fcd990d5723762143db22599b306；子集 SHA 为 fb817d3cf2bcc1d52200d55a382cc99750078933dde6f676faaebd5cd02f321d。完整机读数据及源 pin 见 ACTUAL_RESULT_PUBLIC.json。原始 source body 保持原字；随包源码仅用于审阅，不能在其他主机按路径直接复用。

## 拒收与原子边界

部分候选没有科学评价，冻结 Agent 客户端按 UNQUALIFIED_PARTIAL_EDIT、NO_SCIENTIFIC_EVALUATION 和 NO_NDU_OR_PRODUCTION_QUALIFICATION 拒收。quality_qualified=false。它不是原生服务端的质量评价，完整候选的残差或全目标数学下界也没有被移植成部分候选实测。

原生 publisher 原子发布的是一个不可变候选文件及其逆补丁 manifest 所在的目录。逆操作创建另一个不可变工件，并验证其完整摘要回到原父工件。没有更改生产 owner、运行模型状态或优化器，也没有将用户态 CAS 包装成生产原子回滚。

本次证据只覆盖已固定来源的正常路径；没有断电、强制取消、崩溃、超时或任意并发恢复资格。实际二进制身份已固定且与既有资格相同，但没有 source-commit 构建证明，不把固定 Git 源码与该二进制当成已证明相同。

## 3072 元素仍需独立版本

当前单补丁最多 1024 个元素；已有 cohort 源码也限制整个事务合计最多 1024，禁止重复张量拆片。不能分三次调用来宣称全 3072 原子更新。下一步是保持旧合同原样、增加独立版本的 3072 合同，统一计数、完整 exact norm 与同一发布边界。存储 A 的 L2 与有效 BA 的预算必须分别命名和验证。设计见 COHORT_3072_VERSIONED_DESIGN_ZH.md；本实际结果不声称该扩展已实现或已提升模型质量。

## 证据来源

实际 RESULT、独立 intent/completion、原生 manifest、完整 MCP 请求响应和工件字节保留在私有证据包；公开摘要不含原始权重词。源码支撑使用固定版本 [weight_artifact.rs](https://github.com/TrillionniumFoundation/hepta-runtime/blob/588f31d4501e3f6b0a4aaa7e32ff57cd0beee0f1/src/mcp/weight_artifact.rs)、[weight_artifact_cohort.rs](https://github.com/TrillionniumFoundation/hepta-runtime/blob/588f31d4501e3f6b0a4aaa7e32ff57cd0beee0f1/src/mcp/weight_artifact_cohort.rs)、[weight_tensor.rs](https://github.com/TrillionniumFoundation/hepta-runtime/blob/588f31d4501e3f6b0a4aaa7e32ff57cd0beee0f1/src/mcp/weight_tensor.rs) 和 [weight_norm.rs](https://github.com/TrillionniumFoundation/hepta-runtime/blob/588f31d4501e3f6b0a4aaa7e32ff57cd0beee0f1/src/mcp/weight_norm.rs)。

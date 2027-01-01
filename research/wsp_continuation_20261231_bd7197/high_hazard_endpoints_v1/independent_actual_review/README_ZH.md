# 最大端点的实际产物独审

独立 saved-only 作业 `1a2cff2a27e-17916-5fa` 正常退出，输出完整且 durable。审查原 v1 私有归档的 78 个成员、全部保存读出和原生回执，没有重新执行 score、guard、模型、reference 或 native。

结论是两个最大允许 F32 端点的 3,072 条决策逐行都与旧 joint 候选相同。12 项任务门中仍只有 10 项通过；HCSN 和 EWMA 的 high-hazard 门继续失败。两者该族均为 180/256，冻结 last 基线为 202/256。四次原生 field96 事务和两套 parent 字节、输出探针均恢复。

这比“每族净变化为零”更强：独立逐行比对与 168 组保存比较重计确认没有互相抵消的修复和回退。但它仍只涉及两最大端点；全部中间 F32 半字是否同决策，由另一个预冻结全段证书负责，本审查没有执行该计算。

`ACTUAL_INDEPENDENT_REVIEW.json` 绑定原 RESULT、外层终态、源码冻结、归档和独立审计。`AUDIT_RESULT.json` 保存精确计数。`PUBLIC_TOOL_OBSERVATIONS.json` 是去除能力字段后的工具对象投影，明确不是 wire 原字。原始私有归档、工具能力记录、训练输入均未加入此审查树。

原 360 秒方案失败及 v5 strict-guard 失败保持原状；本次端点结果既不自动授予质量资格，也不授予生产采用。暴露面板没有转成新 holdout。

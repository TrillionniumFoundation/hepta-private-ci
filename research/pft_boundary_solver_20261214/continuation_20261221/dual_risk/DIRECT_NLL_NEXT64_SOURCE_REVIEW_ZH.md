# 直接 NLL 后续实际验收入口：独立源码审阅

## 结论

本次静态审阅未发现阻止所列版本冻结的具体公式或控制流错误。先前的缓存验收身份缺口已经闭合：入口只接受固定 `actual_admission` 字段，并同时核对已验收更新、密封 manifest 和候选 NPZ 的原始数组身份。

这份结论只覆盖实际验收入口的源码准备。拟合结果、候选和最终密封文件尚须据实完成；不可执行模板不构成执行授权或缓存通过证据。本审阅没有运行入口、读取新语料正文、分词、读取 next64 标签／特征／logits，亦没有模型调用或拟合。

## 已检查的绑定与流程

`preparation.fit_identity` 要求 `all_cached_joint_gates_passed is True`、`next64_tokenization_or_evaluation_used is False`，且父统计 SHA 与本轮绑定的原父统计一致。更新身份必须严格为 `{shape, dtype, sha256}`，形状 `[128,28]`、类型 `float64`，SHA 与预先固定 primary 的 manifest 一致。

执行读取 NPZ 后再次比较该更新的 shape、dtype 和 C 顺序原始字节 SHA，拒绝把另一更新放进已经通过缓存检查的回执。旧 design951 比较臂也必须与原归档按浮点位逐字相同。源代码、旧输入、父统计、模型文件和拟合回执都由外部密封 SHA 继续绑定，并在读取和执行后检查完整性。当前固定接口已经取代任意路径上的布尔 true。

`next64` 使用固定的第二个 64 KiB 原始字节片段，独立分词、固定 64 个起点；任何新 context 与旧 186 条 context 相同，或内部存在重复，都拒绝继续。比较不依赖标签。token 不足或身份变化时保留失败，不替换来源或窗口。preflight 读取原始字节作哈希检查，但不创建新 token，也不导入模型。

固定顺序为 direct_nll primary、旧 design951 comparator。fresh64 明确属于已暴露拟合／诊断面板；next64 不参与拟合和选臂。实际原 0.95 概率门、保护门、旧 96 行 NLL 与风险门保持不变；fresh64 和 next64 分别检查平均 ΔNLL≤0.01，没有把新面板改成二次风险验收。

## 统计、安装与失败保留

完整词表 NLL、KL、top1 复用 SHA 固定的 `fresh64/evidence.py`。冻结词表内的真实标签使用原 token ID 和真实 label logit；没有以冻结桶代替真实类别。top1 平局按原词表最小 token ID 处理。

安装使用 `F64(parent_F32_rows)+ideal_F64_update` 后的一次 F32 舍入，完整回读 head 和冻结行，并检查非 head 状态。每臂与外层 finally 均恢复完整父模型及 metadata。父统计、有效更新、实际可写 logits、逐行指标、冻结行异常和未完成观测都沿用已有证据格式保存；失败不会因公开投影被删除。

模型调用与 token 数来自实际计数器，next64 父调用数使用观察前后差值。阶段时间、CPU、RSS、文件字节、输入完整性和最终恢复分别记录。科学通过与执行完成分开，旧比较臂不能替代固定 primary。公开文件限制为明确白名单；完整私有回执留存但不直接发布。外层仍需执行已固定的资源限制和单次运行身份。

作者已执行两组必要合成检查，回执记录 2 组通过、零失败、零错误：一组覆盖缓存身份与错误回执拒绝；一组以独立标量公式核对完整词表、冻结真实标签、token ID 平局和冻结 logits 变化。独立审阅仅阅读测试源码和回执，未重复或扩大测试。

## 绑定版本

| 文件 | SHA-256 |
| --- | --- |
| direct_nll_actual_v1/run_actual.py | b8107e945114a1930948fb32d39306a326e0a6059941c5a445e0ac7cd8ed2f85 |
| direct_nll_actual_v1/preparation.py | 8c999bcedc7b3d3b325e76430c99fd4f02c08f1c3a70da7534973cee8fdc9587 |
| direct_nll_actual_v1/NEXT64_DATA_PROTOCOL.json | 5ba72d210797276c7690b1f4d42b69d067016ffddd976c0b875a2d374338032f |
| direct_nll_actual_v1/test_preparation_contract.py | 05eb0384b7d4cfc18e1aa2d00418b6d712afd378e550bca596de4c9b531d3ed2 |

本次没有对直接 NLL 拟合器给出冻结结论，也没有宣称新面板已通过。该入口必须等待同一数值候选的固定缓存回执通过，再由根代理完成实际源提交和密封身份。

# 有界 continuation 矩与残差校准定理

本包阅读入口为 `CONTINUATION_MOMENT_CALIBRATION_V1_ZH.md`。General 完成 32 项独立数学审阅，ROOT 全文读取后接受声明范围。原论文、作者自查、冻结器和冻结表逐字保留；本包没有执行数值资格、置信区间估计、模型或训练。

## 已审数学内容

对正文固定有界 continuation 区间和 `beta M <= 1` 条件，给出一阶/二阶矩可行域及所有有界分布的精确矩包络。时间统一的矩区间要求预先冻结有限 critic 家族，并满足完整过滤族下的条件矩假设。任意缺失结果按有界和区间扩大处理，不能删掉缺失项或重新归一化。

单侧有限历史残差递推约束一份完整策略，并允许不同叶深。组合 continuation 的联合矩不可由各模态边缘矩自动推出。自适应新版本需后续新数据和错误预算，或另行建立的统一族论证。

有限离散子节点集合、共享参数等附加限制可能令“所有有界分布”的包络只是外包界；不将它说成这些更小分布族的精确解。

## 来源与后续实现

`reviews/independent/` 保存 General 的完整报告、身份读回和 manifest；`reviews/root/` 是作者接受记录，不另算独立证明。原 freeze 的 pending 和 `publication_authorized=false` 属于冻结时历史，不被回写。后续接受由单独 ROOT 门表达。

相邻 `continuation_moment_residual_v1/` 保存另行通过源码审阅的 MomentBox/P256 残差实现。那份实现也仍是 SOURCE_ONLY；本论文及实现均没有已运行的 16+16 资格结果。跨包依赖的原路径、SHA 和出版路径见其 `SIX_PACKAGE_REFERENCE_MAP_V1.json`。

真实条件矩、费用和自然任务的统一覆盖仍待识别；实际完整主机费用与自然总体覆盖保持 NULL。不声称全局神经网络训练最优、质量提升或 IEEE 实现证明。

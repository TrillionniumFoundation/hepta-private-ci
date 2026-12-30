# 固定效用规范与 critic 估计的边界

本包为 **SOURCE_ONLY**：发表已审的解析说明及身份记录，新增模型调用、数值求根和训练更新均为 0。

## 阅读入口

[UTILITY_OBJECTIVE_ANCHOR_V2_ZH.md](UTILITY_OBJECTIVE_ANCHOR_V2_ZH.md) 是当前正文；[V1_TO_V2.patch](V1_TO_V2.patch) 保留六项范围澄清。原 V1 正文与冻结记录在 `source_history/v1/`，完整初审和 V2 差异审阅在 `reviews/`。

## 主要结论与条件

固定输出、回报分布与费用而改变偏好，可以提高所报告的效用值。正文给出负根区间、三个隐函数偏导和无上界折现偏好域中的实数反例；这不建立输出质量改善。

当前已资格 Profile 有 rho 上限、正 M、delta 范围、间隔、rate_bound 和根区间等具体条件。rho 趋于无穷的反例不是当前实现的合法训练序列。固定其他量的偏导也不能直接代替联动参数的总导数。

现有 Profile 是不可变非 Tensor 对象，backward 对它返回 None。本文没有新增可训练偏好接口。softplus／sigmoid 的实数形状约束不自动保证所有实现范围，也不排除浮点饱和、抵消或非有限值。

critic 应由固定任务反馈、条件矩或一致的 Bellman 目标锚定；最大化自己的预测值本身没有提供对真实价值的误差保证。偏好版本变更须与固定偏好下的模型改进分别记录。

HIA 的整数准入只核调用者提供的掩码、余额和 revision；完整身份、epoch、state 和已付决策仍由 owner 事务核对。整数正确性不替代身份绑定或统计正确性。

## 原件与出版

[V2 独立差异审阅](reviews/v2/DELTA_REVIEW_V2.json) 的六项澄清均为 PASS_SOURCE_ONLY；[V1 完整审阅](reviews/v1/INDEPENDENT_SOURCE_REVIEW_V1.json) 保留其实现范围说明。原冻结文件中的审阅时序字段保持原字节，不事后改写。

[PUBLICATION_MANIFEST_V1.json](PUBLICATION_MANIFEST_V1.json) 列出每件原路径、字节数、SHA-256、Git blob 和提交组。本次没有改动既有实验、原负结果或未闭合的云任务状态。REVIEW_MANIFEST 中引用的后续 critic 计划仅为原审阅的来源索引，不在本包宣称实现或通过实际资格。

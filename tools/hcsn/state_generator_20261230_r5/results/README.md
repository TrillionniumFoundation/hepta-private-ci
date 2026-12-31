# 原始结果与保存算术复核

此目录保存唯一 CTMC 执行 `d3165cf3-0b59-40fd-882f-14966d85ec46` 的原件。科学源为 91a95f4，执行包装为 e5f6da5。参见 [完整分析](../RESULTS_ZH.md)。

直接比较可读 CHECKPOINTS_36.json / .csv；它们是原36点的逐项摘录，误差显示使用向外18位十进制，原精确有理数位于 RESULTS.json。R4 对应值、原 split 门及原 reference 区间均保留。

CTMC_CLOUD_RESULTS.zip 是原始外包，内部 science/CTMC_RESULTS.zip 包含原数组、4980事件日志与源/数据清单。ZIP没有重新计算或重压成一个新科学身份。EXECUTION_RECEIPT 与 CTMC_CLOUD_RECEIPT 均须读取 acceptance；进程 exit0 本身不构成通过。

SAVED_DATA_REVIEW.json / REVIEW_EXECUTION.json 记录独立保存算术复核，0 新科学核心调用。ROG_DISPATCH / ROG_STATUS / DISPATCH_PREFLIGHT 记录真实回退，COLAB_INVENTORY、KAGGLE_INVENTORY、FAILED_COLAB_PLAN 保留未能提交的成本。其他owner的tomas未知状态不能由ready库存覆盖。

本目录保留固定面板成功及 R4 原失败；没有全空间/全时间误差资格或性能优势声明。

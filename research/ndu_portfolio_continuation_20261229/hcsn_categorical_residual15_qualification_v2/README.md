# 固定 15 案例：分类残差头资格与完整交付

本目录保存第二次明确授权 cohort 的原始结果、完整冻结源码、独立审阅和第一 cohort 的交付遗失历史。第二 cohort 的有限资格与完整原件交付已获 ROOT 接受；见 [最终实际审阅](reviews/ROOT_COMPLETED_ACTUAL_REVIEW.json)。

## 实际结果

固定 15 案例包括 4 个正常案例和 11 个预期拒绝。实际执行 14 次 fit 入口和 5 次 probability 入口；没有自然数据训练、旧模型重训或 native 调用。四个正常案例保留实际终止原因：

| 案例 | 更新数 | 初始目标 | 最终目标 | 终止 |
| --- | ---: | ---: | ---: | --- |
| zero_features_baseline | 0 | 0.916290731874155 | 0.916290731874155 | FLOATING_STATIONARITY_STOP |
| binary_unique_optimum | 26 | 0.6931471805599453 | 0.22571223545076732 | FINITE_DESCENT_SEARCH_EXHAUSTED |
| redundant_features | 45 | 0.6931471805599453 | 0.15604793080280455 | FINITE_DESCENT_SEARCH_EXHAUSTED |
| one_update_budget | 1 | 0.6931471805599453 | 0.2424524333302835 | ITERATION_BUDGET |

这些是固定合成案例的原始浮点观察。严格最优差距、自然校准误差和完整物理成本仍为 null；有限下降搜索耗尽不等于精确最优性证明。逐步事件和所有拒绝原因保留在 originals/actual/science/。

## 两次 cohort 的区别

第一 cohort 曾观察到科学 exit 0，但临时目录在完整归档转移前消失。其完整权重与 126 个原件字节没有恢复；冻结历史中的部分 ROOT 观察和旧 delivery-pending 审阅不能替代丢失原件。随后明确授权了第二 cohort：相同 15 输入，累计科学 cohort 数为 2，本 cohort 最多执行 1 次。第一 cohort 的原 max1 声明、遗失事实及保留观察均未改写，见 frozen_source/history/。

第二 cohort 的权威工具终态为 chunk 5492c4 / exit 0。完整 ZIP 在同一次编排调用内带回并持久保存，之后没有再次调用 fit 或 reference。原 receiver 的三项静态缺口、修订及独立 delta 审阅全部保留；后续 receiver 只做数据解码和原件核验。

## 原件与资源边界

完整 ZIP 有 134 个成员，包括 131 个 actual/host 原件和 3 个归档元数据成员；全部 CRC、字节数、SHA256 已核验。Git 保存其中 55 个完整 UTF-8 文本成员。79 个 NPY 权重文件完整保留于 Library ZIP，未复制进 Git。源码与历史另由 frozen_source/ 保留；详细持久身份见 [交付索引](delivery/LIBRARY_INDEX_V1.json)。

实际约束是 CPU 0 和每进程 2 GiB 地址空间限制。没有建立或声称聚合进程树 cgroup 内存上限。科学、监督、捕获和归档的各自时限及实际退出证据保留于原 RUN、SUPERVISION、TERMINAL 和 carrier；这些不同计量不能混成一个总成本。

冻结文件中的 SOURCE_ONLY、pending 或旧失败标签是历史原字节。当前接受状态由新增独立审阅说明，不回写历史，也不扩大到自然 encoder、critic、校准或生产部署。

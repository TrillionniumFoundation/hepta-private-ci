# HCSN 均值流、随机生成元与风险不可识别性

本包是 SOURCE_ONLY 数学及源码映射成果。原论文、来源 pin、作者范围与独立全文审阅按原字节保存；没有新增模型、Torch 导入、数值根、ODE 数值运行或随机轨迹实验。

阅读入口为 [HCSN_MEAN_GENERATOR_THEOREM_V1_ZH.md](HCSN_MEAN_GENERATOR_THEOREM_V1_ZH.md)。Natural 的 [20 项全文独审](reviews/INDEPENDENT_REVIEW_V1.json)和[中文读报](reviews/READOUT_ZH.md)通过；ROOT 的共同出版门和完整身份读回位于相邻 theory_reviews/hcsn_mean_and_finite_census_v1 目录。

## 已证明的范围

固定外部输入与系数后，原通道的理想实数动力学与三角仿射 flow/scan 对应。论文给出方块不变性、同一外生系数下单通道收缩，以及近共振多项式截断余项。它没有给出浮点累计舍入误差界，不能把单通道性质推广成整个多层网络的收缩或全局最优性。

论文构造一族按 K 区分的有限出生死亡比例过程与连续 boundary 漂移。它们的一阶矩可以相同，二阶矩与平方场却不同，因此源码均值流不能唯一确定风险生成元。原例中 K=2 与 K=4 对同一测试函数给出不同平方场；这不是声称真实网络已经采样了该过程，也没有识别潜在 K 或真实价值函数。

三个二阶矩的闭合依赖固定确定系数和初始联合 law。随机未来输入、非线性 decoder 或状态反馈仍有额外问题。源码中的 token 构造 events、每单元期望离开次数和实际 VideoAdapter 的 stem 事件预算是不同计量，正文与独审都保留这一区分。

## 原件、历史状态与未完成项

SOURCE_PINS_V1.json 保留确切 ROG 原路径与 SHA256，所列旧源码没有被此发表覆盖或升级。本包不重复复制整个旧模型；ROOT_SOURCE_READBACK_V1.json 同时保留 46 个原依赖和文稿身份。新出版清单把本包文件逐项映射回原件。

原 AUTHOR_SCOPE_V1.json 的 independent_review_pending=true 是写稿时的历史状态，原字段未回写。后续独审通过以独立 reviews/ 原件和 ROOT 门为准。全文审阅也明确未独立核对文稿背景文献；特定推导依据是正文与钉住的源码。

本包没有完成完整 HCSN/HJB、真实条件误差标定、一般随机控制、全网络可行状态或端到端净收益证明。现有实验中的负结果、未知计费和原数值边界都保持不变。此次 Git 操作只整理原件并普通 fast-forward 发布。

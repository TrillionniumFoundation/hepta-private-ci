# HCSN 时钟、费用、reset 与敏感性

本包保存 Natural 的 `HCSN_COST_RESET_SENSITIVITY_V1_ZH.md`、原来源表、六份 Python 基础源码及两份数学基础稿。ROOT 独立完整审阅正文、六源码和数学前提，共 30 项通过声明范围。**当前只有源码和条件性数学结论，没有事件采样、训练或新数值资格。**

## 需要区分的原始含义

源码中的通道平均 flow、整数资源 event 计数、图像 patch 坐标是不同对象；它们没有共同记录采样的 spike/reset 时刻。通道内部时长、主机 elapsed time、事务 frontier 和原 NDU 任务时钟也没有自动等同关系。`basis/` 保留实际来源，不根据名称推断事件过程。

论文在各自显式前提下给出可变时长流的链式法则、事件与 reset 灵敏度、条件均值/二阶矩的路径或 score 公式，以及固定完整反馈的有限生成元变分界。真正事件顺序、横截性、支配交换和共同路径密度仍是使用相应公式的条件；固定随机种子本身不能替代这些条件。

原资源向量、序列化、提交和 retained bytes 与实际物理费用分开。主机、失败、存储、编辑及回滚计价没有被自动补全。最优动作发生并列或切换时，不宣称任意 argmax 都存在普通导数。

## 原件导航

`SOURCE_FREEZE_V1.json`、`SOURCE_PINS_V1.json`、全部 source/readback 文件保持原字节；`reviews/root/INDEPENDENT_MATH_REVIEW_V1.json` 是新稿独立审阅，另附来源读回和审阅 manifest。原作者 pending/self-check 状态保留，由独立报告补充。六包总 manifest 位于相邻 `continuation_moment_residual_v1/`。

这不构成真实 `q/Gamma` 或目标条件律的识别、全网络收缩、自然质量提升、完整浮点误差证明或全图 HIA。原 Parameter32、B07、E+C 和其他有限资格没有被重新标作这些条件的实验。

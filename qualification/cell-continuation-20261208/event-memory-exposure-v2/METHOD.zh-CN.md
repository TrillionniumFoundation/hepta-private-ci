# 全曝光状态分母补充

状态源码现将每个 event 与 projection 的操作划分为 resolved、unknown、conflicted、withdrawn，并保留总 exposure。撤回优先分类；同 operation 不同事件的矛盾声明分别计入各自声明曝光，不能跨事件直接相加当作独立样本。
forecast 同时返回活动可解释标签数和完整曝光计数；只有 observed event 已确定的标签参与原始平滑统计量。未知观察不得从可见分母中消失，也不因此获得总体风险含义。
9 项回归与边界测试通过（1.128 秒），包含 4 个操作分别落入上述 4 类的精确计数和冷重放。新增 1 个机械冷进程，0 个候选执行或模型前向；该冷进程墙钟为 268349281 ns。
本阶段仍仅索引旧公开真实输出作为状态 fixture，不把其历史抽样补写为新的 v3 suite。v1 冷 artifact/source epoch 保持原样；本次是后续源码 epoch。

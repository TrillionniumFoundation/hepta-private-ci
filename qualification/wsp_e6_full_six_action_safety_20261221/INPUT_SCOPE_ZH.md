# 全六动作安全集合的原件盘点

本轮仅核对已曝光 fixed177 的原字节、轴、合法 mask、状态关联及行数，未作新优势计算、价值递推或模型调用。

原 R3 完成结果 SHA 为 c82f15dcb4d065002d2a0dc8584abbe0915e745b9354c567737336c92511151d。354 份完整保存值与 177 份动作文件都在本地，共 1026336 字节，全部匹配原结果 SHA。后续只可直接解析和代入保存 V_R3，不重新运行旧 DP 或换参考策略。

INPUTS_FROZEN.zip 为 9645767 字节，SHA eeebbd0138dba41d2e0d197e66aad6e896e48d393054e8dfa5ef460e8e2a7e67。177 个 world 匹配 case axis 的 SHA；76984 状态与完整组包的 case/ordinal/state/mask 一一对应。两 law 均包含 terminal_rewards、continuation edges 和 posterior 原字。

211203 个尚未分类状态动作对应双 law 422406 行：341296 行为终止奖励查表，81110 行为 continuation，共 113914 条边，最大行度三。这是输入形状计数，尚未得到新的优势符号或安全动作。既有 R3/e6 两动作事实仍来自已完成精确归因。

补算必须保留原 evaluator：终止动作 0/4/5 直接取保存奖励；动作 1/2/3 先将原 F64 probability 字转精确有理数，按原行总和归一化，再求 Σ p·(V_R3(child)−fee)，最后减 V_R3(s)。当前有限时钟 DAG 没有额外折扣乘子，不能加入新 γ。

完整协议、输入及源码 pins、确定预算和独立审查尚待冻结。任何后续新算术都单独记成本；本阶段不选择策略、调权重或读 Fresh6/blind，原旧保护门不变。

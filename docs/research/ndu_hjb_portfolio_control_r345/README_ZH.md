# 冻结 HJB jet 的多输出最优资源组合

完整正文按章节拆为两件；按下列顺序原字拼接，恰为原稿 38105 B，SHA256 `cff1ee1d0171a9e6110b232f4c1544b02bc7cdad405500b480aacbab4a37d3a7`。

1. [01_COEFFICIENTS_CONVEXITY_AND_GAPS_ZH.md](01_COEFFICIENTS_CONVEXITY_AND_GAPS_ZH.md)：完整协方差展开、凸性、SOCP、显式对偶与互补余项。
2. [02_JET_ERRORS_POLICY_AND_HIA_ZH.md](02_JET_ERRORS_POLICY_AND_HIA_ZH.md)：jet/系数误差、局部策略损失、条件有限时域与 STOP 界、HIA 接口。

核心结果是在真实 jet、物理 law、时钟与资源集固定时，将局部 Hamiltonian 化为可求解的二次项加范数项；R 半正定时具有精确 SOCP 表达，β=0 退为 QP。新的曲率下界为 m_H，保留全部互补 slack 后才能用残差给 gap/距离界。

这是实数推导与 SOURCE_ONLY 接口，尚无新求解器、模型或 H 执行。真实 jet 标定、全域动态规划/验证、浮点矩阵与求解器资格仍需具体闭合。完整源包同时保存父证明、原错误文字、最小修订、静态检查和独立窄符号意见；原负实验未改变。

[ROOT_REVIEW.json](ROOT_REVIEW.json) 记录 Root 全文审阅；[ORIGINAL_SOURCE_PACKAGE.json](ORIGINAL_SOURCE_PACKAGE.json) 保存完整不可变源包的原始文本及身份。

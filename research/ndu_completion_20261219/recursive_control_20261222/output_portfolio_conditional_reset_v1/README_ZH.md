# 随机 reset 的条件 continuation

本目录把有限 impulse 的路径条件推广为同一结果前决策域下的条件 continuation 条件。接受稿为 `CONDITIONAL_RESET_VERIFICATION_ZH.md`；原稿、独立全文复核和两处文字澄清同时保留。

主要结果是有限项 tower 恒等式、原全局误差界的条件 reset 版本，以及价值/完整后态规律误差 `2 εv + 4 TV`。TV 使用 `sup_A |P(A)-Q(A)|`；界覆盖同一公共信息、同一前态和完整后态，包括费用、失败与合法观测。reset 与最终 stop 同刻时按实际事件顺序计入。

这批文件没有新数值实验、编译或模型训练。实际 encoder、随机输出核和完整模型的前件验证仍须各自完成。原有限 impulse 与非线性 Hamiltonian 证明见相邻 `output_portfolio_nonlinear_impulse_v1`。

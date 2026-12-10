# B 因果接线报告补充：RNG 信息流约束

本补充针对原报告 `B_CAUSAL_WIRING.zh-CN.md`（SHA-256 `f9c6c7db83c641554af598fb64ff4e65ea51922cab23a6eadf659f7efc06801a`）的后置 Intuition producer 设计。原报告及 34 份固定 ec884 源码原件保持不变；本补充没有实现或执行新的模型行为。

后置 scorer/producer 接收的冻结 frame 只暴露 RNG owner、stream、counter 等身份或承诺，不默认暴露实际随机 draw。若 producer 已知本次 draw，再据此调整候选概率，便不能解释为先固定分布、再依既定随机过程采样。

实际 draw 继续由原 RNG／assignment owner 按原协议获得一次。新输入、候选分数及概率分布先固定，原身份和签名核验仍由各原有 owner 完成，producer 不接管其权限。关联 digest 或 receipt 中出现 RNG 信息，不等于 producer 可以读取实际 draw。

配对干预实验可由 harness 控制相同 draw，以比较真实 Neural 信号改变后完整概率向量和最终选择的变化；该 draw 必须保持在 harness／assignment 边界内，不能传回 scorer。实验还应覆盖 producer 输入结构无法包含实际 draw 的接口约束，以及旧输入签名不能认证新输入的失败路径。

这项约束完善接口中的信息流顺序。它不构成已实现的因果效能、收益提升、学习闭环或 RSI 证据。

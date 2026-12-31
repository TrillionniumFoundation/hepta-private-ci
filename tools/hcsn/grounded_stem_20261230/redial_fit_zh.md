# ReDial 训练权重承诺

在 [9249a42](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/9249a4238141a59478f0b779f459d12f8c4ea700) 后首次打开训练成员。桌面实测官方训练卷有 10,006 段、182,150 个发言、956 个不同参与编号。无相同会话号或完整角色文本序列重复。逐位置的地址和终止标签与 STAR 原提取器相符。

- [计数](redial_train.json) 的 SHA-256 是 `c32c71c914f83db2875541def829586c722979b1caee50af65a4bd13ba4988f1`。
- [权重](redial_fit.json) 的 SHA-256 是 `eda982f3279a37e07a4b66085d65158cc9fae4eaa73e2b20bf26f77004ebff32`，含末尾换行符。下一步只允许将这一摘要送入 [evaluate](redial_stream_zh.md)。
- 主方案的前 5,632 段共有 49,305 个系统预测位置。完整训练共 89,680 个，超出当前 65,536 个容量。全量对照先用主机精确整数执行，不把它认定为可直接部署到原物理分区。

训练和权重文件均为隔离的实机程序原始输出。没有打开测试成员，没有调整分桶、阈值或准入标准。

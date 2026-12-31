# 反馈候选复核与拒绝

[三代库存原件](joinrun_example.json) 与 [Android 测试回执](joinrun_android.json) 是固定输入。两台 Linux 主机各自生成最初的 SQL，在只读内存数据库重算字节，先检查回传与 Android 的实测摘要相同，再将回传和原件交给评分器。此处没有重新操作 Android。模拟偏好由 [预先给定的三个规则](joinrun_reward_tasks.json) 决定。交接与评分彼此分开，只有目标规则的指定 13 条训练行可以触发编辑。

Python 3.12.3 和 3.14.4 分别运行，[报告](joinrun_review_cpu.json) 字节相同。19 种错误回执或标签拒绝，13 条重复只返回原值。两台主机各自导出 8,184 字节候选，19 个 uint32 从零变一，原 K 分区保持原值。另在 Node 复算参考算术和 [方向可靠性](joinrun_cue_zh.md)，两个标准输出都与 V8 原件一致，见 [摘要](joinrun_review_node.json)。

|13 个留出城市上的 Brier 损失|保留偏好|阈值改动|方向翻转|
|---|---:|---:|---:|
|固定二分之一|0.250000|0.250000|0.250000|
|按区域一票|0.111111|0.162393|0.393162|
|按同区城市重复计票|0.054067|0.105349|0.562126|

方向翻转有实际退化，保留此前拒绝晋级的判断。该试验使用独立存储的计数，不包含将其写入大模型再读回的步骤。合成偏好没有真实第三方判断效力。同一区域只出现一个库存量，13 个城市并非 13 个独立市场。更多计票可能放大错误置信。

```sh
sha256sum -c joinrun_review.sha256
A=2a0c84eed3c67d4944b90f107a1b280a7563f1e990562a07c0fbe11e91c07773
python3 -IB joinrun_review.py "$A" < joinrun_example.json | cmp - joinrun_review_cpu.json
```

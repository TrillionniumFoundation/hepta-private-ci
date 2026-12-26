# 两仓增量复核至 2026-12-26 08:31 UTC

[上次复核](UPDATE22.md) · [本次树核对](main23.json) · [Hepta 合并](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/36b599a28267b8eb28e9e2cd496474c9be3b307f)

Hepta 主线在上次复核的 6676030 上增加 65 项并修改 2 项，均在 research。独立重算根 fc21718dd87d8750f36860d37263226919f93c06，核得 19,971 条非目录路径。Chain 主线仍为 660e56ddb933c9a30740599d86ea932d07dc6f5e。

[Hepta 第 23 节](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/36b599a28267b8eb28e9e2cd496474c9be3b307f/research/wsp_continuation_20261225_3b67/README.zh.md)把完整 Actor 与独立分布复核接入同一候选契约。合成资格完成 8 方法与 35 次调用，分布复核固定边界 12 次。记录的 2,772 次真实候选前向、128 次真实动作驱动的独立传播、原生往返写入恢复及新 world 质量验证尚未完成。云端输入包上传超时，任务状态尚未确定。上一次阈值扫描的结果不足以填补此处的新任务。已有独立 TEST 失败和 Pocket4 未观察到新收益的结论仍在。

[Hepta 并行工作中的一位信号](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e45d782613d688f4a9efe4b64d2f643d8b34645a/research/cell_utility/neuro_joint/student_teacher_bit/README.md)使用 48 个进程，在 7,168 份旧模拟面板上运行。报告的替代预测均方误差从 0.002174643 到 0.001578672，但隐藏组的实际改选相对本地选择每端下降 0.0002140，同源组提高 0.0019235。目标差异和分布变化限制了跨组推断。与本分支[分组校准和迁移](LOSS.md)的现象相近，数值没有可加性。

[Chain 并行工作的紧凑目录](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/972d016a19dbb2ae66db9f2cbed88376c0fb7ff0/qualification/trajectory-useful-learning/public_fit_compact.md)在已知 2,829 个位置时将登记目录从 11,320 压至 722 字节。两轮各交付 132,360 个位置，涉及 193,418 次查询。保证只针对已经知道当前归属的键。目录可以选首查分片，不能独立认定成员、消费效用或训练贡献。上述三段外部实验均为上游报告结果。当前分支额外完成[四台实体设备的公开记录复算](FLEET.md)，仍无独立网络服务或生产安装证明。

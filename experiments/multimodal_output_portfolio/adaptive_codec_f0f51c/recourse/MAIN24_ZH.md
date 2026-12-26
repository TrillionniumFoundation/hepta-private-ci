# 共享偏置可实现的策略与其余差距

从[上次核对](MAIN23_ZH.md)到 [5f995823](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/5f995823f87f0f07b0587ab6e0e8b4d28a8f995e)，新增 173 个文件，修改 2 个，均在 WSP 研究目录。重读 167 个不同文件对象的 1,836,249 字节，复算 Git 标识。[发布清单](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5f995823f87f0f07b0587ab6e0e8b4d28a8f995e/research/wsp_continuation_20261225_3b67/MILESTONE_24_PUBLICATION.json)之外的 174 条路径、大小、Git 标识与 SHA256 均相符。以下数值是对主线回执的核对。

[真实输入修复](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5f995823f87f0f07b0587ab6e0e8b4d28a8f995e/research/wsp_continuation_20261225_3b67/milestone24_evidence/README.zh.md)区分了生产方发出的合法动作下标表和消费者内部使用的六布尔掩码。旧合成测试两端共用了错误约定。修复后在已有 128 个训练世界上保留 887 个完整策略区间，仍没有新世界的观测。原 CPU600 云事件没有科学输出。

[实际可修改的三偏置族](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5f995823f87f0f07b0587ab6e0e8b4d28a8f995e/research/wsp_continuation_20261225_3b67/SHARED_HEAD_REALIZABILITY.zh.md)在给定半径内减少 1.135741 次平均调用和 0.020963 的尾部损失，同时减少 0.014911 的平均收益。WSP 目标提高 0.001687，约为此前抽象状态动作见证增益的 2.67%。这是既定编辑族在训练世界的实现程度。独立留出入口通过 40 个合成检查，实际新世界表现仍待测。WSP 的尾部风险目标不同于这里的双层递归。

## 对多输出控制的约束

若两个可见历史得到相同隐藏向量、相同剩余资源和相同合法集合，固定线性头和同一确定性解平手规则无法让它们选不同的赢家。把优化所得调度表直接当作神经权重提升会漏掉这一限制。可行的做法是单独保留可执行调度器，显式传递已付款历史、信号和剩余额度。再评价能否通过更新共享权重实现同一组交付。

[本分支的预约实验](../continuation/dynamic/METHOD_ZH.md)分开验证控制表与实际收发。即使解得表上的最优解，文件恢复仍依赖双方相同的公共常量。即时发图时根本不会使用的缺图参考，在延后购买遇到失败时会改变画面。必须同时核对使用真实接收端的失败路径、文件质量和积分后的效用。

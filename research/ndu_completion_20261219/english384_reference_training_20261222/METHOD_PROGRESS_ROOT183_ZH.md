# 全局 NDU 多输出控制：当前实验连接与下一算法边界

用户日期：2026-12-22（America/New_York）。本文件是连续研究检查点，未将所有原目标阻断标作关闭。

## 已取得的完整结果

| 对象 | 完整实际证据 | 结论范围 |
| --- | --- | --- |
| 完整程序成本审计 | [c73e8cd](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/c73e8cd271f47651373139a6618b55bddce90934) | 原64个fit原子上，平均效用差25/32768；两输出错误风险差均为0。4行收益为125/4096、60行损失为5/4096。 |
| 非零递归NDU训练 | [b11ef0f](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/b11ef0fe2eecda3f93aa366bb256dd38cc497060) | 原一次200更新，800次逐列精确目标非增检查。与共同付费LR基线相比增益约0.01106575555；与原cheap基线的比较仍为null。 |
| 桌面编译与Owner观察 | [85da016](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/85da016ff903017c8c109b4f09833c754162d5c8) | 116对象与别名首末稳定，15角色齐全；尚未执行原13项资格程序。 |
| 两机容量观察 | [bbb92c8](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/bbb92c82a9aea88f94b160703ffbcb886f79bbfc) | 已知cache路径两机均超过不变的12GiB空间门。观察不预留资源；构建前须再次检查。 |

完整程序审计的正均值来自少数提前结束的轨迹所节约的记账成本。它不表示每一条轨迹改善，也不表示实际能耗或墙钟收益已经测量。原校准集和测试集的已暴露诊断保留：同输出完整路线每行损失5/4096，不能用训练集正均值覆盖。

## 已闭合的理论—代码连接

完整程序审计明确比较了零critic、零偏好更新的固定程序与实际动态程序。在同一原64原子的经验律及原信息格上，已核

V_dynamic - V_cheap = (V_paid_catalogue_star - V_cheap) - 访问到的局部动作后悔之均值。

这项连接经过480次信息格检查、352次条件边成员检查以及64行实际程序结果核对。输出文件先持久提交，随后才读取fit outcomes；没有重新训练、重建teacher或读取CAL/TEST。完整科学状态、全部输出、运行时208文件的前后观察和原始H双流均已普通分支保留。

新的saved secant分析源已冻结于[c4f6d9b](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/c4f6d9b53ce15dbb1415d7e07c95c9e386b1c1e6)。其分析对象是原非零运行的6文件与完整H摘要。它将分别核对正secant的oracle后悔传输、有符号的基线收益传输及普通概率的两路风险传输，并将原粗上界的松弛分成共同偏置、动作包络、Lipschitz传输三项。此检查点不填入尚未生成的数值结果。

## 完整程序层的下一实现要求

第一次付费查询可以直接评估完整后继程序，从而与固定路线比较，但它需要新目标、新action-map和与之匹配的权重。不能沿用旧权重而变更动作解释。若查询本身已发生，选择固定路线后仍须支付查询成本。独立预承诺的廉价基线继续保持零router、零critic、零偏好更新。

现有英文参考程序实际使用五类资源额度：encoder、task_reader、critic_reader、control、preference。原每次四分数查询耗8个reader及4个control额度。若在已有三次查询之外再加gate，必须按超预算拒绝，不能以新名称隐藏消耗。

公共前缀返回后的条件状态是一个控制起点。要把这里的正均值推到整episode初始输入，必须证明共同前缀在非线性NDU下的正确条件期望或secant传输，不能直接复用无权均值。

## 连续时间及全模态扩展

连续时间需要单独冻结服务耗时、信息何时可见、共同截止时刻和停止规则。信息在返回时才可见的late-reveal模型，与旧逐child施加Phi再取期望的离散原型不是同一信息合同。Riccati半群与有界BSDE连接正在形成独立新profile，不修改旧Phi原件。

面向文字、声音、图像、视频的编码初值应连接到包含生成prefix、任务完成状态、剩余预算、偏好和可观测历史的控制状态。多输出组合的价值必须覆盖完整执行过程及失败前缀，不能仅优化一个已付费动作子目录中的相对排序。当前英文双输出实证尚不足以代表全模态生成验证。

## 继续推进的实际阻断

1. 完成首次saved secant后分析，保留全部实际结果，并用确切松弛分量指导下一损失与表示设计。
2. 将构建准备和传输明确迁到两机共同cache根，保持原Owner、default features、锁与8+4+1资格条件，然后执行原始13项集成验证。
3. 完成公共clock完整程序目录、廉价基线与路由开销的同律比较。
4. 从after-prefix状态连接到整episode编码初值，并验证完整质量、风险与资源目标。
5. 建立真正未暴露的多模态验证与实际执行成本证据。

云资源入口此前返回的Colab密钥环锁定与Kaggle未认证状态继续如实保留；未取得新授权证据前，不把本地运行称为云运行。没有创建每小时续研自动任务。

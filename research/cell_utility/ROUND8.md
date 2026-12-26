# 从能学会到能证明有用

12 月 26 日 UTC · [上轮](ROUND7.md) · [主线变化和权重求解](recheck/DEC26_0451.md) · [双仓分支复查与输出联合决策](recheck/DEC26_0531.md)

**撤回、交付、分布式复算已经能在本机逐项核对。区分“训练信息有效”和“有更多可供选择的候选”仍是主要难题。** 上一轮保留单端候选强于重复合并的结果仍成立。补齐等数量对照后，响应列错位的候选反而胜过原始训练。现有实验不支持按新增用户、训练步数、收件次数或一次拟合改进发奖。

## 从接入到有用功

- [真实 SDK 与原生 Cell](host/native_cell/README.md)在本地离线跑通了采集、训练、复核、交付和撤回。独立进程七次请求，三次成功，学习许可试读、交付前撤回或清空来源导致另四次被拒。两个故障下均核对了回滚。故障测试使用本机合成事件，尚无用户授权的外部生产消费。
- [收益定价](host/native_cell/utility/pricing/README.md)与[固定 16 个任务](host/native_cell/utility/balance/README.md)显示，多端与多样本应独立衡量。相同训练任务下更换模拟端，宿主后续 Brier 改善 .002105，按任务重抽的 95% 区间为 [−.002101, .007535]。[无留出标签的推导](host/native_cell/utility/balance/dispersion/README.md)证明，在单格平滑的假设下，扩大任务覆盖是否有利，取决于任务间差异与任务内抽样误差的差值。这个判据不能外推到整网。
- [4,096 个新条件](budget159/selection/README.md)中八端提议改变 114 个环境，响应错位改变 256 个。独立评估的 J 分别为 −.233583 与 −.230578，差的同时校正区间完全小于零。逐次比较只在两个环境中与可并行的全序归并不同。可优先把提议与筛选分别计量，筛选器的贡献不能转记给训练者。
- Chain 的[独立训练撤回复算](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/a274332bda924f0296b45383e1a2964884ecf5d7/qualification/trajectory-useful-learning/public_fit_withdraw.md)逐来源核对重训和重入。[新的三专家](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/91f7a89a858ee2ce482c748cbfc5e730cacfac7e/qualification/trajectory-useful-learning/public_fit_specialists.md)未过三分区的采用要求。[403 个公开分支](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/1590733031bd07cf77306f4341cb342989dda100/qualification/trajectory-useful-learning/public_fit_next.md)即使合并候选，也最多能匹配 60 个所需位置中的 31 个。独立来源缺口至少 29 个。未改生产接收、共识或支付。

## 组织结构及其代价

| 实验 | 获得的证据 | 不能据此推出的结论 |
| --- | --- | --- |
| [按收益分差相邻交换](neuro_joint/student_teacher_grouping/README.md) | 分组器看不到模拟条件。48 台在固定组数和组容量下，同条件配对率从 32.71% 升至 100%，平均净分提高 .000200 | 密集组仍弱于随机分组。不能推断开放环境会自行选出组数或培养出功能分工 |
| [四轮同行聚合](neuro_joint/student_teacher_peer/README.md) | 无中心聚合器的 48 个进程恢复相同结果。直连流量从 1,575,936 降到 90,624 字节，丢一包使对应组停用，重试后恢复 | 计时从 .758 增至 1.232 秒，压缩仍能恢复统计，不能声称延迟改善或内容保密 |
| [独立检验后改选](neuro_joint/student_teacher_guard/README.md) | 196,608 个新事件。26 个发生切换的组平均均受益 | 两类面板分别有 2 和 6 个成员受损。组均值不能代替本地同意与结果保护 |
| [八个不同根端](neuro_joint/relay/direct_schur_half/README.md) | 384 批当前目标下降，后续共享 Brier 从 .132574 变成 .133049 | 训练改进不能代替后续表现，航空与零售的差距也不能忽略 |
| [HIA 与 C 原生双向投影](neuro_joint/relay/direct_projection/README.md) | 同一输入逐项恢复有理统计、回复、决定和模型字节。HIA 两次约 1.80、1.75 秒，早先 Python 约 5.38、5.45 秒 | C 均约 1.23 秒。HIA 能承载可核验算子，目前没有在该核上领先 C |

## 权重编辑的时效

[视听核岭重算](recheck/READOUT.md)纠正了目标尺度。保存的 60 项均过原精度，暖启动的 Cholesky 对反向自动微分共轭梯度从仅计读出的 11.74 倍缩至包括核和表示的 1.35 倍。编码器始终冻结。

[解析列幅度](neuron_write/analytic/README.md)在原始 256 个主体之外登记 512 个主体。所有登记和 1,023/1,024 条改写命中，近邻 KL .000339。总 CPU 秒数 89.35，低于二分 118.86，高于 32 步受限 Adam 的 87.22。另取[新主体的稀疏列](neuron_write/compact/PLAN.md)，[首次评分](neuron_write/compact/results.json)登记和改写全中，表小于 512 KiB，近邻 KL .021871 超出 .005。快速写入可带来实际成本优势，但须先定位该写入应该作用于哪些输入。

## 仍需证实

开放域能力仍停留在[多教师预测](generation/teachers/README.md)、[小型神经生成器](generation/neural/README.md)、局部调用和有限技能上。既有教师在新助手的回复前缀上能提供额外信息，不能推出学生能在看不到示范答案时独立完成任务。下一步要分开检验用户未见任务、教师留一、完整生成、多轮执行及撤回后重训效果。任何一组受限指标都不能直接代表新基础模型的形成。

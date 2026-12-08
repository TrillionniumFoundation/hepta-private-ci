# 条件分布训练与动态 NDU 控制：已验证边界

本组增量把原问题中的两项任务分别写成可检验的数学接口：一项学习完整
多模态条件分布，另一项在给定生成核、偏好和预算下改进动态输出策略。
所有新参考均已实际执行并独立复核；它们是有限精确数学参考，尚不是大模型
训练或真实连续状态控制的全局最优证书。

## 分布训练目标

[HARMONIC_PROPRIETY_AND_DATA_FILTRATION.zh-CN.md](proper_training/HARMONIC_PROPRIETY_AND_DATA_FILTRATION.zh-CN.md)
给出两个明确反例和一个成立的构造。单输出相似度效用倾向于选择 Bayes
动作；把 proper 双输出评分平移成正效用，也不能保证取倒数后仍 proper。

固定作用于完整联合观测的 characteristic kernel，令

$$
S=k(Y_1,T)+k(Y_2,T)-k(Y_1,Y_2),\qquad G=6/(5-S).
$$

当完整数据律和两条独立生成轨迹都放在 reciprocal moment 内，

$$
q_\theta=\mathbb E_{(x,T),Y_1,Y_2\mid x}[(5-S)/6],\qquad H=1/q_\theta,
$$

该目标与总体联合 proper kernel score 同序。固定一个 target 后先取倒数、
再对 target 平均，会改变最优点。kernel、embedding、带宽和外部评分必须
相对于 generator 参数固定。该构造保留分布最优点，但其总体梯度只是原
proper-score 梯度乘一个正的全局标量，不能据此声称发现新的学习机制。

参考实际核对了 1,666 个 P/Q/kernel 条件、70 个对角唯一最优点、双轨完整
梯度与文本积分，以及 544 个 partial-graph U-statistic outcomes。原始结果
和 root 独立重跑结果字节一致。数学 manifest 与独立复核记录位于同目录；
未封版的 native 候选和训练草案不属于这次数学证据集合。

## 正即时效用递归的限制

[RECURSIVE_PROPRIETY_BOUNDARY.zh-CN.md](proper_training/RECURSIVE_PROPRIETY_BOUNDARY.zh-CN.md)
证明上述 terminal 构造不自动使原正 flow 递归保持真实分布最优。一个不向
generator 泄露 target 的二类有限反例中，真实率为 3/4，递归 NDU 的唯一
最优生成率为 63/86。对信息到达时间的偏好改变了训练目标。

该文分别给出零内部 flow、固定外生分区与可同时实现条件律等充分条件，
并区分一种可利用 tower 的新 conjugated aggregator。新算子会消去下一层
offset/scale；不能把它称为原正 flow NDU 已经 proper。

因此可实施的路线是：用完整联合 proper 目标学习条件律，再用明确的 NDU
偏好控制推理预算和 STOP；或者明确做偏好倾斜的生成器训练，并另外约束和
评价校准、覆盖与 proper score。两条路线都仍需要真实模型与成本证据。

## 动态策略改进接口

[HARMONIC_POLICY_IMPROVEMENT_CERTIFICATE.zh-CN.md](HARMONIC_POLICY_IMPROVEMENT_CERTIFICATE.zh-CN.md)
给出同一生成核和预算问题下的精确策略差恒等式、保守 critic 区间改进条件
和 log 误差传播。其传播权重不是普通路径访问率。旧策略为随机混合且动作
具有不同即时系数时，必须把旧完整混合作为候选，不能仅枚举纯动作。

64 个精确有限模型实际通过 384 个策略差恒等式、1,152 个 greedy residual、
768 个 critic 区间动作界和 354 次保守替换；在完整有限候选集合下，H 轮
精确策略迭代匹配独立 Bellman 值。独立审查修正了混合动作及可达状态范围
的措辞，并逐字节复现原始结果。

这一保证要求固定模型、有效 critic 覆盖、完整计入规划开销和相同预算。
它不表示共享参数神经 actor 做 H 步 SGD 即可达到全局最优，也不提供当前
连续 native state 上尚未建立的统一 critic 证书。

## 实验状态边界

这些数学参考均为零神经调用、零随机抽样、零 optimizer 更新，没有打开
正式 TRAIN/DEV/TEST。此前原 temporal v3 已观测完成 39/40 分块，原两步
recursive qualification 完成 4/5 部分；各有一个原请求历史效果 UNKNOWN，
保留在原分母中且未来启动已被围栏阻止。新数学和新 paired 候选均不能补填
这两个缺项，也不能把它们改称完整研究通过。

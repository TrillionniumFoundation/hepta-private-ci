# 第九轮，实际节约了什么，损失由谁承担

12 月 26 日 UTC · [上一轮](ROUND8.md) · [06:11 主线](recheck/DEC26_0611.md) · [06:51 两仓复查](recheck/DEC26_0651.md)

**可以让本机 Cell 学到有限技能，并独立核算一些可重复的执行节约。当前结果仍不支持无条件把新用户并入共享回路，或按训练工作量结算。** 最能区分方案的是按身份授权的作用域、逐成员收益和未见任务的完整结果。

## 先看端到端目标

| 用户希望的能力 | 证据 | 尚未解决的问题 |
| --- | --- | --- |
| 其他智能体旁路训练 | [SDK 与原生 Cell](host/native_cell/README.md)已在离线回调中完成更新和撤回。[电信历史](generation/lexical/references/PLAN.md)只用助手可见形状、列表及临时相等关系学习动作与详情参数位置 | [固定 workflow 复算](generation/lexical/references/README.md)两位教师分别 13 和 17 次完整方法命中，各 152 次。整次表现未显著改善。只有 1 和 14 次全对记录涉及详情，不能把所有全对归功于引用。未覆盖其它参数或实际执行 |
| 多教师共同学生 | [零售](generation/lexical/README.md)等量双教师可改善第三位助手的文本预测。[逐词等权](generation/lexical/reply/README.md)在航空及零售都优于整条回复任选一位父模型 | [电信](generation/lexical/telecom/README.md)权重跨教师效果异号。[并行调用](generation/lexical/parallel/README.md)命中 19/199 批却损失 320 条原本正确的单项。仍在给定历史下预测，未形成基础模型 |
| 组织结构与用户增量 | [786,432 项新合成任务](neuro_joint/student_teacher_predictable/README.md)中，关联群组接入 15 位同伴，相对最佳固定策略增加 .003743，16 个面板中 11 个提高 | 打散群组 16 个面板全输给本地学习，参数关联与每单件数也同时变动。关联组仍有 171 台相对最佳固定项下降。尚未证明仅靠用户增长会涌现稳定分工 |
| 有用功 | [4,096 个新环境的读取优化](budget159/essential/duration/README.md)通过四个预设比较，保持原始终止动作，调用期望逐环境精确相等 | 节约来自执行方法。没有真实下游采用或可归给训练主体的付款。Chain [427 个公开分支](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7d287179c26b283c5ac4eca216e5a09e5b22c3a6/qualification/trajectory-useful-learning/public_fit_next.md)也最多补全 31/60 个独立验证位置 |

## 可证明的边界

1. [主线实际改变](recheck/DEC26_0611.md)在原报告的训练条件下带来 .06316844 的 J 增量，重新选择风险阈值占 .00140265。仅改 147 个继续参数时，固定终止排序与 377 项改变中的 23 项相冲突。该上限针对给定状态的指定动作，不约束其它策略可达的最优 J。[下一主线](recheck/DEC26_0651.md)新增 1,386 个捕获记录的报告。清单仍缺原始数组，未重跑它的 128 个训练世界。
2. 在本分支的 E6 上，[八选组合](budget159/portfolio/optimum/SHARP.md)用有理数证书验证固定训练目标最优。[4,096 个新环境](budget159/portfolio/README.md)的十二项比较只过九项，独立评价律仍输给高斯方向和打乱响应。训练最优不保证有用功。
3. [逆解](budget159/stopping/inverse/README.md)在 1,809 节点上逐字重建 489 个有效变化。1,011 个首达字中有 420 个不能用一次实差直接代替。两次整数逆解 CPU 均少于浮点二分的四分之一。重复编译同一 HIA 距离核，在 1,827 个真实参数上复算三个缓冲区。[真实偏置提前停止](budget159/stopping/README.md)在 2,048 个新环境的四项收益比较均失败。
4. [原读取优化](budget159/essential/README.md)的严格调用检验失败。删除观测后，即使逐路径停止日期不变，浮点概率也可能改变。保留旧检验，对新策略增加[分支剩余日期限制](budget159/essential/duration/PROOF.md)。随后抽取与旧 23,088 个环境不相交的 4,096 个。仅 30 个采用，21,870 条路径中 18,954 条确有费用节省。独立评价律的 J 增量 .00052618，校正区间 [.00025655, .00088636]。这笔模拟读费不能兑换为算力或付款。

## 神经回路与 HIA

- [八进程](neuro_joint/relay/direct_process/README.md)按批先预测、后收反馈，确认与后续使用分别核算。[报价下放](neuro_joint/relay/direct_quoted/README.md)使 HIA 从启动到确认的中位数从 420 / 511 毫秒降至 280 / 359 毫秒，八个子进程的 CPU 总量增加，同时报告 C 对照。每次全部 6,144 个版本均核对。不能据此推算跨地域时延。
- [轮换根端](neuro_joint/relay/direct_rotate/README.md)使最忙端收发均值由 15,478 降到 5,583 字节，但后续 Brier 从 .131977 变成 .132092，略差。[HIA 位打包](neuro_joint/relay/direct_bitpack/README.md)与 Python、C 逐字相等，两次各 15,360 帧。表示选择、拓扑和模型效用需要分别验收。
- [固定教师族中的最坏情形](neuro_joint/student_teacher_mandatory/README.md)在 128 次事件下，纯观察和多获成败反馈的最优功效分别为 30.58% 和 31.29%。[在线 HIA 核对](neuro_joint/student_teacher_evidence/README.md)发现 16 位朴素舍入有 112 次假阳性，24 位夹逼仅需两次精算。逐项跨语言调用慢于大整数参考。[六字节状态](neuro_joint/student_teacher_compact/README.md)允许恢复计数。[精确计数](neuro_joint/student_teacher_census/PROOF.md)在还需恢复模式和首达时刻时略多于 47 位容量，打包不等同保密。第二条计数路径的[辅助上限](neuro_joint/student_teacher_census/FAILURE.md)已有反例。改用全部直方图后，两条独立程序的 [1,026 个分片](neuro_joint/student_teacher_census/README.md)逐项相符。

## 直接权重写入能替代什么

[冻结 Pythia 的局部稀疏写入](neuron_write/context/README.md)完成 448/448 登记、855/896 改写，保留 4,480 个近邻。相对同门最短通过的 Adam16，两次总 CPU 少 15.2% 和 11.7%。用同样的权重开放 14 库后，平均近邻 KL 达 .021394，超过 .005。[原文冲突](neuron_write/interference/README.md)给出了只依赖文字的最少两次错误。[54 库目录](neuron_write/directory/README.md)让 25,920 次查询的估计应用层总字节减少 97.72%，实际六进程复算全部 1,246 个外部请求。完整目录会传播登记主体，开放范围又使近邻触发从 5 升到 260。正例总在本库，无异库迁移收益可验。

目前建议将用户范围、当前任务允许的教师及撤回版本作为调度输入。本地词表写入、冻结头直接解与主干表示学习需要不同的成本和效果对照。没有跨用户自然任务的前瞻评估、持续多人独立消费或新模型能力保留证据，保持影子运行，不将动作拟合当作共识与支付资格。

# 已发表研究对照与贡献定位

检索核对日期：2026-12-21。以下链接是正式出版／会议来源或作者的正式论文副本；不是将 preprint 当作已发表论文。摘要范围之外的具体能力需要全文与实现核验。

| 研究 | 能支撑的设计选择 | 不能据此声称 |
| --- | --- | --- |
| Merton, 1971, Journal of Economic Theory, [Optimum Consumption and Portfolio Rules in a Continuous-Time Model](https://www.sfu.ca/~kkasa/Merton_71.pdf) | 在条件机会集、状态、预算下动态优化和最优控制的思路 | GPU活动时钟自动服从金融幅度暴露模型，或逆协方差公式可直接分配四模态算力 |
| Duffie & Epstein, 1992, Econometrica, [Stochastic Differential Utility](https://www.kellogg.northwestern.edu/faculty/skiadas/research/Papers/sdu_Econca92.pdf) | 跨期递归效用、当前状态与续接价值的结构 | 任意神经网络评分或指数CE就是完整一般随机微分效用；本文未实现任意driver |
| Ben-Tal & Teboulle, 2007, Mathematical Finance, [The Optimized Certainty Equivalent](https://doi.org/10.1111/j.1467-9965.2007.00311.x) | 用可优化标量和期望损失表达风险效用；本文指数OCE具有已知理论来源 | 本文发明指数效用、OCE或其基本变分表示 |
| [Transfusion, ICLR 2025](https://proceedings.iclr.cc/paper_files/paper/2025/hash/12678c3948153f4bc391f51e2082bd6e-Abstract-Conference.html) | 连续媒体与离散文本生成目标可在一个共享模型中协同训练 | 已解决Hepta的全局动态预算、联合质量、NDU或所有音视频输出 |
| [Show-o, ICLR 2025](https://proceedings.iclr.cc/paper_files/paper/2025/hash/45f0d179ef7e10eb7366550cd4e574ae-Abstract-Conference.html)；[Show-o2, NeurIPS 2025](https://proceedings.nips.cc/paper_files/paper/2025/hash/43e8fd8b9581faa71a6a61602bc28435-Abstract-Conference.html) | 统一自回归／扩散或flow生成是可用骨干路线，而非四套模型投票的唯一选择 | 仓内现有小型四head模型等价于这些大模型，或论文模型已经接上Hepta普通入口 |
| [MODUS, ICML 2026](https://proceedings.mlr.press/v306/ye26a.html) | 用decoder-only模型从多种模态组合预测其他模态，支持any-to-any架构方向 | 仅凭any-to-any摘要就确认自然文字、声音、图片、视频全部生成能力和同步质量 |
| [Flow-GRPO, NeurIPS 2025](https://proceedings.neurips.cc/paper_files/paper/2025/hash/3a10c46572628d58cb44fb705f25cbbf-Abstract-Conference.html) | 连续生成过程也可进行轨迹级奖励优化，是风险OCE接入连续head的相关基础 | 边际分布等价自动保证首达时间、停止、路径费用和联合输出成本等价 |
| [Feynman–Kac Steering, ICML 2025](https://proceedings.mlr.press/v267/singhal25b.html) | 将奖励倾斜分布和序贯推理联系起来，适合考虑计算与质量的联合控制 | 有限粒子／有限预算已经全局最优，或冻结模型steering本身训练了backbone |
| [PETS, ICML 2026](https://proceedings.mlr.press/v306/liu26dg.html) | 扩散推理阶段的粒子控制是需比较的相关方法 | 自一致性就是正确性，或多粒子方法在同墙钟下必然优于单路径 |

## 本轮可以提出的研究贡献

研究对象是**同一共享生成系统上的联合任务效用、生成／精修／验证／停止控制、实际费用和参数训练的统一契约**。可研究的内容包括条件风险梯度与选中路径训练桥接、带输出完成性约束的动态动作选择、真实模态共享状态，以及执行结果与原候选提交的闭合。

本轮证明／代码只覆盖其中的有限生成树和固定指数风险实例。要提升为全新、有效的全模态训练框架，需要在真实任务上证明：同等训练及推理预算下，相对无控制共享骨干、启发式路由、强RL/flow基线与静态输出方案，联合质量／失败风险／墙钟的可重复改善。不能用基本OCE恒等式、已有RL技术改名或单个toy任务重评分替代这一贡献。

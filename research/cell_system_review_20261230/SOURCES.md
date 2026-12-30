# 最新研究与机制映射

检索日期：2026-12-30。以下为出版方、正式会议或发布机构的一手来源。生物观察、模型结果与 Hepta 工程方案分别标明；类比不是已经证明的系统同构。部分出版方页面经搜索摘要和正文片段核对，不宣称重做原论文实验。

| 原始来源 | 与当前设计有关的证据 | 可落实的实验与边界 |
|---|---|---|
| Yao et al., [A high-resolution transcriptomic and spatial atlas of cell types in the whole mouse brain](https://www.nature.com/articles/s41586-023-06812-z), Nature 2023 | 生物细胞分类呈层级和丰富差异 | 统一生命周期与连续表型；不能由生物学推出固定七族 |
| Ding et al., [Functional connectomics reveals general wiring rule in mouse visual cortex](https://www.nature.com/articles/s41586-025-08840-3), Nature, 2025-04-09 | 功能相近连接偏好及高阶结构 | 比较随机、功能相似、任务信用拓扑；小鼠视觉结果不是语言系统最优图定理 |
| Xiao et al., [Rapid neocortical network changes via dendritic plateau-induced plasticity](https://www.nature.com/articles/s41586-026-11435-1), Nature, 2026-12-23 | 视觉皮层快速双向可塑性及跨秒输入关联 | 资格迹、上下文快速更新；不等于任意权重直接编辑有效 |
| Yaeger et al., [Dendritic plateau potentials drive rapid plasticity and learning in the neocortex](https://www.nature.com/articles/s41586-026-11327-4), Nature, 2026-12-23 | 层/通路特异的快速学习机制及操纵证据 | 稳定感觉通道与快变上下文通道；不把同一更新规则强加整个网络 |
| Sancho et al., [Astrocyte CCN1 stabilizes neural circuits in the adult brain](https://www.nature.com/articles/s41586-025-09770-w), Nature, 2025-12-17 | 星形胶质信号参与成年回路维持 | 分离监测、调整、资源分配，先由现有 VERIFY/LEARN/CTRL 实现 |
| Bonnet et al., [Bayesian continual learning and forgetting in neural networks](https://www.nature.com/articles/s41467-025-64601-w), Nature Communications, 2025-10-30 | 参数不确定性调节持续学习与遗忘 | 参数块重要性/不确定性、保持与新学习速度，计入采样和校准成本 |
| Dohare et al., [Loss of plasticity in deep continual learning](https://www.nature.com/articles/s41586-024-07711-7), Nature 2024 | 遗忘之外还存在学习新任务能力下降；少量单元替换可改善 | 测长期可塑性，再生有利用率、冷却期、继承和回滚 |
| Gierlich et al., [Spike-based alignment learning solves the weight transport problem](https://www.nature.com/articles/s41467-026-74460-8), Nature Communications, 2026-07-07 | 脉冲局部统计与噪声辅助权重对齐 | 比较局部通信和学习成本；解决对齐不等于证明无 BP 全面优胜 |
| Holton et al., [Humans and neural networks show similar patterns of transfer and interference during continual learning](https://www.nature.com/articles/s41562-025-02318-y), Nature Human Behaviour, online 2025-10-30 | 表征复用同时影响迁移和干扰 | 相似/相异任务、A–B–A、共享与隔离联合消融 |
| Romero Pinto & Uchida, [Tonic dopamine and biases in value learning linked through a biologically inspired reinforcement learning model](https://www.nature.com/articles/s41467-025-62280-1), Nature Communications, 2025-08-13 | 对立通路的正负学习不对称与价值偏差 | Call/Put、正负信用分别校准，不由双通道名称推出 NDU 正确 |
| Tang et al., [Mitigating Plasticity Loss in Continual Reinforcement Learning by Reducing Churn](https://proceedings.mlr.press/v267/tang25g.html), ICML 2025 | 持续强化学习中的行为扰动与可塑性 | 衡量编辑和单元替换对已有策略的扰动 |
| Zhang et al., [Darwin Gödel Machine: Open-Ended Evolution of Self-Improving Agents](https://openreview.net/pdf?id=pUpzQZTvGY), ICLR 2026 | 程序修改、候选档案、任务评测的迭代研究 | 同预算程序自改进对照；编码工作流收益不是通用 foundation model 自主训练 |
| Google DeepMind, [AlphaEvolve impact](https://deepmind.google/blog/alphaevolve-impact/), 2026-05-07 官方技术报告 | 自动程序候选与执行评价的应用报告 | 独立评价与候选档案对照；官方应用报告区别于同行评审和 Hepta 实测 |

上述机制用于生成可检验假说。Cell 类型数、HCSN 优势、学习器递归增益都由独立任务、真实采用与成本对照决定。标准小增益和 Hoeffding 分析在本目录明示假设，不归因于上述生物论文，也不冒称新普遍定理。

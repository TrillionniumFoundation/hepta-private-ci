# 从智能体轨迹到可撤回的本机能力

2026-12-24 · [两仓审计范围](AUDIT.md) · [前一轮](ROUND2.md) · [Chain 实验索引](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/2455e9a1c7628d28622b481e9ec4adfd78e5b662/qualification/trajectory-useful-learning/RESEARCH_ROUND3.md)

**推荐把授权的本机影子预测作为可试用边界。** 直接解适合固定表示上的统计更新。能力跨宿主迁移、回路在新用户上的净收益、独立贡献和结算仍分别需要验收。目前没有真实付费采用事件，没有通过真实用户的跨组织训练，也没有训练出跨任务生成式基础模型。

[新来源评测](transfer_domain/dialogue/README.md)在 4,201 段独立划分的服务对话上验证。旧路由命中 59.27%，低于恒选回复的 68.20%。在新语料上直接拟合结构与用户词项后为 79.61%。跨域直接使用仍有风险。

## 哪些环节可以连起来

1. [用户许可与宿主入口](host/README.md)按来源分开批准学习与读取建议，保留撤回路径。用[实际 SDK 的离线 Runner](host/adapter/LIVE.md)把已允许的结构事件逐项交给本机。1,092 个公开模拟回合里只有成功终态更新。并列最高分时跳过该次建议。观察器不接管原智能体。
2. [统一操作名称](transfer_domain/recursive/NAMES.md)后再用可见前缀学习。改名前后调用完全相同，拼写驱动的判断仍最多改变 17,091/32,727 次。简化前缀丢失语义也有代价，任何确定性的同输入规则至少在 1,884 个位置无法复现原选择。可信标识登记和模型输入版本应与宿主绑定。
3. [局部直接编辑](transfer_domain/recursive/README.md)用累积统计量解固定读出。全量电信迁移曾使 93 个任务的命中率从 62.72% 升到 68.57%，但旧任务从 67.59% 降到 63.41%。[Chain 独立复算](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/e01c9a728dfa2ec6c129baa43ec0c8e429bb1131/qualification/trajectory-useful-learning/public_transfer.md)还揭示，重复计算同一电信任务会放大增益。
4. [先检查接收端是否见过同类输入](transfer_domain/recursive/BILATERAL.md)，再按来源分流。[交集门](transfer_domain/recursive/AGREEMENT.md)通过 16 个已暴露面板和逐任务删除检查。相同切换次数的随机选择在期望指标上也通过。[原生 HIA](hia_online/SWITCH.md)能计算精确分支。删掉支持条件的简单规则在电信 Mini 上还更好。当前没有证据要求一律使用复杂门。
5. [多端回路](neuro_joint/peers/runtime/README.md)先独立拟合本机先验，再用保留任务选择通信伙伴与非负读出。[固定通信预算](neuro_joint/peers/gossip/transfer/directions/README.md)下，Ward 聚类在 48 个端点移位中全部达到相对全连接的预定容差。固定坐标合并通过 43 次。以质心代表同组先验降低通信量，仍需处理端点失效、选择偏差及权限。
6. [链外核验与退出](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/105ce566a05cfc556ab3c2467d8394bcdf7dae0c/qualification/trajectory-useful-learning/public_shadow_delivery.md)可在受控本机读取离线影子结果，在同一个持久化记录里拒绝二次处理。真实节点没有接受研究头。恢复整份旧记录会恢复已花状态，不能保证外部动作仅执行一次。

## 能否省掉反向传播

对固定特征 X、目标 Y 与原模型 P，求解

$$
(X^T X + R)W = X^T Y + RP,\qquad R=4I+A^TA/16
$$

其中 A 是旧输入。正定性给出唯一最优解。新任务只需增加其两项统计量，撤回时扣除，再施加一次先验。只在词典、特征坐标、目标与权重约定保持不变时成立。若改变隐层形状，原来的二阶矩通常不足以精确重建新激活。[单轮近似失败记录](gradient_free/hidden_one_pass/README.md)和[两轮真实激活](gradient_free/hidden_two_pass/README.md)保留了这一差别。

| 比较 | 实测 | 适用范围 |
| --- | --- | --- |
| [16 批更新](hia_online/SPEED.md) | 直接解 4.33–4.48 毫秒，统计量上的共轭梯度 19.70–21.38 毫秒 | 7,725 行固定二元特征，不能据此估算深网络 BP 的加速倍数 |
| [定点求解](hia_online/JOINT.md)与[优化](hia_online/FAST.md) | 历史动作核验一致，系数仍有舍入误差。HIA 原生求解未超过同机 NumPy | HIA 适合锁定输入、舍入、边界、拒绝和回放语义 |
| [低精度直接解](gradient_free/hidden_quantized/README.md) | 线性 16 位首选变化 3/49,875，单候选 8 位读出在 25 次比较中全部出现不定矩阵 | 方向和二阶矩需要分开选择精度 |
| [分批接入新意图](gradient_free/hidden_stream/README.md) | 全部接入后定点线性 75.74%，单候选 78.59%，从头 BP 82.89%。累计回放 BP 为 81.31–81.34% | 定点线性通信约 0.31 MB，撤回不重读旧行。回放 BP 约 63.26 MB，撤回重读超过 32 万行次 |

## 哪些结论会因证据不足而改变

- **生成能力。** 现有试验主要预测回复或工具、工具类别与意图。没有学会开放词表生成、参数填充和长期规划。[否定范围](language/scope/README.md)和[追问上界](language/clarify/README.md)显示，即使对特定零售改写增加一次追问，主配置的理想上限仍只有 73/94。
- **群体组织。** [形成连接](neuro_joint/peers/AUTO.md)可以恢复模拟来源结构。[同数据扩容](neuro_joint/peers/gossip/transfer/scaling/README.md)和[额外选一个伙伴](neuro_joint/peers/scale/README.md)也能产生退化。要证明组织协同，必须在同样的独立信息、字节、计算和延迟预算下击败直接合并及全连接，且通过删边与换序对照。
- **跨用户隐私。** [受限随机选择实验](neuro_joint/peers/gossip/privacy/README.md)没有建立完整训练协议的隐私保证。统计量、原型和访问模式均可能暴露信息。当前只对模拟端和受信本机成立。
- **有用功。** [448 组反事实](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/105ce566a05cfc556ab3c2467d8394bcdf7dae0c/qualification/trajectory-useful-learning/public_group.md)说明主体清单影响贡献份额。固定主体可以防止同一授权下的分片重复计入，仍需独立确认主体、受益方、净效用和真实成本。历史测量维持 Aborted 或 NoUpdate，不产生奖励或共识权重。

各试验是独立的研究组件。表中结果没有合并成跨宿主、跨设备、跨链的一次实地运行。来源授权、稳定标识、撤回时序、独立评测、真实采用及外部成本凭据缺一时，不应把本机模型更新换算成可支付工作量。

## 后续核对

- [服务与操作](transfer_domain/methods/README.md)将二选一扩到 30 种完整操作和回复。预定组合模型为 74.19%，7,666 个真实调用只正确建议 2,902 个。[原生分头](transfer_domain/methods/native/README.md)用两个共享编码的 Cell 覆盖 30 个候选。全部 24,363 个位置复现原决策，计算一致无法消除教师模仿错误。
- [核读出](gradient_free/hidden_kernel/README.md)与[压缩通信](gradient_free/hidden_packed/README.md)在固定表示上改进了新意图迁移。十任务初始校准后，96 线性加 144 核坐标、12 位因子，两种顺序的 12 个状态全通过从头 BP 减三点门槛。两种顺序的四批新增和整批撤回耗时中位为 424 和 627 ms，回放 BP 为 4,404 和 3,552 ms。建模选择和首次校准另计。输入已在当地时为 1.394 MB，含输入传输为 6.109 MB。表示变化或初始字典撤回需要重做检验。
- [独立方向](neuro_joint/peers/gossip/transfer/directions/README.md)、[不均分配](neuro_joint/peers/gossip/transfer/robust/README.md)、[稀少验证](neuro_joint/peers/gossip/transfer/scarce/README.md)与[汇总量对照](neuro_joint/peers/gossip/transfer/statistics/README.md)区分网络拓扑收益与本机可用样本。不同领域的小端可能偏好相反的部署方式。
- [贡献预算](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/01697753ff98467bc61b18a8f68ffcdec15d623c/qualification/trajectory-useful-learning/public_budget.md)以 8,192 个分域评分复核了 16,777,216 种组合。24 个模拟主体中，零售 12 人的最差域贡献在单头下都非零，128 条独立路径漏掉所有关键组合的概率仍有 70.41%。不能把抽样零值直接解释为无贡献。
- [跨仓复算](recheck/README.md)检查本地研究目录和选定的 Chain 研究材料。[第五版清单](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/04c4ab81c7ec1bb4a5ecb215e0fb2c4a94fd322d/qualification/trajectory-useful-learning/public_inputs_v5.md)累计排除 23,431 项，含已经使用的开发目录与对话。活动结算未开放。

[后续实验汇总](ROUND4.md)覆盖完整提议、字节生成、运行时撤回和组别敏感性。

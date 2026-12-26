# 第十一轮，如何证明训练确实改善了其他使用者的结果

12 月 26 日 UTC · [第十轮](ROUND10.md) · [两仓快照](recheck/DEC26_1013.md) · [2,940 项固定版本核验](recheck/COVERAGE12.md)

**本轮最有价值的结果是可以少查 97.59% 的反事实调用，仍能逐项重建各端的相对贡献。** 这依赖固定、只读、可重复的模拟服务。另一项重要结果是直接编辑后看似稳定的收益，几乎全能由双方同时删除冗余动作解释。目前没有把交付记录、CPU 消耗、模型调用或通过单方测试直接转换为奖励。

## 两个仓库各自证明到了哪里

- [08:19](recheck/DEC26_0819.md) · [09:00](recheck/DEC26_0900.md) · [09:37](recheck/DEC26_0937.md) · [10:13](recheck/DEC26_1013.md)。最后一次覆盖 5,905 个 Hepta 分支与 429 个 Chain 分支。分支引用、目录树和选定包的文件核验范围分别记录。不能据此推断所有文件都已语义审查。
- Hepta 主线第 26 轮确认短程序可以处理实际参数。上轮 1,024 对条件的独立质量评估仍为 INCONCLUSIVE。此后封存数据没有再增加独立任务。新的原生执行和重新计算既有训练分布均未改写采纳结论。
- [分支独立执行](budget159/stopping/main24/owned/README.md)实际 38,520 字节 HIA 镜像，验证 [8 个中断位置](budget159/stopping/main24/owned/restart/README.md)，再经[本地模型副本](budget159/stopping/main24/owned/recipient/README.md)与 [Chain V2 检查点](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/77eb162997a4bb382cfebaa4d63d288c9739030b/qualification/trajectory-useful-learning/public_step.md)核对。每轮 12 个确认步骤，12 次逆序重送，4 项待定未错误推进。它检验可重放的消费顺序，尚未观察到独立受益者的支付或共识采用。
- [Chain 逐次复核](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/3f08b7e71cc40441c076e5adb14d348aa3b02f24/qualification/trajectory-useful-learning/public_fit_next.md)的候选容量上限仍为 31/60。多一个分支、一个文件或一份回执都不能自动填平其余位置。

## 外部智能体接入与教学

[离线 SDK 对照](generation/lexical/repair/handoff/cell/sdk/marginal/README.md)对同批 162 个模拟任务记录教师独有和本地独有成功。双来源 126 项过，同量本地 114 项过。只看双来源报告，会把多出的 12 项说成 32 项，漏掉 20 项反方向的损失。两端最初来自同一教师，不具备独立教学来源。

[重新分开两种算法教师](generation/lexical/repair/handoff/cell/sdk/subscription/README.md)后，在另一批 79 个任务中预选学生独立完成 49 个，其余 30 个由规则接管。去掉一次冗余刷新后共用 947 个请求，与同样简化的规则持平。按一次选择和一次接管各计一单位，总成本 999，低于只有四例的固定方案 15，高于本地八例方案 38。独立穷举教师另用 85,613 次探索请求。部署前必须把这笔成本按实际复用次数分摊。

[官方工具集合上限](recheck/TELECOM_LIMIT.md)重新核对原始输入和 40 个测试标签。只看报障理由，任何只基于该输入的策略最多完整命中 22 项。即使额外一位由知道正确答案的编码器发送，最多也只能达到 32 项。这个实验没有实际调用工具。应优先验证用户明确允许的本地新观测能否改变所需动作的可辨性。

## 共享回路与有用工作

| 试验 | 已复核结果 | 适用边界 |
| --- | --- | --- |
| [8 个发送进程](neuro_joint/relay/direct_flight_socket/README.md) | 896,204 降为 48,110 字节，保留全部 4,608 次决策 | 实际耗时未稳定下降 |
| [256 种参与组合](neuro_joint/relay/direct_flight_credit/README.md) | 全共享比各自更新多 17 次成功，比冻结多 38 次 | 每端都有负边际的加入顺序 |
| [选择性核对](neuro_joint/relay/direct_flight_audit/README.md) | 额外读数 4,608 降到 111，逐项恢复相对差和 24 个贡献分子 | 仅凭这些数据，仍有 3,190 项绝对成败未知 |
| [读取复用](neuro_joint/relay/direct_flight_reuse/README.md) | 无缓存 4,971 次，共享有效期内结果 1,870 次 | 半日失效升至 3,018 次，无通知的价格变化会造成旧值 |
| [延迟与分组](neuro_joint/relay/direct_flight_delay/README.md) | 每八轮同步，按昨日表现分两组在 16 种排列下都输给全共享 | 仍由同一根节点转发，未证明物理分布式组织涌现 |

[一次试探的相关性界](neuro_joint/student_teacher_roc/README.md)与[完整四档信号](neuro_joint/student_teacher_likelihood/README.md)表明，保持同样的单次信号频率还不足以控制重复决策。在独立信号假设下两类误开约 1.93% 和 2.20%，整段重复同一信号时升至 22.48% 和 24.35%。资源目标提高可以同时伴随个别用户严重回退。学生重选的 319,488 个模拟端窗口不是独立真实账户。

## 权重编辑、反向传播和统一模型

1. [固定主线第 160 区间](budget159/stopping/main24/README.md)在 2,048 个新条件中未保住回报和 J。[首个非零区间](budget159/stopping/main25/README.md)在 4,096 项中只改变 43 项，独立律原始 J 差约 −.000205，重抽区间跨零。
2. [分开漂移](budget159/stopping/robust/README.md)没有任何修改通过。[共同终点](budget159/stopping/paired/README.md)在另 4,096 项中选中 504 项，独立律原始 J 增 .005484。双方同时化简，收益只来自一项，完成率不变，尾部风险严格相等，重抽下端为零。没有证据支持直接改三项偏置能广泛学会新行为。
3. [原梯度对照](budget159/stopping/gradient/README.md)未选对，换成[完整候选与阈值表](budget159/stopping/lift/README.md)后一步反传能复现同一离散最优解。全表与缩表中直接法端到端更快的次数分别是 3/8 和 4/8。此处一步需要事先构造全部候选评分，不能用于推断任意网络一步可训完。
4. [小型语言模型的 3,072 个新主体](neuron_write/partners/prefix/README.md)上，保护样本加中性前缀后误写从零变为 64。形式路由不能替代语义适用性。尚未证明多个教师能被合并为一个兼具迁移、保持和长期稳定性的独立基础模型。

## 仍待闭合

核心证据仍缺真实授权的多宿主持续使用、相互独立的接收方长期净收益、按同等信息和算力对比的多教师单模型、没有固定中心的自发回路，以及计入训练、撤回、重算和验真后仍成立的经济性。主线采纳、链上资格和真实奖励分别需要独立证据。所有模拟与离线运行均不替代这些条件。

# 主线增量与支付前决策

在初始 5bb826a44b29a15edfb3edafcae25be5f0c24461 快照后，复核到主线 [a7c1c3e0](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/a7c1c3e01c1ed54afd3af60600190e291b610d8c)。禁用重命名配对时有 137 个新增路径、2 个修改路径，均在 research 下的两组 wsp_continuation 研究。获取变更侧 127 个不同文件对象，合计 1,881,760 字节。此次主线增量没有改变 hepta-neuron、hepta-ndu、Agentd 或多模态组合实验代码。分支上的实验仍明确绑定原始审计基准。

[当前 episode 信息测试](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a7c1c3e01c1ed54afd3af60600190e291b610d8c/research/wsp_continuation_20261225_3b67/current_episode_signal/RESULTS.zh.md)给出八个精确构造。[解析边界](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a7c1c3e01c1ed54afd3af60600190e291b610d8c/research/wsp_continuation_20261225_3b67/current_episode_signal/ANALYTIC_FRONTIER_DESIGN.zh.md)限定在二元观测、固定提交映射、预算和指定风险规则下。其重点是信息必须改变当前任务的条件分布，某个信号可以在数学上存在并不代表能合法取得且费用可接受。不能把其中的二元错误率门槛拿来判定四个连续输出的联合 CE。

本分支作两个可直接检验的区分。

1. [确定性修复](DOMINANCE_ZH.md)的每个后继是给定输入和动作的确定函数，同一终点和更低价格可由预先安排的路径达到。若执行前自己计算这些后继也有费用，则需把预测所需计算一起计价，不能假定无限免费模拟。
2. [分时观察](speech/PROTOCOL_ZH.md)中付费片段是之前不可见的输入。针对某个根历史，只在条件期望增益能因新片段跨过零时，后续再选择才相对预先承诺有严格价值。新信息可以直接提高声音预测，却不足以改变是否购买视觉的决定。因此要分别报告内容质量、是否买入与反馈本身的净效用。

[主线研究清单](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a7c1c3e01c1ed54afd3af60600190e291b610d8c/research/wsp_continuation_20261225_3b67/README.zh.md)中固定支持的六任务直接编辑 0/6，BP 1/6。在另一个标量问题中存在解析解。由此可把小型动作头解析化、计算精确上界或做有条件的校准。没有从这些结果获得对完整生成网络统一取代梯度训练的证据。

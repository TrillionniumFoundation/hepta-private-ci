# 当前 checkpoint 的 NDU 端口与效用单位

现场native.py的SHA为3d9457539ae4023e4c6d3bb76094277d981be220bdc6207a6a4da3aef53a58a4，与heptatrader@2b5d7ee927d9c2a08498dd2b9aca091ac9fa8f07同名源文件逐字匹配。原训练确实使用原生NDU与Plasticity端口；不能写成“没有接入NDU”。这里的缺口是该调用实际送入的效用单位与业务目标。

## 实际源权重记录

对source94a8…的原candidate4e394…进行一次128MiB只读元数据抽取，job1a2838bc735-774e-1819权威succeeded/exit0，0.002983秒，无模型、native二进制或optimizer重新执行。原candidate记录的native function是codex_hepta_ndu::evaluate_recursive_utility，native source SHA78fdb0cf8537e3a84fc6e0a849707559c80881e8，utility value=-0.24927276745438576，receipt digest3b21e72d8fca24e8d630862f6b855d3340a2f0c8e3024879ce87833363cf4fa9。它保留32事件加终端的33个Q32值；原Plasticity状态RequiresIndependentAcceptance、selection_performed=false、authorization_effect=NONE。

configured native binary SHA0b1829dcec9cfebbf02c6bd392870a3c6bb9241a69d65e04823276fffff2f0e0与原job一致，此次没有重新hash或执行该二进制。UTILITY_RECORD.json是原候选字段的原样读取，不是本轮重算NDU。

## 事件映射

resident_train在PRICE及ACT阶段结束后调用predictive_utility(brier, rows, dataset_digest, objective_digest)。传入的brier仍是32条PRICE训练行的候选七类预测Brier。native.py将第i条事件构造为：

\[
 \mathrm{instant}_i=-\mathrm{Brier}_i/n,\qquad
 \mathrm{discount}_i=\exp(-\max(0,t_{i+1}-t_i)/3600000),
\]

最后一条dt=0，并绑定原outcome receipt digest。随后调用原native的utility运算。此处没有把ACT正确性Brier、Call/Put的支付、成交费用、First-Passage/Reset事件或Continuation Q优势作为instant传入。训练优化器此前使用监督CE/辅助项，NDU receipt在更新后生成并作为提案绑定信息；不把这个事后receipt误称为已经对真实交易NDU作了梯度或全局规划。

原candidate的training-only measurement为PRICE CE2.3504293709993362、Brier0.9829791057854891；对应parent为CE2.352705989032984、Brier0.9836789630353451。它明确pnl_reward_used=false、automatic_cutover=false、broker_orders_sent=0。这些都是原32行训练记录，不是新独立测试或交易收益。

## 单改ACT为什么不能补齐该目标

在固定PRICE输出、同一训练行/时钟/outcome摘要、同一objective_id下，单改ACT因子不会改变以上utility请求的事件列表。NativePorts/Plasticity可以正确校验参数提案，NDU解析算子也可以正确算出分数，但这不会自行把预测评分变成执行效用。ACT Brier在future evaluator另行记录，而当前qualification主门不读取它，见CONSUMER_COMPLETION.md。

当前profile给出action_cost_wrong=3.0、action_cost_escalate=0.5，与将“正确ACT成本0、错误ACT成本3、ESC成本0.5”的分类决策阈值5/6相容。这是分类成本合同，不是已验证的实际交易费用/风险/NDU单位。只有在正确性概率具有相应总体校准、行为后果符合该成本模型等条件下，最小化这项成本才是恰当决策。

一般若ACT在正确/错误时的条件效用为u1(x)/u0(x)，ESC效用为uE(x)，且u1>u0，基于正确性概率p的比较阈值是(uE-u0)/(u1-u0)。若效用还依赖Call/Put路径、Reset时钟、状态Belief、Continuation Q或尾部风险，仅一个正确/错误标签通常不够构成充分状态。必须显式传入原价值/风险合同；不能用调小阈值或修正先验制造“提升NDU”的报告。

此续审给出的是原件和目标映射证据。原生端口存在；当前实机训练路径中的效用投影主要是PRICE预测分数。是否需要更改业务目标、状态表示或连接外部Hepta Neuron解析策略，应另按原风险门与可观察性约束验证，不能由这份四态或40行正确性诊断直接宣布闭合。

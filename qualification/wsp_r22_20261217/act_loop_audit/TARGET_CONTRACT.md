# ACT 标签、训练梯度与实际推理闭环审计

## 结论和证据身份

实际 source94 的 ACT 训练并没有“遗漏loss或从不更新”。v8执行路径继承v5的独立ACT阶段，已有80次已应用更新、80份非空且不同的梯度摘要；两个ACT因子均在优化器参数集合中。与完整父状态比较，实际源A有35个数值/位字变化，B有2个非零变化。但标签目标、抽样分布和最终推荐门之间存在需要分开解释的合同：标签是冻结父模型PRICE答案是否正确，训练使用时间匹配的20+20子集，推理使用训练温度与5/6阈值。它不是Call/Put通道，也不是NDU价值控制器。

本审计固定源adapter94a8…、candidate JSON 4e394…、job6aa613…与closed-source450f…。METADATA.json是2026-12-17T09:52:29Z只读原件输出，7037字节SHA679728…；读取0.0087秒，没有模型执行或新训练。源码在heptatrader提交2b5d7ee927d9c2a08498dd2b9aca091ac9fa8f07的research/neuron_learning/laya_cell目录，CODE_PINS.json逐一绑定10份Git原文与现场runtime SHA。这里使用实际v8分支，不把模块顶部的legacy v1常量当成运行目标。

## 标签的实际含义

[resident_action_v2_closed_source.py](https://github.com/TrillionniumFoundation/heptatrader/blob/2b5d7ee927d9c2a08498dd2b9aca091ac9fa8f07/research/neuron_learning/laya_cell/resident_action_v2_closed_source.py)从原始已闭合plan/prediction/outcome读取冻结父概率，按7类argmax是否等于成熟target构造parent_correct。ACT类0表示父答案正确；ESCALATE类1表示父答案错误。原收集器还验证prediction/outcome文件SHA、父身份、anchor与成熟时钟、报价来源、return到bin的映射及父Brier。未闭合或截止之后的观察不能补进旧训练。

当前闭合源394行中，20行父答案正确，374行错误，45个闭合plan在范围内；1个pending plan排除。此次元数据helper从已固定SHA的closed-source重新核对标签与成熟截止，未重新打开全部原始trial文件。因此不能把“此次元数据重算通过”写成“所有原始quotation重新取证通过”。394行本身也是历史已开闭合trial集合，不是已证明代表未来市场的自然分布。

这个标签没有重算当前candidate的PRICE答案正确性，亦不等于成交成功、费用后的收益、风险、First-Passage或NDU。即使未来ACT能更好预测parent_correct，也还需要明确其服务对象是继续使用该父预测，还是帮助判断当前candidate预测；二者只能在已验证的身份条件下等同。

## 20+20的选择机制

[resident_closed_action_training.py](https://github.com/TrillionniumFoundation/heptatrader/blob/2b5d7ee927d9c2a08498dd2b9aca091ac9fa8f07/research/neuron_learning/laya_cell/resident_closed_action_training.py)先按时间分开两类，少数类做最多20条的确定性间隔抽样，每条少数类配对最近时间且未用过的反类行；最后按正类anchor排序。当前少数类正好20条，所以全部20正例入选，再取20个唯一的时间匹配负例。40行同时成为梯度总体与温度总体；在少数类更少的其他任务，代码可能仅补充额外多数类作温度校准，但当前数据没有该情况。

这不是从374负例中均匀随机取20条。选择依赖标签、时间、配对排他性与row-id tie；时间又可能携带行情、输入尺度和原模型状态的变化。不能由20/374的总体赔率直接断言40行训练概率已完成自然总体校准，也不能未经条件检查把先验赔率修正当作模型修复。

PRICE训练行没有被这些ACT标签过滤；PRICE仍是独立的32条已定输入。因此不能把“平衡ACT”解释成“按收益挑选PRICE数据”。

## loss、梯度和回滚的真实执行

[resident_train.py](https://github.com/TrillionniumFoundation/heptatrader/blob/2b5d7ee927d9c2a08498dd2b9aca091ac9fa8f07/research/neuron_learning/laya_cell/resident_train.py)的run_closed_action_phase选择可训练ACT因子A/B，关闭其余梯度，建立独立AdamW(lr=1e-4, weight_decay=0)。第一次遇到每个有序pair时进行原模型前向，hook仅捕获ACT输入；后续epoch复用同一真实输入，仅执行ACT头。loss为：

\[
 L=0.1\,\mathrm{CE}(\mathrm{ACTlogits}/T,\;1-\mathrm{parent\_correct}).
\]

T来自冻结父模型在选定训练行的绝对ACT margin的90分位，并取至少1；当前T=2688.9150390625。训练与推理使用相同的T。raw margin约2600不能据此判定实际训练CE饱和或梯度为零，因为训练输入是logits/T。

每步backward后显式拒绝任何非ACT梯度，clip总范数到1，再更新；原完整层/global norm门失败时恢复参数及optimizer状态。当前receipt为4epoch、20对、80次尝试/80次应用/0次回滚、40独立行、160次呈现。80次呈现不会变成80个独立样本。历史训练计时26.224687秒是旧训练记录，不是本轮新运行；其中20次encoder batch-forward、80次ACT头执行。此次审计本身0forward。

现存梯度摘要的范数为0.0002576–0.0017095，远小于clip=1，不能把该80步的弱作用归因于裁剪。逐tensor梯度数值未保存，不能从摘要断言A/B每一步均有非零梯度。父ACT B=0时，首步A梯度可以由链式法则为零；之后B非零则A可有梯度。实际完整父捕获与源比较的A35字变化是参数事实；原parent safetensors缺少ACT pair，不能假装原训练artifact已保存父A的逐字比较。

旧step loss为0.08008–0.08195，分别来自不同配对及更新前时刻。首尾loss不能当作同一总体的收敛曲线，也不能把该范围当成final40行或未来质量。

## 推理确实使用ACT，但仍是研究输出

[resident_training_v2.py](https://github.com/TrillionniumFoundation/heptatrader/blob/2b5d7ee927d9c2a08498dd2b9aca091ac9fa8f07/research/neuron_learning/laya_cell/resident_training_v2.py)将action_inference委托给[resident_action_v2_research.py](https://github.com/TrillionniumFoundation/heptatrader/blob/2b5d7ee927d9c2a08498dd2b9aca091ac9fa8f07/research/neuron_learning/laya_cell/resident_action_v2_research.py)：F64 softmax(logits/T)，支持不足时abstain，abs(raw margin)>10T时OOD abstain；其余情况下只有correct probability≥5/6才推荐ACT。冻结温度是训练尺度合同，明确不证明held-out calibration。

现场字节匹配的resident_predict和resident_owner_predict均调用这个合同；前者v2分支覆盖临时raw softmax，后者校验选定profile并返回同一推理report。输出明确action_head_is_trade_permission/model_or_trade_permission=false，没有broker orders。当前owner未连接，不能将“源码存在消费者”写成“生产交易已经采纳”。

action_observation核对profile/support/概率向量与report，并以同一parent_correct计算ACT Brier；目标身份在这层保持一致。顶层resident_evaluate.py在该Git提交的原文与现场SHA不符，已在CODE_PINS列为未绑定，不用它证明整个当前evaluator调用栈。

## 本轮实际缓存推理与剩余问题

真实source94四态ACT已捕获；随后只把其缓存logits交给原运行环境中的原action_inference，未重跑encoder或神经头。四个correct probability为0.72583–0.72995，全部ESCALATE_RESEARCH_ONLY，无OOD。原始raw argmax0与实际推荐ESC同时成立。详见[act_threshold](../act_threshold/README.md)。

固定当前pooled与ACT首层、任意合法PRICE七类概率以及原ACT末层/全局有效矩阵预算时，精确实数外包也到不了实际5/6门；因此继续在同一窄可编辑族优化，不能凭步数改写该四态几何结论。该结论不说明ESC错误，不覆盖其他未测状态或自由因子FP32异常行为，更不替代标签和NDU验证。

下一合理任务应先固定目标是父正确性、当前候选正确性还是终端效用；再检查可用历史缓存覆盖与选样机制，才选择可审查的新输出校准/权重编辑族。修改温度、偏置或mask都必须建立显式新合同与独立验证，不把它们伪装成旧0.005矩阵预算内已获准的改动。

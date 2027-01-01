# 最新仓库与 WSP 来源核对 R28

日期：2027-01-01（America/New_York）。[SOURCE_INVENTORY.json](SOURCE_INVENTORY.json)记录固定源码、完整读取文件身份和原论文链接。本节没有新增科学运行。

## 与 Hepta 当前价值问题的联系

固定 CI commit 387b242 的 [PRED→VALUE 推导](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/387b242aa86ea8a43f9c0dc779db48c00d7fb461/research/cell_system_review_20261231/value_bridge_r0/PRED_TO_VALUE_LOG_WEALTH_BRIDGE_R0_ZH.md)及[独审](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/387b242aa86ea8a43f9c0dc779db48c00d7fb461/research/cell_system_review_20261231/value_bridge_r0/INDEPENDENT_BRIDGE_REVIEW_R0_ZH.md)给出指定逐步结算二元合约中完整轨迹 NLL 与无费期望对数财富的关系。这依赖完整支付定义和因果概率；一个局部预测指标不足以推出实际交易收益。

[上游费用诊断](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/387b242aa86ea8a43f9c0dc779db48c00d7fb461/research/cell_system_review_20261231/value_bridge_r0/VALUE_DIAGNOSTIC_R0_ZH.md)保存96个旧候选、5档费用共480条记录。在其条件风险域中，费用1/200使quarter原接受16个候选全部失去正的费用后价值下界；其他成本仍未测量。本轮报告该固定源码的已有结果，没有重新执行或将它作为新holdout。[有向整数对数参考](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/387b242aa86ea8a43f9c0dc779db48c00d7fb461/research/cell_system_review_20261231/value_bridge_r0/LOG_INTERVAL_PROOF_R0_ZH.md)和[保存学习复核](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/387b242aa86ea8a43f9c0dc779db48c00d7fb461/research/cell_system_review_20261231/learning_gate_r3/saved_review_r1/REVIEW_ZH.md)分别处理有限算术和已有数据。

NDU加入方差后，期望收益的端点规律不自动保留。新的[混合律与对数财富推导](../ndu_mixture_log_bridge_v1/THEOREM_ZH.md)给出内部最坏点反例，目前仍待独立数学审阅。此次compare共1902个差异提交，仅返回250提交和300文件，深入阅读范围是上述五份文件；不称为全仓审计完成。

## 外部最新研究与本项目复现范围

### Compiler

[论文](https://arxiv.org/abs/2612.46094)和[作者仓库](https://github.com/ahmedehabb/wsp-compiler)的源码仍为90f9f4a，与此前实际24compile、28Torch forward、12NumPy、4splice相同；本轮只核来源，不重跑。已暴露的CSE、门及抵消反例继续保留。

### ALTER

[项目页](https://lzrbit.github.io/ALTER/)和[源码](https://github.com/lzrbit/ALTER)给出的协方差ridge编辑可作为廉价提案。Hepta原354行硬保护与母锚预算必须独立重查，软协方差惩罚不能替代它们。特定session_s0.5程序还对time_mlp把B置零，因此不能说所有B都保持原字。原LoRA训练和之后无梯度编辑应分别计费；此轮未复现作者模型。

### Weather 与 SELFWRITE

[Weather论文](https://arxiv.org/abs/2612.11187)和[仓库](https://github.com/AGI-2030/WSP-Weather)公开冻结开发/评价划分及梯度等对照；可借鉴按机制提出局部残差修改、固定对照和暴露数据身份。本轮仅阅读协议，未执行大模型。[SELFWRITE](https://arxiv.org/abs/2611.29513)提供白盒低秩自编辑的另一原始研究来源，同样未计作复现。

原REA未公开Editor会话和隐藏checkpoint仍缺。GPT提案不证明任意内部电路已经理解，或全局最优已经找到。采用须依次有实际参数修改、原保护检验、完整消费、全成本价值与可回滚owner结果。

## 下一段

真实二维区间极窄使完整12维受保护方向值得继续求解；再把候选落为F32词，检查原F64消费语义，最后绑定完整支付、统计评价与NDU采用。解析最优的前提和实际业务前提分开保存。

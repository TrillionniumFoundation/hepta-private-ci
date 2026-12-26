# 实际双 law 闭包：66 维草稿的来源边界

此澄清发生在任何新 DP、候选或数值资格之前。`JOINT_LAW_MASS_THEORY.zh.md` 的66维命题以两套33维隐状态核为前提，数学条件不变；目前恢复的真实第二law材料不满足“已给第二33核”的来源要求，不能据名称补造。

已逐字核的首世界 `world.json.gz` SHA256 为 `9fb615df35aefefc6bee1c24ea99f0a823695eb2e123b5fd308f682c26e35260`。它保存 `states/public/raw_laws`；`raw_laws.independent` 提供按完整公开状态的 conditional edges 与终点 posterior。旧 `global_eta_v1/evidence.py::independent_closure` 正是读取这些字，经显式精确归一化构造有限图。与此不同，learned 的396节点/833标量闭包来自已冻结33维exact-normalized传播，`PROGRAM.private.json` 不能解释成两套物理kernel。

实际最小验证改用完整公开控制图 + 二维law likelihood。在公开节点z，q=(qL,qI)是两law和已见历史的联合质量；每条共同可观察边e的后继质量为 `(qL pL_e,qI pI_e)`。两条law须给同一动作集合、后继状态/费用身份及各自条件概率。terminal posterior只用于该law终点payoff，不重复充当观测likelihood。图状态模型相对原材料精确，不声称重新识别真实物理动力学。

累计费用f来自原read/repair/latency，终端为Uη(±1−f)或Uη(−f)。每步另减的c_call=1/100是原研究目标对inclusive决策数N的逻辑调用价格，绝非再次收取边上的物理fee。后继仍携带完整f以计算root precommitment风险hinge；不使用逐步条件CVaR。

若同一公开图节点经不同历史到达时law后验不同，新的q必须保留，不能只用节点ID缓存。新的二维递推与66维条件命题来自不同状态分解。对known prior θ，产生共享动作的fixed-η策略，可编译完整θ区间的affine上包络；不让各law独立选根动作，也不把known-prior优化称unknown-law minimax。

原66草稿保留为未执行设计，`NEXT_PROTOCOL_DRAFT.json` 仍为not_dispatchable。实际图版本另立 `joint_law_history_v1`，原输入/完整源码/资源上限先冻结；固定旧首世界和原η，不重跑旧彩票或重新命名独立确认。

此澄清产生时新的world、Actor、gradient、DP、native、solver与参数候选均为零。

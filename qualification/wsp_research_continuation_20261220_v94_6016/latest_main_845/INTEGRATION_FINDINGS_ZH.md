# 固定 main 8455623 的研究增量接合

本次只读固定主分支 `8455623b8101e9f020da609f739656f8edd58899`，相对上一轮 `f9163e908418dad64ad150cf0931834086291fb7` 新增 28 提交、154 文件，全部位于 research，均为新增文件。本次没有合并主分支、改变生产代码或覆盖此前实验。完整改变路径已保存；13 件重点原文及原结果逐件匹配 Git blob。

这份记录描述读取主分支时的历史状态；本轮后继 B49 单射线修复及实际生产者检查随后已完成，见相邻 b49_boundary_repair/RESULT_REPORT_ZH.md。原主分支拒绝仍保持其原结论。

会话日期使用客户提供的 2026-12-20；来源文件和作业自身标注的 2026-12-22 保留为 producer metadata，不将它改成会话的“今天”。这一区分也适用于下面 Pocket4 的保存观察。

## Belief49：兼容性成立之后，共享权重仍会在边界失败

[预检查原报告](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8455623b8101e9f020da609f739656f8edd58899/research/wsp_b49_filtered_teacher_realization_20261222_0b80/README.zh.md)检查原 177 个已曝光开发世界的 1,236 个教师 own-law 正支持状态。全部单状态终末标量区间非空；完整 H48、固定 Q0–Q3、合法 mask 构成的 1,236 组均是单成员。这个结果没有找到同键冲突，但不证明 49 个共享权重能够同时实现全部区间。原世界轴为 76,984 状态，支持 BFS 177 次，正边 1,059；新模型、头、LP、DP、PMF 全部为 0。程序 CPU 快照 0.731819625 秒，wall 1.024636363 秒，不能冒称全部调度生命周期。

[后续共享头原事件](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8455623b8101e9f020da609f739656f8edd58899/research/wsp_b49_shared_head_feasibility_20261222_0b80/README.zh.md)把这 1,236 状态转为 1,977 条精确内向 logit 约束：741 个固定动作 slab、243 个负提交、252 个正提交；零等式集合为空。唯一浮点投影返回 FLOAT_TOLERANCE_REACHED，保住 147 个固定参数和原父中心半径，但其真实存储字仍违反 10 条内向行。

实际生产者另完成父、候选各 1,236 次缓存头调用。父 Q6 全字复现，候选固定 Q0–Q3 全部不变；教师动作不符 1 个、相对父动作改变 25 个。这个候选被拒绝，未继承教师 PMF，未报告新的收益、风险或生产 NDU。原程序完整回收父子 CPU 快照 1.747821756 秒、wall 1.8235190238337964 秒；一项拒绝候选不能推出整个 49 参数族不可行。

根完整读取了顶层 RESULT、三个阶段原 RESULT、原 active-set 求解器及投影封套。原 top RESULT 的 13,229 字节与公开摘要引用一致；求解提案和实际动作分开报告。随后回收同一私包 2,304,519 B / SHA256 `75766784f77978dbc604bb7697548d8aba79bfec43156ff572a570f3785507b0`，36 固定版本块完整，221 个 ZIP 成员 CRC 与 220 个逻辑原件 SHA 全部通过。这个新回收动作只复制/验证已有工件，没有重跑原科学。

保存结果把唯一实际不符定位到 support row 164：固定教师动作 2，候选动作 5。原 23 个活跃约束包含全部 10 个精确违规。根据此提出独立的单射线有理修复：向原活跃面内移、用所有行限定步长、保持原父半径、重新核实际 F64 存储字。这是新的开发期修复假设，必须按它自己的源和实际结果报告；不覆盖原拒绝，也不预告成功。

## 首次分歧：已有理论适用于部分实现，但必须实际计算概率

[主分支首次分歧推导](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8455623b8101e9f020da609f739656f8edd58899/research/wsp_partial_teacher_first_disagreement_20261222_0b80/FIRST_DISAGREEMENT_BOUNDS_ZH.md)给出有限共同路径耦合：首次分歧概率 q 乘路径函数的共同范围宽，控制均值差；尾部质量 α 下，CVaR 误差可界为 min(R,qR/α)。多个世界须先池化，再用共同阈值和混合分歧概率。

该证明的前提是共同初态、核、合法动作、费用、终止及充分状态/完整历史。额外模型前向费即使在 q=0 时也要单列。它没有计算本次 B49 不符点的 q，也没有证明这个点安全。本轮将复用该理论，不再把相同推导计为新的理论结果。

## Pocket4：新增的是一次已保存观察

[主分支保存观察](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8455623b8101e9f020da609f739656f8edd58899/research/wsp_pocket4_delivery_currentness_20261222_0b80/README.zh.md)记录 HOLD_NEW_TRAINING_FORWARD_WINDOW、RUNNING 0、COMPLETED 114、FAILED 2、ADMITTED 0，并报告 HOST_FULL_MEMORY_PSI_PRESSURE 与 TRAINING_AND_FORWARD_WINDOW_DO_NOT_FIT。采集状态是 FAILURE 249 / QUOTE 0。该事件没有独立重测 PSI，也未用 /proc 验证采集进程存活，不能把保存状态里的 RUNNING 当作正在训练。

adapter 仍为 9,988 B / `94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0`；候选和 base manifest 也未变化。643,835,514 B 基座仅 fstat、没有新全文哈希。这些新增材料与根上一轮独立只读观察分开保留，不把不同时间跨文件观测合成原子快照，也不由此声称训练或行情恢复。

## 新文献审阅的使用边界

主分支新审阅补了 Nicole 作者实际脚本的反馈、配置与开发暴露边界。根本次再次核到 [作者 12 月 16 日文章](https://www.oreilly.com/radar/weight-space-programming-can-ai-agents-improve-without-training/)：文章中的权重、停止/重试控制和预算是不同干预因素，其条件性得分不能直接变成 Hepta 的同预算增益。作者源的主分支审阅保留为项目材料；未读取的作者文件不冒称根独立复现。

根本次打开 [ASPIRE 官方摘要页](https://arxiv.org/abs/2612.29914)，正式版本仍只列 v1、2026-12-18 02:40:42 UTC。聚合网页写“12 月 21 日更新”不构成 v2 证据；原固定 v1 推导与限制继续适用。其局部补偿目标不能直接替代全局 NDU，亦没有据最新检索新增作者实验复现。

主分支提及的 R³ v1 自报提交日在 2026-12-21，晚于会话客户日历日。本轮保留其作为来源文件中的信息，不将其列入“截至 2026-12-20 已正式发布”的结论。另一个空间任务 LoRA 对照检索命中了多个转载摘要，但官方 abs/HTML 在本次工具中不可达；本轮没有据这些转载新增定量科学结论。

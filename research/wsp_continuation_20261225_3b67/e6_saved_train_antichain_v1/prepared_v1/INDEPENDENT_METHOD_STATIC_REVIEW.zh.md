# 保存 TRAIN 反链 producer 的独立静态审查

审阅者：methodology。仅阅读源码与证明；0 导入被审模块、fixture、原图解析、DP、PMF、模型、参数编辑或真实数据计算。

审查原件：`source_graph.py` 9924 B / `029b68cf4d50e3ed54f8d3512c74eb23d124eeba90a643e1f8ecc9dbcb2fbde3`；`antichain_exact.py` 16894 B / `9478581b4509884a6b3445f148e907143aa09f3ee58294c1eba46a5aa6cf8f3e`；`PROOF_AND_SCOPE.zh.md` 11328 B / `0fb65bc40a69606893ec9cf78377e5bbcb4ae4de8b9972507e0244dc3cc521e8`。

结论：上述完整三件范围内未发现数学或实现阻断。此审不覆盖完整 launcher、资源入口或尚未执行的真实数据结果。

1. 概率从原 JSON 的有限 F64 字精确化，再按每行 Fraction 总和归一；费用闭包保留零概率形式边，且完整有序费用键逐项匹配。cached E6 动作按物理节点使用，fee 不进入其原策略。对这种固定后续策略，Krel 的 incoming-fee 平移精确成立；这不是对任意 fee-dependent policy 的通用压缩。
2. relative_suffixes 构造所有合法首动作及所有物理节点的原后续菜单。零概率边可不累加质量，但完整结构仍在。forward 不读 suffix，独立传播完整 augmented 流，并核 global N=tick+1 与占用和。没有把局部剩余调用数误用成全局调用数。
3. 同 tick 的覆盖是反链，进入该层之前动作相同。verify_layer 先移除全部基线该层后续质量，核非负剩余/剩余总质量，再加新菜单，随后独立 forward 逐原子比对。choices 只覆盖所选同层正基线占用节点，其他所有节点默认原 E6；因此改动后新达的零基线占用后继不会被遗漏或保留为未定义策略。
4. pooled η 是 pooled baseline 的真正 CVaR 最小点，由严格/弱尾条件和 tail-hinge 恒等式核验。局部 mean≥0、calls≤0、hinge≤0 及严格 surrogate gain 经非负占用与等权世界求和后，确能给 pooled 风险和 J 保证。不是逐世界 CVaR 的平均。
5. 单世界 η 未必最优。源码明确保留 slack=η+20H0−CVaR0，并验证 Δrisk≤slack+20Δhinge、ΔJ≥local_gain−slack/4；没有把 pooled 安全结论误写成各世界逐一风险下降。原子等于阈值时 hinge 为0，bisect_left 与尾积分端点语义一致。
6. 源内替换和充分门没有证明147共享权重或统一可观测策略能够实现该跨世界/fee动作表。证明第8节明确该边界，decision/null 与 production_eligible=false 符合现有范围。来源真实性依赖固定原缓存与世界合同，本审没有重新运行 Actor 或验证真实交易环境。

无须为本次静审新增计算。正式来源/资源/全部 before-after 与真实结果仍由各自冻结入口及独立回收记录负责。

# HIA 完成性约束 v1 预注册
本协议与源代码在首次 HIA 导入、验证、机器码发射或调用前冻结。build_sources.py 只构造 Core 和独立集合参照的 512 例期望值；不调用 HIA，不执行神经网络或训练。
固定语义：THEORY_ZH.md 的两次生成动作类、四位 action/missing、三位 ready、u32 steps、u64 budget/reserve，返回 u32 0/1。所有工作负载整数用 Python 原始 JSON 文本传输，禁止 JavaScript number 重写超过 2^53 的值。
固定 Core：hepta.hia.program.v6；单一 completion_admit；40 操作；六 ABI 参数；直接 canonical lowering；shared ELF。没有浮点计算、外部汇编器、LLVM 或神经数值后端替代。
固定工作负载 512 例：256 个 A/M 集合对；128 个全覆盖动作与 ready；64 个步数/u64 最大值；32 个预算不足；16 个非法集合/ready 编码；16 个部分覆盖动作与 ready。repetitions=1，warmup_iterations=0；期望结果由集合参照预先确定。
固定发现身份：catalog 61325aadc2fa6740c84037227c9410f5e299267d908cfbbd0be6b05eedfbfbf8；worker 7f767953145e722f4cf62cbb4e3617fa2f9b388f3940ad926b5bb9a7309ae642；backend implementation 929d12c5e99c8df5cc8c138aad7e9d527560b31dd8953126beec0a2920f0febe。使用本次完整 manifest 的 exact profile 引用；身份变更需保留失败并显式另开版本。
固定 context：max_candidates=1、max_total_wall_ms=180000、max_native_wall_ms=60000、max_memory_bytes=268435456、max_model_tokens=0。baseline_program 与 candidate 来自同一冻结 Core；本任务做功能资格，不声称优化速度。若服务允许，同一 native artifact 作为 baseline/candidate；不伪造不同实现。
固定 objective：artifact_bytes，allow_unchanged=true，min_improvement_ratio=0，require_net_benefit=false，required_claims=[core_admission,encoding_check,lowering_refinement]。
先做 Core admission，再直接发射 shared ELF；对实际 native_artifact/build_receipt 请求 encoding_check 与 independent native lowering_refinement。后者需 caller nonvacuity SAT，以及 memory bounds、SysV state、terminal coverage、return/abort refinement 四项 UNSAT。所有 scope 与未证明义务原样保存。
只有精确 native scope 全部要求成立，才记原生证明通过。unknown/unsupported/refuted/调用失败均保留真实状态，不降格 acceptance、不改标签；对同一未知请求只观察原操作，不另起重复科学执行。
external_costs 三项 null，external_costs_complete=false，expected_invocations=0；真实 wall/构建/验证/测试成本分别保留，无端到端收益或加速比结论。无 slot adopt/rollback、部署、生成模型训练或外部任务执行。

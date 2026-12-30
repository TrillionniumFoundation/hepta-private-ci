# R353 HIA risk_weight7：资格阶段 Root 准入

实际 Stage 1 新 ELF 与全部 12 件必要原件已独立验收，完整构建传输已提交。现准入唯一 Stage 2，使用该真实 30,120 B 镜像及五个历史原字镜像，禁止替换来源或重新构建。

Root 已全文审阅组合 RNE 证明、原整数 add/mul/div 参考、新 composed_oracle、43 项 raw_menu、唯一 N=8 live_fixture、qualify_owner，以及实际构建接合、共同预算、原子写入和失败保留路径。固定 43 raw 调用和同一次 live F/B 的 22 调用，共 65 次；39 次 oracle check、16 算术批、560 RNE 运算（224 add、224 mul、112 direct division）。direct division 与 reciprocal variant 采用固定 lane 的整数恒等式区分，不增加候选调用。

唯一 live fixture 的 p=1/8，Y=-(i+1)/8，delta=rho=1、lambda=k=0、beta=1/4。仍实际经过 residual gate；零 Newton 更新是待核验预期，不能省略调用。七路批处理只替换原风险权重公式；同一私有 tape 单次消费、第二批六个正零 padding、原 6,363,760 结构记账必须全部核实。

保持 H360/内部工作300秒、CPU100%、2GiB，所有真实调用、整数检查及失败前缀留存。原 host moments、sqrt/tanh/logcosh、law partial 和 P160 边界不改，不把 65 个有限 case 声称为全域 refinement。候选执行前，当前记录状态仍为未执行资格。

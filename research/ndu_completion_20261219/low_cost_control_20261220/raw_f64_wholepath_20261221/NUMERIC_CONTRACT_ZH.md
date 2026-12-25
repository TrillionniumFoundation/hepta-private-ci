# 新整路径调用方的数值与费用合同（A 组，尚未执行）

仅使用旧的三个 pre-confidence profile：seed 1103、2207、3301；格式由已冻结准备规则选定，s 为 20 或 24。权重/偏置和阈值不重选、不重训，不使用新的联合训练权重。本模块是新调用方，旧 loader 和资格源保持原字节。

## 新数值环境

计划使用已有 ROG 隔离 Python 3.14.4 / NumPy 2.3.5。解释器的既有核验路径为 `/home/qian-qi/.cache/hepta-ndu-joint-282018167c22/venv/bin/python`，7,477,160 B，SHA256 `52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41`。完整运行环境和来源须在后续 identity-only freeze 中重新固定，当前不是执行授权。

这与旧 Python 3.12.16 量化路径、R2 构建/资格的 Python 3.12.3 均不是同一环境。新有限资格须实际核验该新调用方、NumPy 算术与既有 native artifact 的接线；不放宽旧 loader 的版本门。固定 x86_64、小端、F64、nearest-even 浮点环境、BLAS 单线程；其实际身份由后继驱动检查。

## 向量化量化的静态边界

confidence 的 96 字段依次为 hidden[16] ∈ [-1,1]、onehot[10]、image[64]、used[2]、r、confidence[3]；除 hidden 和 r 外连续范围为 [0,1]。used 是 0/1 且和至多 1；onehot 是 0/1 且和为 1。有限性先于任何其他域拒绝，随后连续域、used、onehot、最后 |r|≤1024；只允许合法有限 r 超快域返回 16 并回退。±0 数值等同，原始位仍保留。

输入先经域检查，再 `np.ldexp(x,s)`、`np.rint`、显式整数盒检查，最后才转 int64。因 s≥0 且 |x_i|≤1（r≤1024），幂二上缩放不会上溢；从最小次正规数向上缩放也不丢失有效位。缩放绝对值最多 2^34，所有舍入后的整数精确可由 binary64 和 int64 表示。nearest-even 环境下，rint 与独立 Fraction 最近偶数结果应一致；该实现条件必须经新的有限资格实测，不用源码证明冒充机器实测。

固定 profile 的整数权重 A、偏置 c 在转 NumPy int64 前检查 Python 整数类型与有号范围，并用 Python 大整数重新求每列 `|c_j| + Σ_i L_i |A_ij|`，严格要求等于保存界且不超过 2^62−1。于是每项乘积、任意子集累加、任意重排的归约以及加偏置都在有号 int64 范围；`q @ A + c` 不依赖有号溢出。三个最终值差的绝对值不超过 2^63−2。此界不是用浮点和估计的。

## 严格动作判据与回退

所有 action 共用正 score 尺度。合法菜单包含 STOP，最大 score 同分取最早索引。保存的整数接受阈值是 `floor(D(E_a+E_k))+1`；gap 等于该整数阈值应接受。恰好等于实数误差界才不能据此接受。新代码使用 `gap >= integer_threshold`，不改变旧固定格式。

严格判据只保证 exact-real linear logits 的动作关系，不是旧 NumPy softmax 经过 exp/sum 舍入后的全输入等同定理。未通过时，两个 guarded 实现都使用同一旧 F64 dot→合法 mask→shifted exp/sum→first argmax；不是 direct-logit 回退。

五配置：static_T；legacy_F64_softmax；F64_direct_logits；guarded_NumPy；guarded_HIA_fused。主要实现对照是后两者。direct-logit 基线独立报告，不把省去 softmax 的收益归给 HIA。

## 完整责任与真实费用

draft 5792，T 3200，I 4928；F64 或整数 96×3 dot 各 288 Linear MAC。普通 F64 控制每次保留 288，guarded 每次预留 576，故 guarded admission 为 6368。动作菜单还预留所选 refinement 之后仍需执行的下一次决策责任；两 refiner 已完成则强制终止，无第三次 actor。

guarded 严格快路实际 288；模糊 margin 后回退实际 576；有限 r 超快域实际只有 F64 dot 的 288。HIA 的域检查调用即使没有执行 dot，仍计 native 调用和非 Linear 耗时，不伪记零执行。任何 ABI / Core 10–15 错误均失败保留，不能自动回退或重试。

特征固定 `r=(B−actual_spent)/18000`；正式 B=18000。576 是责任上界，不能用它替代每次真正 288/576 的 spent。后续 4↔5 比较包含输入位、菜单、阈值动作、fallback、实际费用、RNG 和最终载荷；实现名称/调用计时/native 调用数独立保留。

# HCSN 结构与有限时域推导：根审查

审查对象是 Git blob d6ccf490d9e978e40346f40c4d3fec8a268208cf。原始 signed-self 实验及归档独立检查已经发布在研究分支 e4ed53a0ae57869e999d2d3f3c5c2e45c34e7439；本说明没有重复数值验证或修改旧结果。

根审查完整阅读了结构证明，并对照已封存 contract.py / verify.py 的真实率函数、边界和源固定值。第三节另有独立窄审查 f9e79203b8c3ab81c55cf5fdc26a95ea534841fa；它只覆盖吸收态导数界，不能当作对整篇文字、FP32 后端或未来实验的全覆盖资格。

已核对的条件推导：
- age 基向量的共同特征使反馈导数项抵消；它产生必要约束，不证明全部带权 LP 不可行。有限 q 网格、权重比值上限与求解器时间预算都保留。
- 把 bottom escape 纳入 27 维保守生成元后，每列导数绝对值和至多 2 kappa。列随机 resolvent 诱导一范数为 1，K'=hK Qbar' K。明确取 x=(s_active,0)，从零和输出的一半一范数得到 beta_star=h*kappa 的 total variation 界，避免把吸收质量叫作 active mass 或重复计逃逸项。
- 回嵌 28 维算子时 reset / age-shift 不依赖 drive。该计算使用固定 binary32 位对应的实数参数；没有把实际浮点中间除法、舍入分支或质量误差视为满足这些恒等式。
- 对同一冻结图、同一消息交付和同一版本的 simplex 状态，以特征 oscillation 构造 C，可得到 e(t+1) <= (I+beta_star*C)e(t)+d(t)。矩阵幂和误差卷积给有限时域比较；cross 仅 0/1 到 7 的闭式及相等对角时的 n*a^(n-1) 分支保持。
- 输出 Lipschitz 和 argmax 的双侧 margin 条件只在各自前提下使用。动态改图、异步丢包、版本切换、FP32 drift 与非 fading-memory 任务不能由该条件结果覆盖。

发布通过的是这一条件数学稿。旧 12 个 M2 非 Schur 结果、96 个均匀候选严格点失败、零已通过的 signed contraction certificate 全部保持。新常数减少一半不自动克服极小的混合率间隙；有限时域误差界也不是无界持续训练、全局收敛或 foundation model 能力证明。

# PFT graph_edit 独立数值审阅

审阅对象是 `graph_edit.py` SHA `0b314e259d08d7b6a659e2e625e890c7c22869fafd589f578697761abfc90585`，并阅读了 `qualify_graph_edit.py`、`qualify_provider_edit.py` 及两份已发布说明。没有修改这些源码或任何 provider 数据库。

共享残差的 Schur 公式、跨 owner 的 block diagonal 度量解释、确定性 owner 排序与坐标拼接在阅读范围内一致。现有的 27 组普通尺度 KKT 对照和真实价格联动没有被以下反例推翻。以下三个问题出现在 API 当前允许、现有资格未覆盖的数值输入上。

## R1：信任半径检查的不是实际返回的参数改变量

`solve` 先以内部 `deltas` 检查 metric norm，随后才把 `prior + delta` 物化为返回的 binary64 参数。加法舍入可能使实际存储的改变量明显超过已经通过的信任半径。

完全可复现的单 owner 输入为：

- prior 为 `[float.fromhex("0x1.7d783ffffffffp+26"), 0]`，即 `[99999999.99999999, 0]`。
- boundary 为 `[1, 1]`，metric 为单位阵，target 为 `100000000`。
- trust radius 为 `1.2e-8`。

求解器返回 accepted，报告 metric norm 为 `1.0536712127723509e-8`。实际返回参数是 `[100000000, 7.450580596923828e-9]`；减去原先的真实 prior 后，改变量的 norm 为 `1.666000468656264e-8`，超过半径约 38.83%。精确 Fraction 二次型与半径平方的比值约为 `1.927470528863119`。metric 条件数为 1，并不需要极小 metric。

建议最终 gate 使用即将发布的返回数组减去原 prior 得到的实际改变量，再计算其度量 norm；报告也应区分解析中间改变量与实际物化的改变量。这个检查可以拒绝不满足半径的结果，不必把参数强行投回约束面。

## R2：二次型下溢把非零改动报告成零成本

单变量输入 `prior=0, boundary=1, metric=1e-300, target=1e-20, trust_radius=1e-180` 全部通过当前输入检查，metric 条件数仍为 1。求解器 accepted，返回 `9.99988867182683e-21` 左右的参数，报告 `metric_norm=0`。原因是先计算 `delta.T @ metric @ delta` 时约 `1e-340` 的正数下溢为 0。

精确 Fraction 检查返回参数得到实际 norm 约 `9.99988867182683e-171`，约为允许半径的 `9.99988867182683e9` 倍；norm 平方与半径平方的比值约为 `9.999777344893054e19`。

可考虑对实际改变量使用 Cholesky 因子的缩放范数以及避免平方下溢的 hypot 归约，并验证中间数值有限。另一种处理是明确收窄数值 profile 并在输入处拒绝这些尺度。仅检查条件数不足以排除这个问题，因为整体缩放不改变条件数。

## R3：绝对秩阈值错误地把可行标量约束归为不兼容

单变量 `prior=0, metric=1, boundary=1e-8, target=1e-8, trust_radius=2` 有精确可行解 `theta=1`，norm 为 1；metric 和标量 Schur 算子的条件数都是 1。求解器却把 `S=1e-16` 与 `eps*max(lambda_max,1)` 比较，给出 rank 0，并以 `incompatible_boundary_constraints` 拒绝。

把同一条等式的左右两边同时乘以 `1e8` 后，约束变为 `theta=1`，求解器 accepted。两者的精确可行集合相同。这里不是奇异或真实不兼容的边界，而是绝对尺度 floor 带来的可行域误拒绝。

建议先对边界行做明确缩放，或者使用相对 Schur 尺度的秩判定并对真正的零算子单独处理。若 profile 刻意不支持该尺度，报告应区分数值 profile 拒绝与数学不兼容，避免把数值阈值当作不可达证明。

## 证据与范围

`review_graph.py` 生成 `qualification_v1/REVIEW.json`，记录完整输入、原 solver 响应、真实返回权重、精确有理二次型及源码 hash。参考检查不复用 Schur/KKT 求解器：两个 trust 反例直接对实际返回数组计算 Fraction 二次型，标量兼容性使用明确的精确候选 `theta=1`。本次实际运行 Python 3.12.16 / NumPy 2.3.5，发现数为 3。

这是一组独立诊断用例，不是重新拟合或选择模型参数。没有新增梯度训练，也没有声称已审阅所有 NumPy 数值环境或网络协议。已发布 provider 价格实例使用普通尺度和宽松半径；本审阅不把上述边界缺口表述为该实例的实际失效。

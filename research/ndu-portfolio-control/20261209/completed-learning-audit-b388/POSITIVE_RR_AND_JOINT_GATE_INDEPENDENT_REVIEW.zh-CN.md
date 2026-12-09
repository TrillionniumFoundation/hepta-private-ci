# Positive RR 与 NDU/风险联合门的独立源码审阅

审阅人：`repo_core_audit`。审阅对象与逐文件 SHA 见同名 JSON；数学候选源没有改动。本次没有神经执行、optimizer 更新或真实性能测量。

## Positive RR

核读了 `positive_rr.py` 与证明。固定 time-only 偏好下，令 child 值均值为 z、上界为 M，`r=cM/(β+cM)`。正几何 N 的生成函数给出 `E[(1−z/M)^N]=(1−r)(1−z/M)/(1−r(1−z/M))`，因此 `M_t[1−product]` 的均值为 `z/(β+cz)`。子节点独立且辅助 shape 与模型创新独立是这一步的必要条件。

对 `N_L=min(N,L+1)`，有限几何求和得到代码中的精确均值 `f(z)[1−{r(1−z/M)}^(L+1)]`。局部单侧误差由 `M_t[r(1−a)]^(L+1)` 控制，再使用 child 值区间上的 Lipschitz 常数传播。`Profile.bounds` 的 lower 取较宽的 `a*M`，所以其导数上界方向安全。

代码保证每节点至少一个 child；节点样本值仍在 `[a*M_t,M_t]`。每层平均 child 数的乘积给平均叶数，逐层前缀乘积之和给平均 core 数；不受 cap 的总叶数正几何合成参数是各层成功概率的乘积。没有把期望小成本当硬最大成本。

`factor_bindings` 对每个真实非根 transition 恰登记一次 core 因子，终端登记对应 text/raw-media，避免共享前缀按叶重复计分。已固定辅助 coin 概率不带参数导数；`retained_tree_value` 替换整个 affected subtree 后确实不读取被替子树的叶值。`evaluate_exact` 检查原父状态未被 child 改写，但回调真实性、随机独立性和总定义性仍须实际 driver 证明或明确假设。

这里的 shape 是独立于模型创新的外生随机树。给定 shape 每叶有原路径边际，因此平权叶均值的第一矩可以仍无偏；共享叶不是 IID。这个特例不反驳 stochastic STOP 中拓扑由动作/状态决定时的 length bias 反例。

## NDU 与完整风险联合门

核读了 `joint_gate.py`、`risk.py` 与整份证明。全局 inverse 目标明确是 `E_X Wθ(X)`，并不混成 `E_X[1/Wθ(X)]`。

cap 的单侧误差给 `ΔW=d+b_new−b_old≤d+B_new`。因此拒绝 `E[D]+B_new+τ≥0` 是对应 population 改善的保守充分证据；不需要额外把 `B_old` 加到右边，也不能删去 `B_new`。

四粒子绝对风险保留完整 QQ。样本风险可写为 `||μhat−μQ||²−(mean_diag−||μhat||²)/3`；非负 off-diagonal 与 diag≤1 保证下界−1/4，上界为 `1+QQ`。真实总体风险非负不允许把无偏 U-statistic 逐样本截成非负。资本使用抽样前就固定的人口统一 QQ 上界，避免用当前输入的 QQ 值不当地改变 global-null 的下注幅度。

两过程都用 increment 区间上端与 Q64 向下资本，固定正权 mixture 不变；某过程越界后冻结，直到两个条件均满足。候选 alpha 拆分、once-only slot 与七个共同科学身份的 family 绑定，以及两个模型身份的最后 stale 检查都保持。回调需给每模型四个独立完整 RR root，风险用四条指定 child-0 完整路径，而非同根四个共享叶。各统计量可相关，不妨碍 union bound。

没有发现新的公式或核心 API 阻断。这个结论不替代实际神经接线/完整 raw 验证：当前 profile 仍是 fixed three-shared，再 STOP；它没有完成动态 actor 的递归 NDU 训练。初始 incumbent 可行性、生成 kernel 全域 totality、实际随机源 IID 与自然数据泛化也没有因本次源码审阅而闭合。

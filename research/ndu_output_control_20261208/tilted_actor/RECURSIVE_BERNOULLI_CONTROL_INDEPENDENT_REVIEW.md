# Recursive Bernoulli actor oracle 独立审查

日期：2026-12-08。已全文阅读一般证明、267 行精确参考及其 Dual/hex 依赖。没有修改源文件；最终参考独立完整复跑一次，结果与原件逐字节相等。在声明的冻结生成核、固定 STOP、合法条件信息状态和 `[1,2]` 边界 utility 下，未发现数学阻断。

## 文件身份与实际执行

| 对象 | SHA-256 |
| --- | --- |
| `RECURSIVE_BERNOULLI_ACTOR_ORACLE.zh-CN.md`，初审 179 行 | `0077b89ec2451d257edfc2bb7d786324d98035be85ea09e9cf5a5859e0189c6b` |
| `recursive_bernoulli_actor_reference.py`，267 行 | `8591f06a47372734ee104581db7fe7144edfbe7d2317161ddbc5a1660b4a70dc` |
| `tilted_actor_path_reference.py` 依赖 | `3c08c4993bfb17b2bbbe6f8b40153d3e369cf116a3854cb5315d286e841e7c99` |
| 原/独立完整结果，53,596 bytes | `36d807ba1e43476dbc9ca79ff4aef613071585a5e23099eca5fb5f5e1f79c1a9` |

独立输出为 `recursive_bernoulli_actor_control_independent_results.json`，与 `recursive_bernoulli_actor_reference_results.json` 直接比较全部 bytes。实际通过 36 个有限模型、时域 0 至 5、174 个递归行，以及 30 个仅保留最后成功 spine 的错误梯度反例。0 neural、0 random draw、0 optimizer；没有把解析 PGF 求和称为已运行无限随机树。

## 一般推导的核对

1. 返回概率递推 `C=q/(1−(1−q)/2)=2q/(1+q)` 正确。一次父节点的尝试期望为 `A=C/q`；利用 child 的 `C` 加权质量而非逐层粗乘 `4/3`，可归纳 `m_h≤2hC`。外层查询的 cost 与成功事件可以相关，renewal 方程仍给完整成本期望 `m_h/C≤2h`。
2. 每次 actor score 必须记录当前原 proposal 和其完整递归子树。`v₀+v₁=0` 后，完整成功树联合 score 为 `(v₁+v₀C/2)/D=∇C`，条件成功均值为 `∇log C`。取其负值得到所需 `∇log U`。删掉本树中的失败 subtrees 会改梯度；把外层此前失败的完整 root-query scores 加回来也会改估计量。
3. 二阶成本递推中的 `d₀=(1−q)+E[T_child 1{B_child=0}]` 保留了 child cost 与结果的相关性。使用它可得到 `a_{h+1}−a_h=4h²+10h+4`，累加正好为 `a_h=(4/3)h³+3h²−h/3`。外层全部 root queries 的二阶 bound 为 `a_h+8h²`。
4. 硬预算的 primitive 是**每一次非终端循环尝试，以及每一次 terminal/固定 STOP Bernoulli 查询**，不是仅一次函数初始化，也不是仅原 K 调用。这样 H=0 的连续失败 root-query 仍消耗预算。以 `n=H+1` 作为保守归纳指标，leaf cost 1 满足一、二阶基底。
5. 限制所有 primitive 到 R，未取得完整成功 root 时返回预先声明的零梯度，并保留全部失败前缀，才可耦合为 `G_R=G 1{W_total≤R}`。Cauchy–Schwarz 与二阶 Markov 给 `B√(a_n b_n)/R`，不需要 cost 与 gradient 独立。未知超时/数值失败不能事后冒充该预登记 cap。
6. uniform score bound 的 last-layer-only scope 明确。完整 MLP 的高斯电压输入不自动有这个 B；generator/encoder 的 hitting、transport 与 terminal payoff 导数也没有由 actor identity 消失。

## 参考实现的核对

PGF 设 `A_b(z)=z E f_child,b(z)`。代码中的 `a_b=P_child(b)+E[T_child;b]` 与 `b_b=E[T_child²;b]+E[T_child;b]` 分别是 A 的一、二阶导数；从 quotient identity 恢复 `E[T²;b]` 时正确补上了一阶矩。

完整 tree score 二阶矩保留了 current score、child score 以及重试子树 score 的交叉项。源码保存的是 raw second moments，最终检查 variance trace 非负及 `B² E[K²|success]` 上界。terminal 的 K 成本为零、primitive 成本为一，两个 profile 分开推进；H=0 的路径也实际覆盖。

## 随机边界 law 的解析推论

在合法 observed terminal state 上，若有一个与 actor 参数无关、正确的 conditional boundary law，可以先抽取实际 `G∈[1,2]`，再返回 Bernoulli(1/G)。其返回率为 `C_leaf=E[1/G|state]`，固定 state 下 actor 导数仍为零；原概率、cost 与 score 归纳都适用。

这只是解析推论，当前 36 个模型未另执行该随机 leaf profile。leaf primitive 必须包含其真实 emission、codec 和 observer 工作；不能把随机 G 先作 learned STOP 的 affine lift，也不能复用错误的隐藏 target。shared-latent residual 的保守风险界不赋予此 oracle exactness。

## Native 边界

当前结果未证明真实 posterior/feedback oracle、全部原生数值尾部、物理墙钟与费用模型或训练收益。完整条件状态、原 proposal law、actor 参数块、失败 law、primitive cap 及全部 attempted-work ledger 均须在新 native profile 中冻结。证明提供了可实现的算法与条件式成本/误差，不构成现有神经模型已通过这些 gate 的结论。

详细执行身份保存于 `RECURSIVE_BERNOULLI_CONTROL_INDEPENDENT_REVIEW.json`。没有改动已发布 tilted-path reference 或任何神经源码。

# 完整成功查询树：用停止鞅收紧 actor 二阶矩

这是已发表 recursive Bernoulli root-success 算法的二阶矩改进，不是新的无偏采样算法。原 `B²a_(H+1)` 是按成功树成本平方控制 score 的有效粗界；下面利用 actor score 的条件均值为零，得到线性时域界。没有修改现有 native/profile/梯度，也没有新增模型网格或神经实验。

## 1. 固定范围与探索 filtration

固定生成器、encoder、初态 law、emission/target 条件 law、actor 无关的 STOP 边界和确定 flow 计划。只有 actor 参数 φ 可变；每次原策略提案在共同合法支持上有 score `s_j=∇φ log πφ(A_j|state_j)`。假定既有完整树 score identity 的微分交换条件成立，且 `‖s_j‖≤B`。

将一次完整 recursive query 的 actor 提案按其实际深度优先执行次序编号。每次动作之前，已发生的父状态、先前失败 child、固定重试 coin、目前调用栈和全部先前创新都纳入 filtration。某次提案是否会开始是可预测的；执行时仍从原 π 抽动作，故

\[
E[s_j\mid\mathcal F_{j-1},\ j\le T]=0,
\]

其中 T 是该次 query 的全部原 K/actor 提案数。条件环境/terminal coin 在动作之后可以影响后续 T，但不改变该条件均值。此处使用原 query law，**不是**已条件化成功后的 law。

把尚未发生或已经停止后的项置零，即 `I_j s_j`，其中提案开始指示 `I_j` 对提案前的信息可测。在有限 `T∧n` 上，score martingale 的交叉项为零。如果 `E T<∞`，尾部二阶矩不超过 `B²E[(T−n)_+]→0`，因此给出 L² 收敛。完整树 `S=Σ_(j≤T)s_j` 满足

\[
E S=0,\qquad E\|S\|^2
=E\sum_{j\le T}\|s_j\|^2
\le B^2 E T.
\tag{1}
\]

这包含本树内所有失败子查询，不能只对最后成功 spine 求和。完整根查询之间的重试属于另一个层次。

## 2. 成功筛选与全局 data root

设本次 query 的结果为 A∈{0,1}、成功率 C。既有一阶身份是 `E[A S]=∇C`。在原根独立重复完整 query 直到成功，只返回最后一棵成功树的 `G=−S`，所以仍有 `E G=−∇C/C=∇logU`。由式 (1)，

\[
\boxed{E\|G\|^2=E[A\|S\|^2]/C
\le B^2 E T/C.}
\tag{2}
\]

对于归一化 flow `i=1−β`、β∈(0,1]、terminal reciprocal `[1/2,1]`，既有更强成本界是 `E T≤2H C`，因此

\[
\boxed{E\|G\|^2\le2HB^2.}
\tag{3}
\]

若再限定恰好 H 层、共同常数 β、terminal `[1,g_max]`，新的深度包络给 `E T/C≤S_H=Σ_(d=0)^(H−1)[1+β^d(g_max−1)]`，可进一步使用 `B²S_H`。

全局 data-root 每次重新抽原类 x∼p_x 及完整 query，直到成功；其接受质量为 `p_x C_x/q_*`。成功树必须取自这次已接受 class-query，不能夹入此前失败的完整 data roots。相同计算直接得到

\[
E\|G_*\|^2\le\frac{B^2\sum_xp_x E[T_x]}{q_*}\le2HB^2.
\]

所有失败完整 roots 仍完整计费和留存。这里没有再执行 fresh 外部 tilted path；如果原研究已经执行了它，其实际费用不能在回顾分析中删除。

## 3. 总 primitive cap 与使用边界

对 global root-only 后端，W 包含 class draw/encode 和整个查询树的所有 proposal、terminal primitive。使用一般 β 附录的 `a_n`，`n=H+1`，令 `c` 是全部合法状态上 `1−β` 的共同上界，

\[
a_n=2n^2+4c\,n(n+1)\bigl((2n+1)/3-1/2\bigr),\qquad
L_n=a_n+8n^2+16n+6.
\]

既有与成功相关的 renewal 给 `E W²≤L_n`。fixed-half 时 `c=1/2`，还原原来的三次多项式。预登记最多 R 个 primitive，未得到完整成功 root 时返回整零，则

\[
E\|G_R\|^2\le2HB^2,\qquad
\|E G_R-\nabla\log U_*\|\le B\sqrt{2HL_n}/R.
\tag{4}
\]

有 `S_H` 界时可将 2H 替为 S_H。该 cap 与目前“global root 后还执行 fresh outer”的 cap 是不同后端；不能在原协议中悄悄替换。全 primitive cap 也不一般对应某个 scalar 截断目标。

本改进仍然**没有统一方差支配**。当 `G_terminal≡1`、两动作各半、共同 logit score 为 ±1/2 时，一次 recursive query 总是一条 H 步物理路径，成功树梯度真实均值为零、方差 H/4。fixed-half fresh-outer 方法在同一模型的方差是 `(1−2^(−H))/4`，但它做了更多前瞻查询。β=1 时，完整根后端则避免通用 fresh-lookahead 的额外查询。应比较同目标、同真实费用及实际方差，不能只看哪个绝对上界较小。

如果训练完整 MLP，则式 (1) 的精确条件 Fisher 和仍成立，但不能直接套一个尚未证明的 uniform B；需要整个**分叉探索树**的占用加权 score 二阶矩。单条物理 episode 的 feature-moment 界不自动覆盖自适应重试树。若同时训练 generator/encoder/utility，动作 score 不再是完整导数，本文不处理遗漏的直接项。

当前 catalog 的 inner policy packet 虽保存了解析 last-layer score，但其封存梯度只用 outer-live token。任何复用已存树的 root-only 后处理必须另行声明成功根的完整后代集合、预算停止规则、数据复用和费用，不能改写已封存结果或称为独立新样本。

## 4. 最小精确复核

`successful_query_martingale_reference.py` 只读取已发布 `recursive_bernoulli_actor_reference.py` 及其完整精确结果，先验证两者原 SHA，再用 Fraction 检查其中既有 36 个模型的成功树二阶矩满足式 (2)–(3)。它不重跑或扩展原模型网格。原 fixture 的两个 score 方向有固定导数绝对值 `1/10,1/12`，两个动作的概率都至少 `1/5`，故共同 `B²=(1/100+1/144)/(1/5)²=61/144`。验证还直接给出常数终端两动作例的 exact 方差，显示二阶上界改良不等于算法统一支配。所有值用可逆十六进制有理数保存，无随机、Torch、模型、训练或 provider 调用。

# 固定 half、有限深度 global sampler 的 primitive 尾界

本文是既有 global-data-root 加 fresh-outer 算法的成本与截断偏差改良，不是新算法或新 native 资格。它适用于当前声明的 fixed-half、H=2、共享 R=64 primitive 上限；不修改冻结科学源、不增加模型或查询人口。所有随机论证针对理想独立创新 law，有限 PRNG、浮点梯度误差和实际运行失败另行核查。

## 1. 范围、计数与待支配算法

固定 encoder、生成器、actor 参数、外生类质量以及合法条件 leaf law。每个 terminal query 返回 Bernoulli(X)，其中逐样本 `X∈[1/2,1]`；生成媒体与 posterior target 的工作完整包含在该 leaf 调用中。内容深度恰为 H，内部 flow 为 `i=β=1/2`，没有额外提前 STOP。global data root 为零流 harmonic 聚合。

primitive 计数为：每次公开类抽取与初始化算 1；每次原内容 proposal 算 1；每个完整 terminal query 算 1。控制 coin、拷贝、媒体文件、CPU 墙钟等实际费用仍必须完整计量；一个 primitive 并不代表相同物理工作量。

内部条件 query 的逻辑为：在非终端节点提案一个 child 并完整查询；child 成功则返回 1；child 失败后以概率 1/2 返回 0，否则在原父状态 fresh 重试。global root 独立抽类并查询，直到返回 1。此已接受内部 future 被丢弃，然后在原初态运行 fresh outer。每个 outer 行虽然有 race/alive 两 phase，但无论 phase 如何，第一次 child-query 成功时该行都会结束：race 时 kill，alive 时返回一条原 child edge。

## 2. 单棵 query 的路径级支配

按逻辑调用树的地址预先安排独立的潜在 proposal、leaf uniform 和 fair failure-stop coin，而不是要求两个程序消耗同一个顺序 PRNG 流。完整地址包括每个祖先的第几次重试。实际状态、target、媒体可依赖已发生历史；它们只决定该 leaf 的 X。将所有潜在 leaf 的 X 同时降低为 1/2，并保留对应 uniform 和内部 failure-stop coin，得到一个无需模型状态的最坏结构树。

令一次深度 h query 的实际返回与成本为 `(B_h,W_h)`，最坏结构为 `(B_h^*,W_h^*)`。有逐路径归纳

\[
B_h\ge B_h^*,\qquad W_h\le W_h^*.
\tag{1}
\]

基底 h=0 的成本均为 1，且 `1{U≤X}≥1{U≤1/2}`。归纳步比较同一父节点上的第 j 次 child：若两 child 都失败，使用同一 failure-stop coin，故同时终止或同时重试；若最坏 child 成功，实际 child 必成功；若实际 child 成功而最坏 child 失败，实际已经结束，最坏程序还须完成该 child 或继续额外工作。逐次调用的成本归纳给出 (1)，无需认为成本与返回 bit 独立。

对于真实程序可能永远不执行的潜在分支，可任意补充满足 X 范围的条件 law。构造只使用新鲜独立潜在创新；它没有把不同输入的模型状态或真实执行痕迹伪称为相同。

## 3. 最坏结构的联合 PGF

设

\[
S_h(z)=E[z^{W_h^*};B_h^*=1],\qquad
F_h(z)=E[z^{W_h^*};B_h^*=0],\quad 0\le z\le1.
\]

初值 `S_0(z)=F_0(z)=z/2`。一次父提案增加 1 primitive，失败 child 后的一半继续同一原状态，因此

\[
S_h(z)=\frac{zS_{h-1}(z)}{1-zF_{h-1}(z)/2},\qquad
F_h(z)=\frac{zF_{h-1}(z)/2}{1-zF_{h-1}(z)/2}.
\tag{2}
\]

将完整 child query 重复到首次成功，且每次再付 1 个 proposal 或 class-draw primitive，所需成本 PGF 是

\[
R_h(z)=\frac{zS_h(z)}{1-zF_h(z)}.
\tag{3}
\]

这利用返回 bit 与成本的**联合** PGF，不把一次尝试的平均成本乘上一个被错误假定独立的几何次数。

## 4. Global root 加完整 fresh outer

global root 的实际成功不晚于对应最坏 query 首次成功，所有已执行尝试的成本也不大于最坏尝试，所以根阶段由 `R_H` 支配。

在 outer 阶段先忽略 auxiliary kill，强制走完 H 行。这只会增加工作；原 race 在第一次 child-query 成功即终止行，因此每行的工作都由相应的 `R_(h−1)` 支配。在任意已发生历史与 accepted child state 后，最坏结构 law 都只依赖剩余深度。每一行使用独立 fresh 潜在 tape；global root 所用的 future 也不与 outer 复用。故可以构造相互独立的最坏阶段，使完整实际成本 W 满足

\[
W\le W^*,\qquad
E[z^{W^*}]=D_H(z):=\prod_{h=0}^{H}R_h(z).
\tag{4}
\]

注意 `D_H` 是**支配变量**的分布，不是实际成本分布；不能据此填写实际执行账本。fresh-outer 条件是乘积 PGF 的依据之一。共享已接受内部 future、非独立重试或另一个 β schedule 需要新的证明。

H=2 时 (2)–(4) 化为

\[
\boxed{D_2(z)=\frac{8z^9}
{(2-z^2)(4-z^2-z^3)(8-2z^2-z^3-z^4)}.}
\tag{5}
\]

这里 `D_2(1)=1`，且 `E W^*=D_2'(1)=65/4`。最坏变量最小值为 9；实际算法可能因 outer kill 更早结束，这不影响支配。

## 5. R=64 的精确尾与梯度偏差

令 `d_n=[z^n]D_2(z)`，则

\[
P(W>64)\le P(W^*>64)=1-\sum_{n=0}^{64}d_n=:\tau_{64}.
\tag{6}
\]

参考实现只计算该一个有理 PGF 的前 65 项：一条路径从 (2)–(4) 的形式幂级数递推计算；另一条路径直接用式 (5) 的整数分母系数递推。两者逐项 Fraction 相同，并校验非负性、最小支持、归一化和均值。它不采样任何树或媒体，不新增 finite-model 网格。

若末层 actor 的单 edge score 范数不超过 B，完整 outer 仅返回最多 H 条 edge，所以 `‖G‖≤HB`。原共享 primitive-cap 语义是未得到完整结果时整份归零，故耦合无限算法有 `G_64=G·1{W≤64}`，从而

\[
\boxed{\|E G_{64}-\nabla_\phi\log U_*\|\le2B\tau_{64}.}
\tag{7}
\]

当前末层理想 score 的 tanh hidden 宽 32，因而欧氏联合 weight/bias 范数可取 `B=√(2(32+1))=√66`。式 (7) 给 `2√66·τ_64`，也可使用精确有理上界 `√66<65/8` 得 `65τ_64/4`。有限 autograd 与解析 score 的一次 tolerance 检验不等于所有机器运算的 uniform 误差证书；本文没有将其并入理想界。

该界不证明截断梯度来自某个 scalar 目标，也不保证同 optimum 或有效训练。普通 callback/数值失败、墙钟超时、UNKNOWN 或缺失 artifact 不属于 `{W>64}` 事件，不能筛掉、改写为零梯度或借式 (7) 宣称完整资格。正确 conditional target/feedback law 仍是原无偏极限梯度身份的前提；成本支配本身不能替代这个前提。

实际纯 Fraction 结果为 `τ_64 = 0xdc957ecbeb / 0x100000000000000 ≈ 1.3147828937284944×10⁻⁵`。因此理想末层联合梯度的有理上界 `65τ_64/4 ≈ 2.1365222023088035×10⁻⁴`。完整 65 项、两条递推的一致性和原执行 receipt 位于 `FIXED_HALF_PRIMITIVE_TAIL_RESULTS.json` 与 `fixed_half_primitive_tail_run_v1/`；小数仅供显示，断言使用精确 Fraction。

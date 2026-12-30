# R353：对真实初始参数的独立区间基线

状态：SOURCE_ONLY。本文不包含新的模型、区间、求根、控制求解或训练执行。

## 1. 本次要回答的问题

R350 比较同一实数半径上的 joint 与 omitted-denominator 提案。即便 joint 的最优值严格高于 omitted，也不能推出它高于原始参数 θ₀。R353 单独包围 θ₀ 的最优值，并把全部旧提案逐一与它相减。没有新控制搜索、没有依据结果选择半径、没有参数采用。

固定 seeds 为 34101、34102；公共 context 为 public_0、public_1、public_2、public_3。前两个组成原 train split，后两个组成已经观察过的 eval split。每个 split 的权重固定为 1/2、1/2。本次不是新的独立留出试验。

## 2. 初态的对象与准入

每个 seed 的 8 份原始提案必须给出逐 word 相同的 80 个 `initial_parameter_words`，并各自接合其原 JSON 和 640 字节 endpoint 文件。两 seed 共 16 份全部保留。不能从某一较优提案另选初态，也不能用舍入后的向量减法反推初态。

令 B(w) 为有限 binary64 word 的精确实数解释。唯一初始目标是

\[
\theta_{0,s}=(B(w_{s,1}),\ldots,B(w_{s,80})). \tag{1}
\]

直接初态不是正半径径向对象。本实现新建带私有构造 token 的 `InitialPoint`，只从完整八提案准入返回；不调用 `build_radial`，不构造假的 `RadialRay`，不修改原 token 校验。每个点绑定原始 `Work`、seed、完整 word 向量和预定四个公共观察。每个 context 只消费一次 NN 返回和一次控制评价；失败污染该点与全局工作块。

将 (1) 按原 P160 网格向外包围。若某个极小 word 不能正好落在 P160 格上，使用包含该精确实数的区间，并不把它舍入成另一个实数点。区间内所有参数不必等于 θ₀；只需 θ₀ 被完整包含。

## 3. 同一个实数 encoder

原六参数块的顺序为 trunk.weight(6,3)、trunk.bias(6)、z_head.weight(4,6)、z_head.bias(4)、alpha_head.weight(4,6)、alpha_head.bias(4)，合计 80 坐标。对三个公共观察 word 的实数解释 x，目标仍为

\[
 h=\tanh(W_tx+b_t),\quad z=\tfrac12\sigma(W_zh+b_z),\quad
 \alpha=\frac{c+2c\,\sigma(W_\alpha h+b_\alpha)}{3/2}, \tag{2}
\]

其中 c=3602879701896397/2⁵⁴，正好是原源码 binary64 `0.2`；2c 正好是原 `0.4`。不把它们改写成精确 1/5、2/5。线性层、tanh、sigmoid 直接复用原 `radial_network` 私有算术函数，十个父科学模块完整原字不变。

由区间包含性与激活单调性，返回的四维 z、α 区间包含 (2) 在 (1) 的实数值。context ID、split、目标和 seed 不作为 NN 输入；它们仅绑定固定记录与环境。此实数扩展不是对 Torch 各中间步骤舍入结果的同一性主张。

## 4. 固定控制与五个中心

每个 seed/context 唯一选取原 `joint/radius_power=3` 的完整旧 solve 和 case；保存其 20 维控制 q 及四个 late、一个 outer 中心。此规则在新数值调用前冻结。旧中心只作残差包围中心，旧控制只作可行比较点。二者均不要求在 θ₀ 处最优。

`evaluate_saved_intervals` 原字复用，并重新检查完整环境、四维初态/α 盒、所有严格事件边际、αL<log 2、精确非负控制与四个 carry 预算。各中心的隐式方程 H(v)=rhs 使用原

\[
 H'(v)\ge c_H=a-b>0,\qquad
 |v-v_c|\le |H(v_c)-rhs|/c_H. \tag{3}
\]

这里的 rhs 按 θ₀ 新区间计算；绝不把旧 radial root 直接当成初态 root。共声明 8 次新区间 NN、8 次 saved-forward、40 个残差中心根包围。没有二分求根或控制求解。若任何域/配额失败则停止；不换中心、q、精度或账户。异常前未返回的 core 局部 root_records 不可补造，只有外层输入、Work 和已返回结果前缀保证留存。

## 5. 初态完整最优值区间

对同一固定环境的完整可行域

\[
 K=\{(x,y_1,\ldots,y_4):x,y_j\ge0,\ \mathbf1^Tx+\mathbf1^Ty_j\le1\}, \tag{4}
\]

令 F₀(q) 为 θ₀ 实数 encoder 诱导的原 NDU 值。上述原域检查与父证明保证 F₀ 对 q 凹，真实全梯度 g 被同次区间 forward 包围。完整支持函数是

\[
 \sigma_K(g)=\max\{\max_i g_{x_i},\ \sum_{j=1}^4\max(0,\max_i g_{y_{ji}})\}. \tag{5}
\]

式 (5) 含全部 20 坐标。它不是选定方向的增益，也不是某个活动集的局部残差。对固定可行 q 和任意 q*∈argmax_K F₀，凹性给出

\[
 0\le F₀(q*)-F₀(q)\le g(q)^T(q*-q)
 \le\Gamma_0(q):=\sigma_K(g(q))-g(q)^Tq. \tag{6}
\]

若原区间核返回 F₀(q)∈[l₀,u₀]、Γ₀(q)∈[g_l,g_u] 且 g_l≥0，则

\[
 V^*_0\in I_0=[l₀,u₀+g_u]. \tag{7}
\]

这里不需要强凹常数、距最优点估计或 q 在初态处接近最优的先验。宽 gap 只会使结果未决，不能由此追加求解。

## 6. 只读旧结果与所有新差值

R350 的完整 921536 字节归档、317352 字节 RESULT、64 个完整 case、原输入 pins、同次 NN/forward 绑定和全支持间隙逐件接合。父归档 whole hash 固定；旧数值调用一个也不重放。旧提案 p 的最优值区间记为 I_p=[l_p,u_p]，其中 u_p 仍含其旧完整 support gap。

对相同 seed/context，真实模型最优值差满足

\[
 V^*_p-V^*_0\in[l_p-(u₀+g_u),\ u_p-l₀]. \tag{8}
\]

64 个 context 差值全部保留，不因臂、半径、符号或宽度删除。每个提案与 split 的两项等权平均满足

\[
 \tfrac12\sum_{c\in split}(V^*_{p,c}-V^*_{0,c})
 \in\left[\tfrac12\sum L_{p,c},\tfrac12\sum U_{p,c}\right]. \tag{9}
\]

实现直接对 P160 整数端点相加，并把分母改为 2¹⁶¹；不经 binary64 均值。共 32 个 split 差值。

若下端>0，记录 `strict_proposal_higher`；若上端<0，记录 `strict_initial_higher`；只有两端同时等于0才记 `exact_tie`，其余记 `unresolved`，另显式记录是否包含0。不同界之间的依赖不会破坏确定性区间加减；但这不提供新的统计独立性。

## 7. 范围、首错和预算

两 seed 各使用一个原始 `Work`，每块最多 2,000,000 显式 hit，总计最多 4,000,000；4096-bit 与 P160 均不改。共享绝对 480 秒科学截止，第一块正常完成且落盘后才可创建第二块。任何错误/触帽停止全菜单，不能更换 Work 续同块。准备/JSON/hash/IO 另记实际字节和期限，不声称 Work 覆盖每条 Python bigint 指令。

父失败、所有负/零/未决和新失败前缀均保留。完整执行成功仅说明预定计算与接合完成，不要求正收益。`adopt=false`；物理时间/费用未标定；没有证明实际部署控制器收益、真实世界 law、训练因果性或新的泛化。本文及当前源均未执行新科学入口。

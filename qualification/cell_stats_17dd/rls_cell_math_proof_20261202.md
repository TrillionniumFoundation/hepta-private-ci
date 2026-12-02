# Hepta 固定特征在线学习：可合并性、时钟与缓存的数学闭环

## 已实际核对的代码和实验

推导所核对的源码快照：HEAD `976a066054d7ced46319d8a3d60373b250a46859`。以下先描述该快照；后续独立原型和原生验证见本目录 README。已与 `audit_hepta` 协调，未修改它负责的工作树。

- `cell_head_ridge.rs` 的 `fit_with_objective` 实现 **SUM** 平方误差加 parent ridge，含 bias 正则；最多 256 行、64 个非 bias 特征；action/value 输出训练，uncertainty 保持冻结。
- `cell_head_ridge_solver.rs` 是 FP64 缩放、Cholesky、残差/条件诊断，然后在 fitter 中 Q24 舍入。它不是递归 RLS，也没有跨 Cell 充分统计量合并。
- `cell_readout_learner.rs` 是另一个逐坐标对角模型的 Q24 闭式更新，不等同于 dense-head ridge。
- `cell_head_retention.rs` 的 anchor 标签来自 parent **实际整数推理输出**，不是任意调用方标签。
- `shared_encoder.rs` 区分静态 feature-space digest 和 generation；其 runtime feature-space digest 绑定 encoder/tokenizer/preprocessor/normalization/quantization/维度，源码注释明确 private head/dynamics/calibration 变化不自动改变静态基础特征空间。
- `cell_edge.rs` 的增强特征为 `[基础特征; ReLU(固定上游 head 的实际 action logits)]`，其 digest 额外绑定 upstream artifact 和 base generation。

实际运行脚本：本目录 `rls_cell_math_check.py`。
结果：本目录 `rls_cell_math_results.json`。
命令：`OPENBLAS_NUM_THREADS=1 python rls_cell_math_check.py --output rls_cell_math_results.json`。
16 个随机种子、137 样本、6 个含 bias 特征、3 输出、4 个不均匀非IID分片、每种子3种RLS顺序；计算约0.092秒。batch/merge最大差 `2.78e-16`，batch/RLS最大差 `6.31e-16`。这是数值验证，不是解析证明的替代，也不是模型质量实验。

## 1. 精确目标与充分统计量

将 affine bias 并入 `z=[φ(x);1]∈R^p`，`W∈R^(k×p)`，目标 `y∈R^k`。先验矩阵 `Λ≻0`，parent `Wp`。预先固定非负样本权重 `a_i`，定义

\[
J(W)=\sum_{i\in D}a_i\|Wz_i-y_i\|_2^2+
\operatorname{tr}((W-W_p)\Lambda(W-W_p)^T).
\]

令

\[
S=\sum_i a_i z_i z_i^T,\quad T=\sum_i a_i y_i z_i^T,
\quad H=\Lambda+S,\quad B=W_p\Lambda+T.
\]

展开平方并对 W 求导得 `∇J=2(WH−B)`。因为 `Λ≻0` 且 `a_i≥0`，H 正定，唯一最小值为

\[
W_*=BH^{-1},\qquad W_*-W_p=(T-W_pS)H^{-1}.
\]

严格凸性证明不需要数据 IID、随机抽样、教师相同或用户同分布。那些条件关系到泛化与统计效率，不关系到给定有限数据二次目标的代数恒等式。若权重、特征、路由、目标随着待优化 W 改变，此处只证明冻结它们的一个条件子问题，不能推出原来的联合非线性问题最优。

实现应求解 `WH=B`，而不是仅为获得 W 显式形成逆矩阵。下述 P 用于说明 RLS 与合并性质。

## 2. 跨 Cell 合并定理与必要协议条件

把事件集合 D 划分为互不重叠的 `D_c`。每个 Cell 发送 **不含先验** 的 `S_c,T_c`。则

\[
H=\Lambda+\sum_c S_c,\qquad B=W_p\Lambda+\sum_c T_c
\]

与集中读取全部样本完全相同。相同目标下可任意分片、任意合并树、任意顺序，实数算术结果相同。

如果客户端已经各自加入同一个先验 `H0,B0`，则其 posterior 为 `H_c=H0+S_c, B_c=B0+T_c`。正确公式是

\[
H=\sum_c H_c-(C-1)H_0,\qquad
B=\sum_c B_c-(C-1)B_0.
\]

这里 H0 可以包含旧训练数据和共同 anchor，不仅是 `λI`。共享历史也必须只计一次。

必须绑定的协议语义：

1. 同一基准模型/parent、同一 feature ABI、输出/action schema、单位、量化、bias约定、mask和正则定义。
2. 同一冻结的目标生成规则；若 target 是 continuation/Bellman bootstrap，需要绑定生成它的 parent 和 horizon。上述闭式最小值不等于 Bellman 固定点或策略最优。
3. 样本事件身份、数据 lineage、权重、时间戳/时钟和遗忘规则一致。
4. 统计块互斥，或有可验证交集并减去交集统计。只提供 S,T 不能一般恢复哪些事件重叠。
5. 在浮点实现下定义容差、稳定性和量化规则；实数恒等式不保证任意归约顺序的逐bit一致。

**同 parent 是常规 fork-merge 协议的充分条件，而不是所有可能数学构造的绝对必要条件。** 如果客户端保留纯数据 `S_c,T_c`，且它们的 z/y 仍是同一语义，协调者可以选择新的先验。若只有 posterior 且先验已知，也可先去除各自先验再加入唯一新先验。但如果旧 parent 改变了 feature、目标或 anchor 标签，不能只改 parent 字段后宣称兼容。

### Parent-output anchoring 的细节

源码 anchor 标签为 `ŷ_j=Q24Eval(Wp,z_j)`。把共享 anchors 视为固定基准：

\[
H_0=\Lambda+\mu\sum_jz_jz_j^T,\qquad
B_0=W_p\Lambda+\mu\sum_j\hat y_jz_j^T.
\]

整数 truncation 使 `ŷ_j` 一般不精确等于实数 `Wp z_j`，所以一般 **不能把 B0 重建为 Wp H0**。需要保存 H0 和 B0 两者。anchors 若每个客户端复制一份，则合并时仅计一次；如果它们是各自不同的真实约束，则作为不同贡献计入。现有单次 batch fitter 正确地显式加入每条 anchor；这里是未来持久化/合并时的条件。

## 3. 错误合并的最小反例

标量，`λ=1,Wp=0`。Cell A 只有 `(z=1,y=1)`，Cell B 只有 `(z=2,y=0)`。两个客户端样本数相同。

| 计算 | 结果 |
|---|---:|
| A 本地最优 | 1/2 |
| B 本地最优 | 0 |
| 正确合并 | 1/(1+1+4)=1/6 |
| 等样本数平均 delta | 1/4 |
| 直接相加 delta | 1/2 |
| posterior 直接相加，重复加入 ridge | 1/7 |
| 正确 pooled P=H^-1 | 1/6 |
| 平均本地 P | (1/2+1/5)/2=0.35 |

一般地，若 `P_c=H_c^-1`，正确公式是

\[
P=\left[\sum_cP_c^{-1}-(C-1)H_0\right]^{-1}.
\]

若 `Δ_c=W_c−W0` 且 `B0=W0H0`，正确 curvature 加权关系是

\[
\Delta=\left(\sum_c\Delta_cH_c\right)H^{-1}.
\]

这解释为什么仅凭 delta 和样本数不能一般恢复全局解。推荐传纯数据矩而非用“平均 P”近似。

### 当前 repeated parent ridge 不是累计 RLS

先验0、ridge1，依次拟合 `(z=1,y=1)` 和 `(z=1,y=3)`。如果每批把上一批 W 当 parent 但重置 curvature 为1：先得到0.5，再得到1.75；反序得到1.25。集中全部数据得到4/3。这个算法可以被定义成有意的 proximal 更新，但不能称为与全部历史等价的 RLS。要做到累计等价必须保留 H/B 或 P/W，而不只是权重。

## 4. RLS 与 batch equivalence 的证明

对一个新样本 `(z,y,a)`，`a≥0`。设当前 `P=H^-1,W=BP`：

\[
g=\frac{aPz}{1+az^TPz},\quad
P'=P-gz^TP,\quad
W'=W+(y-Wz)g^T.
\]

Sherman–Morrison 给出 `P'=(H+azz^T)^-1`。将 `B'=B+ayz^T` 展开 `B'P'`，约去项后得到上述 W'，故每次更新与扩充后的 batch 解相同。归纳得到任意样本顺序的精确等价。

数值注意：递推浮点 P 可能逐渐失去对称性/正定性；此次小实验没有证明无限更新稳定。生产方案优先 square-root/Cholesky 更新，或保留 H/B 并定期重新分解，明确 residual/condition 检查；当前仓库 Cholesky 与 reject gates 可以保留为批量校准基线。量化后的 W 不应反过来覆盖浮点累计状态，否则又丢失 exact batch 关系。

## 5. 权重、非IID和轨迹重复

同样的数据，SUM、全局MEAN、每用户MEAN是不同目标。例：A用户1行 target0，B用户3行 target2，全部 z=1、ridge1。按样本SUM解1.2；每用户先求平均再相加解2/3；全局MEAN且ridge仍1解0.75。若要把 SUM 改成 MEAN 而保留解，ridge必须同时除以总权重/样本数。

非IID不破坏代数合并。但“每个用户同等影响”需要预先定义 `a_i=β_user/n_user` 或其他质量权重。用户样本数改变时，旧样本权重也可能改变；若只保存一个全局总矩，通常无法重新归一化每个用户，需要按用户/可回退分块保存矩。

重复同一事件会改变目标：`z=y=1,λ=1`，一次解1/2，两次解2/3。数值完全相同但来自两次独立观测的事件可以合法计两次；不能把所有相同 input_digest 都当作攻击。因此去重必须依赖带来源的 canonical event/trajectory-step identity、授权/lineage及重放规则，而不是仅靠特征相等。

当前 `validate_samples` 拒绝重复 `row_id`，`source_digest` 非零但为调用方声明；holdout还拒绝训练 input_digest。它不提供跨用户轨迹来源真实性或跨批去重保证。应保持数学输入验证和外层真实性验证的边界。

延迟奖励/标签更正：同一事件 y 从 y_old 改成 y_new、特征和权重不变时，只需 `T += a(y_new−y_old)z^T`，S不变；这是替换，不是追加新事件。若权重同时变化，则 S/T 都需要先撤销旧项再加新项。需要保留相关事件或可认证增量，不能仅有不可逆总矩。

## 6. 遗忘因子必须与共同时间语义一致

定义事件时间 τ_i、统一参考时间 t、半衰期 h：

\[
a_i(t)=a_i^0\,2^{-(t-\tau_i)/h}.
\]

客户端统计的参考时间为 t_c 时，聚合到 t 要先乘 `γ_c=2^{-(t−t_c)/h}`，再合并 **数据矩** S/T。同一时间轴、时区/单位、允许的延迟与未来时间规则必须绑定。按客户端更新次数衰减和按真实事件时间衰减，在活跃度不同的客户端一般不等价。

如果 parent ridge/anchors 保持不衰减，令固定基准 H0/B0，则前进一段时间 γ 后加入新数据的正确递推是

\[
H'=\gamma H+(1-\gamma)H_0+S_{new},\qquad
B'=\gamma B+(1-\gamma)B_0+T_{new}.
\]

经典直接 `H'=γH+S_new` 对应连先验也一起衰减的**另一个目标**；它不是普遍错误，但不能声称实现固定parent ridge。

反例：两事件时间0/10，z均1，y为1/3，半衰期10，在t=10评价，ridge1固定。正确权重是0.5/1，正确解1.4。未把两个client参考时间对齐得4/3；衰减整个H（连ridge）则得1.75。脚本验证上述固定基准递推恰得1.4。

迟到事件可以按它的事件时间折算到当前t后加权，不必倒放全部历史；但如果目标采用“反馈到达时间”而非“行为发生时间”，需明确这就是不同任务语义。

## 7. 缓存失效与允许的坐标变换

### 任意已知线性映射允许运输数据矩

若对所有相关输入都能证明 `z'=Mz`，则无论M是否可逆，都有

\[
S'=MSM^T,\quad T'=TM^T.
\]

已知矩形映射也能运输数据统计；不可逆降维会改变可表达函数集合，不能声称原模型行为完全保留。新增坐标如果是旧坐标的已知线性组合也可处理，但使用新 `λI` 会定义新的正则/参数化问题。

### 可逆变换保持原问题，需要同时变换先验

若M为方阵可逆，令 `W'=WM^-1,Wp'=WpM^-1`。要保持原目标必须令

\[
\Lambda'=M\Lambda M^T,\quad H'=MHM^T,\quad B'=BM^T,
\quad P'=M^{-T}PM^{-1}.
\]

于是 `W'z'=Wz`，最优解和预测一致。一般缩放或归一化后仍使用原 `λI` 会改变目标；只有正交坐标变换保持等强度各向同性ridge。脚本的非正交例中，正确变换预测差4.44e-16；错误保持各向同性ridge导致最大预测差0.1252。

affine变换 `φ'=Mφ+c` 通过增广矩阵 `[[M,c],[0,1]]` 处理。当前代码正则化bias，因此平移特征也需要变换完整prior，而不只是调整bias。

### 非线性新特征一般不能从旧二阶矩恢复

令 dataset A 的x为 `[-2,1,1]`，B为 `[-1,-1,2]`，y全1。二者旧含bias Gram都是 `[[6,0],[0,3]]`，RHS都是 `[0,3]`。但新增 `ReLU(x)` 的平方和分别是2和4，增强Gram不同。由同一输入统计不能唯一产生两个不同正确输出，因此不存在只用旧Gram/RHS计算一般新ReLU统计的算法。

这直接适用于 `cell_edge.rs`。**基础encoder未变，则逐行基础φ缓存仍有效；上游head或ReLU边改变，则增强edge feature需要重新生成。** 保留经过owner认证的基础φ后，只需重新计算轻量head/ReLU与新统计，无须重复运行昂贵基础encoder。若只存总Gram，则这项增量优化一般做不到。

例外：已证明的全局线性关系（如正比例缩放满足ReLU(cu)=cReLU(u),c>0），或缓存覆盖的数据上有逐行、可验证不变的门控模式，并存有足够的分区矩，可能允许局部运输；未经这种证明不能复用。

### 缓存有效性的精确划分

| 改变 | 基础逐行φ | 基础Gram/RHS | 增强ReLU缓存 | 其他必要动作 |
|---|---|---|---|---|
| 仅readout W变，z/y规则不变 | 可复用 | 可复用 | 若该W是上游则失效 | 新artifact/generation仍需owner重新认证 |
| 输出target更正 | 可复用 | S有效，T更新 | 取决于是否改upstream | 撤旧标签增量，保留事件identity |
| tokenizer/preprocessor/encoder/量化语义变 | 通常失效 | 通常失效 | 失效 | 重新编码或证明精确映射 |
| 已知线性z'=Mz | 可运输 | 可按公式运输 | 仅若关系涵盖整个增强map | 同步prior/ABI/quantization |
| 静态φ不依赖的私有dynamics参数变 | 可复用 | 若y不变则可复用 | 依赖链逐项判断 | 动态state与bootstrap target可能失效 |
| state生成依赖的drift/reset/time pooling变 | 历史state特征通常失效 | 通常失效 | 通常失效 | 重放历史或提供状态共轭变换证明 |

不能笼统说“任何dynamics改变都使encoder缓存失效”；应按实际依赖关系判断。当前源码的 static shared feature identity 已刻意避免无关head/dynamics变动拆分feature空间。反之，如果feature实际含动态state而digest没有绑定它，则是未绑定依赖风险。

## 8. Q24、有限精度和可证明范围

令 `Q=2^24`，每个参数由实数最优W*四舍五入到Q24，误差每项≤1/(2Q)。无clipping、overflow且输入为固定Q24时，源码一次总和truncation给每输出

\[
|\hat f(z)-W_*z|\le\frac{\|z\|_1}{2Q}+\frac1Q.
\]

由于∇J(W*)=0，真实二次目标增加量精确为

\[
J(W_*+E)-J(W_*)=\operatorname{tr}(EHE^T)
\le\lambda_{max}(H)\frac{kp}{4Q^2}.
\]

上述两条是对**精确实数最优解 W***直接舍入的条件定理。脚本实际使用 NumPy FP64 解作为 reference，观测相对该 reference 的最大预测差2.40e-7，最大实际/逐行舍入上界比例0.6192；舍入扰动的二次形式6.69e-13，小于其谱上界3.57e-12。脚本并未用区间算术认证 reference 等于 W*，故该二次形式不能直接称为相对真实最优解的完整目标增加量。

### 实现还必须计入 FP64 求解和矩构建误差

令实际求解得到的系数为 `W̃`，`Δ=W̃−W*`，最终 Q24 舍入误差为 `E_q`。则相对真实最优解的可靠条件式为

\[
|\hat f(z)-W_*z|\le
\left(\|\Delta\|_{\max}+\frac1{2Q}\right)\|z\|_1+\frac1Q,
\]

\[
J(W_*+\Delta+E_q)-J(W_*)\le
\lambda_{max}(H)\left(\|\Delta\|_F+\frac{\sqrt{kp}}{2Q}\right)^2.
\]

设精确目标矩为 H/B，实际 FP64 构建值为 `H̃=H+δH,B̃=B+δB`，把 `R=B̃−W̃H̃` 定义为真实算术残差。直接展开有

\[
\Delta H=-R+\delta B-\widetilde W\delta H,
\quad
\|\Delta\|_F\le
\frac{\|R\|_F+\|\delta B\|_F+
\|\widetilde W\|_F\|\delta H\|_2}{\lambda_{min}(H)}.
\]

这清楚区分数据矩的构建/转换误差和线性求解残差。Q48 i128 统计去除了合并归约误差，但转 FP64、加先验、缩放、求解仍产生误差。源码 residual 与 condition_estimate 用 FP64 计算，注释明确不是 interval certificate；因此它们能用于数值拒绝诊断，不能未经舍入误差包络就代入上述精确界，宣称实现已经获得严格最优误差证书。源码 trust-region/parameter-range gate也不求解带盒约束二次问题；它只拒绝超界候选。

这也给候选排序一个局部判断：若实数logit前两名间隔大于两类各自误差上界之和，则量化不会改变该输入的argmax；低于界时必须运行实际Q24内核，不得由FP64拟合分数推断行动一致。

实数坐标等价不自动意味着Q24逐bit等价。符号置换在现有单次i128总和设计下可直接证明数值不变（仍需通过范围/溢出检查）；任意旋转/缩放可能产生额外舍入。整数固定点统计的精确累计可去掉归约顺序的误差，但需要明确fixed-point权重ABI与i128溢出界；随后FP64求解的误差及Q24半格边界仍需处理。

## 9. 本轮闭合了什么，下一步能如何改代码

理论已闭合：固定数据/权重/feature下唯一ridge解；不含重复的充分统计量合并；共同基准posterior减重；RLS与batch等价；共同时间的固定先验遗忘；已知线性映射运输；非线性ReLU从旧二阶矩恢复不可能；Q24输出与目标扰动上界。

数值已验证：16seed非IID/加权分片与3种顺序；平均delta/P、重复ridge、错误时钟、丢弃曲率、错误坐标先验等反例；正确/错误缓存变换的区分。

可实现的最小增量：新增版本化 `RidgeStatistics` 保存 H0/B0身份、纯数据S/T、feature ABI、输出schema、固定权重/时钟语义与事件集合承诺；batch与merge都经同一Cholesky/Q24 finalize。之后增添经过验证的base feature缓存，先避免重复encode，再考虑RLS/square-root更新。不要把现有 `PlasticitySufficientStatisticsV1` 的三因子group delta误当ridge矩。

仍需实验/真实系统证据：长序列FP稳定性、数据来源授权/去重真实性、恶意矩拒绝、encoder省时、实际多用户提升、端到端延迟、任务保持、候选采用/回滚、teacher独立能力和Circuit收益。上面的定理完全不能替代这些验收。

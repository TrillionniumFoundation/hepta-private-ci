# LocalRead 有限类 onehot 的闭式 ridge 更新：实际目标、量化和接入边界

状态：SOURCE-BOUND DERIVATION / IMPLEMENTATION NOT AUTHORIZED BY THIS REPORT。没有新增求解器实现，没有执行数值检查脚本、Rust、Cargo、HIA、模型或 provider。这里只执行过自有源码身份核对、复制和文本读取；本文的算式和小例均为手推。本文形成时执行环境离线，末尾明确保留两次未完成的补充读取。

## 1. 结论及适用对象

在目前实际 LocalRead 配方的特征确为一个64维单位 onehot、训练样本单位权重、目标为动作 onehot、损失使用未除以样本数的 SUM SSE、全部动作权重与 bias 都以同一个 λ 向 parent 正则化时，父任务给出的闭式公式成立。它是这个严格凸实数目标的唯一解，不需要构造或分解65×65矩阵。

然而，当前已存在的 D 实现已经采用 n×n dual kernel，n≤31，并不是每个动作各解一个65×65系统。可替换的是当前 dual 数值提案部分；来源验证、逐行身份、量化后的整数证书、保留集、单次 attempt、completion 与冷恢复都仍存在。本文没有取得端到端提速测量。

令每类计数为 n_c，父模型在类 c 的动作分数向量为 w⁰_c+b⁰，标签计数向量为 h_c。定义

\[
S_c=h_c-n_c(w^0_c+b^0),\qquad
v=\delta b,\quad u_c=\delta w_c .
\]

则

\[
\boxed{
v=\frac{\displaystyle\sum_c S_c/(n_c+\lambda)}
        {\displaystyle 1+\sum_c n_c/(n_c+\lambda)},\qquad
u_c=\frac{S_c-n_cv}{n_c+\lambda}.}
\]

这里 v、u_c、S_c 是动作向量；分母为标量。未出现的特征列有 u_c=0，但所有输入仍受到共享 bias v 的影响。特别是“只训练 Observed 类”不能推出 Initial 类分数不变。

最小可实施方案应是独立且显式的有限类数值 profile：在真实 SharedFeatureBatch 和当前权限经过原入口后检查完整 onehot 域，用闭式式子提出候选，保留原量化候选整数 gap 证书、保留集与 journal。不能把新路径伪装为旧 dual Cholesky receipt，也不能把计数材料当成来源、ModelUpdate 或 teacher 许可。

## 2. 固定源码、身份与阅读范围

本次预声明 PLAN.json 为2,898字节，SHA256：

4c4cd67bdfc7ddf9ed57bc4afd3873b12f46e6c3905856865f6cd83918e46fce。

主要源根是本次 source/codex-rs/hepta-neuron/src。原身份目录 SOURCE_IDENTITIES.json 为17,008字节，SHA256：

de17634507b7cc5f87f22e249a4b570bf60e59a38c4fd29077bd42034d910480。

该初始索引的语义阅读状态是采集时状态，不将其事后改成“全读”；最终范围另存 SOURCE_READ_SCOPE.json。初始20正文189,720字节，另追加 action-only certificate 与两个真实 D 测试正文。Q3 原完整输入表为：

- 路径：/tmp/hepta-native-followup-3f50/q3-hepta-full-source-composition-v1/inputs.projected.json.gz。
- gzip 812,317字节，SHA256 4d6929c1ad09b9219c59614137c9114909d54567a5696c99513bda7d59b47ffb。
- 10,337项组合身份：6d8ff1fb6bcc2399fc290a8a98d0620e881df517fccf429c658866d9b174adba。

D 生产与测试正文来自已保存的最终 D 源，并逐项与 Q3 实际组合表的 mode、size、SHA256、Git blob 相等核对。未变原件来自 exact 113391 保全包，也逐项对当前表核对；没有凭目录名称推断当前身份。D 原 pre-fix 测试身份 d26c… 与 final e0bb… 不同，本文不把最终字节写成重新测试过。

L2a 与 L2c 则是独立 SOURCE_ONLY 新源，不能借 D 或 Q3 的 native 资格。L2a 的 local_read_state.rs 是9,395字节，SHA256 aa7b5c7eac695eb759e63ac69f383dc5797a19318b19d43d5bc1b357f1003cbb。L2c 已完成的独审为 local-cell-l2c-worker-independent-review-v1/REVIEW.json，SHA256 e4636cac234931df7c9d2202aa0d4dadd30b273ed4fad6e6f9fa43428e194ba8；该独审的源码范围与本次数学阅读分开记录。

|实际正文/入口|本文依赖的事实|本次阅读范围|
|---|---|---|
|cell_head_dual.rs / fit_cell_head_action_only_dual|真实 dual 目标、原 solver、parent+correction 后统一 round、原 gap gate|全文|
|cell_head_dual_types.rs / for_shape、validate、digest|n≤31、p×k≤1024、λ域、预算分箱、计划身份|全文|
|cell_head_ridge.rs / fit 与目标形成|原 SUM ridge、unit weights、bias 正则和旧路径边界|全文|
|cell_head_ridge_targets.rs|ActionOnly 目标验证、行/feature 验证|全文|
|cell_head_ridge_solver.rs / solve|一次多输出求解、完整 inverse/condition/residual诊断|全文|
|cell_head_action_only_certificate.rs、cell_head_ridge_certificate.rs|现有实际量化候选 gap 上界及整数 residual|全文|
|cell_head_update_dual.rs|原 update plan、completion成本、retention与单attempt接线|全文|
|cell_head_dual_history.rs、cell_head_training_dual_material.rs|冷材料和完整新 profile 复核，不能制造 live batch|全文|
|cell_head_update_action.rs|原 action-only retention 与语义保留|已读1–155行，文件尾在此范围|
|cell_head_action_only_statistics.rs|可信统计对象建立、与真实行和 parent/context 绑定|1–240行|
|cell_head_ridge_statistics_core.rs|真实 i128 moments、行承诺、merge/subtract与摘要前部|1–245行|
|cell_head_ridge_statistics.rs|原统计接口、数值目标和 receipt边界|全文|
|cell_head.rs|实际 Q24 evaluate、动作/value/uncertainty与abstain|1–230行|
|cell_head_update_data.rs|dataset/retention和重复检查|1–230、250–文件尾；231–249未列为新读|
|cell_head_update.rs|fit后retention与保留实际失败证据|190–315行及函数名定位|
|cell_head_training_dual_completion.rs|历史证据与真实 candidate关系复核|131–290行|
|cell_action_head.rs|numerical/legacy recipe区分、actual parent/binding|1–165行|
|cell_head_training_types.rs|类型定位|只符号定位，不称全文审|
|cell_head_dual_tests.rs、cell_head_update_dual_tests.rs|已有真实 fixture、预算、gap、失败retention和冷读测试定义|两份全文，未运行|
|local_read_state.rs|18类onehot64、Observed16类、view不入特征|全文，沿本次任务前紧邻L2c阅读保留|

当前 numerical binding 的旧 source_width 门仍是至少5；本文特定 d=64 合法。不能拿旧一维/二维错误 fixture 当当前有效 native 对照。两个实际 D 测试文件已修为真实5维；它们在本次只读中未执行。

## 3. 真实有限域不是“任意64维输入”

LocalRead 明确64坐标，Q=2²⁴。一类只在一个坐标取 Q，其余63坐标为0。18类是：

- Initial：preferred primary/backup 两类，编号0、1。
- Observed step1：c=2+4p+2a+e，编号2…9。
- Observed step2：c=10+4p+2a+e，编号10…17。

p、a 为相应二值文件选择；e 表示最后 exit 非零。返回文本 view 被完整保存和验证，但它不是数值特征，不能通过 input_digest 偷渡为可区分的 latent。

L2c 当前 prepare 路径只接受 Observed，因此该拟议训练入口的类别集合为16类2…17。动作顺序固定为 read_primary、read_backup、stop，即 k=3。18是 codec 定义域；16是当前标签来源的 Observed 子域；64是 artifact feature_width。这三个数字不能互换。

训练集仅 row_id 去重；多个真实行可以有同一类别、同一 input digest、不同 row_id。故 C≤16 不意味着 n≤16，也不意味着最多15个训练行。原 D 数值上界仍为1≤n≤31。实际 worker 的 training 与 retention 合计32行限制、owner 的来源容量与权限另约束可获得的数据，不能因公式可聚合就绕开。

原 train↔retention 以及 retention 内 input 去重必须保留。该规则会限制同一个有限类别如何进入独立保留集，却不允许把训练行重复类改成错误。统计层的一个 class counter 既不是独立样本计数证明，也不证明上游没有重复 observation 记功。

## 4. 从原目标推导闭式解

用 x_i=e_{c(i)} 表示实数 onehot，增加显式 bias 坐标1。每个 action a 的父参数是 w⁰_a∈R⁶⁴、b⁰_a；目标 y_i∈{e_1,…,e_k}。当前目标为

\[
J(W,b)=\sum_{i=1}^n\|W x_i+b-y_i\|_2^2
+\lambda\left(\|W-W^0\|_F^2+\|b-b^0\|_2^2\right).
\tag{1}
\]

这是 SUM，不是 mean；bias 与权重同样正则。λ=L/Q，整数 L 满足1≤L≤10⁶Q。λ>0使包括未观察列在内的整个动作参数目标严格凸。

定义 residual r_i=y_i−(w⁰_{c(i)}+b⁰)，以及 S_c=Σ_{i∈c}r_i。令 u_c=w_c−w⁰_c、v=b−b⁰。省略与更新无关的常数后：

\[
J=\sum_c\sum_{i\in c}\|u_c+v-r_i\|^2+
\lambda\bigl(\sum_{j=0}^{63}\|u_j\|^2+\|v\|^2\bigr).
\]

对每个出现类和 bias 求导，约去公共因子2：

\[
(n_c+\lambda)u_c+n_cv=S_c,\qquad
\sum_c n_cu_c+(n+\lambda)v=\sum_cS_c.
\]

代回第一式后，bias 的 Schur 系数是

\[
n+\lambda-\sum_c\frac{n_c^2}{n_c+\lambda}
=\lambda\left(1+\sum_c\frac{n_c}{n_c+\lambda}\right)>0.
\]

右端是 λΣ_c S_c/(n_c+λ)，即得到§1公式。各 action 使用同一组 n_c 与同一 scalar 分母，只改变 S_c；没有必要对三个动作重复任何矩阵分解。

未出现列的一阶条件是 λu_j=0，所以保持该列 parent 值。这里“保持列”绝不是“该状态分数保持”：未出现类 d 的输出变化为 v。Initial0/1 也在这一范围。共享 bias 是跨类别耦合的真实部分，不能删去再宣称相同目标。

### 损失口径与 bias 两个必要条件

若改为平均损失 (1/n)Σ loss+λ penalty，等价 SUM 中正则系数是 nλ，不能继续代入原 λ。手例：两条同类 target1、parent0、λ=1，原 SUM 得 u=v=2/5；mean 口径得 u=v=1/3。

若不正则 bias，Schur 分母中上述额外1消失，且无观察时问题性质也不同。当前源码明确正则 bias，本文不将无罚 bias 的常用线性回归公式套进来。

数学上可扩展 n=0 时返回 parent，但当前原函数明确拒绝空 training，且它关系到真实 attempt/来源语义。新 profile 必须同样在分配与求解前拒绝空集。

## 5. 充分统计的准确内容、整数表示及范围

最小数值统计可保存每类 n_c 和每类每动作标签计数 h_ca，满足 h_ca≥0、Σ_a h_ca=n_c。它们与 parent 无关；residual S_c 则依赖 parent。

同一数值计数不能跨 parent 直接复用旧 S_c，不能重新标注旧 live SharedFeatureBatch 的 generation。可对新 parent 重新计算数值 residual 的数学事实，不等于拥有重新训练/使用这些来源的权限。

设父系数的 Q24 整数为 W⁰_ac、B⁰_a：

\[
R_{ca}=Qh_{ca}-n_c(W^0_{ac}+B^0_a),\quad
D_c=n_cQ+L.
\]

R 是以 Q24 tick 表示的 residual 总和。则

\[
v_a=\frac{\sum_c R_{ca}/D_c}{1+\sum_c n_cQ/D_c},
\quad V_a=Qv_a,\quad
U_{ca}=\frac{Q(R_{ca}-n_cV_a)}{D_c}.
\tag{2}
\]

V、U 是尚未量化的 tick 值，不是可以先存入 i64 的中间量。

父参数各自满足绝对值≤8Q，所以 |R_ca|≤17n_cQ≤527Q<2³⁴；D_c≤(10⁶+31)Q<2⁴⁴。计数、R、D 都能精确表示为 binary64 整数，也能安全放入相应有符号整数域。这个范围结论不代表后续有理除法精确，也不代表把所有 D_c 相乘的公分母会放得进 i128。最多16个不同 D_c 的精确分母乘积可能远超128位；不能把“所有输入整数很小”外推为“任意精确有理求解免费”。

第一条现实实现路线可用固定顺序 binary64 闭式提案，再用已有整数证书验证实际量化 candidate。若要求与实数最优的 correctly rounded 系数完全一致，则需要另行审计带范围保证的精确有理或区间算法，不能在本报告中假定存在。

### 统计量不替代原行闭包

n/H 足够确定该数值目标和其唯一最优解；但没有记录 row_id、source_digest、原 input/feature identity、scope、route、target recipe、实际 owner、权限时点或训练/保留划分。它们不能代替现有逐行校验、排序摘要、拒绝重复 ID、冷材料核验或 source authorization。

即使要记录目标值，onehot 目标的 Σ||y_i||²=n 与 h/n/parent 足以重建数值常数项；仍不使计数成为来源证据。新私有统计对象必须由经过真实原入口验证的行构造，不能从公开 JSON 数组直接制造训练能力。

## 6. 现有 dual 路径与“相同实数目标”的差别

当前 fit_cell_head_action_only_dual 从真实样本构造 X=[x,1]，K=XXᵀ+λI，RHS=Y−XW⁰。它一次求解 k 个右端，再形成 W⁰+Xᵀa。p=65、n≤31、k=3时已经是31×31或更小的系统。

原 solver 对缩放矩阵执行 Cholesky，还计算完整逆矩阵各列，并检查 inverse residual、κ∞ 和 solve residual。源码中的阈值包括 inverse residual≤10⁻⁸、condition estimate≤10⁶、maximum relative residual≤10⁻¹⁰。这些是该数值 profile 的接受域，不是实数目标本身。

闭式公式无需这些通用过程，但删除它们会改变准入规则，不能继续填旧 receipt 的 kernel_condition_estimate 或 kernel_maximum_relative_residual。填0、填默认值、把未执行检查写成通过，均不可接受。

### onehot 下 K 的条件数可由计数描述，但仍是新算法

令每类有 n_c 个样本，a_c=λ+n_c，
T=1+Σ_c n_c/a_c。K=λI+UUᵀ+11ᵀ，其中 U 是行所属类矩阵。先反转每类 λI+J 块，再作 rank-one 逆更新，得到：

\[
(K^{-1})_{ii}=\frac{\lambda+n_c-1}{\lambda a_c}-\frac1{a_c^2T},
\quad
(K^{-1}\mathbf1)_i=\frac1{a_cT}.
\]

所有非对角项非正、对角项正，所以

\[
\|K^{-1}\|_\infty=
\max_c\left[2\left(\frac{\lambda+n_c-1}{\lambda a_c}
-\frac1{a_c^2T}\right)-\frac1{a_cT}\right],\quad
\|K\|_\infty=\lambda+n+\max_c n_c .
\tag{3}
\]

这是精确实数表达式，可供新 profile 设计一个明确的条件门；它不重现旧浮点 Cholesky 的全部中间误差或 inverse-residual 检查。

若所有 n 条样本同类，K=λI+2J，精确 κ∞=1+4(n−1)/λ。n=2、λ=1/Q 时，κ∞=1+4Q，明显超过旧10⁶门；但闭式实数最优仍唯一、有限。此例证明新路径可能改变接受集合，不是一次原 Rust 测试，也不是现 solver 错误。

## 7. 两个不可机械重排的 Q24 反例

现有生产代码先计算完整 parent+correction，再乘 Q，并调用 f64::round；拒绝非有限/参数越界和 delta 超限，没有 saturating clamp。Rust 官方 f64::round 定义 nearest，恰好半值向远离0方向；这与 ties-to-even 不同。

官方当前文档：https://doc.rust-lang.org/std/primitive.f64.html#method.round 。本次保存的官方文档读取范围支持此 API 语义；尝试精确1.96.0文档 URL 失败，未把当前文档当成固定1.96运行验证。具体方法调用还由本次固定源码确认。

以下是新快速实现错误重排的反例，不是现有 fitter 的已发现错误，也没有执行任何数值代码。

### 7.1 不能先量化 bias 再计算权重

n=1，λ=1，parent=0，一个类一个 target1动作。准确实数解 u=v=1/3。因为 Q=16,777,216：

\[
Q/3=5,592,405+\tfrac13,
\]

所以完整独立量化后的两个系数都是5,592,405。

若先把 bias tick 量化为 B=5,592,405，再代回 u_tick=(Q−B)/2，就得到5,592,405.5，按上述规则量化成5,592,406。新实现因此相差1 tick。式(2)中的 V 必须是尚未量化的值。

### 7.2 不能量化 correction 后再加整数 parent

n=1，λ=2，关注一个目标为0的 action；另一个 action 的目标为1，使整行仍为合法 onehot。这个 action 的 parent weight 与 bias 各为1 tick，即1/Q。由公式可得 δw=δb=−0.5 tick。

完整候选系数为+0.5 tick，round 得+1；但若先 round(−0.5)=−1，再加 parent1，就得到0。半值远离0的 rounding 不具有这种跨正负半值的整数平移交换性。

### 7.3 禁止把拒绝改成截断到边界

n=1、λ=1、目标1，父该列权重8、bias−8；每个父参数合法，父输出0。更新δw=δb=1/3，权重候选8+1/3超限。原门必须拒绝。改成 saturate 到8会改变目标、分数和证书对象，不是闭式提速的合理替代。

### 7.4 与旧 binary64 实现的有条件字节一致

相同实数目标不保证两种浮点算法产生相同 Q24 字节。若对每个准确候选 tick θ*Q，旧算法和新算法均有已证明的误差上界，且该准确值离所有半整数 rounding 边界的距离严格大于两个误差上界的较大者，则两个最终 round 相同。边界上或没有误差界时不能保证。

即使冻结系数相等，旧 solver 诊断、耗时、profile/plan digest 和 receipt 都不应冒充已执行。本文不提供“现有 D 所有输入均 bit-equivalent”的结论。

## 8. 原整数证书如何给动作保持的充分条件

对同一合法 onehot x=e_c，CellHead 的整数仿射计算为

\[
q_{ca}=W_{ac}+B_a
\]

个 tick，前提是完整输出仍通过原范围检查。乘以 Q 再除以 Q 不产生 fractional truncation，因此这里的 score 是量化参数的精确整数和。这个性质只针对本 onehot 域，不可推广到任意Q24向量。

### 8.1 系数误差到统一动作 margin

若两组完整实数系数对每个 weight/bias 的差都不超过 ε，则任意 onehot 类、任意 action 的分数差≤η=2ε。若 ε 是新算法在最终量化前相对于准确解的每系数误差界，再加 nearest rounding 半 tick，则相对于准确解有

\[
\eta\le 2\varepsilon+1/Q.
\]

对全部要保持的类，若参考最高动作唯一，top1−top2 分数 margin 严格大于2η，则 argmax不变。tie或恰等界不保证；必须遵守实际 canonical tie规则，而不是把平局当作任意动作都正确。

用整数差表述：若每个完整系数的 tick 差≤E，则每 action score差≤2E tick；参考 top margin>4E tick足够。这里的“全部类”可包括所有16 Observed，若部署会读 Initial则还需检查Initial；只看已观察训练类不够。

每个参考 action score 距±8边界还应大于η，才可据此推出新 action score仍在原有效域。仅 argmax margin不保证输出范围合法。

### 8.2 复用现有 exact_affine_gap，而非另造 task-quality 证书

现 CellHeadActionOnlyStatisticsV1::certify_affine_gap 针对实际量化候选给出

\[
J(\theta_q)-\min_\theta J(\theta)\le G.
\]

该证书检查 actual parent/candidate、相邻 generation、固定 value/uncertainty及abstain、整数统计与明确L。它的 authority为DENY_ALL。

设 A=XᵀX+λI，则

\[
J(\theta_q)-J(\theta^*)=
\sum_a(\theta_{q,a}-\theta_a^*)^\top A(\theta_{q,a}-\theta_a^*)
\ge\lambda\|\theta_q-\theta^*\|_F^2.
\]

onehot加bias后的行 z 长度为√2，所以统一每 action 分数误差满足

\[
\eta_q\le\sqrt{2G/\lambda}.
\tag{4}
\]

若参考与新候选都以同一真实样本、parent、λ为目标，证书分别为 G_r、G_q，则它们之间每 action 的差可界为

\[
\eta_{r,q}\le\sqrt{2/\lambda}\,(\sqrt{G_r}+\sqrt{G_q}).
\]

参考唯一 top margin>2η_rq 是一个足够条件。它可能很保守，尤其λ很小时；不能据未通过此充分条件就断言动作一定变了。

证书限制的是这个 SUM affine objective，不是 teacher competence、任务效用、因果credit、全局收益或外部授权。保持动作也可能保持一个错误动作。

### 8.3 abstain 与 generation

ActionOnly 路径严格冻结 value、uncertainty 的全部权重/bias以及 abstain threshold。因此对相同 canonical onehot数值、各自实际 generation 的合法 SharedFeatureBatch，辅助分数与 abstain结果完全相同；无需为它们杜撰另一个近似误差项。仍须执行原类型/范围检查，不能把旧 generation 的 batch直接喂给新 head。

如果未来扩展允许更新 uncertainty或threshold，才需要针对实际阈值比较符另立 margin条件；本文不为该新合同预先背书。argmax保持不等于动作已经执行，也不等于 Q3/Chain 已采用 candidate。

## 9. 统计形成与整数证书能否也专门化

确有进一步机会，但应作为后续独立切片。当前 general statistics 为每行形成密集 i128 Gram 与 cross moments，随后整数残差/上界计算；提案变快不自动消除它们。

onehot 下可由 n/H 精确形成 Q48 moments：

\[
S_{cc}=n_cQ^2,\quad S_{cb}=S_{bc}=n_cQ^2,\quad S_{bb}=nQ^2,
\]
\[
T_{a,c}=h_{ca}Q^2,\quad T_{a,b}=(\sum_ch_{ca})Q^2;
\]

其余不同 feature列间 Gram元素为0。仍可输出与旧完整矩阵同布局的数组，从而保留旧摘要和下游类型。逐行来源/身份校验、row commitment构造及排序不可删。

对实际量化 candidate，用整数 correction dW=Wq−W⁰、dB=Bq−B⁰，旧实数正规方程 residual 的 Q³ 缩放可写为

\[
r_{c,a}=Q^2[n_c(W^q_{ac}+B^q_a)-Qh_{ca}]+QL\,dW_{ca},
\]
\[
r_{b,a}=Q^2[\sum_cn_c(W^q_{ac}+B^q_a)-Q\sum_ch_{ca}]+QL\,dB_a.
\tag{5}
\]

这正是当前 full moment residual 在该域的代数压缩；它不是新的来源证明。未出现列在正确候选里 dW=0，故对应 residual0；如候选篡改该列，不能省略 λdW 检查。

当前 residual 上界 kernel 使用 checked i128、向上缩放平方与二进制有理上界，不是给一个无舍入的 exact objective gap值。式(5)可以作为未来独立验证的预期，但不能直接把旧 residual_product_count 改小再称旧 receipt。

建议第一片只更换提案，仍调用原密集 statistics/certificate和原冷复核。第二片才证明 moments、row digest、residual、gap上界和计数的完整等价，逐一更新 typed cost和cold读取。第一片更容易审计，但它保留了当前大量成本。

## 10. 当前完整成本与能实际减少的部分

以下均为源码定义的逻辑预算项，手工代入，不是运行时间、等价 FLOPs、计费或测得CPU指令数。n=31、d=64、p=65、k=3：

|当前 D 数值阶段|源码表达式|该shape|
|---|---|---:|
|dual提案products|p n(n+1)/2+(n³−n)/6+(n+k)n(2n−1)+2npk|113,584|
|整数statistics products|n p(p+k)|137,020|
|certificate products|k p(p+2)|13,065|
|bound squares|kp|195|
|上面四分箱混合和|四项相加|263,864|
|completion重复verification|statistics+certificate+squares|150,280|
|retention原parent+candidate|2r(k+2)d|640r|
|原learner相关steps合计|263,864+150,280+640r|414,144+640r|

这也说明“从65³降到16k”不能当成当前端到端提速比：当前已经dual，且原证书/完成校验占有明确额外工作。r=1时上表最后是414,784，但实际r由原dataset约束决定，不能默认保留集永远只有1行。

源码的 FP payload逻辑上界为38,136B，statistics为79,936B，certificate为156,792B，numerical payload取二者阶段最大值156,792B。若只换FP提案而保留旧certificate数组，不能宣称最大numerical payload已下降。该预算本身也明确不含allocator overhead、caller保留输入、身份编码或RSS。

闭式新提案的求解部分可为 O(Ck)，C≤16；完整真实行验证/计数仍为 O(nd+nk)，还需完整head输出与摘要。三个action可共享每类分母与bias总分母。一个仅计数表的示意存储是16×(1+3)个u64，即512B；这不是全部训练状态，更不包含私有 SharedBatch、行身份、source材料、parent/candidate、证书或journal。

延伸的稀疏 moments形成可把原数值乘法循环换成计数加法和 O(p²+kp)完整数组填写，但哈希/存储仍扫描完整表示。若要连dense表示也删去，需要新材料/摘要profile与实际cold消费者，范围比闭式提案大得多。

此外必须独立计入teacher请求/输出、encoder、真实权限当前检查、Memory source读取、保留集、artifact序列化、持久写入、重读和失败留证。它们可能主导，但本报告没有测量哪个主导。所有既有失败、编译、warm target及资格成本不能从新“快solve”统计中抹去。

## 11. 最窄有语义的接入切片

这不是批准实施或签发权限，只是供源码实施决策的具体边界。

1. 新显式有限类 profile 与独立 plan/receipt。固定 LocalRead64 recipe、Observed2…17、固定有序3动作、unit weight、SUM、parent中心、L域、round策略与预算。不要把同样64宽的 Ordered UTF8或任意numerical batch自动送入。
2. 从实际 live SharedFeatureBatch 和原 ActionOnly onehot标签进入私有 checked counts。逐一保留 row_id/source/context、parent/feature generation、source_scope、action语义和真实source能力。全64坐标验证一且仅一个Q、其余0；拒绝Initial或非该profile输入，拒绝soft targets/empty/n32。
3. 提案固定类序和动作序计算，所有中间量保持未量化；只对完整 parent+correction最终量化。保留原参数范围、delta、generation+1、value/uncertainty/threshold冻结；不clamp、不自调λ、不重试fit。
4. 继续对实际最终candidate执行现有整数 certificate、原retention与canonical argmax检查。新proposal数值门必须明确其接受域；若采用§6解析条件门，也须有实际可验证实现，不能复用未运行的旧Cholesky诊断名。
5. 更新真实 learner 分支、plan digest、steps/cost、material、journal completion、cold验证和公开/内部消费者。冷开只验证历史数值材料，不能造live SharedBatch、重新fit或补发ModelUpdate。失败retention后可保留实际fit evidence，却不能返回Candidate。
6. 生产接线须由真实 L2d source→当前权限→原executor完成，继续使用已有ModelUpdate消费与当前检查；L2c仅取得可见label，不签发更新许可。本文没有闭合issuer，也没有把本地lease等同链上权限。
7. 新计数对象可数值merge的条件必须是同目标定义；原owner、来源、父版本、数据划分、标签域和适用许可仍独立。初片不新增跨批持续缓存，不借该公式把当前32行有界训练改称无限在线学习。

若希望完全保持旧D的接受集合，保留原solver校验会削弱提案优化收益；若选择新数值接受域，应真实新profile、实际source/native门，不可暗改旧门。现有 exact-gap与retention可以复用其数学含义，旧 kernel receipt不能复用其未执行的事实。

## 12. 必要而有限的原生验证计划（本次未执行）

先用真实 source 形成独立候选，经过源码审后再由 sole runner安排原门；不能以本文手算代替native资格。

### 正控应来自独立解析答案

- n=1、λ=1、零parent、一个onehot类：各选中weight/bias准确1/3及§7.1最终tick。
- n=1、λ=2、合法双action目标、off-target parent各1tick：§7.2原完整round答案，捕获correction先round的错误。
- 两个不同类与不均匀counts，带非零parent、非零frozen辅助rows：直接由§4正规方程的解析小解给期望，不写一份镜像新实现当oracle。
- 训练只覆盖Observed，显式检查未见Observed与Initial的共享bias变化；若使用域要求它们不变，必须由真实retention/计划规则拒绝，而非删bias。
- 与当前真实dual在双方都准入的原fixture作逐artifact或明确误差/score比较；半tick和不同接受域要分开，不要求未经证明的普遍字节相等。

### 负控应触发原合同

拒绝wrong recipe/feature space、Initial、两hot、非Q单位、隐藏第18…63坐标非零、soft目标、wrong ordered action语义、empty/n32、duplicate row_id、wronggeneration/source/scope、错误λ/预算、参数越界/delta、候选辅助row改变、retention冲突/劣化、统计或证书篡改。训练同类且不同合法row_id是必须保留的正例。

原单attempt复读、失败retention保留真实fit但不Candidate、cold无refit、真实current权限与journal一致性都要走现有owner路径。模型输出相同但来源不同不能被统计合并成新的授权。

已有测试可作为原门锚点，包括：

- dual_nonzero_prior_bias_and_frozen_tail_match_exact_quarters_after_cold_load；
- dual_kernel_condition_and_exact_gap_are_a_distinct_acceptance_domain；
- dual_real_maximum_rows_and_all_five_exact_budget_boundaries_are_enforced；
- dual_exact_lambda_and_profile_binding_refuse_implicit_reinterpretation；
- dual_learner_retains_original_fit_and_full_retention_without_a_second_attempt；
- dual_update_budget_profile_and_failed_retention_keep_the_original_gates。

这些正文已读，本文没有执行它们。后续应保留原完整包门，不能只运行新函数名然后借旧fullsuite资格。

性能验收若获授权，应固定相同合法source/parent/labels/retention、同数值接受profile解释、同artifact/证书检查，把提案、统计、整数证书、completion、retention、持久化与teacher各自记账。未知或失败成本单列。一次较快solve不构成端到端训练速度结论；本次没有新增性能实验。

## 13. 可复用的结论与仍然开放的项

已证明的是：在固定onehot有限类、SUM、单位权重、parent中心、权重与bias同λ条件下，目标可由n/H精确确定，闭式式子是唯一实数最优；存在具体可避免通用矩阵分解的数值提案机会；量化顺序、共享bias、old诊断和原来源/冷恢复合同是实质边界。

仍开放的是：新profile真实实现及其FP误差/接受域、必要caller与cold协议更新、全部原native门、实际端到端收益、teacher标签的任务效用、生产ModelUpdate issuer/完整授权、自动网络生长或foundation训练能力。本文不替代这些证据。

### 阅读失败和交付状态

在核心源已读、两个真实D测试全文已读之后，尝试补充重读 cell_head.rs130–240 与 L2c native_local_state_input.rs1–250。两次 exec_server 读取在环境断连后以 recovery timed out after45s失败。它们没有执行项目、模型或数学程序；本文没有把这两次计入新的阅读成功。相关事实来自此前已完成的 CellHead1–230范围与完整L2c独审，后者的独立manifest明确保留。

本报告完整正文先保存在函数内存。随后环境恢复，但父任务已确认原/tmp被清空；这次损失涉及此前PLAN、source索引和复制的正文，不能把它们写成当前仍在本地。本文按已完成阅读的事实和已保存身份记录如实给出范围；能从原工具输出精确恢复的PLAN须先核原SHA，其余原件等待从既有保全包按原SHA恢复，不按记忆重写。新报告及阅读状态将create-only保全到Mac；恢复过程不重新计算或补造任何测试结果。

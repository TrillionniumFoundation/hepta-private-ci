# 矩形 TV 下界与完整固定 P0 → 原 Gap22：最小接线核对 V1

状态：SOURCE_DESIGN_ONLY；本次只读既有完整源与元数据，没有新增求解器、runner、候选或参考执行。
冻结的矩形 bound 42 件、原 Gap22 核与资格、已执行的旧实验均不改。本文不是新桥已实现或实际通过的声明。

## 1. 结论与精确核对范围

现有 Gap22 数学核已足够消费同一点的 L、完整 P0 的 U0 及其有号 gradient 盒；M=9 合法。
当前 42 件的所有 Python 源没有导入 approximate_inner_gap_v1；在本次核对的两包内尚无该消费入口。
需要一个小型、独立命名空间的组合 adapter，负责完整绑定、明确 paid face、计量合成和保留失败前缀。
不需要修改 Gap 的精确算术、增加一个优化器、重求 NDU 或重新调用 leaf。
本文只检查下列固定源；不声称全仓不存在其它接线。

| 对象 | 精确 Git blob |
|---|---|
| 新 bound 完整 42 件 packet | f745dca35685f1c714326f7792d8c3ab9c40e697 |
| 新 bound contract / lower | f05a9e32d53726fb214eab068b7529b673cfe408 / f98eaeafe7e0cd76c724a4e9989668124a77e9e2 |
| 原 Gap contract / work / kernel | 3e6e3618a7cbe0779220357cd5c7ea41aead442c / 1395816998608f7d9f91bb9998ee0ff9aa86ee18 / 2abd3c32ebdb1ca14c7e042d776d9ee5d71bbff9 |
| 原 Gap API / METHOD | 515f9d2e040369370103fde0a990602f6dd22159 / 7a232c1d7487b5cca39df8b1f2a975c7367547cc |
| 原 P256 Work | 2f6327145a601bc3cdc58f3e7b1fd7d99ebf7830 |
| 原 DAG contract / admission | d76aa57682190b25195da467fae83e28241d7c38 / 49d38e3d3519a66257fe1902648b77959c794c5f |
| 原 TV104 Scope admission / leaf | 03dba70fbad7bfff84ddce4ee96b57e1974c1573 / 9788550a4782981477f0e6dfd7033ae66ccfde73 |

原 Gap 核接受 d1b0b3238f5fd66f281f12ae42bdff2e4132935a；完整固定 P0 接口接受 db2b2ff6db37617869c228a81354ba80e80707f1。
新 42 件仍由 ROOT 独立审阅；本文不替代其审查。12 件直接相关源的缓存全文重新核 SHA256 / Git blob 全部匹配。

## 2. 数学对象必须固定

令 I 为此次已经实际计费的模型坐标集合，保持同一固定图、叶报告、观测轴、目标、gamma/eta、费表与时钟。
每个 TV 行集合及固定 Chance 行必须在整个权重域上不变；完整集合是这些行的笛卡尔积。
令 F(x)=inf_{P in C} J_P(A_I x)，其中 A_I 把 paid 坐标嵌回原 K 坐标、unpaid 恒为 0。
同一实际 bound 调用给 L<=F(w_I)<=J_P0(w)<=U0，且原 fixed_gradient 包含同一完整 P0 在同一点 w 的梯度。
固定 P0 的 J 凹，因而任意 x 在同一 paid face 有 F(x)<=U0+g_I·(x-w_I)。
对原 Gap 输入梯度盒取其对应 paid 坐标，原核的顶点支持函数 S_G 和 Delta=min(0,U0+S_G)-L 即是该域的有效上界。
这里没有要求当前 P0 恰好是最坏律；U0-L 必须保留，不能把下界逐行选择的梯度拼入 P0。
F 的凹性及上述切线都只对固定图/策略、固定费用和固定 C；对策略再取 max 通常不保凹。
输出应命名 fixed_paid_face_weight_gap；global_policy_gap、跨 paid-set 目录 gap 仍为 None。
若真实模型有跨行共同参数约束，必须另证完整 P0 对真实集合可行；不能把 product target 的 gap 改名成真实耦合目标 gap。
自然校准、物理生产器、真实计费与上游表示误差未知仍为 None，不由标签或名义类型自动补齐。

## 3. Paid face 与 epsilon：不能静默删坐标

原 DAG 要求 unpaid 坐标的权重为 0；paid 坐标允许为 0。整个 K 维报告及 ambient gradient 都保留。
原 Gap 只有 W_{k,epsilon}={x:sum x=1, x_i>=epsilon}，没有 paid_mask。
因此直接把带 unpaid 坐标的原 K 向量送入 Gap，会把增加 unpaid 坐标也当成不增加费用的方向。
这不是原 paid face；epsilon>0 时还会在原零权重处直接失败。

最小且完整的同-face 方案：
1. 固定 I 为 paid_mask 中置位索引的递增 tuple，保留 full_K、完整 model_ids、paid_mask、I 和原完整权重/梯度。
2. 仅对原本恒为 0 的 unpaid 坐标作显式线性嵌入；所有 paid 坐标都保留，包括权重为 0 的 paid 坐标。
3. 输入原 Gap 的 weights/gradient 为 I 对应的子向量；不重新归一化，不改变 fee，不重新求值。
4. epsilon 必须是精确 Fraction，0<=epsilon<=1/len(I)，且当前每个 paid 权重都>=epsilon。
5. paid zero 与 epsilon>0 不相容，直接拒绝；不得为了过门再删除 paid zero。
6. epsilon=0 才覆盖完整闭 paid face；epsilon>0 的结果只覆盖明确声明的截断域，不能无边界误差证明升级到完整 face。
7. len(I)=1 或 epsilon=1/len(I) 仍保留 U0-L；域虽只有一点，原核的保守 Delta 不必为 0。

若首版不实现显式 face 映射，可更窄地仅接受 paid_mask==(1<<K)-1，并明确拒绝其它合法 bound；不得暗称全域接通。
建议采用上述显式 I，因为它只需 tuple 索引，且 g_I=A_I^T g 的链式关系精确。
它不授权删除模型对应的原预测、历史、已付费费用或任何 source 记录。

## 4. P256 → Fraction 与原位宽门

令 S=2^256。直接构造 L=Fraction(lower_units,S)，U0=Fraction(fixed_upper_units,S)。
L/U0 在 [-9,0]，分子绝对值最多 260 bit、分母最多 257 bit；约分只会减小。
原有号梯度端在 [-1,1]，相应 Fraction 的分子/分母最多 257 bit。
原权重是通过 leaf 准入的 <=128 bit 规范 Fraction；M=Fraction(9)。
因此这些转换都满足 Gap 的 512 bit 输入门；epsilon 仍独立受原 512 bit 门约束。
原 Gap 的 8192 bit 临时整数门和精确符号端点运算无需改动。
不使用 float、不舍入或 clip L/U0，不把 L>U0 装饰为零 gap，不扩大任何旧 32 bit prediction/fee/law 门。
保留 bound.inner_gap，并与原 Gap 返回 inner_error_upper 的精确 Fraction 相等关系核对；该关系检查也要收费。
同一值转换和区间端点选择只用已有结果，不能调用另一个 P0 evaluator 重新获取梯度。

## 5. 完整 scope 不能压成 Gap 的五个标签

原 CallerScope 只有 task_id、law_id、model_id、fee_id、point_id、epoch。
建议分别取 dag_scope.task_id、dag_scope.law_id、joint_model_id、dag_scope.fee_catalog_id、dag_scope.point_id、dag_scope.epoch。
这只是兼容记录，不包含完整 objective、report_version、模型/模态/标签轴、gamma/eta、paid face、图、fee 值或 TV 集合。
adapter 必须另外保留原 Bound.source、expected_scope、uncertainty_spec、fixed_p0 和完整 face 映射/epsilon。
完整 source 已含逐 leaf context/outcome/report 与同点设置，逐行 children/counts/radius/scope 与 fixed P0 不能互换。
dag_scope 的标签沿原 leaf 要求是可打印 ASCII；joint_model_id 在当前 TV104 admission 只要求 ASCII，允许空白或控制字符。
因此直接映射 model_id 会对这部分已合法 Bound 被原 Gap 的 SCOPE 门拒绝。
最小桥应显式拒绝这类不兼容 joint_model_id，并声明范围；不 trim、替换、拼接或假称旧源已保证可打印。
也可以未来另定义安全的关联标识，但必须同时保留原完整身份；本首版方案不引入该额外机制。

推荐组合入口概念为 bound_then_gap(problem, expected_scope, epsilon, work, progress)：
一次调用现有 bound，直接消费该调用刚返回的真实对象，避免从任意外部手造 dataclass 推断来源。
progress 保留 bound_progress、bound_result、原 GapInput、GapWork、face 映射、provisional 和首错/traceback。
若另设消费已有 Bound 的只读入口，它仍须标为依赖调用方提供真实来源的条件接口；类型、哈希或 bool 不是来源认证。
新桥没有实际 producer、durable owner 或 controller 生命周期接线，不能借此把自然训练闭环宣称完成。

## 6. 同一总预算和期限：两种 Work 不可直接互换

compute_gap 精确要求 type(work) is GapWork；原 P256 Work 直接传入必为 WORK_TYPE，伪 subclass 或 duck type 也不能绕过。
但原 GapWork 已提供 checkpoint 钩子，故无需改它：构造真实 GapWork(deadline_ns=outer.deadline_ns, operation_limit=128, checkpoint=hook)。
hook 只调用同一个 outer.check()，不修改输入/GapWork；两者共用同一绝对 monotonic 期限。
GapWork 同时保留原构造后 5 秒上限，因此是 min(outer deadline, local start+5s)，不是延长外层期限。
对总预算，先用 outer.atomic 对 Gap 算术预留 128 单位；预留不可退，失败也不能归零。
scope/face/转换/初始化/关系核验/返回记录另由同一 outer Work 计量，不能包含在未经证明的免费宿主工作里。
128 是原 Gap 逻辑算术硬帽；成功精确步数 4k^2+7k+22，k<=4 时最多 114，checkpoint 最多 230。
保留 outer 的 reservation/attempted_units 与 Gap 的 public_attempts、attempts、completed、by_kind、trace、checkpoint 计数。
二者口径不同；不得强行相等，P256 library counter 也不包含 Gap 的 Fraction 算术。
只在 hook 中按 ':before' 增加外层计数不足以代表所有失败路径；原本地预算先于 hook 拒绝，因此推荐一次保守预留。

outer.atomic 的 callback 在 compute_gap 返回后、outer 的 finally 检查前，就应把返回对象留到 progress.provisional。
如果最终 outer clock 或计数观察失败，保留 Bound、GapWork、已完成结果和首个异常，不把局部 Gap RETURNED 当组合成功。
若 Gap final checkpoint 失败，其 provisional_result 已在 GapWork 内，但 public_returns=0；原样保留。
Gap record_bytes 另有 4 MiB 上界且不包含完整异常消息/traceback；外层仍须保留原异常对象/tb，不以序列化失败替换首错。
本次不编写新 serializer/runner，不能声称这一组合保留路径已执行通过。

新 bound 的保守全形状上界已经可超过 outer 原 100,000,000 帽；连接 Gap 只能再收费，不能提高原帽。
若剩余预算不足 128 或期限已过，应在进入 compute_gap 前拒绝，留下完整 bound；不以更换 Work 恢复可用预算。
不能保证所有合法最大图都成功返回；本接线只证明一旦完成时的数学和账本含义。

## 7. 最小后续实现范围与当前阻断

建议仅两个新生产文件：contract.py 保留完整组合输入/结果/进度；bridge.py 完成以上连接。
复用原 5 件 Gap core、当前 bound 全部原运行依赖及原 Work；不复制算术、不引入新根、优化器或 oracle。
真正待写的是面域/身份检查、收费转换与两层失败保留；它们不是旧核心缺陷，也不应回写冻结 42 件。
可用少量普通测试覆盖全paid边界、非相邻paid映射、paidzero/epsilon拒绝、单点inner gap保留、
scope不一致、余量不足、Gap末检查和outer末检查；本次没有新增测试源或执行任何用例。
输出仅是固定图、固定 product C、同一 paid face/epsilon 域上的条件权重 gap；其余全局和真实物理声明保持未知。

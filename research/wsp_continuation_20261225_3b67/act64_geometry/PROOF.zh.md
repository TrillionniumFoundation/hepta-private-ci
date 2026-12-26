# 真实 ACT64 缓存的精确几何与条件机器外包围

## 1. 本次问题与固定输入

只读已通过逐行 8 字节 NOOP 的 72 行缓存：基座 ACT 权重为 2×256，trainable branch 只使用前 64 维；原实际 A 为 1×64，B 为 2×1。本次固定原 B，验证 `B0=-B1!=0`，研究任意实数 A 的理想几何，以及满足明确 IEEE 合同和精确合并范数约束的有限 F32 A 的保守外包围。不修改 A/B，不构造新参数，不调用 head、encoder、v2 decoder、优化器或反向传播。

前 32 行 PRICE 只作保持区，没有 ACT 标签；后 40 行 ACT 是已曝光开发数据，20 个原 `parent_correct` 对应目标 ACT=0、20 个对应目标 ESCALATE=1。它们不是买/卖标签，也不是新 holdout。保存的 child 原始动作全部为 0；实际 v2 推荐全部为 ESCALATE_RESEARCH_ONLY。本次仅解释在固定原合同中的修复空间，不把丢弃输出、统一升级或 NOOP 当作正确率改善。

## 2. 固定 B 仍有完整 64 维方向

记嵌入到原 2×256 层前 64 列的映射为 L(a)=B a^T，其余列零。令 beta²=||B||²，d=B0-B1，v=d a，则 d²/beta²=2。因此

`||L(a)||_F² = ||v||² / 2`，`g_i = s_i0-s_i1 + h_i^T v`。

只要固定 B 非零，a 到 v 是双射。不能把固定 A、只改 B 的一维局限当作此完整 64 维族不可分。这里的 g 是理想实数 branch 加在已保存基座 logits 上的间隔；F32 unmerged 前向另行处理。秩不足或满秩本身都不是带符号分类可分性的证明。

## 3. 两个预算参考与舍入中心

原历史代码 `norm_report` 的 ACT 层相对限值 L 是原 binary64 `.005`，全体 adapter 的 global 限值是 `.0025`。本次分别报告历史 base 参考 W 与 prospective child 参考 R。后者对应 `restore_parent` 后重新保存的 `parent_effective`，不是把每代半径误当作相对 base 的累计半径。

原 `full_effective_weight` 用 `B@A` 后对唯一列做 `index_add`。本次按明示的 RNE32、渐进下溢、有限数合同，逐坐标精确重建

`R_ij = RN32(W_ij + RN32(B_i A_j))`。

共 128 个 product 与 128 个 addition，其他 384 个权重不变。它不是一次新的原 Torch merge 运行，也不单凭 NOOP 推成所有后端普遍合同。正负零在实数范数几何中相同；原模型字节仍由此前 NOOP 独立保留。

对任意参考 Q∈{W,R}，令 E=Q-W，a_c[j]=sum_i B_i E_ij / beta²，E_perp=E-L(a_c)。这是 Frobenius 内积的正交投影，故

`||W+L(a)-Q||_F² = beta²||a-a_c||² + ||E_perp||_F²`。

设 r_Q²=L²||Q||_F²，v_c=d a_c。理想合并范数条件等价于

`||v-v_c||² <= 2(r_Q²-||E_perp||²) = R_v²`。

若右边负则该理想族为空。base 参考时 a_c=0、E_perp=0；child 参考必须保留舍入导致的中心位移与 E_perp，不能无证据写成 Q=W+BA。两种参考的分母都使用完整 512 个 ACT 权重，branch 的可编辑部分仍只有 128 个。

这一节是理想实数合并范数问题。它与对 RN32 合并权重施加精确范数 gate 的机器问题不同；理想区间不是机器族的无条件外包围。

## 4. PRICE 的理想仿射保持与零空间

记 H 为 32×64 PRICE 特征矩阵，v_old=d A_old。理想保持条件是 H v=H v_old；围绕当前 child 的增量写成 H(v-v_old)=0。对每种预算中心，令 P 是 H 行空间的正交投影，p=P(v_old-v_c)。最小的被迫行空间位移为 p，所有满足保持条件的向量可写为

`v=v_c+p+n`，`n∈ker H`。

球预算还要求 `||n||² <= R_v²-||p||²`。右边为负表示理想保持族为空。于是任一特征 h 的可达实数间隔范围为

`s0-s1+h^T(v_c+p) ± sqrt((R_v²-||p||²)||P_null h||²)`。

未保护时用 `s0-s1+h^T v_c ± sqrt(R_v²||h||²)`。平方根均采用向外有理上界，因此输出区间可能略宽，不会由向内舍入制造不可达。

源码将所有 F32 特征转为精确有理数，清分母得整数行；用无容差 Bareiss 求 PRICE、ACT、合并三种秩。PRICE 独立行组成 M，G=M M^T；对 72 个特征与两个中心差，共 74 个 RHS 同时求解。每个解再独立核验原整数 Gc=rhs，计算 row/null 平方范数并核 Pythagoras；32 个 PRICE 行的 null 范数必须精确零。证书保留独立行、原 Gram、系数、精确余量。

**理想 Hδv=0 不等于实际输出 8 字节保持。** 分步 dot、乘 B 与加 base 的舍入可改变字节；反过来，实际字节相同也可能允许小的非零理想投影。因此本次不把该理想保持集合当作真实 PRICE 字节约束的等价实现。若日后构造候选，仍须原 head 逐字复验全部 PRICE 行。

## 5. F32 前向的条件外包围与原 F64 gate

本次机器区间复用已独立合成资格通过、原字节固定的 `bound.py`。它包含 F32 product/merge 误差、64 维 dot 的至多 128 个舍入节点、乘 B、加原 base logits、渐进下溢绝对项；平方根与全部运算向外用 Fraction。这里绑定实际固定 B，不能自动外推到任意新 B、全部 256 维或其他 head。

对于额外精确条件

`||RN32(W+RN32(BA))-Q||_F² <= L²||Q||_F²`，

相对 base 的合并半径由三角不等式外包围为

`r_total <= sqrt_upper(L²||Q||²) + sqrt_upper(||Q-W||²)`。

输入旧 bound 的 W 仅含被编辑的两行各前 64 列；完整层分母已经计入 r_total。它输出 |g_machine-g_base| 的条件上界。源码另用同一 rank-one 范数上界和实际非零 B，界定 A、dot 各部分和、branch 与最终 logits；若保守 envelope 未落于有限范围，结果会明确为 false，不能以有限中间值假设悄悄排除溢出。保存的 child logits 落于该外区间只是此输入的一致性检查，不是全后端证明。

原 `norm_report` 先做实际 F64 差、平方、归约、除法和 Python/C pow(.5)。本次 AST 固定其源码与数值常量，却 **不调用原 gate，也不假定实际 libm pow 的普遍误差合同**。额外 exact gate 是与原 gate 的交集；它不能替代原 gate、也不证明原 gate 接受的全部参数都在本次半径内。原 global gate 未纳入几何，只有在“更大的 ACT 层可行集合也不可达”时才可用作必要条件排除；不把它当作候选通过完整预算。

对当前重建 child，本次分别计算相对 base 与相对自身的 ACT 层精确范数检查，字段明确写 LAYER；不据此宣称其他 adapter 的 global gate 已通过。

## 6. 原始动作、固定温度推荐与 OOD

原始动作 tie 归 ACT0：目标 ACT0 需要 g>=0，目标 ESCALATE1 需要 g<0。因此上区间端点<0 才排除 ACT，下端点>=0 即排除 ESCALATE。不能把严格关系都替换成弱关系。

原 v2 使用固定 T=2688.9150390625；训练数据选出的冻结温度同样用于导出概率，原 base buffer 和 raw logits 不随它变化。理想 ACT 推荐需要 sigmoid(g/T)>=5/6，即 g>=T ln5，并且原 OOD 需要 |g|<=10T。这个门距 raw argmax 的零边界很远，翻转 raw 类别本身不保证研究推荐改变或成本降低。

源码用 z=(x-1)/(x+1) 与 128 项正级数给 ln(x) 的精确下界，尾项上界为 `2 z^(2N+1)/((2N+1)(1-z²))`。分别报告精确5/6对应的 T ln5，以及原 binary64 literal 5/6 的 log-odds 阈值；后者比理想5/6稍高。区间排除先与 [-10T,10T] 求交，并使用阈值下界，避免数值边界误排除。F64 margin subtraction 的 RNE 上界单独报告。

**实际 torch.softmax 的全输入误差合同尚未建立。** 因此这些是理想或明示条件下的推荐不可达；不会把 libm 身份、原72个概率观测或“距离很大”直接冒充全域实现证明。本轮没有新增 decoder 调用，也不调整 T、5/6 或 OOD 门。

## 7. 可得结论与不能替代的后续验证

相同前64特征字节、相同两字 base logits、相反 ACT 目标，足以给固定 deterministic head 家族的别名冲突；源码只在实际保存字节完全相等时记录。没有别名也不证明同一共享 A 可同时实现40目标。逐样本球上界只是必要条件；没有构造共同分类解，没有最小范数或最优质量声明。

所有秩、区间、误差与门槛结果都是已曝光缓存的数学资格。source status=passed 只表示资格计算和内部恒等式检查完成，不表示模型改善、BP 输赢、泛化或交易收益。本轮 0 新 head/encoder/decoder/backward/LP/候选，失败原样保存且不自动换预算或重跑。若可达空间仍存在，后续 direct/BP 试验须独立冻结支持、原预算参考、实际 F64 gate 与 exact gate 交集、PRICE字节门、原推荐成本、全部构造与验证开销；本轮不提前发起该试验。

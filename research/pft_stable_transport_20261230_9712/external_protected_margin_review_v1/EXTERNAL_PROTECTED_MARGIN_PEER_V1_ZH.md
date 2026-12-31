# 两项外部保护行与 choice margin 提交的独立只读审阅 V1

## 1. 结论和证据范围

固定审阅对象为 TrillionniumFoundation/hepta-private-ci 的外部提交 `7568b707064f411a5c98683e6716730e53382650` 和 `2ed13534be44a2410230517ec3b518c929ede5e5`。两提交把上一轮 Laya 权重编辑草稿推进为可运行的小型数值原型：已有保留父适配器的单行构造、基于原 K/H 的独立检查、共同坐标的数据分片统计聚合，以及从正确选项标签生成保护性 margin 不等式的候选求解器。作者公开记录 11 项 protected-row 检查和 7 组 margin 检查通过。结果归外部提交作者，本审阅没有重现它们，也没有把它们归为本线程实验。

对已明确限定的“小型、固定特征、普通浮点数值候选”范围，源码与公开结果的叙述相符；未发现推翻所报 7 组结论的静态数学错误。两次提交没有完成真实 checkpoint 编辑、原始特征采集、Torch 行路径验证、完整模型前向、发布后重新载入验证或物理多节点实验。它们也没有把数据分片的 primal 正规方程转换成参数分块的 dual Gramian。

部署前仍有具体接口缺口：

1. 数值接受允许 constraint_absolute 容差；正的目标 margin 不能单独保证严格正确 argmax。必须把数值残差、存储误差和实际前向误差一并纳入最终正间隔门。
2. 独立 stored-factor 检查、Torch 行路径、实际模型接受尚未接成一个有来源身份和完整成本的流程。
3. 数据分片只有五个字符串 context 字段和局部重复检查；没有完整 roster、typed axis、全局 objective/metric/storage/cost/version 契约。不能直接作为已经接通 Cell 的证据。
4. 当前本线程 typed bridge 的 MAX_DIM=32。Pythia 拟实验的联合 44 约束不在这个参考实现的维数范围内，不能因这里使用 NumPy/SciPy 可处理更大矩阵就声称已经接入，也不能更换 Pythia 已冻结求解。

本文只作静态审阅和文件身份核验：新求解器调用 0、源模块 import 0、测试执行 0、模型/图前向 0、云调用 0、Git 写入 0。文件读取、散列、打包和 Library 保全有真实元数据计算成本，不能写成“零计算”。

## 2. 来源、父提交和全文阅读边界

| 固定提交 | Git parent | 提交含义 | 本次文件数 |
|---|---|---|---:|
| 7568b707064f411a5c98683e6716730e53382650 | 68a6f39cd8a5d10e9096daafd0817079a3ba4662 | 保护 scorer 行编辑和独立 stored-factor 检查 | 9 |
| 2ed13534be44a2410230517ec3b518c929ede5e5 | 7568b707064f411a5c98683e6716730e53382650 | 保护性 choice margin 候选及非有限接受路径修补 | 5 |

Git author/committer 记录为 Qian QI，GitHub 登录名 ProfHepta；这标识提交来源，不代表其工作由本线程执行。Git 元数据原始时间分别为 2026-12-31T10:51:08Z 与 10:54:27Z。两提交树分别为 f3a11c67a180feb73d8d5a990539b84a909555fe、825efaf5e6ded5f3318c951b72fe19751db70908。不追踪后续可变 HEAD。

公开路径前缀：
`research/pft_inverse_boundary_20261231_debb7f791085/real_checkpoint_edit_v2/`。

已获取并完整阅读 14 文件，共 67,167 字节。其中 5 个 Python 源全文审阅，合计 42,339 字节；另 9 项为说明、manifest 和原结果。逐个重算 Git blob SHA-1 与 SHA-256；14/14 与 Git 返回身份一致，作者两份 manifest 内 8+4 个条目逐一匹配。详细原始响应在 ACQUISITION_V1.json，完整身份表在 SOURCE_IDENTITIES_V1.json。

| 子目录/文件 | 字节 | SHA-256 |
|---|---:|---|
| protected_solver/protected_row.py | 10250 | bdf1c7e3d61cc0d34e9987dbf49621e738b4178a6dd22eb8f6ea352f23085efc |
| protected_solver/independent_checks.py | 9175 | 530b4f4d7751ce8b2bb0edf006bc10a36840287d1690a5e5cc439475e22293ef |
| protected_solver/test_protected_row.py | 9400 | 7904865a963b2ac51a2cdda6a9def74e2561be33d59d3cba58f3db265db860a3 |
| margin_edit/margin_edit.py | 9442 | 115ab678cf59d3d7f65acb5a63f762355e22c9e24b9807fd88311f922123db36 |
| margin_edit/test_margin_edit.py | 4072 | 82fa8992174912c0c246c246c5d9adde33dd832bd7e7a54bff6fb41043d826c0 |
| protected_solver/NUMERICAL_CHECK_RESULTS.json | 361 | 73785a6531d18051f9e4f62176d1dc8e8073773a82a74e3fb5d347294f1c38ff |
| protected_solver/MARGIN_REVIEW_RESULTS.json | 779 | c3e985403ab0a6ee5aa2305d9e28875d52de94d81e7d8934f4c5caad461737a7 |
| margin_edit/analytic_checks.json | 1274 | c48144d7a0e2a7dd15549e21cfcec2aee0c6d24e88111fbee100d68a0dfad69d |

保护行 manifest 自身 SHA 为 d458878ef2fb27bfa19217aae558e5393c353edd83499bd4f7359df5d2d9dde7；margin manifest 自身 SHA 为 f721451647e0e4a581143152731ab57253186e69e24d2d3525ce41fda3c85203。其余四份说明文件身份见完整清单，不把获取来源记录当成原私有 checkpoint 的验证。

固定来源入口：
- [7568 提交](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/7568b707064f411a5c98683e6716730e53382650)
- [2ed 提交](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/2ed13534be44a2410230517ec3b518c929ede5e5)

## 3. 保护行求解：数学、实际实现与接受边界

### 3.1 精确问题及数值近似

使用列式特征 K∈R^(d×p)、H∈R^(d×n)，编辑行为 δ∈R^(1×d)，写入残差 R∈R^(1×n)。精确硬问题是 δK=0、δH=R，并在可行更新中选择最小欧氏范数。

若 Q 的列是 ker(Kᵀ) 的正交基，则 δ=zQᵀ，令 C=QᵀH，问题化为 zC=R。可达条件是 R=RC†C，最小范数解为 z=RC†。源码 protected_row.py 的 protection_basis / protected_solve 与这个方向、矩阵形状相符。

实现两次 SVD 并按声明的绝对/相对阈值截断，因此 Q 只是数值选定的可编辑子空间，不能把丢弃奇异值等同于原 K 的精确零空间。代码没有只检查投影残差：最终计算原 δK、δH−R、math.hypot(δ)，分别与 protection_atol、write_atol、update_norm_max 比较。完全保护时只剩零方向；不相容写入返回被拒绝的投影候选。这些关键区别被原测试覆盖。

accepted_float64_proposal 是上述普通 F64 数值条件的 conjunction。它不是存储后的接受，更不是原模型接受；上游 SVD 异常不会被包装成成功。原文针对微小非零奇异值、正规方程条件数和候选拒绝不等于精确不可行的限制是必要的。

### 3.2 父适配器与 F32 写入

row_candidate 先计算父有效行 base+B_parent A_parent，再用其输出构造 R。新因子为 B_new=1、A_new=cast_F32(B_parent A_parent+δ)。这保留父适配器的完整有效增量；只把 δ 存进新因子会覆盖父增量，源码已避开该错误。

单个输出行的 rank-one A/B 可以表达任意一条行向量。这一事实不能外推到旧草稿中任意多行 rank-one 适配器。源码显式限制 base/A 为 1×d、B 为 1×1，bias 固定。

F64 成功后 F32 舍入仍可使写入失败；源码返回 factors_finite，但始终置 deployment_accepted=false。独立 check_factors 不 import 求解器，重新读取父/新因子与原 K/H/Y，检查存储有效行的保护、写入和范数。它使用 Python float 产品与 math.fsum，属于独立普通浮点复核；这不等于 exact Fraction 或外向区间严格证明。

### 3.3 原生行与完整模型仍未执行

torch_port_check 函数存在，但两提交未执行它。它检查真实 CPU Torch 的 base F.linear、A F.linear、B F.linear 和相加，关闭 autocast；这是有用的下一层接口。其有效权重范数按父/新有效行分别 F32 合并、分别提升到 F64、F64 相减和平方求和，避免把 F32 相减范数误认为该指标。

实际函数对 before_K、after_K、after_H 三组各计算一条三层 F.linear 行路径。因此静态代码有 **9 次 F.linear 调用**，并不是一次实际过程总共 3 次。docstring 和 scope 中的“三次”宜限定为每条行路径的结构；未来成本账应按完整三组调用计数。当前执行次数确为 0，不由静态调用数推造实测。

三组行输出全部有限才继续比较；完整模型前向始终 false。Torch 行检查没有重新获取特征、tokenizer、mask、cache 或所有中间层状态，更没有验证序列生成。原文字面区分这一点，报告中应保留。

fp32_row_error_bound 包含渐进下溢的加性项，覆盖声明的顺序乘加/无溢出等算术条件。它不覆盖 FTZ、TF32、autocast、未知重排、特征误差；实现本身用普通 F64 计算界，没有外向舍入，因此只能作为条件诊断。原测试仅核一个顺序 F32 示例，不能把一次示例升级成通用数值严格证明。

## 4. Choice margin：不等式构造、最小范数与数值接受

### 4.1 标签成为真实线性端点约束的前提

对固定共享 scalar scorer，给每样本的所有合法选项固定隐藏向量 h_ij、正确标签 y_i、父有效权重 w0 和正目标 margin γ。每对竞争选项产生
D_(i,j)=h_(i,y_i)−h_(i,j)，b_(i,j)=γ−D_(i,j)w0。
则 Dδ≥b 等价于新有效行的正确选项相对每个竞争选项至少领先 γ。共享固定 bias 抵消。choice_constraints 的循环、标签范围和 pairs 记录与这个公式相符。

它需要真正位于 scorer.3 入口的逐选项特征，并且所有这些选项都合法。已有模型 logits、错误层缓存、不同 parent 或 mask 规则不能直接替代。该函数没有获取上述特征；其输入仍由后续实际 adapter 提供并绑定来源。

精确问题是 min 1/2||δ||²，约束 Dδ≥b、Kᵀδ=0。对精确正交 Q，设 δ=Qz、C=DQ，得到标准凸 QP。可行集非空时严格凸目标给唯一最小范数有效更新；这是由选择目标得到的唯一性，不是原始历史权重可识别性。限制到 C 的行空间在精确代数下不改变最优点。

### 4.2 求解流程与对偶方向

源码先对 K、投影 D 作两次相对阈值 SVD，得到 reduced basis；HiGHS linprog 找数值可行初值，再由 SLSQP 以显式二次目标和线性 Jacobian 提出候选。这里没有网络反向传播，但确实有 SVD、LP、QP、NNLS 数值优化，不能称为“不用任何求解”。

约束 Cz≥b 的对偶为 max_(λ≥0) bᵀλ−1/2||Cᵀλ||²，stationarity 为 z=Cᵀλ；源码符号正确。最后用近活跃约束的 NNLS 恢复非负 λ。NUMERICALLY_VERIFIED_CANDIDATE 同时要求：

- SLSQP success；
- 在原 D、b、K 上的数值保护/不等式/范数检查；
- stationarity 不超过 stationarity_absolute；
- primal−dual gap 落在声明的正负 gap_absolute 容差内；
- complementarity 不超过 gap_absolute；
- NNLS 没有 RuntimeError。

源码明确将对偶范围限定为声明的数值 reduced basis。即使原数组的可行残差过门，丢弃 K/D 方向、浮点 Q 的正交误差和普通 F64 计算仍不支持“原完整精确空间已经取得全局最小范数”的结论。basis_protection、projection、orthogonality 残差被报告，但后两项没有作为严格数学认证门。

零点满足全部 b≤0 时返回 ALREADY_SATISFIED，原矩阵验证一并返回；数值子空间无方向和 LP 未成功分别返回不同未解决状态。文档正确说明拒绝不代表精确原问题不可行。

### 4.3 两个已修复的非有限/下溢漏洞

protected_solver 的外部交叉审阅结果明确绑定当前 margin_edit.py 的 SHA 115ab678…，与 2ed 中的实际文件一致：

- 有限大数乘积可先溢出，得到非有限 slack；只取负 slack 的错误旧路径曾可能放过。当前 verify_candidate 显式要求全部 slack、leak 和 norm 有限，否则返回拒绝。
- 非零极小 δ 的平方范数可下溢为 0，错误穿过零预算。当前使用 math.hypot；公开反例 δ=10^-200、cap=0 已被拒绝。

这两项在第 7 组公开 margin 检查中再次出现。这里确认的是已发布源与已发布结果的对应，没有重新执行反例。

### 4.4 必须新增的部署 margin 门：一个纯代数边界

默认 constraint_absolute=10^-7。verify_candidate 接受 Dδ−b≥−10^-7，因此在忽略算术误差的理想解释下最多推出真实目标差 ≥γ−10^-7；γ>0 本身不够。

无需数值实验即可给一个静态反例：两选项 h_0=0、h_1=1，正确标签 0，w0=0，γ=10^-8，δ=0，K 无列，cap=0。于是 D=−1、b=10^-8，检查器的违反量为 10^-8，小于默认容差，保护与范数均为 0，所以其 accepted_numeric_constraints 可为真；新 logits 仍相等，不具正 margin。此例只说明这个公开检查器的容差语义；不声称 SLSQP 在此输入必返回零，也不否定其名为 numeric 的候选接口。

最小接入修补是在独立最终接受层要求：
γ > 数值不等式误差上界 + 存储有效更新造成的差分误差上界 + 原生前向差分误差上界，
并直接核验所有实际 logits 的严格目标间隔。若普通 F64 残差本身没有可靠误差上界，优先以最终原生输出和规定的 strict margin 为接受对象，不能将该式中的数值误差只取 10^-7 而忽略计算误差。每条标量输出误差界为 η 时，成对差分通常需要两项误差之和。合法选项 mask、tie-break、stop/cache/processor 语义必须同源。

## 5. 数据分片统计：本次改善和仍缺的 typed 契约

local_statistics 对固定公共 basis B、每个数据分片 H_i/R_i 和非负对角全局样本权重 Ω_i，生成 A_i=H_iᵀB、S_i=A_iᵀΩ_iA_i、g_i=A_iᵀΩ_i r_i，以及残差平方。merge_statistics 按 owner 排序、补偿加和，拒绝重复 owner、重复样本和 context 不一致；全局 prior 只加一次：
S=ΣS_i+τBᵀB，
g=Σg_i+τBᵀB z0。
对于非正交 B，这个 BᵀB metric 比直接加 τI 更符合有效参数增量的范数。原始 check_sharded_solution 从原 H/R/weights 重算 objective、gradient、保护和更新 norm，明确 hard_write_claim=false。

这些是 **data-shard / primal** 统计：所有分片共享同一组未知坐标 z，按样本加正规方程。它不是 **parameter-shard / dual**：
G_i=C_i M_i^-1 C_iᵀ，G=ΣG_i，Gλ=b，z_i=M_i^-1C_iᵀλ。
后者所有参数块面对同一个端点残差 b；前者各样本贡献行式观测。两个 S 的形状即使偶然一致，也没有自动转换。独立的 full-target 解不能相加，否则一般把同一残差满足多次。

相对本线程 typed bridge，这里的字典协议还缺：

- axis discriminator 和不同统计/solution 类型；
- parent、feature、protection 之外的 objective、metric、variable/residual layout、units、storage、cost、implementation/version 共同绑定；
- 固定完整 owner/sample roster。当前只检查传入集合内部不重复，遗漏一个 shard 仍可生成另一个子问题的候选；
- 严格 canonical wire、强制原始统计重算与解绑定、批量预算和异常 partial-work 记账；
- 参数块 recovery、共同 λ 与完整端点 assembly 的独立接受。

context 的五个值只是非空字符串，basis 值还会对 B 算 array_id；其他四个字符串并不自动证明输入属于其所称 parent/feature/targets/protection。原始独立检查比仅相信 S/g 强，但必须由实际 adapter 绑定完整原始数据，否则检查的仍可能是错误子集。

可复用边界是把 local_statistics 的原始数学输入作为 typed data-axis builder 的来源，而不是原样信任其字典。参数分块则须从原 C_i/M_i 生成另一 typed family。原型可用作浮点对照，不应覆盖原 exact Fraction 身份/维数/预算门。

附带的来源硬化点：local_statistics 检查了 S/g/residual_square 的有限性，但返回的 weight_sum 没有再次检查。有限权重之和可以溢出，例如两个 10^308、零特征和零残差；数学统计仍为零而辅助 weight_sum 可为 Inf。此项不会推翻已报的非零正常例或自动产生部署接受，但在严格 JSON/Cell 接入时必须拒绝非有限元数据，或改用有声明的精确/缩放求和。此为源码的静态边界观察，没有实际运行该例。

## 6. 公开检查结果与成本口径

### 6.1 11 项 protected-row 检查

原 NUMERICAL_CHECK_RESULTS.json 报 11 tests、0 failures/errors/skips、successful=true，NumPy 2.3.5。测试全文覆盖：
父适配器保留与损坏拒绝；完全保护；不相容写入；原 K 拒绝截断泄漏；原 H 拒绝丢弃写入方向；预算拒绝；非零微小更新不能穿过零预算；F64 成功而存储 F32 失败；加权两数据分片与原始增广最小二乘比较及重复/context 拒绝；一个顺序 F32 算术界示例；有限输入引起溢出时拒绝。

| 原记录 | 数值 | 真实计时范围 |
|---|---:|---|
| wall_seconds | 0.0823072469975159 s | unittest body |
| cpu_seconds | 0.08229860999999994 s | 同一 body 的 process_time |
| torch_row_check_executed | false | 未执行 Torch 行函数 |
| real_checkpoint_edited | false | 未编辑真实 checkpoint |
| physical_multinode_executed | false | 未执行物理多节点 |

计时开始于 imports 完成后，并在 JSON 写入前读结束时间；不含 Python 启动、导入、源码构建、先前开发尝试、结果持久化。无整个 child-tree CPU/wall/RSS、终态 operator receipt 或固定执行环境封装。不能与本线程 bounded Colab whole-child 成本直接作速度比。

### 6.2 7 组 margin 检查

| 组 | 原结果 | 可支持的范围 |
|---|---|---|
| analytic_protected_minimum | δ=[0,2,3]，dual gap 0 | 一个解析保护 QP 的已知解 |
| actual_norm_cap_rejects | passed | 同例 cap 从 4 改 3 后拒绝；这里的 actual 指数值范数门，不指真实 checkpoint |
| opposite_required_margins | 0≥2 的矛盾 | 一维相反约束的精确不可行例及数值 LP 拒绝 |
| full_protection_zero_and_nonzero_targets | passed | 无编辑方向；已满足时零更新 |
| original_protection_rejects_rank_truncation | passed | 原 K 漏出门拒绝近零方向误放行 |
| labels_to_actual_choice_differences | logits 约 [0.75,0.25,0] | 一个三选项小数组的标签差分构造；actual 不等于真实模型 |
| peer_overflow_and_zero_budget_underflow | passed | 两个已公开非有限/极小范数边界 |

七组全报 passed。test_margin_edit.py 的静态序列包含七次 solve_minimum_norm 顶层调用和两次直接 verify_candidate 调用，组数不能当成 SciPy 内部函数评估次数或模型 forward 次数。实际 LP/SLSQP/NNLS 内部工作、迭代日志和峰值内存没有完整发布，不能自行补造。

原 analytic_checks.json 的 wall_seconds 为 0.03648472300119465 s，计时在 run() 内、imports 后开始，报告返回前结束；没有 CPU/RSS 或整个进程计时。文档写 NumPy 2.3.5、SciPy 1.17.0，但该 JSON 本身不包含完整环境锁定。七组不是 Laya checkpoint 的修改实验、模型质量实验或端到端性能实验。前面的 MARGIN_REVIEW_RESULTS 也没有独立成本字段，不与七组耗时相加推算总研发成本。

## 7. 相对上一轮审阅、Cell 与 Pythia 的变化表

| 问题 | 上一轮固定 0497/8e 审阅时 | 此次新增 | 尚未闭合 |
|---|---|---|---|
| 已知输入/目标如何决定更新 | 单行保护伪逆草稿 | 可运行 F64 SVD proposal；原矩阵门 | 全权重历史不可识别；模型/系数并非仅由答案给出 |
| 保留 parent 与因子写入 | 需明确 D_new=D_parent+δ | 代码已完整保留；F32 失败小例 | 真文件写入、重载、全字段和原生范数 |
| 分类目标与写入量 | 固定层/目标协议草案 | 从逐选项特征和正确标签构造 D,b；QP 选择 | 原特征采集、严格 margin/native gate、合法选项语义 |
| 保护约束 | K/nullspace 理论 | 原 K 残差拒绝数值截断漏出 | 真实 protected panel、存储/前向保护指标 |
| 数值边界 | 无本目录已执行小例 | 11+7 公开检查、两 false-accept 修补 | 精确/外向保证、完整运行账与全部极端输入资格 |
| 数据协同 | S/g 草稿 | common-basis weighted shard merge + raw gradient check | 完整 roster、typed/identity/cost wire、物理协同 |
| 参数协同 | shared Gramian 有独立理论 | 本目录没有新增 dual-block 生产路径 | 同一 λ、参数块分配/回收/assembly 接入 |
| Cell 生产接口 | byte/evidence/range gate 与真实编辑之间有桥接缺口 | 没有 Rust/生产 Cell 修改或 host dispatch | 类型适配、来源验证、接受/发布/生效链 |
| Pythia 单次实验 | 独立已冻结设计 | 没有执行或修改 Pythia | 不直接复用 Laya 特征/parent；typed MAX_DIM32 不涵盖联合44约束 |
| 高效无网络 BP | 固定线性层可不用网络 BP | 小型 SVD/LP/QP/NNLS 原型支持该窄范围 | 不等于无需特征成本/导数/优化；无端到端速度证据 |

这批源码实现的是冻结上游特征的线性编辑问题。margin 文档中的确定性边界控制等价也只是对同一个有限维端点选择的重述：固定 T 时常值控制实现 z，积分能量为 ||z||²/(2T)。它没有从未知权重反推 FBSDE 系数、没有减少观测需求，也不能推出任意深度模型的去中心化全权重训练。

## 8. 最小接入顺序与不新增计算的判断

本轮结论允许接纳这两提交为真实的外部开发进度，并重用其小型数值证据，避免再执行同样 11/7 组。接下来的实际接入应顺序固定：

1. 明确 scorer 层、parent 全身份、数据拆分、逐选项特征来源、K/H/labels、mask、bias、存储和实际范数定义；只把原始输入送入对应 typed family。
2. data-axis 走完整全局样本 roster 与 weighted/prior-once 合同；parameter-axis 另走共同 residual / dual Gramian。32维参考限制不能隐式放宽。
3. 候选只在声明的数值子空间内提出；拒绝状态保留。按原父完整 adapter 编码 F32，并从真实存储重读独立检查全部字段。
4. 用最终实际 logits 与严格正间隔、保护、预算门接受，完整计入特征获取、SVD/LP/QP/NNLS、serialization、原生行与模型前向、I/O/网络/重试；同一过程不能用 body time 代 whole-child。
5. Cell host 的数学/原生接受与 candidate publication/activation 分开记录，不能从 JSON passed 或 evidence hashes 推出生产激活。

这些是针对现有源码的接口要求，不是授权新的科学调用。本审阅未更改对方源码、typed bridge、已冻结 Pythia 或 Git 分支。

## 9. 审阅记录、成本和文件保全

14 个公开源码/结果原字节保留在 source/。源获取使用 GitHub 正常只读接口；对 Git 对象与本地源作 bytes/blob/SHA 核验，没有导入被审代码。SOURCE_IDENTITIES_V1.json 的 metadata_stage_cost 仅指首次保存 14 源与身份核验的进程阶段：CPU 0.004859146000000009 s，wall 0.004885191003268119 s，peak RSS 10624 KiB。它不包含工具服务耗时、完整人工静态审阅、后续打包或上传，不能标成完整审计总成本。

READ_SCOPE_V1.json 明确逐文件全文阅读及零科学执行；SOURCE_AFTER_CHECK_V1.json 将记录封存时逐个源 SHA 与前表一致。包保留原始获取、身份、报告和输入/结果来源，不把公开源码包冒充私有 checkpoint 或原始运行日志。Library 收据在包外独立保留，避免自指 manifest。

审阅者：本线程 interval_verify 子代理。所有作者公开运行结果均以原记录引用；本次没有申请或执行复跑。




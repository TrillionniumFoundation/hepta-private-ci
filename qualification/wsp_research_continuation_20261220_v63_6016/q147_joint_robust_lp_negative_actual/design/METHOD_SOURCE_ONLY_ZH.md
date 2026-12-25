# 新旧约束共同进入的 Q147 存储稳健 LP：冻结数学合同与源码接口

**状态：SOURCE_ONLY。** 本文件和两个新模块没有执行。没有生成新矩阵、求解、新候选、舍入、Actor、forward、native 或 DP。上一单次 LP 的全部负结果及结束审计失败保持原样。新请求必须独立经根节点审阅，不能重放原 V1/V2 key。

## 1. 具体问题

继续使用同一原 P196 中心、原外盒半宽、同一 E6 原 F64 B49 和 body。仅编辑 147 个 continuation 参数，坐标按动作 1、2、3 各 48 权重加偏置排列。使用原四个输入 ZIP，不改变六个恢复目标、1,569 状态联合闭包、mask、first-legal 规则或历史 margin。

旧 13,165 活动行和新 5,086 比较一起进入一次 LP，固定顺序为全部旧行、再全部新行。变量仍是 (q,τ)∈R^148。旧活动行来源为 8,865 个 old 和 4,300 个 new；新目标行含 2,506 strict、2,580 weak，其中 1,336 为固定终止通道之间的常量比较。后者也保留在 LP；strict 常量行可限制 τ。

旧 17,116 常量比较和 16,404 固定 B trust 不重新构造 H·B，沿原 complete COMMON 合同检查保存的 exact scalars。复用的先决条件仍是 E6、COMMON 模型的 canonical_without_Q 完全相同、49 个 F64 B 字和所有非 Q 字段一致；该门必须在 solver 前，存储后再次读回。原 196 头部 R4 继续独立验收。

六目标位于已曝光 128 IID 组，旧行为合同覆盖原 49 世界。已完成的 after-only 审计没有找到同世界原件或同完整精确 H48 的直接反向约束对。它不证明本联合 LP 可行。若来源审核发现真正相反且不可相容的原行，必须先报告而不能删行继续求解。

## 2. 外盒与每坐标 RN32 上界

原 P196 的第 j 个 Q 坐标原区间为 [P_j−h,P_j+h]。与上一合同相同，令

    L_j = ceil_F32(P_j−h),   U_j = floor_F32(P_j+h).

这里 ceil/floor 是数值顺序上的有限 F32 向内端点，并经相邻 F32 的精确比较验证。COMMON 保存的历史 reserve 内盒不替代此区间。

设 x_j∈[L_j,U_j]，q_j=RN32(x_j)。因为 L_j、U_j 已是 F32 且 RN32 在实数顺序下单调，

    L_j ≤ q_j ≤ U_j.

正负零数值相等，不改变此结论；存储的零号约定仍由原 rational_f32 和 candidate freezer 执行。超出精确盒的数值 solver 点不能借此定理获得保证，也不允许先 clip 再假装原返回。

令 M_j=max(|L_j|,|U_j|)。M_j=0 时区间只有零，取 r_j=0。否则取

    e_j = max(floor(log2 M_j)−24, −150),   r_j=2^e_j.

则对本区间所有实数 x_j，|RN32(x_j)−x_j|≤r_j。正规数所在 binade 的最大半 ULP 是 2^(floor(log2 M_j)−24)；次正规和零附近的半步长为 2^-150。在 binade 上界恰为二的幂时该表达可能更保守，但不会低估。原 finite-adjacency 盒严格位于 (−2^127,2^127)，没有 F32 溢出问题。

实现只用 Fraction 的 numerator/denominator bit_length 定位 binade，并用相邻二次幂作 exact witness；不用浮点 log2。147 个 r_j 固定于原盒，绝不根据求解结果、当前松弛或 AUC 调整。

## 3. 每行存储误差与保持旧含义

对任一原线性比较 a_i·q≥b_i，定义

    E_i = Σ_j |a_ij| r_j.

由三角不等式：

    a_i·RN32(x) ≥ a_i·x − E_i.

因此使用以下共同充分内域：

- 旧活动行：a_i·x ≥ b_i + E_i。b_i 是 original_active_rhs，含原 margin。旧 margin 不改，τ 不进入这些行。
- 新 weak：a_i·x ≥ b_i + E_i。
- 新 strict：a_i·x ≥ b_i + E_i + τ。
- τ∈[0,1]，目标 max τ。

若 x 精确满足这些约束且 τ>0，则一次 RN32 后全部旧 closed 比较、新 weak 和新 strict 原比较通过。常量行 a_i=0 的 E_i=0；也不能因没有 Q 项而丢弃。

τ 是新 strict 的额外动作排序裕量。E_i 是存储误差上界。两者都不是价值、收益或 NDU 增量。旧正 margin 已经包含在 b_i，不得被 τ 替换或减小。

同一盒内可能存在满足原存储比较的 F32 点，却不满足这个充分内域。因此 solver infeasible、τ 非正、预算失败、浮点末点或最终舍入被拒绝，都不能升级为整个 F32 域不可行。缺少直接反向行同样不能升级为可行。

## 4. 原有理 RHS 到 F64 的保守方向

旧 original_active_rhs 可能不是可精确表示的 F64。新源码先用 Fraction 精确形成 B_i=b_i+E_i，再构造

    β_i = ceil_F64(B_i).

实现保留 normal float(Fraction) seed；若其 exact lift 小于 B_i，则仅向 +∞ 移动一个相邻 F64，并要求

    previous_F64(β_i) < B_i ≤ β_i.

每一行都作该 exact 方向与相邻门。遇到转换溢出、非有限数、门失败即在 solver 前失败，不能放宽 b_i。零采用数值 +0，前驱为负最小次正规数，不用 raw-bit 顺序代替数值顺序。

数值 LP 写为

    −a_i·x + t_i τ ≤ −β_i,

其中 t_i 仅在新 strict 行为 1，其余为 0。此方向只能收紧原 RHS。所有 H/bias 系数保持原 exact F64 值，逐项要求 Fraction.from_float(converted)==coefficient。

这不同于直接对 old compiled["rhs"] 求解；该数组来自历史 proposal 的旧收紧。本方法复用 compiled["A"] 的已核原字，但只读取 compiled["original_active_rhs"]，明确不使用历史 compiled["rhs"]、lower、upper 来替换本次原 RHS/原外盒。

## 5. 数值 solver 与精确保证的分界

上述蕴含要求“精确连续可行点”。HiGHS 的 status、tolerance、残差显示和正 τ 不证明这个前提。即使矩阵和 RHS 保守构造，数值算法仍可能在 1e-9 的 feasibility tolerance 范围附近返回点。

因此新请求仍只用一次 highs-ds，先完整保存唯一 OptimizeResult、所有 warnings、实际矩阵与唯一返回向量，然后：

1. 唯一有限 148 向量对应唯一候选，不按旧门或价值挑选返回。
2. 对其前 147 坐标各做一次原整数 RN32；不 clip、补邻点、增加步或第二 solver。
3. 保存完整 gzip 后读回 196 头部，检查 147 个实际 F32→F64 字和 49 个原 B49 字，所有非 Q 字段相同。
4. 在真正存储字上执行原完整 5,086 新比较和 46,686 旧后验，保留全部失败。
5. 原外盒/R4、源与 runtime、完整输出及关闭流也必须通过。任何失败均不得接 Actor/价值验收。

不增加第二次 pre-RN exact 点积扫描；RN 理论仅说明新收紧的目的，最终实际资格仍由唯一存储后验给出。τ=0 时该理论不保证 strict，但仍不另选点；最终 exact strict 后验自行裁定。

## 6. 最小源码与既有接口

新 source/joint_robust_rows.py 只做三类工作：

- coordinate_cushions(domain, ...) 从原 directed_outer_box.build 返回的 lower_exact/upper_exact/bounds 导出 147 个 r_j；
- 从已资格 compiled["A"]、identities、original_active_rhs 逐行构造旧原义行，完整扫描 13,165×147 个系数字，不重跑 COMMON compiler；
- 与 compile_action_rows.compile_rows 已给出的 5,086 Row 串联，计算 E_i、保守 F64 RHS，保存逐行来源、E 的完整十六进制分子/分母、上界和前驱 F64 字。

每行保存原 RHS 的原文件索引，而不重复嵌入大有理数；原 EXACT_VALUES.rationals 完整继续绑定。没有选择 safe witness、重标标签、重解码不同世界或丢弃重复/常量行。

source/joint_single_lp.py 只把这些行写入一次数值 LP。原 single_lp.py 的 record_array 与 retain_result 作为未改的原始结果保全 helper 使用；不调用其原 solve_once，不修改它的全局常数。每块最多 256×148=37,888 元素，solver 单向量最多 18,251 元素，均低于该原 helper 的每数组 72,760 元素及 4 MiB 门。

继续原字复用以下实现：bind_lp_inputs.py、load_shared_problem.py、shared_rows.py、shared_q147_codec.py、directed_outer_box.py、compile_action_rows.py、freeze_lp_candidate.py、exact_shared_final.py、两个 RN32 helpers。所有数据仍为当前四个完整 packet。新父/入口尚未生成，也尚无可派发 request。

新正式入口需对旧 ending audit 的具体 /proc/self/maps realpath 失配做最小源修复，按本进程实际 canonical path 精确绑定；不能放开任意 /proc、修改旧 V2 失败或为收尾重跑旧科学。此运行封套修订与数学两模块分开交根审。

## 7. 固定数量与资源建议

| 项目 | 数量/上限 |
|---|---:|
| 新唯一数学问题 | 147 Q + τ = 148 变量 |
| LP 行 | 13,165 + 5,086 = 18,251 |
| 原旧 origins | 8,865 / 4,300 |
| 新 strict / weak | 2,506 / 2,580 |
| 新常量行 | 1,336，保留 |
| 盒 RN32 cushion | 147 |
| 旧 dense 系数字读取 | 1,935,255 |
| 旧 reserve 精确乘积与累加 | 各≤1,290,170，零项可省但计读字 |
| 新 reserve 精确乘积与累加 | 各219,912 |
| guarded RHS 精确相加、F64 seed、方向门 | 各18,251 |
| RHS nextafter | ≤36,502 |
| RHS F64 exact lift | 54,753 |
| dense LP 系数格 | 2,701,148，21,609,184 B |
| matrix pages | 72，每页≤256行 |
| 新求解 | 1 call，highs-ds，20 s /1,000 iterations |
| 新唯一候选 | 1 gzip，147 RN32，0 B49 量化 |
| 新存储比较 | 5,086，219,912 exact products |
| 旧后验 | 完整46,686；活动行13,165，其原缓存点积上限保持 |
| 新 Actor/body/Bdot/native/DP/training | 全0 |

原COMMON解码、38,483有理数、固定常量/trust门、原294外盒端点及完整非Q/输入/运行时核验若在新请求中再次执行，都必须计入新实际CPU和计数，不能因为可复用数据而记成免费。若随后决定复用上一实际域原件，须先冻结它与 P196 的完整来源检查及节省的具体操作，不能静默切换。

建议维持原 child45/46 CPU、wall60、1GiB、solver20/1000；原输出writer每件1MiB、总64MiB和失败前缀门继续。dense矩阵变大与新增 reserve 页全部计入实际保全容量；封套冻结时须核完整序列化上限。当前仅冻结算法数量，不用尚未审过的封套宣称可执行。

## 8. 解释范围与后继

新问题针对上一结果的两项具体缺口：8 条 weak 边界没有存储余量；517 条旧行为失败的约束根本未进入该 LP。它不改变旧margin，不复活其他硬标签训练，也不把此问题可行性预先当作结论。

如果唯一新候选通过全部精确存储与运行门，下一阶段仍需单独绑定原 Actor 的 BLAS/完整score语义及固定177的价值、路径调用成本与风险指标。保持 H 和147参数维度不增加 head 算子，并不意味着动作改变后整条轨迹费用不变。当前没有该阶段的资格或数值结果。

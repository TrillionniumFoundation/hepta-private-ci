# 固定 paid face 的多点顶点包络：实现与接口 V1

状态：SOURCE_ONLY。新 namespace paid_face_vertex_bundle_v1；原 two-pass123、五件已审设计与 ROOT 接受原文完整保留。
本包没有执行 Python AST、导入、fixture、候选、参考、普通测试、模型、provider 或 Git ref。没有新运行器。
设计依据为 0d1fc238fae4511e196416b7bfa54c73c1df723f / ced5ec437b740955e2104dd223119833d419eabd；ROOT 设计接受为 3d7d1a2e371d5b8f0bc6bcf33cc43aae2f381263。

## 1. 唯一入口与目标

evaluate(base, *, expected_scope, epsilon, queries, work, progress) 接原 TV104 Problem / Scope、原 caller-owned Work、新 Progress。
queries 是 1..8 个本包 Query(weights, point_id)。所有权重先完整准入，然后才调用任何原 two-pass 点入口。
必须把 base.binding 本身作为 expected_scope；这个对象绑定方便检查派生关系，不是物理来源认证。恢复后的调用者应直接使用已恢复 base.binding。
所有查询由同一 base 通过 dataclasses.replace 构造；只替换权重和 DAG/各叶的 point_id，TV 行、固定行、费用、报告表、情景、其他 scope 声明保持。
原模型数 K≤4，固定 paid face 有 k≤K 个坐标。未付费坐标仍在完整轴且权重0；已经付费的零权重坐标不删除。
epsilon 仍为原512位规范 Fraction，0≤epsilon≤1/k。权重逐项及共同分母仍遵守原128位门；没有缩到32位，也没有放宽原叶门。
本包初步检查 base 的形状/权重/叶模板；每个派生点仍经过原完整图、报告、TV、费用和 scope 准入。它不接收外部已求值结果或缓存。
源及调用方 Work 在单次调用期间不能被并发修改；这里的 frozen dataclass 与原类型是接口约束，不是对任意 Python 对象内存的防篡改机制。
目标固定为 R(w)=inf_{P∈同一逐节点矩形TV集合} J_P(w)，其中完整图/策略、报告、费用、paid face 和不确定集合均不随 w 改变。
本包不对其他控制策略取max，不跨paid集合；global_policy_gap、cross_paid_set_gap、physical_cost、calibration_coverage、representation_error均为None。

## 2. 每条平面来自一个完整真实调用

points.collect 对每个查询仅调用一次原 rectangular_tv_two_pass_v1.evaluate，传入同一个 Work，不新建外层预算或时钟。
原 two-pass 内部完整准入、每叶一次、lower选行、完整P*非叶value/gradient、原Gap均保持。原点逆100000/full inverse200000/100M硬帽不改。
一个点返回后，先保留原 Progress、完整 Result 和 local_returned，再执行外层时钟检查；晚取消仍能取得原返回。
核对 original_source、expected_scope、完整P*的model/source、权重对象、费用对象、完整paid face，以及不同点的完整uncertainty_spec。
新的模型仍可能随查询点改变；每条cut只使用自身那个完整可行P*的值/梯度，绝不拼接不同P*的梯度或给R强行声明精确梯度。
点记录按查询顺序保存。不同查询允许重复权重或point_id；数组索引和完整 source 保留区分，标签不承担数学认证。
提交点后维护两项安全fallback：所有已提交点的最小原Gap.value_upper，和最大lower对应的真实查询点。并列选择最先点。

## 3. 顶点相关的 affine cut

令 r=1−k epsilon。若r>0，用 z=(w−epsilon·1)/r，z位于完整k维simplex。
原Gap保存的第j条 VertexRecord 已给出该截断单纯形顶点方向的带符号支持上界 c_ij；直接读取其 cumulative[-1]。
对第i个完整模型及同点真实梯度，凹性切线在每个顶点≤U_i+c_ij；对顶点作凸组合得到 R(w)≤A_i(z)=U_i+Σ_j z_j c_ij。
各顶点的梯度区间最大值不必由同一个梯度同时取得；上述是逐顶点上界插值，没有伪造共同最大化梯度。
每条cut保留完整原点和全部 VertexRecord，包括原vertex、direction、selected_gradient、products、cumulative。
代码核对Gap.source的值和gradient与该原P256结果一致、face权重/epsilon同对象、顶点数/维度及原单点最大上界。
令D_i为原paid权重共同分母，e_d为epsilon分母，S=2^256，T_i=S D_i e_d；保存整数B_ij=T_i(U_i+c_ij)。
r=0或k=1时域只有一个权重点，直接取所有完整模型U_i的最小值，不除以r，不运行LP基枚举；仍保留paid零轴和全部原点。

## 4. 完整有限LP

对r>0、k>1求H_raw=max_{z∈simplex} min_i B_i·z/T_i，然后H=min(0,H_raw)。
Result.lower=max_i L_i，selected_point指这个已完成真实查询；gap=H−lower，负gap显式拒绝，不clip为0。
对所有i，有H≤原第i点Gap.value_upper及gap≤原第i点Gap.gap_upper。源码在返回前逐项再核。
LP没有增加“0”这第九条cut；0仅在完整LP之后截上界。负目标和带符号梯度不改变基枚举。
支撑集大小s时枚举s个坐标和s条活跃cut；总数Σ_{s=1}^{min(k,m)} C(k,s)C(m,s)≤494。
每个s×(s+1)矩阵行为[B_i,−T_i]。删除每一列后做至多4!项有符号Leibniz行列式，带交错符号得到齐次零向量。
归一分母为前s个余子式之和；0则SINGULAR。否则统一正号，检查非负权重、和为分母及所有m条cut不等式。
重合、退化和负权重基不删除其记录；完整基目录穷尽后才把最大的可行t作为LP最大值。基之间用整数交叉乘积精确比较。
有限顶点存在性及枚举完备性的完整证明沿已审设计；目标t向下无界不妨碍有限最大值存在。
未穷尽的最大可行t只是LP最大值的下界，不是R的上界。部分枚举只可使用已保存scalar_upper；completed_lp_upper保持None。
精确LP witness映回完整模型轴，未付费坐标0。它可能超过原128位权重门，故witness_is_evaluated_point=False，不自动作为下一次查询。

## 5. 整数位宽与最后向上输出

原P256值分子≤9S、signed gradient端点≤S，原权重共同分母D_i<2^128、epsilon分母<2^512。
T_i<2^896；Σ绝对方向≤2，因此|B_ij|≤11T_i<2^900。源码逐行验证分母/系数位数和幅度。
4×4乘积<2^3600，至多24项使余子式绝对值<2^3605；归一分母<2^3607。
所有行可行性交叉运算<2^4512；不同基目标比较<2^7216；独立8192位门覆盖这些未约分整数。
每个mul/add在实际运算之前检查输入位数和未约分上界；fraction转换/gcd/除法也只接受该有限域。越帽拒绝，不舍入。
最终gap用与L相同的P256分母作精确整数差；其分子/分母<2^3872。映回权重的中间量<2^4120。
upper_p256_units=ceil(S·H)用整数整除实现；精确H和gap仍同时保留。向上端点不能代替完整Fraction证据。
这个界不把原物理/校准误差置0；它只组合原同目标数值包络。

## 6. 共享Work的实际收费位置

Meter在阶段开始先对同一个原Work.take预留，再检查时钟；没有内部创建新Work、重置、退款或自行延长deadline。
perform保存当前kind/参数/成本，记attempted后检查时钟，执行有界操作，保留返回值和completed/by_kind，再检查时钟。
每个阶段有硬的内部logical-operation帽；下表是源码显式整数操作、组合检查和有限记录处理的保守总数，不是CPU指令、bigint位操作或物理费用。
复合成本（如header32、复制node32、比较32N+8E）覆盖固定字段/tuple控制处理；逐个大整数乘加、gcd、比值转换和比较另在Meter中记账。
原two-pass调用本身仅在薄层记一次入口；它的所有实际Work预留仍由原实现累计在同一个Work，不包含在薄层成本中。
work_before/work_after仅是6个有界标量快照；完整原Work及各点Progress保留真实库计数和原secondary，不复制调用方任意扩展的by_kind目录。

| 阶段 | 源码保守logical数 | 阶段预留 |
|---|---:|---:|
| 全部query与base初步准入 | 17019 | 65536 |
| 每点构造、调用、绑定、fallback | 234+64N+8E≤20778 | 65536 |
| cut整数化、原记录核对、排列表 | 2159 | 16384 |
| 每一个支撑/活跃基 | 867 | 1024 |
| 最终值、witness、所有点比较与原件引用 | 1719 | 2048 |

session界为149+257·62+8·113+32；N≤257、E≤512。无叶的Chance检查比62更小。
setup界为6+8·197+513+32+32。513=Σ_{s=1}^4 s!(s²+2)，包含排列奇偶计数。
basis界为32+24+80+600+2+4+6+4+80+3+32；600=5·24·(4+1)，8行可行性最多80。
final以≤505阶段、≤494基记录计，result_fields为64+494+2·505=1568；其余含结束检查≤151，总≤1719。
所有阶段各自的attempted/completed/by_kind对保守预留可检查；一次最多1+8+1+494+1=505阶段。
总薄层预留≤65536+8·65536+16384+494·1024+2048=1114112，仍在原100M下累计。
每个原最大图点可预留至78814264；多个最大图点可能在原预算内中止。8点是调用次数帽，不是保证8个最大图都完成。
时间门是原caller绝对deadline；Gap仍使用其原最多5秒局部门。bigint/gcd单个操作不保证被异步打断，前后合作检查的含义不扩大。

## 7. 失败与有界保留

fresh Progress检查在任何调用前；复用Progress不覆盖其旧primary，也不会新调用点。首次入口绑定原输入/Work后再进入try。
每个点记录在预留前加入，包含新原PointProgress；每个基记录和attempted_bases在其预留前加入。失败精确反映“已尝试但未完成”。
当前minor保存最后部分乘积、permutation、term_index、subtotal，所有已成余子式保留；归一量及已经检查的全部行保留。
全图最多8个原点及其原Progress、8个cut、494个基记录、505个阶段记录；full failed raw input按原引用保存，不对恶意任意对象承诺序列化大小。
单个基的有界整数/小索引引用保守≤128个，每个≤8192bit；该界不含共享原点对象，也不等同Python RSS或JSON字节门。
没有保存所有行列式排列历史；保存当前minor计算前缀和最终全部余子式。原Gap顶点的每个产品/累计原文全部保留。
最后Result先赋给progress.provisional，再作末时钟检查；失败仍留下完整候选Result和failed阶段，progress.returned=False。
成功返回的Result.stages指向完成后的记录；late failure时work_after仅是provisional时刻快照，实际终态要看Progress.work和原异常。
本层只有原异常对象与traceback的保存及裸raise，没有文件写入/cleanup可替换primary。原Work/Gap的secondary照旧留存。
结果是内存对象，不是持久化承诺；本包不新增artifact writer或硬编码磁盘容量。未来运输必须为真实原件另绑其已有预算，不能把这里引用数当文件字节帽。

## 8. 普通方法和审阅分组

新普通8方法含13次公共evaluate尝试：7返回、6预声明拒绝/中止；原two-pass点24尝试24返回，23提交到bundle，另1为末检查取消前已返回的原点。
计划覆盖解析内点改进、重复cut与494基、非连续paid面、epsilon=1/k、512位epsilon、单坐标、非法输入、完整TV行、部分枚举及两处晚取消。
所有解析锚由闭式有理Brier小图手算，不导入另一个oracle；没有训练、有限差分、额外基准重跑或一般资格框架。
普通方法固定共享class的300秒绝对截止，各caller Work硬帽100M；一个方法特意复用同一Work做两次bundle以核累计。
完整调用/预留计划在ORDINARY_CALL_LEDGER_V1.json；实际h/log/cosh/isqrt、elapsed、RSS及执行结果均未知。
新生产7模块586行，审阅组A合同/计量/点构造326行、组Bcut/LP/调度/导出260行；普通测试163行。各逻辑组<500，总新Python749行。
原123来源全部作为basis保留；运行根只加入明确的五个import roots，不自动发现旧测试或原94入口。
本实现需ROOT独立源审后由Runtime唯一安排实际；作者没有执行本普通计划。

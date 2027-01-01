# 同点完整最坏行模型重估：最小接线 V1
状态：SOURCE_ONLY。新 namespace 为 rectangular_tv_p0_refinement_v1；不改原 42 件、75 件、P256、TV24、Gap22 或其旧结果。本包没有候选、参考、测试、模型或 provider 执行，也没有 AST 或 Git ref 写入。
## 1. 目标与既有范围
原 42 件在固定有限图、同一 paid face、同一点 w、固定报告/费用/参数下给矩形 TV 稳健下界 L，并完整求值一个原名义 P0。原 75 件把该完整 P0 的 U0 与同点有号梯度接入原 Gap22。
本增量解决一个接缝：把该次 lower 保存的全部 prepared_law 行组成一个真实完整 P*，在相同点完整求值与求导，再调用原 Gap22。旧 P0 和新 P* 的值/梯度/Gap 始终成对保留。
目标仍是固定图、固定策略、与 w 无关的逐节点 TV 集合乘积及固定费用上的凹函数 R(w)=inf_P J_P(w)。不是 max_policy R_policy(w)，也不覆盖跨行耦合集合或改变真实条件律的网络更新。
原 42 件 f745dca35685f1c714326f7792d8c3ab9c40e697 已有 ROOT 接受 4aa351b8f3726d2a7ac194a3b879b20f0938c523；原 75 件 b95d2f81462e8456fc06c06e884959423fac3833 完整逐字保留。
## 2. 最小 API 与实际调用顺序
唯一新公共入口为 evaluate(problem, *, expected_scope, epsilon, work, progress)。problem 与 expected_scope 仍使用原 tv104_joint_bounded_dag_v1 类型；work 必须属于原 Work 类体系，progress 必须是全新本包 Progress。
执行顺序固定为：原 75 evaluate 一次 → 读取旧 lower 区间 → 组装全部 P* 行 → 原完整 fixed-P0 evaluate 一次 → 原 GapWork/compute_gap 一次 → 分别选择内部误差与全域 Gap。
原 75 的调用本身包含原完整 P0 evaluate、values-only lower 与一次 Gap22。本增量没有另写根、CDF、叶算法、投影或梯度实现。
所有源类型、完整概率轴、归一性、scope、节点拓扑、闭盒、费用与 paid face 的准入仍由原消费者执行；新层不得用名义类型绕过它们。
原普通测试、资格、模型、自然输入都不会在入口之外隐式执行。本包没有 CLI、runner、磁盘 writer 或运输栈。
## 3. 完整 P* 的身份与可行性
assemble 从刚完成的 baseline.bound.extrema_rows 建索引，要求它与原图全部 TVChance 节点一一对应，无重复、无缺行。
每条记录要求 source 与原 law 为同一对象，prepared_law 为真正 CommonDenominatorLaw，原 P256 行结果的 law 就是该 prepared_law。
原 scope/counts/N/A/B/C 必须完全不变；原 ordered children 等于 scope.child_ids；完整 numerators 等于保存的 scaled_numerators。全部零项和重复使用的子节点都保留。
新模型逐节点构造：TVChance 只换成保存的 prepared_law；固定 Chance 和 ScoreLeaf 重用原节点；dataclasses.replace 只替换 nodes。
新 problem 的 binding/weights/eta/fees 与原 problem 保持原对象，gamma 与 paid_mask 相同。新完整 evaluator 仍会再次检查全部准入、TV 可行性并重新转换所有行；这些操作收费。
ModelBinding 保存原 bound、完整新 problem 和按节点顺序的 RowSelection。每项含原 law、prepared law、expected scope、原 P256 enclosure 和 TV24 extrema result。
同一个 joint_model_id 在本接口标识不确定模型家族，而不是选中概率数值的唯一身份。P0 与 P* 的具体身份由各自完整 Problem、全部行分子/分母、scope 与成对 Evaluation.source 决定；不能仅凭相同标签视为同一律。
本层不接受外部伪造的 Bound，baseline 必须在本次入口内从原 API 实际返回。Progress、标签和 Python 对象身份不是来源认证或持久防回滚机制。
## 4. 完整求值、求导与两个选择
新 fixed-P0 evaluator 在全部行准备完成后，重新调用每一个原 bounded-score 叶和每个原非叶 backup，得到完整节点区间、根区间和全部有号梯度。
不得把原 P0 的梯度配到新 P* 的值上。ModelPoint[0] 保存原 Evaluation 与原 Gap；ModelPoint[1] 保存新 Evaluation 与新 Gap。两个记录都保留完整 Gap.source。
第二个 GapInput 继承原 Gap 的 scope/M/epsilon/paid weights/L，仅把 U0 和梯度端点替换为新完整 Evaluation 的对应字段。
每个模型 i 独立给 E_i=U_i-L、T_i=min(0,U_i+S_i) 和 G_i=T_i-L。支持函数 S_i 由原精确 Gap22 的所有有号顶点方向计算。
inner_selected_index 取 E_i 最小者；gap_selected_index 取 G_i 最小者；并列固定选原模型。两个索引允许不同。
输出 inner_error 来自前者；gap_upper 与 value_upper 同时来自后者。调用方使用支持平面时必须取 points[gap_selected_index] 的完整值/梯度/Gap，不得把两个索引合并成一条模型记录。
在共同固定目标假设下，两个上界均有效，故取二者最小的全域上界仍有效；并未证明任意新 P* 的数值 U 一定小于原 U0。
若 U*<L，原 Gap 准入会拒绝；不以 max(error,0) 掩盖不一致。未完成新求值或新 Gap 时，不返回成功组合，但原完整 baseline 仍留在 Progress。
## 5. 完整选行的内部误差推论
ROOT 论文 eea441a86f03e2f5c1233da395645000f6849a62 与独立 16 项 peer f605c9365b83dbbb93cb076142f35419626a37d4 均全文随包。
沿用 h(u)=(1+rho)u+lambda logcosh(u)、M=9、beta*M<=1、rho>lambda>=0 和闭盒条件。固定同一行的 backup 单调，且为 C=(1+rho-lambda)^-1<1 的 sup-norm Lipschitz 映射。
令 L_v 是原 lower 下端点，delta_leaf 为原叶区间宽，delta_v 为原 lower 保存的 inverse 区间宽。以真实值单位定义 D_leaf=delta_leaf、D_v=delta_v+C max_child D_child。
原 lower 的真实下界和同一行单调性给 0<=J*_v-L_v<=D_v；P* 在同一矩形集合内可行，故 J*_root-R_root<=D_root。
若新根区间为 I*=[A*,U*]，则 U*-L<=D_root+width(I*)。这是数值内部松弛的解释，不是自然概率校准，也没有新任意精度能力。
本增量只收费保留 lower_enclosures=(index, ordered_children, lo_units, hi_units)，不实际计算 D。所有宽度转真实值需除 S=2^256；新根区间在 points[1].evaluation.value 中。
叶有效下界确由原算法保证；只知道任意区间包含真叶值而未证明 L<=真叶值，不足以得到归纳。共享节点、零质量边、非等深路径均按原 DAG 顺序处理，不补虚构时间步。
## 6. 参数、闭盒与数值域保持
所有 P256/Arithmetic 源逐字继承：BITS=256，S=2^256，M=9，Delta=1，signed gradient∈[-1,1]。
rho=5764607523034235/2^58，lambda=5764607523034235/2^60，beta=3602879701896397/2^55，均来自原冻结 binary64 字的精确有理解释。
费用与 leaf 不重定义；完整原 inverse 对整个 rhs 检查 h([-9,0])。ROOT 后续提出的单端 inverse 优化不属于本版，原 inverse 200000 预留与两端算法保持。
原输入的 32/128/512 位门、TV104 完整分母与 4096/8192 位算术门均不放宽。本层不接受 float、未知校准费率或伪造二进制梯度。
新的 U、L、gradient 都由原有界整数端点/S 转为 Fraction。第二个 Gap 复用原 512 位输入门、8192 位中间门与最多 128 操作；K<=4。
## 7. 跨模型比较的有限整数界
原叶/全图准入使每个 w_i 分子分母<=128 位，epsilon 分子分母<=512 位；所有模型根值和梯度的分母都整除 S。
设 D=S*den(epsilon)*prod_i den(w_i)，至多四个完整权重。保守 bit_length(D)<=1281；每个顶点方向乘梯度、累加支持、加 U 减 L 的规范分母均整除 D。
方向绝对值<=1，梯度绝对值<=1，四项支持绝对值<=4；U,L∈[-9,0]。规范 Gap 中间坐标的分子可保守界到 1285 位，实际返回 gap∈[0,9]。
因此新 _less 先查两个规范 Fraction 的分子/分母均<=2048 位，再比较；其未约分交叉乘积<=4096 位。超帽拒绝，绝不静默舍入或调用已返回 GapWork 再改变其账。
这是一条源域推导，不是假设每个输入都只有 128 位就把累加分母当 128 位；最大宽度来自完整分母乘积。
## 8. 同一预算与期限
所有步骤持有原调用方的唯一外层 Work。不会 new 外层 Work，也不重置原 f/e 计数；同一绝对 deadline 沿用。
额外原 GapWork 是必要的原严格名义类型，只在外层 gap22_refined_reserved=128 已准入后构造；其截止为 min(外层 deadline, 构造时刻+5秒)。
每个 Gap checkpoint 重新检查外层 Work；local final 成功之后还要经过外层 atomic 的最后观察/期限检查。局部成功不替代外层成功。
planned 是纸面上界，completed、by_kind、attempted_units、library_observed 是实际调用后保存的不同账。没有任何一项被标成未执行的实际 CPU 或物理费用。
记 N 为节点数、E 为全边数、R 为 TV 节点数、E_TV 为其边数、k 为付费坐标数。assemble 新逻辑收费恰为 4N+41R+8E_TV+9。
本层在 baseline 与实际完整 P0 evaluator 之外，成功路径新增预留总数为 579+12N+43R+8E_TV+16k，其中包含第二个 Gap 的 128 预留与配对账留存的 256 单位。
给定 N<=257、E<=512、R<=N、k<=4，新增预留受 4096+64N+32E 控制；不是把每次原 evaluator 的局部 completed 都从0开始便声称全局预算有效。
总 planned 上界为 baseline.planned.upper + original_P0.planned.upper + 4096+64N+32E。统一最坏保守值为 104373208+1024+51707224+36928=156118384。
该数大于原 100000000 帽；最大合法图可以预算中止，没有全域保证返回。旧三遍 inverse 的真实计费没有缩为两遍，也未将少算上端当成自动半价。
Clock、快照、保存位置和 Python 宿主时间由同一期限覆盖；reservation 是可审逻辑口径，不是每条宿主指令的精确 CPU 计数。
## 9. 原件、首错与末检查
Progress 在任何操作前保存原 problem/scope/epsilon/Work；baseline 返回、完整模型、每行替换、重估 Progress/Evaluation 和 GapWork/GapResult 分阶段留下。
Trace.step 在预留之前检查，在回调返回之后保存结果再检查；Trace.atomic 先记原参数，回调成功即记录 result/completed，之后才走外层末检查。
新 Gap 的 final hook 失败时，原 GapWork.provisional_result 与原异常保留；若 local Gap 已返回而外层末检查失败，gap_result、public_returns=1 与 last_atomic.completed=True 保留，但新组合返回仍为 false。
最终 Result 先写入 p.provisional，最后 Trace 检查之后才设置 p.returned。最终失败不会冒称已返回成功。
首个异常对象和 traceback 写入本层 Progress；原嵌套原件、原 Work.secondary 与 local Gap.secondary 各自保持，没有 I/O 清理来替换首错。
若可信调用方提供的 Work 子类故意抛错，普通测试可验证失败边界；此注入不是一次真实超时、实际 provider 失败或来源认证。
## 10. 查重与未接外层
既有 optimizer c2d3fe981f2159e1b3f7ea4fd287536b3f2cb560 的 optimize/evaluate_at 会自行构造 Work，不能直接移用为本层共享预算外循环。本包附原文作查重依据，不导入它。
既有 ad849889d6ccf4b30141063b6334831131387f3e §5 已有 epsilon-supergradient、有限投影、近似梯度与投影误差结论，本包不重称新收敛定理。
此增量没有外层权重迭代、步长选择、支持集枚举或全动态策略搜索；只给当前点的两个完整可行模型以及可直接消费的两个 Gap。
global_policy_gap、coupled_target_gap、cross_paid_set_gap、calibration_coverage、physical_cost、representation_error 均保持 None。execution_permission 仍 DENY_ALL。
自然 paired law、真实 producer、共同校准事件、真实费用有效性和未来执行授权仍是独立义务；源码或名义 scope 不能证明它们。
## 11. 依赖与历史
新 runtime 四件共312行，ordinary tests一件185行，合497行。没有覆盖或修改旧文件；新增源码与测试各自给出 add-only patch。
完整原75在 basis/rectangular_tv_gap_source_v1；其内部原42、Gap core以及所有依赖原文继续保持。新 import roots 见 ORDINARY_TEST_PLAN_V1_ZH.md。
旧75中16个 origin.parent_path 曾误含运输前缀 science/core_source/；原45包28892789db6e76fc87d64dcaecc3e12a669e202b的真实路径是 core_source/。PROVENANCE_CORRECTION_V1.json 逐项列明全文等值映射。
本包新 origin 直接绑定原75真实路径；不改旧历史元数据，也不伪造旧报告。所有新 metadata 是当前 source-only 作者记录，不能替代 ROOT 的独立审阅。

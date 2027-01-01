# Uniformization 独立参考与32例预注册合同

状态：SOURCE_ONLY / NOT_EXECUTED。本文冻结参考与输入，不是运行器或启动授权。
完整候选源是 ROOT root_uniformization_v1，source-freeze SHA43aef9b4d281b39c158db60cc4c005d8cc269b99dd0eab5d2b7468022603bc45。
只新增 general_persistent/uniformization_independent_reference_source_v1；不改候选、joint26 或旧实际结果。

## 1. 后续唯一接线

候选公开 API 由 Runtime 的独立源码审阅提供（本作者未读 core.py）：
semigroup_direction(FiniteGeneratorPath(...), *, deadline_ns, operation_limit=65536) -> UniformizedDirection。
字段为 transition、direction、row_total_variation_bound、direction_row_l1_bound、
poisson_mass_lower、poisson_first_moment_lower、exp_negative_bracket、rate、horizon、work。
scope='FINITE_AFFINE_CTMC_ONLY'；physical_cost/calibration_coverage=None；execution_permission='DENY_ALL'。
异常 UniformizationError(code,work)；UniformizationDeadline 是 TimeoutError，code='DEADLINE'。

本包参考 API：
block_reference(generator, direction, horizon, *, deadline_ns, operation_limit=76000) -> BlockReference。
它没有 candidate、Work、R、rate、Taylor权重或返回值参数。
新名字空间 uniformization_block_reference_v1 只依赖 Python 标准库和本包 reference_guard。
__init__.py 不导入任何子模块；候选阶段可直接导入 fixtures.py，而不会导入参考。
完成全部候选并封存前，必须确认 block_reference/reference_guard 尚未出现在模块缓存；随后才显式导入参考子模块。
fixture与参考的实际模块file/spec/code来源均须纳入最终 source/module 身份门。

本包不提供第二套 supervisor、运行CLI、进程或 provider。
Runtime 可在ROOT审过参考与固定输入后，在一个具体最终RUN中整合；原输出数/名单/资源不得直接继承 belief28 或 joint26。

## 2. 固定正例和调用数

positive_fixtures() 返回且只能使用以下固定次序：
P01_h_zero、P02_q_zero_d_nonzero、P03_j_zero、P04_l_zero_x_four、
P05_noncommuting_three、P06_full_four_j32_m31、P07_legal_negative_direction、
P08_rare_rate_2m63、P09_one_state_d_zero。

正常候选调用32次：9正例+23拒绝；参考严格9次，只对应正例。
不为某个宽界或时间结果更换矩阵、rate、h、τ、J、m，不追加case，不做参考重试。
每个候选使用自己的原 FiniteGeneratorPath 名义类型，本包 PositiveFixture 只是预注册输入记录。
正例统一 operation_limit=65536、fresh绝对deadline≤now+5秒；各次J/m按固定字段，不自适应。
J是最大下标，实际保留J+1项，最大33项，不写成最多32项。
本参考K64固定，所有零项都计算；同一个候选结果只对应一个参考。

## 3. 固定23个拒绝

所有拒绝从已声明 P07 字段独立复制，不回写正例。rejection_recipe 给出唯一字段变更及调用模式。
正常错误必须对应下表实际第一拒绝代码；不能用任意 Exception 冒充。
拒绝的参考调用一律0。两个预算案例也不做fallback调用。

| ID | 唯一改变 | 预期首拒 |
|---|---|---|
| R01 | 原始dict，跳过候选路径构造 | PATH_TYPE |
| R02 | 合法零Q/D改为5×5 | STATE_DIMENSION |
| R03 | Q外层改list | GENERATOR_TUPLE |
| R04 | D首行只有1项 | MATRIX_COLUMNS |
| R05 | horizon=False | FRACTION_TYPE |
| R06 | horizon=Fraction(1,2^64)，分母65位 | INPUT_BITS_OR_DENOMINATOR |
| R07 | rate=0 | POSITIVE_FIXED_RATE |
| R08 | horizon=-1 | NONNEGATIVE_FIXED_HORIZON |
| R09 | τ=0 | FEASIBLE_STEP_RANGE |
| R10 | τ=2 | FEASIBLE_STEP_RANGE |
| R11 | J=False | POISSON_CUTOFF |
| R12 | J=33 | POISSON_CUTOFF |
| R13 | m=2 | ODD_TAYLOR_DEGREE |
| R14 | m=33 | ODD_TAYLOR_DEGREE |
| R15 | h=5、ν=1 | POISSON_MEAN_CAP |
| R16 | Q首行=(-2,1) | GENERATOR_ROW_SUM |
| R17 | D首行=(1/4,-1/2) | DIRECTION_ROW_SUM |
| R18 | Q首行=(1,-1)，仍行和0 | GENERATOR_OFFDIAGONAL |
| R19 | D首行=(2,-2)，端点非对角为负 | ENDPOINT_OFFDIAGONAL |
| R20 | rate=1/2，基点退出率1超过它 | GENERATOR_EXIT_ABOVE_FIXED_RATE |
| R21 | D首行=(-1/2,1/2)，端点退出率3/2 | ENDPOINT_EXIT_ABOVE_FIXED_RATE |
| R22 | operation_limit=1，其他输入合法 | WORK_LIMIT |
| R23 | deadline_ns=绝对0，其他输入合法 | DEADLINE |

R22要求attempts=2、completed_terms=0；R23要求attempts=1、completed_terms=0、expired=true。
错误tick已计入attempts，不能写成成功完成算术。
其余拒绝必须保留实际 work 全字段，不能把未执行数值系列推成“无宿主费用”。

这些是最小必要样例而非所有私有 guard 的完整分支覆盖。
N=1由P09通过，N=5由R02拒绝；本批没有额外N=0例。
精确Q/D行和为0时，端点行和必为0，不能靠同一输入假装独立触发 ENDPOINT_ROW_SUM。
R23只覆盖预先到期，不覆盖半途时钟触发、异步signal或清理注入。
普通拒绝不是已发生的生产故障，当前所有实际调用数仍0。

## 4. 正例判定与独立性

必须先保存每个输入、enter记录、候选原值/异常/计量，逐条partial。
全部32次原候选阶段结束、文件fsync并回读、source与module身份不变后，持久seal，再导入参考。
每个参考先保存entered，原结果或失败立即保存，再比较；异常保primary/tb，保存失败只记secondary。
不只保存passed摘要。失败不返回半张矩阵冒充成功，也不覆盖先前已落盘原件。

每个正例核候选字段/名义类型/合法概率与零和方向、报告误差非负、a/b范围、声明误差恒等式。
按 METHOD 的严格参考上端检查报告覆盖；失败或参考上端不能证明时保留原INCONCLUSIVE/FAILED，不放宽门。
此外核手算锚点，特别 P02真实F=hD非零、P03近似0不代表真实0、P05非交换、
P06 z8最大边界、P08非零稀有方向、P09一状态。
所有误差比较精确有理，不用f64、Decimal容差或有限差分。

reference_operations 必须逐例等于固定表：
P01/02/03/04/07/08各10464，P05=32566，P06=74156，P09=1706；
合171212；每次series_terms=64、tail_terms=65，正常attempts=completed_operations。
参考中做了对原Q的独立域检查，仍不取代候选端点/rate/τ准入。
候选全正常操作数沿其已审源码上界<17000；本包不伪称自己已读core重算其逐例精确work。
实际candidate work必须完整保存，并由最终runner源审决定其精确数值核对，不能从参考计数复制。

## 5. deadline、表示与宿主预算

独立参考：64位输入；规范结果196608位；单次76000步骤；started到最后检查最多5秒。
9次参考调用的逐次时间帽合45秒；这不是包含模块导入、fixture构造、保存、比较与退出的整体时间。
候选32次各最多5秒，逐次时间帽合160秒；两者合205秒也不是整条作业的wall承诺。
未来外层总phase/tree/cleanup/输出预算由Runtime最终RUN单独冻结，必须计入上述宿主过程；本包不擅定或声称既有120秒门可容纳205秒。
一个有理数原语不能被这种轮询时钟抢占；还需进程监督/资源门。
不承诺aggregate cgroup、最大RSS或实际CPU速度；physical_cost/calibration_coverage均unknown。

一般64位参考输入的结果只受196608位帽；固定九例可以使用更小且有证明的序列化界：
它们的Q/D/h分母乘积H≤2^252<2^253（最坏来自P08四个2^63分母），
METHOD的共同分母界改用253后，分母<2^17680，规范分子<2^18142。
因此这九例的参考wire可用18432位上限，不能扩大成所有合法输入的wire保证。

候选既有METHOD用包括全部输入分母、rate正分子、32!的H。
本批所有分母乘积<2^253、rate正分子≤2；用8!=40320<2^16可得32!<2^128，
故该候选H<2^382，已声明160幂+幅度界给规范分子<61261位；本批候选wire可用65536位。
这是套用已审候选表示界的固定输入推导，不是候选实际输出位数。

使用有符号hex分子/正hex分母，不直接十进制str巨大整数，不改Python安全转换门。
每个参考最多101个Fraction（两个center、两个区间矩阵及5标量）；每个候选最多40个Fraction。
若每Fraction的JSON结构开销≤24B、其余字段≤128KiB，参考最坏1064312B、候选最坏1442752B，均<2MiB。
未来runner仍须实现并实核这一具体wire合同；本包没有借一个writer上限冒称实际保存已通过。
总报告应引用各case文件及哈希，不把全部稠密分数重复塞进一个2MiB总JSON。
完整输出数/总bytes/manifest自计容与资源/primary门仍须最终运输源审，不从本包推断已部署。

## 6. 当前状态

已授权的当前工作只是源码、纸面证明、固定fixture、文件hash和行数读取。
当前 AST/import/candidate/reference/exp/FD/model/native/science/provider/Git 请求均0。
四个源互相依赖闭合，不依赖旧实验结果、未来媒体或postseal oracle作为免费在线量。
资格通过以后也只证明这个有限仿射CTMC接口的固定数值范围；不建立真实HCSN参数律、自然校准、NDU训练闭环或端到端收益。

# 预协议：有界整数合同变换入口

版本状态：静态设计，未冻结科学执行源，未运行 qualification。本文件预先列明有意义的有限检查；root 独立读完理论和候选源码后，再决定实际首轮使用的源码和固定输入。不得把这些手推预期记成已执行结果。

## 1. 首轮目标

验证新 PSD-G 入口能接受明确的原非 SDD Gram，拒绝不合格见证并保持原 ridge 误差语义。第一版不实现 H-only，不测试通用非线性训练、不自动采用 CellHead，也不重跑此前真实两宿主实验。

所有 oracle 使用精确整数或 Fraction。需与 Rust 本身分开实现 CGCᵀ 和 residual，不能把同一个函数调用两次称独立核验。第一轮应保留原 stdout/stderr、源码 SHA、固定输入 SHA、返回码及所有失败。

## 2. 当前原生候选测试与独立算术参考分开

root 的 congruence-work/head_congruence_moments_tests.rs 当前包含四个候选 Rust 测试函数，读取时尚未取得执行回执。本稿不把它们与以下手推参考混计：

| 原生候选测试函数 | 实际预定输入和断言 |
| --- | --- |
| singular_and_positive_non_sdd_grams_match_rows_and_closed_form | lambda=1、首 action prior=0。单行 x=2Q、y=3Q 给精确 weight=Q、bias=Q/2；两行 x=(Q,2Q)、y=(−Q,4Q) 给 weight=Q、bias=0。C 分别为 [[1,0],[−1,2]]、[[1,0],[−3,5]]。比较完整 from_rows/new 结果，除各自统计身份外一致，残差与误差均为0，并保留未学习的两个额外输出行 |
| invalid_changes_of_basis_and_indefinite_gram_are_rejected | 单字段变更核 C 奇异/非下三角/超范围、当前 C 不足、G 不定、G 非对称、bias 错误 |
| maximum_profile_handles_large_cancellation_and_rejects_without_row_sum_overflow | 65维和65536样本计数下，精确消去 C 接受；下三角全一 C 安全拒绝。完整实现会在较前行拒绝，未计算末行完整超界行和 |
| existing_objective_binding_and_exact_delta_budget_are_preserved | 真实编译结果的 delta budget 减1拒绝、相等接受；改变 regularization 而不改原目标绑定则拒绝 |

root 的这两个求解案例与 THEORY 第6节非零 residual 的 lambda=1/16 算术案例不同。原生资格实际结果应按实际源码 SHA 单独回读；不能把下表的26词界写成上述原生测试产物。

### 2.1 未执行的独立算术参考

以下是预先推导、有需要时可独立实现的参考，当前没有安排为另一次科学执行，也不构成本轮 Rust 测试数：

| ID | 固定输入/结构 | 预定结果与意义 |
| --- | --- | --- |
| rank_one_non_sdd | n=1，G/Q²=[[4,2],[2,1]]，C=[[1,0],[−1,2]] | 原 SDD 拒绝；新门接受；B/Q²=diag(4,0)，最小 margin=0 |
| full_rank_non_sdd | n=2，G/Q²=[[10,4],[4,2]]，C=[[1,0],[−2,5]] | 原 SDD 拒绝；新门接受；B/Q²=diag(10,10) |
| bounded_family_incomplete | n=1，真实行 (1,Q)，G=[[1,Q],[Q,Q²]] | 理论证明任何当前合法二维下三角 C 都失败；首轮仅用一个固定合法 C 的拒绝作为实现检查，不能把有限运行称穷举证明 |
| regularized_spd_is_not_gram | n=1，G/Q²=[[0,1/8],[1/8,1]]，C=I | PSD-G 拒绝；即使 lambda=1 后 H 严格 SDD，也不准借 H-only 通过 |
| bounded_offsum_overflow | n=65536，d=65，G=n vvᵀ，v=(M,…,M,Q)，C=K·lower_ones | CG 和 B 各项可装 i128，某行完整 offsum>2^127；逐减准入安全拒绝。不创建 65536 行数据 |

第五例的公式参考不必构造巨大 ID 列表或进入线性求解器；root 的原生边界测试会真实构造容量范围的 ID 集合。二者信息条件与成本应分开记录。它们核验拒绝路径的算术需求，不是训练 benchmark。

第一例附带独立固定候选检查：prior/Q=(1/4,−1/2)、目标 3Q/4、ell=Q/16；指定 p=(9165331,−5903095)。精确 p*/Q=(59/108,−19/54)，误差平方 170/729，residual/Q²=(−13/16,−7/16)，原 E=26，误差预算32、trust budget Q²/4。独立算术 oracle 应复核这些预期。

若测试原生编译器，则实际候选由运行后读取；若词与手推指定候选不同，只能按冻结的原 residual、误差和预算判据判断，不能为了相同输出而改变准入条件。若预先明确要求 exact candidate parity，则必须单独固定为更强检验，首跑差异保留。

## 3. 最小格式/身份拒绝

从已有固定案例只改一个声明字段，检查：

- C 对角为零：必须先拒绝非可逆。
- C 上三角非零：必须拒绝当前限定格式。
- 一个 C 词绝对值超过 2^20：必须拒绝范围。
- Gram 非对称或 bias 项不符：继承原必要条件，不由 C 掩盖。

不为已删除逻辑写测试，不为单纯常量声明写测试。实际新增 Rust 单测可按项目现有风格把相近拒绝合并；固定协议不要求笛卡尔扩充。

## 4. 绑定与观测

每个实际接受例记录原 G/RHS、C、精确 B、最小 margin、新声明摘要、原目标与 prior 摘要。若调用 solver，记录候选完整对象、原坐标 residual 向量、E、trust delta，并核同一 G/RHS 的 from_rows 路径或独立 Fraction 预期。

必须分开记录：

1. 原统计的数学来源说明和 receiver 所读取的信息。
2. receiver 只读声明矩与 C 的事实。
3. 摘要对传输字节的绑定。
4. 实际 API 编译运行结果。
5. 采用权限仍未执行。

时间字段只作本轮执行成本，不升级为训练加速。首版计算量上界由 THEORY 给出，测量不能替代整数安全证明。

## 5. H-only 的隔离

APPENDIX_H_ONLY.zh-CN.md 的正定界和预算化 mul/div 是未来独立路线。它的例子不混入首版通过计数，也不把新 curvature 公式传进原 PSD ridge 类型。若未来实现，另写协议、独立类型和冻结源后再首跑。

## 6. 首跑顺序

先完成理论、实现静态审阅和具体 fixed inputs；冻结源与协议 manifest；再一次首跑，保留原失败；最后由独立 reviewer 读取实际输出。原生四测试由 root/runtime 按既有项目入口组织；本目录的独立算术参考与 H-only 附录当前均未执行，不生成伪造的 result 或 SOURCE_MANIFEST 执行身份。

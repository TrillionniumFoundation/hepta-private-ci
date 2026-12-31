# 同 T、同 N 联合保持：精确最优性下界、可行性与不可行性见证接口

版本：pft.same-target-raw-box-witness.v1。状态：接口规格，未实现、未运行、未对真实矩阵产生见证。所有数学定义见 SAME_TARGET_JOINT_RAW_RETENTION_ZH.md。

## 1. 问题对象必须先独立固定

| 字段 | 精确含义 |
|---|---|
| problem_identity | 唯一问题身份；包含父/候选、特征集合、输出行、解释规则和各原件完整 SHA |
| feature_dimension / output_rows | d 与三条固定输出行的原始 ID；禁止仅依赖形状 |
| teacher_feature_ids | 原 12 列的有序 ID |
| protection_feature_ids | 原旧 32 列后接已曝光 32 列的有序 ID及组别 |
| candidate_old_words / candidate_new_words | 原 F32 位模式及轴顺序，有限数；禁止重新序列化为低精度十进制 |
| exact_decode | 每个有限 F32 按其位模式解释为有理值；D_c=new−old 在有理域相减，不对差值再舍入 |
| A / B | 固定原特征的精确值，或能独立恢复这些值的已绑定原件 |
| T | 必须核对 T=D_c A；不得从旧 wanted_D 或回答标签替换 |
| norm_budget_squared | 必须核对 N=Σ(D_c)_ij²，当前宣告分子 655086278669748542289、分母 1180591620717411303424 |
| epsilon | 精确 1/5000，逐元素作用于 DB |
| scope | 理想线性 raw、固定三行、12 teacher、64 已曝光点；不包含 fresh holdout/native 全网络结论 |

一项原件缺失、数值解释不明或身份不一致，应拒绝验证。SHA 绑定字节身份，不自动证明 Gram、T、N 的数学关系正确。不得修改声明以适应现有输入。

所有有理数用有符号十进制整数字符串 numerator 和严格正的 denominator 表示；要求 gcd(|numerator|,denominator)=1，零必须为 0/1。禁止 NaN、Inf、浮点自动容差和不带分母的近似十进制。原 F32 的 +0 与 −0 在精确实数值上都为 0，但原位模式身份仍保留。

## 2. 四个核心见证类型

### PRIMAL_UPPER

输入：D∈Q^(r×d)。计算 exact_teacher_residual=DA−T、exact_protection=DB、norm_squared=ΣD²。

只有每个 teacher residual 精确等于 0，且每个保护量的绝对值≤1/5000，才接受为可行上界。随后：

- norm_squared≤N：FEASIBLE_AT_OR_BELOW_BUDGET；
- norm_squared>N：FEASIBLE_UPPER_ABOVE_BUDGET，原预算问题仍未决定。

严格保护通过与预算通过分别记录。不能用“残差小”接受精确等式。

### DUAL_LOWER

输入：Λ∈Q^(r×m)、Z∈Q^(r×n)。计算：

    S = Λ Aᵀ − Z Bᵀ
    a = <Λ,T> − ε Σ|Z|
    twice_lower_bound = 2 a − ΣS²

该值始终是可行更新范数平方的下界。精确有理比较 twice_lower_bound>N 才报告 NO_SAME_TARGET_UPDATE_WITHIN_BUDGET。否则报告 LOWER_BOUND_ONLY。

不要求输入先提供可行 D。负下界也可以是合法但无用的下界。使用 Gram 路径必须另核它与原 A、B 的关系；直接 S 路径不依赖数值 SVD。不接受仅由外部求解器填入的 q 值。

### FARKAS_INFEASIBLE

输入：同 Λ、Z。只有 S 的每个分量精确为 0 且 a>0，才报告 CONSTRAINTS_INFEASIBLE。这比原预算不足更强；不要把普通 DUAL_LOWER 的严格预算拒绝升级成此状态。

若 S 非零，即使极小，也不通过此见证。一个合法 Farkas 见证可另提供正有理缩放来形成 DUAL_LOWER；缩放代价与位长要计入实际核验预算。

### KKT_OPTIMUM

输入：D、Λ、Z。先通过 PRIMAL_UPPER 的 teacher/保护可行性检查，再要求 S=D，并逐项检查：

- Z_ij>0 ⇒ (DB)_ij=+ε；
- Z_ij<0 ⇒ (DB)_ij=−ε；
- Z_ij=0 ⇒ 仅保留普通 box 条件。

随后计算并要求 ΣD²=twice_lower_bound，报告 EXACT_OPTIMUM_CERTIFIED，附精确 N 比较。这是双向见证，不接受只提供一方或仅验某个全局残差总和。也可输入 U,V≥0 并完整核两个互补积，但必须固定符号约定。

## 3. 可选投影压缩见证

为使用主文 (19)–(21)，输入 Λ_0、R、Z。核验器从原 A、B、T 计算：

    D0 = Λ0 Aᵀ
    require D0 A == T
    Q = B − A R
    require Aᵀ Q == 0
    C = D0 B
    require C == T R
    Λ = Λ0 + Z Rᵀ
    S = D0 − Z Qᵀ

这些等式都须逐分量精确成立。然后采用相同 DUAL_LOWER 或 KKT_OPTIMUM 判定。无需把伪逆矩阵、秩估计或截断小特征值作为信任输入。

可以额外核 \(Q^\top Q=K\) 和主文压缩表达式的结果相等，但这不产生第二次独立科学实验。任何压缩关系不成立即拒绝压缩见证；不得退化为忽略该关系并接受原声称值。

## 4. 行、Gram 与 sparse witness

三条输出行的 dual lower 可以相加后对总 N 比较。不能从某行超过它原先的行预算推出全局预算失败，因为联合问题允许行间分配。

完整 Gram 路径包含 G=AᵀA、H=AᵀB、J=BᵀB，共 2,926 个不同内积。每个内积的 exact producer、源字节与列顺序必须核对。对 sparse Λ/Z 可以只取支撑并直接计算 S；未出现列的系数必须精确为 0，不可因稀疏编码遗漏非零项。

主文的分块公式给出了代数恒等式；本接口没有要求无条件执行全 Gram、伪逆或 64 维 QP。找 witness 的生产者与只核 witness 的核验器分开记录，生产者即使使用近似优化也不能改变最终精确判定。

## 5. 有界执行必须另行冻结

下一实际资格至少须固定：

1. 输入总字节、每个矩阵维数、每个有理整数的位长，以及所有结构字段的上限。
2. 每种见证最多执行的乘加、比较、gcd 次数及中间位长；不能只按浮点 FLOP 估计大整数成本。
3. 正常资源入口、CPU/wall/AS/FSIZE/NOFILE/CORE、独立执行身份和父监督器。
4. 代码/协议/输入的完整 SHA、输出 create-only 路径、启动前与终态 bookend、失败前缀和实际成本。
5. 精确正/负案例：box 边界、秩亏、teacher 不相容、零预算、相等预算、坏符号、错目标、错行顺序、错 Gram、近零但非零 Farkas、过长有理数，以及 old-box 被错误固定为等式的范围差异。

本稿没有为尚未写出的实现编造具体 CPU 资格，也没有把现有云 CPU600 或 HIA 资格迁移到此核验器。资源不足、位长越界或执行中断应保留为 NOT_VERIFIED 或 EXECUTION_UNKNOWN，不能归类成数学不可行。

## 6. 输出必须同时保留结论与适用范围

建议结果至少包含 schema、problem_identity、witness_kind、witness_sha256、所有被消费原件 SHA、精确比较双方、每类检查结果、operation_count、输入/中间最大位长、CPU口径、wall口径、实际终态、公开/私有数据边界，以及：

    claim_scope = fixed_teacher_exact_displacement_and_64_raw_boxes
    candidate_target_verified = true only after T == Dc A
    budget_verified = true only after N == ||Dc||²
    native_f32_or_full_model_claim = false
    fresh_holdout_claim = false
    mathematical_result = one of the documented statuses

这些字段是未来结果格式，不是现在可预填为 true 的准入。当前状态必须为 NO_ACTUAL_GLOBAL_WITNESS_OR_UPPER_COMPUTED。

外层应独立核原工具的 authoritative 终态和结果字节，再引用该结果。核验器自报成功不替代该步骤；来自任何旧 UNKNOWN 请求的空输出或缺失文件均不能用来制造数学证据。

# 七个固定保存策略列：有界提案与精确 LP 验收
版本：source_v1。源码冻结时七列重评分尚未执行；本包没有真实七列 LP 结果。
实际模型、NPZ 读取、H、Git ref 和物理 dispatcher 都不在此 JS 包内。固定小例是独立的合成资格。
## 1. 原合同及输入边界
沿用 penalty_mixture_finite_lp_v1（发表 b5301b0f4ef51f15609a59111f70a66b27312e02）的完整列准入、同一物理律与真实调度开销条件。
固定列依次为 initial_baseline、mean600、full_root600、raw_selected600、cv_n1_600、cv_n2_600、same_mu600；baseline 是列 0，顺序不能依结果更改。
生产器初版 core index 为 042bf3af3beac3afcb42267fb065a52026941f19；后继 source_v2 index a2752bbd64c632c0b1f516cadc7353384379de67 的 decoder 也已全文读。其 C/F 标志严格区分，按原顺序解码再复制成 C；study 数学原字未变。已全文读取 rescore_arrays.py 与 rescore_study.py，前者验证八成员格式，后者按同一实际 epoch 独立重评分七个完整参数模型。
每列 P1078 与 C512 各有 id、metrics、root_moment_eta5、quality、pixel、macs、utility、route_mass；metrics 顺序是 [M, −Q, pixel, saved_F64_MAC/18000]。
C512 按真实 ID 映射后逐字复制 P；原数据门还要求其恰为冻结训练前 512 行。P 开头 ID 为 1059、205。它不是已曝光 USPS，也不是新选择的子集。
本消费者只用 id、metrics、macs 三个原始 payload。八成员整体 NPZ、producer RESULT/MANIFEST/source/epoch/H 的真实性与完整闭合必须先由 Root 既有 bounded reader/准入完成，不能由本包的 expected 计划自证。
packet adapter 对 42 个已读 payload（534240 B）重做 SHA，按 little-endian u64 直接转 16 位十六进制；不经浮点运算，不开 ZIP、不读文件。它保留全部 55650 个 metrics/raw 字值和 11130 个 ID。
actual 计划包含原 NPZ pins、producer 四个 SHA、真实 H 终态、每列原 18 parameter SHA 和三个 buffer 的 bytes/SHA；这些分别取自 RESULT 原 parameter_before 与 buffers_before，且原 after 必须相等。不创造 aggregate parameter hash。
source_v2 的运行库 alias 门后来被作者报告为尚未执行的阻断，其后继正在修订；本包没有把该版 source-only 状态当作来源实际通过。当前 ACTUAL_PLAN_TEMPLATE 中实际值为 null，必须在七列真实完成并核收后另存固定计划。缺字段或身份不符即拒绝。这里不重新执行旧评分，也不替换旧字段。
## 2. 精确保存表 LP
令 n=512、P=1078、ε=1/512、η=5，Wε=(511/512)·uniform+(1/512)·simplex。
对指标 j∈{M,−Q,pixel,saved_normalized_MAC}，列 a 相对 baseline 的第 k 个顶点系数为
G[j,k,a]=(511·Σ_x(v[a,x,j]−v[0,x,j])+512·(v[a,k,j]−v[0,k,j]))/512²。
这恰为同一个 μ_k 对差值的平均；不能分别求 new 和 baseline 的最坏值后相减。
c_a=(1/1078)Σ_{x∈P}M[a,x]。保存表问题是 min c·w，w≥0、Σw=1、G w≤0（2048 行）。
每个有限 binary64 字值按其精确有理数解释，绝不把其与理想 exp 的真值等同。输出是连续 soft-law 已保存评价层上的有限目录证书；不是 physical q+ 或完整全网络最优。
w 是一次选择完整策略的常数概率。它不是参数平均、输出拼接、按 context 再选列、路径分支拼接。七个生成器参数不同不妨碍定义完整策略抽签，但会影响真实加载/选择成本；那些成本尚未加入此保存表。
如部署 coin/dispatcher/加载会改变叶成本，则净奖励及 exp moment 也会改变。不能仅写“已计费”却仍使用这些旧系数；实际调度未认证时本包 physical_mixture_verified 始终 false。
## 3. 整数构造及 baseline 消元
令 U=2^1074，每个输入 value 对应整数 V=value·U。非正规数直接用 fraction，正规数用 (2^52+fraction)·2^(exponent−1)，最后施加符号。
所有有限字值均可精确转换，无除法舍入。−0 的原字保留于 packet；进入有理运算后数值等于 0。
C_a=Σ_P V[a,x,M]，A[j,k,a−1]=511Σ_C ΔV+512ΔV_k（a=1…6）。
令 y_a=w_a、w_0=1−Σy。整数问题为 min C_0+d·y，A y≤0、−y≤0、1ᵀy≤1，d_a=C_a−C_0。
目标最终除 1078U，hard 残差除 512²U；这些均为正尺度。baseline y=0 恒满足相对保存表的弱约束，但没有严格改善。
额外构造 512 个 rawMAC 差值顶点；不以 raw/18000 替换原保存 normalized 列。F64 除法可使不同 raw 字值映到相同 normalized 字值，Q11 给出真实 RN-even 反例。
因此 normalized LP 的精确最优与“同时过 rawMAC 门”的候选分别报告。若最优候选 rawMAC 不通过，不声称强化问题的可行解或最优解，需另立明确的新问题；本包不静默改原四指标问题。
## 4. 浮点阶段只有提案权限
六维 active-set 从 baseline 和 −I 六行出发。各行按整数位长缩放，Gaussian partial pivot 解六阶系统，按固定最小索引规则选择离开/进入行。
最多 256 次 pivot，同时受 16000000 个登记 float 操作限制；1e−11 比较容差和 1e−12 pivot 容差只影响候选搜索。
循环、数值奇异、近似不可行、没有数值阻挡、费用耗尽均有独立停止状态。算法不保证在退化或病态实例上找到最优基。
浮点驻点/solver 成功没有验收效力。最后只取六个原约束索引，恢复精确基解；没有把近似系数或近似权重送入 exact checker。
## 5. 六阶精确证书与对偶证明
取基矩阵 B，rhs b_B，D=det(B)；N_i=det(B 的第 i 列换成 b_B)，M_i=det(Bᵀ 的第 i 列换成 −d)。
D<0 时 D,N,M 全部变号；D=0 明确拒绝 singular_basis。Bareiss 每次除法都检查余数为 0，并在整数乘/加前预约位数。
y=N/D，λ_B=M/D；其余 λ=0。精确验收不只查六条基行，而是检查所有 2055 行、所有非负权重、Σw=1、λ≥0、d+Bᵀλ=0。
任意可行 z 满足 d·z=−λᵀBz≥−λᵀb_B，因此 ℓ=C0−λᵀb_B 是下界。候选值减 ℓ 必须非负；只有原始可行、对偶可行且 gap=0 才标 exact_saved_catalog_optimum。
另把非负/单纯形乘子消去，显式复核全部七列 reduced costs：C_a+Σ_hard λ_i A_i,a−ℓ≥0（baseline 的 A 列为零）。
这给出原七权重表示的对偶证书，而不是仅依赖消元式的代码同义检查。转回原单位，hard 对偶权重为 λ_i·512²/1078，下界除 1078U。
若对偶下界≥baseline 值，则严格降低 P1078 moment 不可能，即使本次候选不是唯一最优。若某一 hard 行对六个非 baseline 列系数全正，则唯一可行权重是 baseline。
没有上述分离证书且本次得到 baseline，不推出“只有 baseline 可行”；nonbaseline_feasibility 保持 unresolved。非零质量、P 严格改善、C512 严格 moment 改善分别输出。
若只有原始可行而对偶不成立，输出 feasible_only；若完整原始门失败，输出 candidate_rejected。预算/奇异/输入失败保留 first_error 和所有已登记部分 work，不当成数学不可行证明。
## 6. 同 μ 的 NDU 界
已验收权重下，Mnew(μ)>0、Mbase(μ)>0。比值 (μ·Mnew)/(μ·Mbase) 的最大值在 Wε 的顶点取得：任意凸组合的比值是顶点比值按正分母再加权的平均。
因此 r=max_k Mnew(μ_k)/Mbase(μ_k) 可由全部 512 个精确整数比值交叉相乘求得；不能把不同顶点的分子最大和分母最小当成同 μ 结果。
最坏同 μ 改善是 −log(r)/5。无需 log，即有 (1−r)/5 ≤ inf_μ ΔJ ≤ (1/r−1)/5，对任意 r>0 成立。
本包给出这两个有理界和最紧顶点。r<1 等价于全部顶点严格 moment 降低，但它与 P1078 uniform 目标改善不同（Q03）。
## 7. 位数、工作与输出上限
输入整数幅度 <2^2098；P 求和、C 差分及 511/512 顶点系数均可保守用 2120 位封顶。
六阶 determinant 的 Leibniz 界为 6!·2^(6·2120)<2^12730；Cramer 矩阵也满足该界。Bareiss 中间乘积用 <25500 位保守上界，约去后仍逐次检查。
moment 比值交叉乘积可用 <30000 位包络，因此统一 32768 位预约/返回帽有余量；不是将以前 16384 位算法直接套在新乘积上。
每个 Work 限：integer_ops 3000000、integer_checks 6000000、gcd_steps 1000000、coefficient_cells 120000、word_decodes 40000、exact_rows 12000、determinants 40、bases_attempted 4。
一次正常 actual 管线只恢复一个基（13 determinant），完整 packet 解码 37730 个 P 字值；C 的 17920 字值只逐字比对，不重复解析。四次问题结构核每次 12330 cells。
packet+expected 的实际 UTF‑8 总输入上限 2 MiB；expected 最多 65536 字符。packet 55650 word_fields、ID 实际检查含 expected 合计 12720，固定帽分别 56000/16000。
输出 JSON≤2 MiB；超限保存内存中的 partial result、拒绝序列化成功标志。计数器是源码中标明的算术/比较/解析/行扫描单位，不是 CPU 指令、OS 时间或峰值内存证明。
字符串/数组结构处理仍由固定 7×(1078+512) 形状和字节帽约束。纯 JS 会话不新造 OS owner，不宣称 wall/RSS 的内核强制保证。
12 资格各有独立 Work，失败实例也列入总账；fixture 五个固定大 packet 的 278250 个 word、55650 ID、≤10 MiB hash 输入另账。Q11 adapter 的 534240 B、66780 次固定写入及所有输出 hash 字节单列。
## 8. 固定资格与最小使用方式
源码先冻结，再以清单顺序串接 UTF‑8 七件，调用 runSevenLPQualification() 一次。预期 12 项中 7 正常返回、5 指定异常；其中正常返回包含拒绝的 primal/dual 证书，不是七个可行案例。
Q01 验两互补列各一半、值 9；Q02 一条正 pixel 行证明仅 baseline；Q03 P 改善而 C 不严格改善；Q04 不可行 primal；Q05 错 dual；Q06 奇异基。
Q07 在真实 512 顶点公式下均值 pixel 为 −255/524288、最坏支持却为 767/268435456；Q08 错 ID；Q09 错列序；Q10 非有限字；Q11 normalized 相同而 raw 增加 2^-39；Q12 第一整数操作预约后费用拒绝。
合成 packet 的 IDs 为 1…1078，明确不是真实训练 ID；实际 mode 还核 1059/205 与冻结 C 前缀，故资格不会冒充真实数据准入通过。
实际调用先用原 bounded reader 取已认证 NPZ 的三 payload，调用 packSevenDecodedTables(decoded, frozenPlan)，Root 独立固定 packet SHA 后调用 runSevenSavedCatalog(text, expected)。
结果只在真实输入接入后产生；当前 source delivery 的 actual_input、actual_solution、physical_dispatcher 均 null。来源未闭合不能通过设置布尔字段绕过 Root 原准入。
## 9. 后继解释边界
若找到 saved_recovery_candidate，只证明保存表目录里的原四门及额外 raw 门和 P moment 严格改善。新的完整 dispatcher、实际选择概率字格、物理 q+、模型库漂移及其它域均待分别核验。
若精确证明无 P 改善，可保留基线并输出证书；这不是训练算法成功，也不否定整个 NDU 方法。新增候选至少须打破已有分离行/对偶支持所刻画的方向障碍。
所有原训练、旧 endpoint 失败、固定有限信息实验与已发表理论保留，不以这里的新 LP 重标。

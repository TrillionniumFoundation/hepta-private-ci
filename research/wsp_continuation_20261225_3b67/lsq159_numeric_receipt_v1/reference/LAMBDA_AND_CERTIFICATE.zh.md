# 共同 λ 搜索与独立精确后验门

状态：原生 LS159 后续设计，0 求解/模型/新数据。与 NATIVE_KERNEL_CONTRACT.zh.md 配套；本文件不修改当前 spectral/Adam 方法或已封存候选。

## 1. 一个数值向量对应的精确对象

以原始有限 F64 字的精确值定义三块 G、b、常数 c 和输出 xhat。λ 也以实际传给核的有限字的精确值定义，共同 λ≥0。核内部的 RN(Gii+λ)、LDL 舍入与三角解误差全部由最终原矩阵残差覆盖：
r=(G+λI)xhat−b。

这里每个矩阵向量项在独立 Fraction 检验器中精确求和，不采用数值核中近似 dot 或近似残差。即使 native 额外返回了一个 residual word，也不能直接拿来作为安全上界。原矩阵/参数字身份与数学检查都必须通过。

原 exact_spd_certificate 的输入资格是每块 G_a−mI 的严格正 Fraction LDL，m=1/131072。可读入已有证书后在原坐标重核，也可独立重算，但均必须由单独冻结资格负责；数值 kernel 的正 pivot 不能替代它。恒定 c 仅影响目标值报告，不改变解和 gap。

## 2. 原 KKT gap 的精确推导

令 A=G+λI，xλ=A^−1 b，S=||xhat||²，Q=||r||²。A≻(m+λ)I。

原问题最优值 F* 满足弱对偶：
F*≥min_x[F(x)+λ(||x||²−R²)]。

平方完成给出
F(xhat)−min_x Lλ(x)
=λ(R²−S)+(xhat−xλ)ᵀA(xhat−xλ)
=λ(R²−S)+rᵀA^−1r
≤λ(R²−S)+Q/(m+λ)。

因此，只要输出精确满足 S≤R²，
0≤F(xhat)−F*≤B_gap，
B_gap=λ(R²−S)+Q/(m+λ)。

λ 是同一标量，不是各块各自选择的乘子；S、Q 是全部 159 坐标的和，不能误用每块半径 R。所有量都以原保存字/有理参数精确计算，G 不换成 RN 后的对角矩阵 B。因 m>0，分母严格正。

当前 solve.solution_certificate 仅要求 finite/domain/实际球，保存这个上界；它没有“gap 小于某 ε”阈值。因此新设计不能把一个临时 ε 称为旧 gate。若希望要求数值精度，须在独立新协议中预先给 ε_gap，并注明相对于哪个绝对/相对尺度；未预定时，只能报告 certified feasible proposal 及实际 gap，不能凭小数看起来小而宣称最优或质量 ACCEPT。

若 S>R²，拒绝球资格，不可因为 λ(R²−S) 为负而制造更小的 gap。m、λ、R 或源身份不符，也不生成成功证书。原 Fraction 分子/分母 bit cap=16384；超限属于证书未完成，不能放宽资源、截断分数或默认为可行。

## 3. 真解范数区间与无 sqrt 精确比较

由 r=A(xhat−xλ)：
||xhat−xλ||≤sqrt(Q)/(m+λ)。
定义 T=Q/(m+λ)²，得到
max(0,sqrt(S)−sqrt(T))≤||xλ||≤sqrt(S)+sqrt(T)。

设目标半径 r_target>0，B=r_target²，以精确有理数比较。真解“肯定在球内”的充分条件为：
D=B−S−T≥0 且 D²≥4ST。
这与 sqrt(S)+sqrt(T)≤r_target 等价：两侧非负后平方，不能遗漏 D≥0。

真解“肯定严格在球外”的充分条件为：
E=S−B−T>0 且 E²>4BT。
这与 sqrt(S)−sqrt(T)>r_target 等价：先要求 sqrt(S)>r_target+sqrt(T)，移项和平方后的 E 必须严格为正。

两判据不同时成立。它们是误差区间相对于球的分类，不是“真实 xλ 在内/外”的必要条件；失败时称 interval straddles boundary / insufficient certificate。不得用数值 ||xhat|| 或误差区间中点替代。特别地，outside 的两个严格号都必要，inside 的两个弱号保留边界可行性。

这些判断只涉及 Fraction 加乘/比较，无需 sqrt、eigh、libm 或浮点公差；与原 λ 解的数学单调性可以安全组合。

## 4. 单调的是精确 xλ，不是舍入求解器

精确解满足 xλ=(G+λI)^−1b，导数
xλ' = −(G+λI)^−1xλ，
d||xλ||²/dλ = −2xλᵀ(G+λI)^−1xλ。

b≠0 时导数严格为负，b=0 时恒为零。这是 SPD 矩阵上的数学性质，不需要执行 eigendecomposition。不同 λ 下的 RN64 LDL 向量 xhat(λ) 可能受舍入、pivot 边界和解误差影响，没有证明可令其实际范数单调。即使本次几个样本呈单调，也不能把样本当全域证明。

因此，搜索只能在第 3 节给出肯定内/外证据后更新端点。若区间跨界，无权按 xhat 的范数将 λ 放到任一侧。

## 5. 保留原 reservation 的有界搜索设计

原 direct 的工作半径是 float(F(R)*F(reservation))。新独立资格需保存这个实际 F64 word，并以独立格点参考核其为 RN64(R·reservation)；在此设计中不提前计算或捏造该 word。设其精确值为 r_w，先验证 0<r_w≤R。原报告/预算始终使用 R，r_w 只作为原预留规则的搜索目标。

建议第一版外层为以下确定过程；这些步骤仍不是执行授权：

1. source/manifest/SPD/约束前门通过后，在 λ=+0 调用固定 λ 核，独立保存输出和精确 S/Q/B_gap。若有预声明 ε_gap，满足实际球且 gap≤ε_gap 可直接返回；否则不得称精确最优。
2. 若 λ=0 的真解区间肯定内于 r_w 且实际 xhat 满足原球，则可返回带原 gap 的内点 proposal。若区间 straddles，正常终止为 insufficient_bracket；已有合法向量只保留为独立 certified-feasible 记录，不冒称找到了球乘子。
3. 只有 λ=0 的下界严格外于 r_w 才建立 lower=0。从 upper=1 开始，最多 64 次乘 2。每个实际 λ 字独立验残差。肯定在内且实际候选在原 R 球内才建立 upper。模糊点不更新 lower；可按既定次数继续上界扩展，但不能把它标为 outside。λ 是 1..2^64 的精确二次幂，不额外改变矩阵 ridge。
4. 建立内/外端点后最多 96 次二分。中点严格按 RNadd(lo,hi) 后 RNmul(...,1/2) 定义；lo/hi≤2^64 所以此加法无溢出。若中点等于任一端点，停止并记录 binary64_lattice_exhausted，不能无限重复同一个数值点。
5. 中点的真解区间肯定在内时更新 upper（同时要求实际参数原球门通过）；肯定严格在外时更新 lower；straddle 时不更新，停止并保留最后已认证 upper proposal。若不能返回一个完整可信且 exact-ball 的向量，则 fail closed。
6. 搜索成功的含义只是返回一个预声明规则选出的、具精确 gap 的候选。gap 大、straddle、cap 到达或浮点格点耗尽分别报告，不能改阈值/重跑更多点来隐瞒。若后续 protocol 明确设置 ε_gap，则仅 ε_gate 通过才能叫精度资格成功。

任何 kernel 非零数值状态、工具执行 UNKNOWN、输入/软件身份变化、Fraction 超限或后验 checker 失败，都保留前缀，不产生完整成功搜索或 model REJECT。数值失败与数学不可行分开；精确 SPD 并不保证无 pivot 的 RN64 LDL 对所有病态输入都能运行成功。

当前 64/96 仅复用既有 direct 的硬上限作为新设计的最大边界；第一资格不应自动运行其全上限。正式原生菜单可以先只核一个固定 λ。任何精度目标、点数削减或不同搜索停止规则都要作为独立协议冻结，不能回写原 D/A 研究。

## 6. λ 搜索不赋予新质量结论

后验门只约束已封存编译二次型。exact.py 的 teacher 固定风险 η=1、固定 F64 terminal winner，target 已舍入；G 还含已声明的 F64 编译误差与 ridge。小 compiled gap 不自动等于小逐行真实 MSE，更不等于小策略 regret、CVaR 改善或三预算通过。需要另行保存数据诊断和真实 quality gate。

未来若使用 TRAIN 的 G/b/c，只允许在候选/TEST 信息边界外读取已封存同一 fit packet，登记为新数值功能研究。不得根据 TEST 或原 D/A 的质量结果挑 λ、改 radius/ridge/m、换 block 算序或候选；不得把 native 向量替换现 study 已冻结的任一 arm。

完整原件、λ 原字、input/work/output extent与SHA、方法源/原语源/编译器/native身份、已运行真实计数、精确证书、before/after门和可信终态构成 proposal provenance。数值 status0不是采纳授权；后续策略质量、保持区、事务发布与回滚合同必须独立通过。

## 7. δ 与最终写入参数必须区分

当前 exact.decode 把 [3,53] 向量直接作为 residual-head 参数 delta，在已有 parent continuation scores 上计算 parent+delta@phi；这里的 159 字不是任意神经层的绝对 θ，也不是可以无条件再加到另一份159父向量上的更新。

若未来模型映射直接存这159个 residual参数且按原decoder使用，则应逐字确认实际加载的字正是已验 delta。如果采用 theta_written=RN(theta_parent+delta) 的不同写入合同，必须从最终 actual written 与 parent 原字重建精确差 delta_written=theta_written−theta_parent，并对该差重新检查球、原矩阵残差及 gap；不能继承未真正写入的 delta 的证书。若父中心/坐标语义也不同，还需另定目标编译合同，不能仅靠重新相减解决。

现 Runtime 已有通用张量 patch/restore；本设计不声称缺少 F64 编辑器。最小接线应先形成独立 numeric-result admission receipt，decision=null，说明哪个实际字节向量通过哪些数学门。数学资格不授权模型质量采纳、inverse或live发布。

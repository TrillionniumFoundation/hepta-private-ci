# 独立数学窄审：固定 677d 缓存折点与可行 occupancy 混合

审阅对象：ec79c9d4fa7c15f267ab8fcb185793a56b1a346d，完整 165 行。结论：所声明的一根一活动行、有界查询及精确原矩阵校验范围内，未发现数学阻断；这是方案审阅，尚无新源码、折点、混合策略或执行结果通过本审。

1. 固定 c^-、原 κ 和 P0 下，D(λ)=min(C^-+λ(κ−Q_m)) 是凹分段仿射函数。λ≥0 保证其对全部四 floor 的最小成本给下界，允许其 witness 自身不可行；g 是超梯度，符号正确。
2. 两端点各是其 λ 处的全局 modified minimizer、且 g_L>0>g_H 时，原两条最优性不等式推出 λ_I 位于 bracket。单有交点不够；新 oracle 加原矩阵 dual 校验必须给 D(λ_I)=两线共同值 V，才能认定两旧 witness 在同一 λ_I 都最优。
3. θ=−g_H/(g_L−g_H)∈(0,1)，混合完整 45 维 occupancy 得 g_mix=0。flow/minmass/alias 都是线性的；其余三个 floor 仍须逐行核。全部 primal/dual 行列及 c^-u_mix=D 完全相等后，弱对偶闭合整个四约束 c^- LP，不需要先假设只有一个约束应活跃。
4. g=0 的单 witness 也须全部 floor 通过；λ=0 时则不要求某一行恰好等号。D<V、无 bracket、其它 floor 失败或 32 次结束都不证明不可行。
5. 混合局部 count 表通常不等于混合 occupancy。原根动作≥1/16、两个 chance 各 1/2，故子节点 reach≥1/32；按自己 reach 恢复策略有定义，同 alias reach 和 occupancy 维持同条件策略。连续混合一般不是 D16，更不保证共享 115 词 NN 可实现。

## 位长复核

6. 固定 D=3377596642099200000<2^62，H=1024D<2^72，S=1024·2^192=2^202。每个 oracle endpoint 必须保持原极端 D16 witness，不能递归地拿上次 mixture 作新线端点。成本 A=a/S，g=b/H。
7. λ_I=Δa·H/(S·Δb)，0<Δb≤2H<2^73，未约分分子<2^274、分母<2^275；另核 0≤λ_I≤65536。用同一 κ 可再减小某些界，但协议的保守界已足够。
8. λ 乘叶质量或 κ 时，H/D=1024 消去 D；所有 modified 项可取公共分母 S·Δb，两层 DP 至多再乘 2^10。λ≤65536、有限列和的绝对量界与该分母合并，320 位 normalized numerator 界保守有效。
9. 最终根 bound 以完整 witness 的 A+λg 恒等式重写，分母回到 S·Δb。旧 dyadic λ 值可用 t=H 表示为分母 S·t。每域仅四个新非零根，其余 λ0 根在 1/S 格上，所以聚合端点分母除 8S∏t<2^497。
10. 保留 best 从正的 λ0 下界开始；原 677d 全 floor 可行及 c^+≤1 给每根保留 L≤1，feasible U≤1。于是保留汇总端点分子也在497位内。任意被拒负 dual 不应套这个正值汇总界；单根试探值仍受≤2^16量级的独立保守界。
11. 512 位用于约分后 Fraction；2048 位用于分阶段二元运算临时整数。任何源实现仍应逐项检测。若输出 U−L，闭合根应以同一已核 mixture 表达 L/U；未闭根可用原 D16 feasible fallback，避免无说明地把两个任意不同连续 primal 的分母乘积也当成497位。

## 目标、误差和停止语义

12. c^- primal=dual 只关闭有理下端系数 LP。对任一完整 floor 可行 u，c^+u 给真 exp 最小成本上界；每根 L_c≤opt_c≤U_c，先按 1/8 平均成本，不能平均 CE。
13. c0−log_upper(U)≤最优量化 CE≤c0−log_lower(L) 的方向正确。两个域各两端加复用 log(2) 共至多五次 log、零新 exp；有限区间宽度不能改称精确超越函数最优性。
14. 原已实现 677d CE 下端只用于实现类 lower；放松 primal 不是 NN 下界。未量化 reward 比较仍保留两模型 Q32 误差 2^-32。
15. 16 个旧 zero 核验不是新 DP；八任务各 1 high+32 intersections，新增至多264次。该上限不保证150 CPU/165 softwall内完成，完整资源/输出/身份要等新源码实际冻结再审。

独立纯整数／有理核仅验证常数、有限 toy 交点反例及上式代数；不调用原 minimal/propose_dual/exp/log，不求解任何新 LP。旧 source、14 件 actual 原件及实际 argv 事实保持原样；已封独立 actual peer f8dcd8788d71ffacb07ee841e487f1250121fe8d 的实际数量仍为1264次、1265条 SEARCH记录。

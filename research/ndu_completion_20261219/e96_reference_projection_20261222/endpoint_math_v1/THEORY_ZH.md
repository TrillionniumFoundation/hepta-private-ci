# 稀疏新块与旧严格方向：可证明的候选桥接

## 1. 固定对象及允许的结论

以下均在同一原 STEP600、同 512 行的四个保存参考上讨论。旧坐标 d∈R⁶⁴、新坐标 u∈R³²，四行分别为 (a_i,b_i)，i=0,1,2,3；符号和原单位见已交 downstream_review_v1/FIELDS_ZH.md。后面所有“增益”若未写实际端点，均指这些固定线性参考。

一般定理允许任意独立新盒 ρ>0。本 SOURCE ONLY 后继提议固定 ρ=r=1/16，三 seed 同值，t 仍为八个 2^−k；这是沿用旧每坐标绝对盒的单一对照，不是敏感性归一化、ρ 最优选择或显著收益保证。Root 已报告三个真实 sparse 参考见证为正；该取值没有拟合其 γ 或 USPS 结果，须 Root 审阅后才能形成/评测。原 E96 请求和旧实验不改，未知余项不从经验改写为已知曲率。推理时 θ 固定，不能把每状态独立选动作的可拼接控制自动当作共享参数可实现策略。

## 2. 正稀疏见证的组合定理

假设既有 sparse 构造器和独立 checker 均完整成功，给出

Bz=0，b₀·z=γ_z>0，||z||∞=1，support(z)≤4，B=[b₁;b₂;b₃]。  (1)

任一旧弱可行 d（||d||∞≤r 且 a_i·d≥0，i=1,2,3）可扩为 D=(d,ρz)。新盒成立，且

(a_i,b_i)·D=a_i·d，i=1,2,3；
(a₀,b₀)·D=a₀·d+ργ_z。  (2)

证明只用 Bz=0 与独立盒，不需要额外小步假设。因此若 d 是旧弱 LP 最优解，就有 V_ext(r,ρ)≥V_old(r)+ργ_z。若 d 是旧 max-min 严格方向，则保留其全部原单位辅助裕量，同时增加根线性值。两种情形均没有证明 D 是扩块根最优解。

设旧完整严格证明给出 κ>0、n_i=||a_i||₁>0、d=u_old/16。则

a_i·d≥rκn_i，i=0,1,2,3。  (3)

此处 n_i 仍是旧 64 维范数。扩成 96 维后 ||(a_i,b_i)||₁ 一般改变；不能把原 κ 继续叫 96 维归一化 max-min 最优值。无需为了保持原有理裕量而再次归一化新行。

给定任一旧最优非负 dual λ，原理论仍给上界 V_ext≤V_old+ρ||b₀+Σ_jλ_j b_{j+1}||₁。正 z 是构造性下界；单个保存 λ 的残差非零只是上界松弛，不是正增益证明。另外 (b₀+Bᵀλ)·z=γ_z≤||b₀+Bᵀλ||₁，故正 sparse 见证与同数据的零 saved-dual projection 不能同时成立；这可作为后续确切一致性检查。本接口不另外运行旧最优 dual 面或 Γ 求解。 若沿已发表扩块理论记 Γ=inf_{λ∈Λ_old*}||b₀+Bᵀλ||₁，则同一个正 z 对每个 λ 都给 Γ≥γ_z>0：无需逐个枚举旧 dual，零空间等式已提供一致下界。Γ 的最优数值没有求出，原结果中 Gamma_determined=false 保持；但在上述弱齐次独立盒参考问题内，其严格正性可由本推论证明。不得将此升级为实际 q+ 或非线性 NDU 已改善。

## 3. 无纯新块零空间见证不意味着扩块无效

一个可直接手核的有理反例：旧盒 |x|,|y|≤1，根目标 x+y，三条相同约束 −x≥0。旧值 V=1，旧严格可行点 (−1/4,1/2) 的根和三个辅助内积均为 1/4。

加入 |z|≤ρ 和三条约束 −x+z≥0，新增根系数为 0。其一维新块 B=(1,1,1)ᵀ，故没有正根零空间方向；补 31 个零列即得到 3×32 接口，任何新块零空间向量的根内积仍为 0。然而

V_ext=1+min(1,ρ)>1。  (4)

取 y=1，z=min(1,ρ)，x=z 即达该值，上界来自 x≤z、x≤1、y≤1。收益通过旧坐标补偿获得。故 sparse 的 complete/inconclusive 只结束这个纯新块构造，不允许记为扩块 Γ=0；不完整或位长拒绝的结论更弱。

## 4. 最小实际字值构造：保留已验证的旧 64 槽

每个 seed、每个预定 k=0,…,7，t=2^−k：

1. 原 strict proof 和 stored-slot 必须独立核完。直接复用该槽原 proposed_bias_hex[64] 和确切实际步 s_old；不重新生成、放大或顺次叠加旧槽。
2. 从同原 STEP600 读新 bias 原始 32 个 binary64 字，核 full_model_identity 中的对应角色。不能用 hidden 激活数组替代。
3. 对 z_j≠0，形成确切有理 target=original_j+tρz_j，进行一次 RN-even。若实际步越过 tρ，至多向原字值作一次 nextafter，再精确回检实际半径。非有限、溢出、一次修正不足均拒绝该槽；没有循环修正或容差。
4. 对 z_j=0，直接复制原始字节，包括 −0 的符号；不把未修改的 −0 经有理零重编码为 +0。这样新块实际改字支持包含于 support(z)。
5. 形成完整模型候选时，只允许两项 bias 角色变化，其余 19 个参数/缓冲角色按原完整模型身份门逐一相等。候选始终从原 STEP600 建立，不从上一个槽或旧接受候选累加。

原 strict_slots.form/verify 的整体形状固定为 64，不能直接将它们用于新 32 或全 96 输入。本包 e96_pair_slot.py 复用其已冻结 word/nearest 单字函数，显式形成和独立 RN-even 回检 32 字；两个 API 和全 96 内积记录尚未实际执行。原 64 槽仍须由原 backtrack_inputs/load_tables 完整验证，不能以新核中的字段检查替代原证明。

## 5. 实际舍入后的充分条件与精确回检

令 p_i=a_i·s_old 为已验证旧槽的实际有理内积，新块实际步为

s_new=tρz+e，m_i=t rκn_i/2。  (5)

由 (1) 得到完全精确的等式：

ℓ_i=(a_i,b_i)·(s_old,s_new)=p_i+b_i·e，i=1,2,3；
ℓ₀=p₀+tργ_z+b₀·e。  (6)

旧槽已经核 p_i≥m_i。但 b_i·e 可为负，Bz=0 不会自动变成 B s_new=0。新候选至少应对实际 96 个字值重新核所有 ℓ_i≥m_i 与两个实际盒。

设 S=support(z)、ε=||e||∞。由于零坐标逐字复制，e 在 S 外为零，故

|b_i·e|≤||b_{i,S}||₁ ε。  (7)

对 i=1,2,3，若 ||b_{i,S}||₁ε≤p_i−m_i，即足以保留原半裕量。根行可以直接核 (6)，或用 p₀+tργ_z−||b₀,S||₁ε≥m₀ 的充分条件。使用全行 ||b_i||₁ 也保守有效。任何未知舍入余量不能写为 0。

本后继在源中**预声明**额外构造资格 b₀·s_new≥tργ_z/2>0，其充分条件为 ||b₀,S||₁ε≤tργ_z/2。此项识别新块被舍入吞掉的情况；代码将它与四个实际半裕量一起记录。它不是原五个真实科学门，也不能事后加到旧实验的验收结论。

一个确切 binary64 反例说明必须回检：在两个新坐标上取 B=(1,−1)、z=(1,1)、原字值 (2⁵³,0)，tρ=1/4。理想 Bz=0；RN-even 后实际步为 (0,1/4)，两步都在各自半径内，故不触发内向修正，但 B s_new=−1/4。把小 t 当作自动保持零空间是错误的。

## 6. 原五个真实门如何接入全 96 步

令完整实际根预测 ℓ₀=(a₀,b₀)·(s_old,s_new)>0。下一版本调用原 inner_actual_gates 时必须传这个完整有理值，而不是旧 slot.actual_directional_products[0]。后三个 signed 辅助内积的符号仍为 quality、负 pixel、负 MAC。

原五门保持：

- root_net_CE_gain 的 160 位区间下端严格 >0；
- exact mean quality 非减；
- exact mean pixel error 非增；
- exact mean physical path MAC 非增；
- 同一 root 区间下端 ≥ℓ₀/4。

四个参考内积正值不是这五项的替代品。新根贡献提高 ℓ₀ 的同时也提高了 Armijo 要求，不能继续沿用旧较小阈值。cheap-gate 若已拒绝，CE/Armijo 必须保留 not_evaluated；接受仍要求五项完整为真。

若预先证明实际输出下界 L_i(s)≥ℓ_i−R_i(s)，其中 L₀ 就是最终使用的区间下端、其余 L_i 是对应精确 signed mean 差，则

R₀≤3ℓ₀/4 且 R_i≤ℓ_i（i=1,2,3）  (8)

足以通过原五门。只界真实理想 CE 而没有覆盖最终区间舍入宽度，还不足以推出实际门。八个预定 t 可能全部拒绝；不能以连续存在小步代替有限 binary64 格点存在。

## 7. 为什么现有 E96 导数不能填补全部 R_i

对明确的连续参考 f_i 和真实端点指标 J_i，设 bridge_i=J_i−f_i。任一实际存储步 s 的精确分解为

ΔJ_i−g_saved,i·s
=[f_i(s)−f_i(0)−Df_i(0)·s]
+[bridge_i(s)−bridge_i(0)]
+[Df_i(0)−g_saved,i]·s。  (9)

保存 baseline bridge 只给 bridge_i(0)，不能界成对增量；hybrid 差也不能单独称曲率。g_saved 来自浮点参考 AD/确切锚定累积，不自动成为理想解析函数或 row-wise q+ 程序的导数。最终 root 区间门还需其数值误差项。

已有 E96_DIAGNOSTIC_ZH 的 anchored MAC 二阶界可用于第一括号：沿固定步 (d,u)，
D_j=|d_j|+Σ_k|W_jk||u_k|，H_j=2Σ_k|W_jk|u_k²，
S₁=Σ_j|A_j|D_j，S₂=Σ_j|A_j|(D_j²+H_j)。
在整段 A、W、锚点与非负 upstream w 固定时，|Π″|≤S₁²/64+S₂/16；乘成本 3200 与 Taylor 的 1/2 得 anchored cost 余项上界 1600·average(Σw)·(S₁²/64+S₂/16)。若逐上下文收紧界，必须逐项乘 w 后平均。这里步长已在 D/H 中；若写 (d,u)=t(d₀,u₀)，整个界按 t² 缩放。

该界没有覆盖 normalized anchor→真实投影、batch→row-wise、F64→整数 q+，也没有给出根/质量/像素的新统一 R_i。h=±1 及 sigmoid 端点按既有常值延拓，不能以无穷 atanh/logit 伪造有限界。未知项继续未知，不从当前 saved 数据外推出全域曲率。

## 8. E96 可保留的物理合同及必须替换的旧单块门

实际 model.py 的两个 image_refiner bias 只改变 I/TI refinement 输出；encoder、两初始 head、text_refiner 参数及 actor 参数都固定。因此下一版仍须逐字核原 frozen_upstream_state_and_leaf_semantics：

h、初始 text/image logits、feature_0/feature_1、p0/pt、actor_0/actor_1 的概率/整数计数/对应 logits、初始 image0 和全 leaf token/route/image-index/MAC 相等。允许 image_i/image_ti、feature_2、actor_2、pit 及相应叶值改变；不能将其强行加入“原值不变”。

在这些实际相等条件、Q=2⁵²、同叶成本下，完整 MAC 差仍满足

Δ mean MAC = 3200/(512 Q³) Σ_x,i c_p0(x,i)c_actor0,I(x,i)Δc_actor2,T(x,i)。  (10)

必须同时用完整 320 叶物理 q+ law 计算实际 MAC 并核该恒等式。风险 tilt 权重不能代替物理概率。I/IT 像素相同仍可消去分流，但 I/TI 像素本身可变，不能省掉对应 Δpixel。quality/CE 也不能用该像素消去恒等式代算。

必须新接线的是：single-64 bias_edit/完整角色 allowed-set、原字与候选字散列、全 96 signed products/Armijo、两块恢复及失败记录。原 64 字 HIA transaction/Native ABI 没有因此变成 96 字支持；此研究候选也不等于生产采用。原冻结源码和历史16试次不改。

## 9. 最小下一阶段的完成语义

真实 E96 和 sparse 三构造/三 checker 现已由 Root 实际完成。后继只读这些保存结果和同原 STEP600，不重跑 sparse 或参考计算；按本候选的固定 ρ/两块字值形成接入原五门。构造未完、数据位长不适配、无正纯新块见证、实际拒绝、未运行要各自保留，不能互相改名。

若继续原 first-feasible 合同，则每个 k 从同 baseline 独立形成并按固定次序运行；首次实际完整五门通过才停止，其后 not_run。不能拿旧三个 k4/k5/k4 结果替代新的两块试验，也不能把 first-feasible 叫有限可行集合中的 root 最优。

候选必须完整恢复两块参数、requires_grad/.grad、observer/RNG/buffer 状态并保留来源、费用、全部行/叶和实际外层终态。得到 retained-domain 的 ex ante mean 五门也不等于每输入 Pareto、正确率提升、外部分布改善或全局递归 NDU 已提升。

## 10. 新字值核的有限位长与作用域

e96_pair_slot.py 要求实际四新行高度不超过 (110,112,104,3667)，z 的公共分母高度≤G=15535、support≤4；这由前一 sparse 证明支持并在新核重新检查。原旧槽 p_i/m_i 的 record 仍≤16384 位。ρ=1/16 与固定八个 t 不变。

实际新步是 dyadic；盒检查之后 |s_new|≤1/16、分母整除 2^1074。ideal 与 error 的公共分母可取 D_z·2^1074，故其高度≤G+1074=16609。对于至多四个非零坐标，行 i 清分母的高度≤4L_i，因此：
- 新实际 dot 部分和≤4L_i+1074+2，最大15744；
- error dot 及 ||b_i,S||₁||e||∞≤4L_i+G+1074+2，最大31279；
- 旧实际 p_i 加新 dot≤16384+15744+1=32129。
目标原字值加 ideal 的整数高度由最大有限 binary64 再加上述分母界控制，不超过17634。新完整根值的 /4 仍小于32768。使用已显式声明的 Book 返回 cap32768；超限保留未完，不将它记为几何不可行。比较/GCD/LCM/未注册 unary negation 与序列化不冒称已逐个 Book 计数。有效路径基本分数运算的未约分整数粗界≤64259位。

每个 form/verify 仍单独采用原 10s、50000 Fraction/200000 operations 的有限 Book。实际一次 RN 转换和一次内向修正的 attempted/returned、partial words 与费用在 observation finally 保留。verify 只对至多四个非零坐标调用独立邻接 RN-even 检验，零坐标保留原 −0。整个新核没有 IO、模型、AD 或 LP 调用。

Root 报告的三 γ 是约 3.19e−9、6.92e−10、1.87e−9；本提议的理想新贡献只有 tργ。没有把该小参考下界称为真实可用收益或训练加速。若新端点完成，须另外比较与旧已接受候选的同训练域 root 区间和实际工作，允许“原五门通过，但没有优于旧候选”的结果；这项报告不改 first-feasible 接受规则。

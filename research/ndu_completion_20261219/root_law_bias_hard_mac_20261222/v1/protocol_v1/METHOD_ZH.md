# 训练域显式期望路径 MAC 约束：精确证据与参考几何

## 结论和范围

已有三 seed 的接受点均提高了固定训练域 root CE，同时增加期望路径 MAC；这不能证明其他方向也必须增加成本。
当前保存的三个参考梯度分别是 root CE、mean quality、minus mean pixel error，没有成本梯度条目。
本交付给出从保存端点字值形成一个明确光滑参考的成本梯度、实际 q+ 成本恒等式、完备的有理 LP 判据及下一次有限试验预注册。
尚未形成三个 seed 的新成本向量、求解新 LP 或评价新端点，因此不能宣称硬成本约束下已经存在或不存在改善方向。
所有数值事实沿用已保存训练资料；不读取 USPS/holdout，不改旧 74 源、旧 H 失败身份或原科学结果。

## 1. 实际目标与成本单位

令 n=512，输入分布仍为原训练 ID 的均匀分布，η=5，费用 λ 为保存的 binary64 5e-6。
原接受门使用
A = -(1/5) log[(1/n) Σ_x Σ_l q⁺_xl exp(-5 R64_xl)]，
其中 R64 = float64(float64(G64) - float64(5e-6)·float64(M_l))。
新增硬门为 Δ mean_q⁺ M ≤ 0；保留严格 root CE、mean quality 非减、mean pixel error 非增及 1/4 reference Armijo 四门。
这是固定训练分布下所选路径注册 Linear MAC 的期望约束，不是每条路径硬上限，也不是延迟、能耗、role-copy 或完整双端点评价成本。
原路线 MAC 是 STOP=6080、T=9568、I=11296、TI=IT=14496；I 后继续 T 的增量是 3200。
原 18000 路径预算仍由合法菜单保护；新增期望不增门没有替代该原约束。
来源：已读冻结 source/row_ops.py、references/model.py、endpoint_metrics.py、root_acceptance.py，身份见 INPUT_BINDINGS.json。

## 2. 实际 q+ 成本差的精确整数公式

Q=2^52。对实际两端已验证不变的 initial p0 与 actor_0 计数，定义
ω_xi = C_p0(x,i) C_actor0,I(x,i) / Q²，i=0,…,9。
I 之后的 actor_2 仅有 STOP/T 两个合法动作；I 槽计数为 0。
所有 IT 叶的 MAC 相同，physical_pit 的每张表总和恰 Q，所以它在成本求和中消去。
当完整上游表、全部叶成本合同及角色身份均满足原 paired 检查时，
ΔM_x = (3200/Q³) Σ_i C_p0(x,i) C_actor0,I(x,i) [C_actor2,T(new)-C_actor2,T(old)]。
再对全部 512 行取精确平均，得到新增实际硬门的 Fraction。
本式已在原 6 trial 全 3072 行逐行核对过；这些既有证据不因新增协议而被重分类。
仅冻结 actor 参数不足以推出表不变：I 后图片进入 xi，故 actor_2 的输出会随 generator bias 改变。
新源码 row_cost_delta 只承担公式核对；完整角色、其他表、叶语义与 outer closure 必须继续由父检查器验证。

## 3. 为什么不能从旧三个梯度恢复成本梯度

旧 reference_graph.MOMENTS 恰为 moment、quality、pixel_error，每行做三次真实 reverse API；全三 seed 共 4608 次。
root CE 梯度含风险倾斜权重、概率律导数和 reward 导数；它不是 mean reward 的导数。
即使忽略 F64 舍入，也不能写 c=(g_quality-g_root_CE)/λ。
旧 REFERENCE_VALUES/TRACE 保存的三个反向结果未包含一个独立成本方向；不能编造第四个已运行反向结果。
本方法继续标注 upstream_reverse_API_calls=4608；新增参考构造不调用 AD，并不使整条方法变成 BP-free。

## 4. 从保存字值定义一个精确、可复核的成本参考

以下是一个明确的新参考定义，不声称等于整数 q+ 的梯度或旧 torch 图按位返回的第四梯度。
只取每 seed 原 k0 的 baseline 保存端点，完全不按哪个候选成功选择基准。
取 actor 的 standard_weight α 与 scale s，图片坐标在 xi 中是索引 26:90：
a_j = (α_(26+j,T)-α_(26+j,STOP))/s_(26+j)，j=0,…,63。
所有 α、s、图片 y_xij、actor_2 返回概率先转为其精确 binary64 Fraction；除法在有理数中进行。
先得精确 π_xi = P64_actor2,T / (P64_actor2,STOP + P64_actor2,T)，再冻结 p_xi=RN64(π_xi) 为一次正确舍入的 F64 锚点；ω 使用第 2 节实际整数前缀权重。
每次锚点舍入与精确 π 的差均保存，|p-π|≤2^-53；这样参考中的概率/像素均为 dyadic，避免跨 5120 个不同奇数分母累加造成无意义的分母膨胀。
这一次舍入是新参考的明确组成部分，不把 p 称为精确归一化 Pstar。若某保存概率或像素为 0/1，下面的倾斜定义仍连续且对应项导数为 0，不偷偷剪裁它。

定义 y_j(δ) = y_j exp(δ_j)/(1-y_j+y_j exp(δ_j))，
D_xi(δ) = Σ_j a_j [y_xij(δ)-y_xij]，
p_xi(δ) = p_xi exp(D_xi(δ))/(1-p_xi+p_xi exp(D_xi(δ)))。
令 C̃(δ) = B + (3200/n) Σ_xi ω_xi p_xi(δ)，
其中常数 B 令 C̃(0) 等于保存的 baseline 期望 MAC。
直接微分得
c_j = ∂C̃/∂δ_j(0)
    = (3200/n) a_j Σ_xi ω_xi p_xi(1-p_xi) y_xij(1-y_xij)。

这 64 个系数完全可由保存字值做有理加乘除得到，无模型调用、无新 exp/log、无反向、无重新编译 q+。
若括号内正，sign(c_j)=sign(a_j)；饱和或零权前缀可能令相应项为 0。
source/exact_cost.py 实现上述系数，明确保存正权前缀、概率/像素饱和、5120 次概率锚点舍入及全部坐标计数。
该“精确”指所声明参考及保存数值的有理运算；原 F64 forward 的舍入、softmax/σ 内核与 q+ 跳变没有被消除。
原 g0/g1/g2 来自保存的浮点参考反向，c 来自上述保存端点锚定参考；LP 使用这组明确混合的参考系数。
它们足以提出和认证参考方向，实际端点五门仍独立决定是否接受。

## 5. q+ 的量化关系与能证明的边界

固定两个正支持动作，令 p 为实际返回 binary64 概率归一化后的 T 概率。
正支持 midpoint 的 T 计数为
C_T = Q-1-ceil((Q-2)(1-p)-1/2)。
因此 C_T 对 p 单调不减，且 |C_T/Q-p| ≤ 3/(2Q)。
若仅一个动作正支持，则 q+ 与该退化概率相同，误差为 0。
对任意实际两个端点，将只在 actor_2 处用 p 替代 C_T/Q、保留同一 q+ 前缀，所得成本记为 M_π。
于是
|ΔM_q⁺ - ΔM_π| ≤ (9600/Q) · (1/n)Σ_xi ω_xi ≤ 9600/Q。
推导只使用每端 3/(2Q) 的误差以及 I→IT 的 3200 增量，没有调用概率编译器。
若每个真实端点再作相同的一次 F64 概率锚定，其与 π 的差≤2^-53，得到较松的两端成本差界 12800/Q·mean_I_prefix_mass。
这只是实际端点数据表示之间的界，不是新端点预测误差界。
此式没有界定新参考 p(δ) 与真实新 endpoint 返回概率之间的差，更没有给出模型舍入或二阶余项界。
因此 c·d≤0、c·actual_s≤0、甚至 c·d<0 都不能单独宣告实际 q+ 成本门通过。
整数计数是阶梯；机器输入/输出也有离散字值。小步可保持成本不变，边界处可跳变，不能把一个非零 c 称作真实 q+ 经典导数。

## 6. 参考方向存在性与精确 LP 证书

设 g0/g1/g2 分别为保存的 root CE、mean quality、minus mean pixel 梯度，r=1/16。
令 A 的三行依次为 g1、g2、-c；对指定非负 margin b，考虑
P_b = max g0·d，约束 A d ≥ b，||d||∞≤r。
对应精确对偶是
D_b = min_(λ≥0) [r ||g0+Aᵀλ||₁ - λ·b]。
对任意 primal 可行 d 和 λ≥0，g0·d 不超过该对偶值；相等即最优性证书。
全部输入是有理数，有限 box LP 的 primal/dual 证书可取为有理数，允许完全精确核对。

主 profile 固定 b=(0,0,0)。d=0 始终可行：
- 存在满足三个线性约束且 g0·d>0 的有理 d，就证明存在正的参考改善方向，不要求先证明它最优。
- 精确最优值 P_0>0 证明上述参考存在性。
- λ≥0 且 g0+Aᵀλ=0 证明 P_0=0；反过来 P_0=0 也有这种证书。
- P_0=0 不证明量化 q+ 的全局最优、非局部不存在改善或模型训练失败。
- 不能把 solver 超时、pivot cap、缺失 dual 或浮点容差宣称为 P_0=0。

若以后保留原 half-reference 的正 quality/pixel margin，需要另外明确 b，不得偷偷放松。
该正 margin profile 不可行，当且仅当存在 λ≥0，使 λ·b>r||Aᵀλ||₁。
这是严格分离证书；无严格不等式的近似结果不算不可行。
本次不会求解或按端点结果选择第二 profile；该判据只说明如何区分“原正 margin 过强”与“弱成本约束没有正参考方向”。
r=0 要单独处理；本协议固定 r>0，不把上述 polar cone 必要条件滥用到零半径。

## 7. 保存字值与实际接受

未来唯一候选方向从主 profile 的已冻结精确 primal 产生。
固定 k=0,…,7，t=2^-k；每点都从同一 original bias 做 Fraction(b)+t d 的一次 binary64 舍入。
若舍入后超过 t/16 半径，只允许一次 nextafter 向原 bias；失败记为该槽未合格。
用真实 s=stored_new-stored_original 重核 g0·s>0、g1·s≥0、g2·s≥0、c·s≤0 和半径；不把 t·g·d 当成实际内积。
不把旧成本增加的 d_ref 混入新方向，也不临时改变 β、半径、步格或 margin。
通过参考资格的点再做完整实际两端评价，五门全部通过才接受：
严格 root CE lower>0；quality≥0；pixel≤0；root CE lower≥g0·s/4；实际 mean MAC≤0。
四个旧门保持原义；新增 MAC 硬门只按全部 512 行的精确均值决定，不用容差消掉小正数。
保留逐行 MAC 增长、所有旧负行、所有失败与未决；全局均值预算不意味着每行 MAC 都不增。
八个点无必成功保证，资源耗尽是 incomplete，不能归类成已评价全部点后拒绝。

## 8. 当前交付边界

源文件是精确代数内核和 inner gate，不包含已发布/已资格化的 NPZ 输入适配器、LP 求解器或新 supervisor runner。
尚缺的执行工作已列在预注册阶段门；在它们固定并通过资格前，计划明确 dispatch_ready=false。
本交付只保存和静态审阅源码，未 import/执行这些内核、未读取新的 NPZ 成员、未形成新梯度或新 LP 数值结论。

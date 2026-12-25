# 同一保存乘子的 B49 必要外域转移

2026-12-20。推导与执行前合同。原4640行内域对偶已由root独立复算；本方案不复算它、不求解新问题、不创建参数候选，也不调用模型或价值评估。以下新外域数值尚未执行。

## 1. 固定对象与原结果

继续使用BP4的49个Belief参数、保存2288行H48、固定Q0..3原字、原2271行保护并集、合法动作和first-legal顺序。原196头参数到R的平方半径仍为16，非B的147参数不变。令B=B0+x、d0=B0−R_B，逐坐标|x_j|≤η=1/2。固定Q消耗C_Q，可用B平方半径ρ²=16−C_Q。

旧QP目标f(x)=||x+d0||²/2。精确约束Ax≤b有每状态一对logit行（4542）及98个±x_j≤1/2盒行。原SLSQP末点不可行，唯一RN32候选亦未通过η和全部区间后验，未采用。另一方面，原保存λ的4640项全部非负，root已精确验证其Aᵀλ、λᵀb和对偶下界g。本方案直接读取已核g和ρ²，不重算H点积、范数或原对偶。

g≈10001.820795234566、ρ²≈15.997145039851459是旧保存结果，不能预先推断新外域仍被排除。新过程只计算必须扣除的松弛成本。

这里的理想参考族固定原保存Q0..3为实数常量，以精确z=h·B和理想sigmoid构造q4=1−2p、q5=2p−1。它不是重新解释Q为精确Q147点积，也不是任意新平台NumPy Actor。曝光过的Fresh128仍是历史保护集，不是新OOS。

## 2. 原源码的端点、MU和reserve

原protected_b49.py的pointwise逐合法比较使用strict=(competitor<target)。固定非终端和仿射终端给p的精确开闭区间[ℓ_s,u_s]。全部2271行点态非空；原端点/原字由原RESULT、POINTWISE_SUMMARY、协议及源码绑定。

dyadic_enclosure在旧过程对全部2914个唯一内点端点生成并验证80位向外包围a(t)≤logit(t)≤b(t)，b(t)−a(t)≤w=2^-64。本新过程只读取原概率端点，不重算log、atanh级数或旧宽度。

关键源码事实：MU=1/65536加在logit，并非概率。原make_inner构造

L_s=max(−700,b(ℓ_s)+MU)，U_s=min(700,a(u_s)−MU)，

只有0<ℓ_s<1或0<u_s<1时才启用相应端点；缺失下/上界保留−700/+700。旧inner_failure_count=0，已排除有限理想p无法达到的ℓ=1或u=0。

令r_s为旧RN32行reserve、z0_s=h_s·B0，原精确RHS：

- lower：−h_s·x≤z0_s−L_s−r_s；
- upper：h_s·x≤U_s−r_s−z0_s。

旧QP去掉LP保守球近似，却保留reserve和MU。新方案仍保留原η盒和完整R4。

## 3. 三个固定外域，不调参

保持A、d0、λ不变，每对logit行RHS同时加e_s；98盒行加零。

**A：删除reserve，保留原数值切面。** e_s=r_s，得到L_s≤h_s·B≤U_s。这包含原reserved inner，但仍采用向内包围和正MU，不能称全部正MU理想目标域。

**B：准确正MU理想目标的必要外域。** e_s=r_s+w，得到L_s−w≤h_s·B≤U_s+w。对活跃下端点b(ℓ)−w≤logit(ℓ)，上端点类似，因此任何满足z≥logit(ℓ)+MU、z≤logit(u)−MU的精确正MU参考点都在该闭外域。

**C：原零margin/first-legal目标的必要外域。** e_s=r_s+w+MU。若原目标被理想p实现，活跃下/上界分别给z≥logit(ℓ)、z≤logit(u)，原strict tie仅更严格，闭化是必要放宽。因此z≥L_s−w−MU、z≤U_s+w+MU。没有给原target另加margin，也不把闭化称充分。

原|H_i|≤1、bias=1已在完成旧前缀检查。新过程仅对保存B0做一次49项绝对和S=Σ_j(|B0_j|+η)。若S<700，域内所有候选|h·B|≤S<700，原理想clip不激活，±700切面不会漏掉原η域内理想解。

若该充分前提失败，A的数值域仍明确，但B/C的完整目标必要性不得宣布；保留未决，不另选界/样本。准备期没有计算S。

## 4. 固定λ的精确转移

任何λ≥0都有g(b;λ)=−λᵀb−(Aᵀλ)·d0−||Aᵀλ||²/2≤inf_{Ax≤b}f(x)。

对已证明包含目标的RHS放宽e≥0，g(b+e;λ)=g(b;λ)−λᵀe，无需KKT、可行末点或新最优λ。令Λ=Σ_{i<4542}λ_i、Rλ=Σ_s(λ_lower(s)+λ_upper(s))r_s，则

g_A=g−Rλ，g_B=g−Rλ−wΛ，g_C=g−Rλ−(w+MU)Λ。

仅严格2g_D>ρ²才排除相应域在原R4内可行。等号/负差不排除；未排除也不证明可行。不追加λ搜索、网格、第二solver。

新程序读全4640个原binary64 λ字，整数IEEE解码为Fraction，拒绝负/非有限，不截负、不重定标。原SELECTION与INNER_ROWS绑定2271顺序，逐状态保存上下λ和reserve贡献。98盒乘子仅核字/非负，不扣RHS。原Aᵀλ、λᵀb、g与范数不重算。

## 5. 第四固定外域：指定native B49加保存Q0..3

只适用于已资格HIA Belief链的确切算法/源，不适用于NumPy exp。该native合同每乘加安装RNE/gradual-underflow，48乘、49加、49 exact widen；对所有有限F32 B、|H_i|≤1已证明

|z_native−h·B|≤γ97 S+97·2^-1075/(1−97u)=E_z，

u=2^-53、γ97=97u/(1−97u)，S取候选盒统一界。包含下溢项，不能省略。原生近似sigmoid相对sigmoid(clip(z_native))的每终端误差严格小于2^-46。clip为1-Lipschitz、sigmoid为1/4-Lipschitz，所以相对精确z的每终端误差保守取E_T=2^-46+E_z/2。

Q0..3在此合同直接复用原保存字，误差零。一个terminal的比较关于p斜率绝对值2，分差误差≤E_T；两个terminal比较斜率4，误差≤2E_T。因此native target成立的必要条件是参考p落在[ℓ_s−d,u_s+d]，d=E_T/2=2^-47+E_z/4。固定Q↔Q不受影响；strict只放宽。这里允许两终端误差独立，是保守必要界，不用相关结构偷缩界。

无需新logit：令α=min_t min(t,1−t)，t遍历旧2914内点概率端点。若0<d<α≤1/2，松弛端点都在[α−d,1−α+d]。该区间logit'(p)=1/[p(1−p)]≤1/[(α−d)(1−α+d)]。固定有理数K=d/[(α−d)(1−α+d)]同时上界所有端点logit扩宽，第四外域取e_s=r_s+w+MU+K，下界g_N=g−Rλ−(w+MU+K)Λ。

若d≥α，统一导数界不适用；native域未计算，不另调局部端点、求新logit或增预算；前三结果仍可报告。若native下界严格排除，只能写指定native链、原保存Q0..3、原H/η/R4/保护目标下的结论；不覆盖新native Q147、body变更、原NumPy Actor、无η盒的B49或其他价值合同。

准备期完整阅读native METHOD与root数学源码审阅，依赖其已绑定普适误差合同，没有重做13源/常量证明/native执行。新程序actual_FP_exclusion_admitted恒false，另列native_fixed_savedQ_theorem_domain_excluded，防止笼统实际FP不可行。

## 6. NumPy仍缺什么

NumPy np.exp、dot/BLAS次序、FP环境不由native定理覆盖。两个固定checkpoint完整原字对照、很小实测误差、相同动作，不是覆盖η/R4所有候选的普适exp界。转给该实现须固定实际图和全域exp保证，或独立全候选验证器；若Q0..3也改实现，还需计其误差。反对称/p=.5三字条件也不代替全域误差界。

新过程没有head/clip/exp/sigmoid/argmax/NDU，不用native改进抹掉原86回退。另一工作区939b的Q147/NDU实际收益属不同合同，既不能证明本2271目标可行，也不应把全局收益研究写成0进展。

## 7. 唯一有界执行建议

尚未准入。一次纯标准库整数/Fraction过程：4640乘子解码，2271行reserve加权，49个B0绝对值，2914个原端点距边界比较，3个固定转移及最多1个native条件转移。0LP/QP、新λ、参数候选、原g重算、H点积、log/exp/tanh、训练、Actor/DP、新数据。

建议单科学过程CPU soft5/hard6秒、wall15秒、AS256MiB、FSIZE4MiB、nofile64、单affinity、nice15；内部CPU4/wall10门保留失败写盘余量。预设预算未经性能测量。新key为wsp601614-b49-savedlambda-outer-20261220-v1，旧UNKNOWN云任务不碰；失败/未知保留，不换venue重试。场地/外层由root审阅，本准备不提交作业。

完整数据/历史原件只存私有包/Library；公开稿只含方法、源码、pins和真正执行后才有的结果。

## 8. root有限对偶坐标稿静审

全文读4,757B Hepta_Native_B49_Dual_Projection_Derivation_20261220_ZH.md。v=−d0、x(λ)=v−Aᵀλ、增量t r_i−q_i t²/2与t=max(−λ_i,r_i/q_i)符号/因子正确，0增量合法保证精确不降。logit含bias±1、盒行范数1、零行例外处理正确。

f(x)−g=||x−v+Aᵀλ||²/2+λᵀ(b−Ax)正确；到唯一最优点距离界以x精确可行为前提，文稿已保留。浮点维护x不能自动继承恒等式/单调性，有限停止不等于最优或可行。

RHS转移绑定同一精确A/d0/λ，并先证明扩大域包含目标，“更宽”需e≥0。以上是其具体化。没有重跑4640行独审，未核文末论文网页全文，不宣称新增文献审计。

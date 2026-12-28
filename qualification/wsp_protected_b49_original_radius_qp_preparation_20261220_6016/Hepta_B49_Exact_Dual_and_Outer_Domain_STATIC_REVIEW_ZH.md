# B49精确对偶与必要外域：独立静态复核

本次只读原文并推导，0 solver、0模型、0端点计算、0乘子调整及0数值验证。审阅对象为 Hepta_B49_Exact_Dual_and_Outer_Domain_20261220_ZH.md 的 5916 B 原版本，SHA256 4236bf209208828d3847c27a23eceef20698c52d73b821a5f8ccb31a22d63e7c；本文不自动适用于后续修订。

## 1. 对偶配方与二分之一目标

对 f(b)=||b-r||²、Ab<=d、b∈C、lambda>=0，令 w=Aᵀlambda、t=r-w/2，有

f(b)+lambdaᵀ(Ab-d)=||b-t||²-||w||²/4+lambdaᵀ(Ar-d)。

原可行点的lambdaᵀ(Ab-d)<=0，因此在C上取下确界的g是正确下界。有效闭盒的距离可逐坐标clip精确求出，不要求lambda最优或KKT。若盒自身为空须先分支，不能直接套普通clip式。

若可行b的f(b)=g，则弱对偶即证连续问题全局最优，严格凸性还给出唯一最小点。不能升级为所有F32格点、全网络或NDU最优。对闭球排除必须严格g>rho²，等号不能排除边界。

我冻结的目标是0.5||delta+d0||²。对应显式盒C_delta的公式为

v=Aᵀlambda，
g_half=0.5 dist(-d0-v,C_delta)²-0.5||v||²-v·d0-lambda·beta。

当前worker将盒作为98条普通不等式放进A，并在整个R49取下确界，故距离项为0。这一界有效；给定state乘子时保留显式盒距离一般可以加强它。2g_half才可与剩余平方半径比较，不能把half目标乘子直接放进原文的四分之一式。

将有限保存乘子按原二进制字解释为有理数并逐项max(0,mu)，会得到合法非负见证。即使求解器符号不同或截断很弱，弱对偶仍有效。精确原始可行、stationarity和互补性齐全才称KKT；数值success不能替代。

## 2. p_ref与实际p_hat必须区分

第三节在e_j覆盖完整 |s_hat_j-s_j(p_ref)| 的前提下，必要优势

s_y(p_ref)-s_k(p_ref)>=-(e_y+e_k)

正确；严格tie关系向非严格松弛也保持必要性。

第四节“程序计算p=σ(clip(z_fp))”应改为理想参考 p_ref=σ(clip(z_fp,-L,L))。原Actor实际p_hat是平台exp、加法与除法舍入后的数，不一般等于精确sigmoid。若J_out来自只覆盖双terminal表达式舍入、以p_hat为变量的误差合同，就不能直接把它当p_ref的区间后取logit；这会漏掉sigmoid路径误差，可能错误排除真实候选。

可统一规定e_j直接覆盖相对p_ref的完整误差。或者单独证明 |p_hat-p_ref|<=epsilon_p，再按仿射概率系数绝对值把误差传入分数：Call/Put贡献2epsilon_p，固定非terminal概率系数0。实测最大误差不是全允许参数域的统一界。

## 3. 饱和阈值与包含方向

在p_ref及完整 |z_fp-hᵀb|<=zeta 的定义下，原文方向正确：

ell>σ(-L)时，必要 hᵀb>=logit(ell)-zeta；
u<σ(L)时，必要 hᵀb<=logit(u)+zeta。

必要下界取logit(ell)下包围减zeta；必要上界取logit(u)上包围加zeta。与充分内域的收紧方向不同。

实现有理包围时需明确分支门：σ(-L)∈[a_minus,b_minus]，只有ell>b_minus才足以证明下界分支激活；σ(L)∈[a_plus,b_plus]，只有u<a_plus才足以证明上界分支激活。不能用ell>a_minus或u<b_plus，否则可能对饱和的合法clip前logit附加不必要的有限约束。

阈值未确定时省去该约束仍是合法但较松的外域。概率范围交集可用向外范围[a_minus,b_plus]；若连此较大交集都为空，可判必要域为空。精确等于σ(-L)/σ(L)时对应一侧有限logit约束必须省去，因为clip前z_fp可越过饱和端。原文的严格分支符号本身正确。

## 4. 实际必要外域的完整合同

若用对偶界排除真实F32，C_out必须包含原允许的全部存储候选。规划为量化收紧过的盒、MU、RN32 reserve及rho_in不能直接变成必要条件。半径须回到原16-C_Q。

zeta和e_j应绑定同一参数域、同一H来源和同一算术路径。Q权重不变不等于不同平台实际Q字必然不变；固定Q来自共同平台原字时应绑定其执行合同，或把Q路径差异纳入e_j。第一层/表示一旦变化，保存H上的外域不能自动继承。

原文已正确要求这些合同未完成时不得声称真实FP排除。建议把p_ref、阈值不确定分支和外盒范围写明，防止把组成部分误作已成立的全部前提。

## 5. 对当前冻结QP的影响

无需修改已冻结QP或进行任何数值验证。它只声明固定reserved-inner的KKT和局部对偶意义，actual_FP_exclusion恒false。当前原数值LP失败仍不排除全B49。本文是下一必要外域设计的静态边界，不产生新候选，不改变预算，也不触碰旧unknown任务。

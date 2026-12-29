# 固定有限时域 Poisson 接线独立同行审阅

## 结论与读入范围

在该包明示的固定单活节点、独立模态强度、吸收终点、同一payoff/law/费用与T=1/4的新模型范围内，所读源码与数学没有发现新的确定阻断。源码身份是MF `a8b55dea667f81cf863181d62eaea558acc22ed40fccd1699ee2bf088675d614`。此结论是静审，不是执行成功、数值区间已返回或原B2递归C0最优性。

本次全文读四个新数学模块fh_profile/fh_enclosures/fh_oracle/fh_experiment、新完整run_once、继承poisson_bounds/rate_solve/risk_bounds/jump_model、THEORY/PROTOCOL/API_MAP/FIXED_MATRIX/runner完整diff。旧输入、资源、QP、strict exp等逐字身份继承范围单列；不将hash检查当全文语义审阅。完整清单及原字pin在READ_LIST/SOURCE_IDENTITIES。

原THEORY第5节D公式排版少了两个加号，必须随独立errata保存。实际 `poisson_bounds.held_policy_loss_step` 已有两个加号，未发现这处影响源码：

\[
D_{k+1}\le {D_k\over1+\rho h}
 +h\{\delta_k+(K_J-\rho)E_k\}
 +\tfrac12(K_J-\rho)M_Ih^2.
\]

本审阅不覆盖原冻结稿，不要求重跑局部实际，也不把未见的有限时域结果填为PASS。

## 1. 费用、模型与两域

继承原jump_model的内部现金坐标：C=static15+critic，c_m=dynamic_root+current_m+terminal_m−static15，Y=Ggross−c_m；最终u−C，terminal G0为保存Stop gross。Y−C等于原对应完整净收益。共同费用在完整时域之后只减一次；改变为净坐标却保持−rho*u−kappa*u³会改变效用，当前源码没有这样做。新二次rate费和机会时间明确另立，非已标定硬件价格。

新扩张contract保留原tight返回及pin，另显式绑定k=cap=d=1、B=1、Lambda=1、Cmax=2、rho≤1/8、kappa≤1/16、A≤1/4、旧law正且精确归一。Lambda来自sum r≤1，而非四caps的和。Cmax=2是安全松界，不依赖事后更换为simplex紧界。

I=[−1/4,1]对最优H成立：下边界可选idle，上边界所有控制向内。任意固定策略不能用idle替自己建立同一下界。J=[−13/16,1]由公共下解ℓ(s)=−1/4−s(A+2)建立：在ℓ≤0且ℓ≤全部Y时，r·E(Y−ℓ)和负耗散均非负，剩余成本至少−A−2。故任何可行时间策略的值不低于ℓ；上端1对所有策略向内。T=1/4给出J。两域在源码分别用于最优积分和策略比较，未混淆。

令D为共同域直径、M为幅值，λ总强度≤1。每固定控制的导数为

\[
h'_r(u)=-\sum_{m,j}r_mw_{mj}[1+2g'(S)(Y_{mj}-u)]-\rho-3\kappa u^2.
\]

由−A≤g'≤0及2AD≤1，有−K≤h'_r≤−rho，K=1+2AD+rho+3kappa M²。H=max_r h_r继承同一secant界，即便最大控制切换也不需可微。

I给K_I≤31/16、M_I≤59/16；J给K_J≤71/32、child系数余量≥3/32。h=1/16符合hK_I≤31/256<1/8。固定四步与这先验门一致，不是依据实际gap调步。

## 2. 局部原解、witness与表示误差

每个新端点/中心先用原精确payoff/law形成a(u)、非中心v(u)，不把v当方差。原Q24规则对a/v分别使用，uniform E覆盖每个可行r的线性项与风险能量误差。新representative未改变pref/horizon/原价，完整exact和nominal都保留。

rate_solve的完整原全域bound与被推荐同一rates保留。全局upper有grid curvature、相邻cell与quadratic界相交；feasible lower对应推荐witness，必要时明确选择idle并置其确切lower0。不是把nominal最优值冒充exact-input策略值。

round_local先保全原返回，再J.lo向下、J.hi向上、witness lower向下到192bit。h_from_solver只减一次exact rho*u+kappa*u³，gap用J.hi−chosen_lower，常数耗散抵消。meet_h只与已证[−M_I,M_I]相交，且保留原H；它不把gap偷偷缩成一个未经witness证明的新值。solve_at还显式核同witness、rounded gap≥raw gap、rates非负且sum≤1；每格另核完整18轴资源。

原risk192/QP256输入门没有被更宽的存储门替代。原 gp 端点的dyadic/解析交形式及Q24名义能量说明此固定域有合理位数余量；运行仍以原门实际拒绝为准。risk/exp/solver结果都未在本审阅计算。

## 3. Euler区间、舍入与时间轴

若U(s_k)∈[l,b]⊂I，hK_I≤1使u↦u+hH(u)单调。流余项≤K_I M_I h²/2，于是原endpoint oracle给

\[
U(s_{k+1})\in[l+hH^-(l)-R_h,\ b+hH^+(b)+R_h]\cap I.
\]

源码先完整保存interval_euler原返回，再向外192舍入、与独立已证I相交；原raw/outward/meet和增加宽度均保留。两个I端点本身是精确dyadic，此交不缩掉原已证next，源码逐项检查这个包含关系。空交真实失败。

初格三个角色同值，复用同一完整返回；后续格的left/centre/right为精确不同Fraction。R_h>0、1−hK>0与非退化不变I使成功路径每格正宽的计划合理。源码实际仍检查1/3/3/3，失败不自适应。没有跨格复用旧anchor结果。

centre=(l+b)/2精确，不另舍入，E_k=(b−l)/2已含此前oracle与Euler舍入；若以后改成rounded centre，必须加入centre displacement，本版字段为确切0。remaining-time从0到T生成；最终反转cells，日历第k段是[T−s_{k+1},T−s_k)。该反转与backward terminal utility一致。

## 4. 真实持有策略误差

一格固定同一可行r_k。设W是此反日历策略的真实递归值，U为最优值，D=U−W≥0。gap函数Γ_r=H−h_r≥0；由两者secant均在[−K_J,−rho]，Γ_r的Lipschitz常数可取K_J−rho，非无谓的2K_J。

已保存局部gap δ_k覆盖Γ_r(z_k)，且|U(s)−z_k|≤E_k+M_I(s−s_k)。因此

\[
D'\le-\rho D+\delta_k+(K_J-\rho)(E_k+M_I(s-s_k)).
\]

积分，利用e^(−rho h)≤1/(1+rho h)并把非负forcing的指数权≤1，得到本文开头的三项递推。用的是I内最优速度与J内共同导数；r_k确实持满一格。源码调用原helper，原返回保留，再D向上192并作为下一格输入，保证误差不因舍入丢失。

终点U∈[l_N,b_N]且0≤U−W≤D_N，故W∈[l_N−D_N,b_N]∩J。源码对应此式，不能把[optlo−gap,opthi]解读成另一次policy ODE数值结果。两个区间最后同减C，后置费用灵敏度是1。若比较对象收费不同，此抵消不能使用。

## 5. 计数、保全与接受边界

成功计划为20个新point oracle；固定6个point角色各20、4个cell角色各8、其余admission/final角色合计后为168个非backend边界，backend上界5880，总6048。普通checks为初始1+两行各(3+4×4+4)+最终1=48。风险=2×QP、exp=2×sqrt；zero branches可以减少backend实际数，不能填满上界。

完整run_once已读：单进程CPU/AS/数学wall/finalization门、returned与retained分开、完整typed再编码、源后验、ZIP_STORED全成员SHA/CRC/EOF、sibling receipt与exit结合。源静审不保证512MiB、fsync或600秒normal完成。没有以局部1.6秒结果替代新20-oracle资源保证。

没有读取新targets，也没有调用任何Fraction/risk/QP/Euler/ODE/native/模型函数。源码结构/manifest/AST检查只是身份与语法，不是48检查的实际结果。本profile不含任意时刻的Stop；其结果不能自动声称超过可立即输出的策略。该缺项的严格补层在STOP_LAYER_ZH.md，原冻结N4不改。

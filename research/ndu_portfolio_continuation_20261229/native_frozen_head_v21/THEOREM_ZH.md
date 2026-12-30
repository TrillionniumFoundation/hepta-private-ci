# R371：冻结原生 90 维 head 的完整 S23 与浮点端点桥

状态：SOURCE_ONLY；没有运行 native、更新参数、训练、采样或新科学菜单。本文承接 R370 已验证的有限 shared-latent law，把同一目标与 native f64 端点明确接合。旧包及旧菜单不变。

## H1. 同一目标、输入与参数坐标

固定六个输入 x，权重 rho_x=1/6。每个输入的八维 f_x 取自一次成功 native Model::forward 的保存 features，把每个有限 f64 位模式精确提升为实数；之后 f_x 冻结。目标是捕获 features 定义的目标，不冒称理想实数 body 的输出目标。

theta 属于 R^90：前 80 项为 feature-major 权重，最后 10 项为 bias。native 索引是 76+10j+o 与 156+o。定义
l_x,o(theta)=theta_(80+o)+sum_(j=0)^7 f_x,j theta_(10j+o)。

native 源 hcsn_qvi.rs 的固定身份为 blob 2494aed61430e9b3b712dd669d8b1e8de253cc67，18313 B，SHA256 dd67a32894130ac8ea3eac4e6252ba662015fcd0bce209b972b763ed056fed28。其 Model::forward 末尾按上述索引读取 head；body step 只读取前 76 参数。此源事实不代表新实际调用。

固定四原子 payoff U_x(y0,y1) 位于 [-1,0]，费用 cost_x 与 head 无关。标签、portfolio 与 payoff 表在更新前冻结，不从本轮输出反向选择。六输入目标是 mean-conditional NDU，不是一次 over mixed input/output law 的 NDU。

## H2. 明确的新 joint-law 定义

对 binary pair raw=(a,b)，P_i=(1+l_i²)/(2+a²+b²)。全部实 raw 下 P_i 严格正且归一。
十 logits 的槽位是 gate (0,1)，H=0 decoder (2,3)、(4,5)，H=1 decoder (6,7)、(8,9)。给定 H 后两个输出条件独立：
q_x(y|theta)=sum_(h=0)^1 w_h(l_x) p_(h,0)(y0|l_x) p_(h,1)(y1|l_x)。

这定义一个新的受控有限 joint model，不是从 native 八条边缘 law 唯一恢复的 joint law，也不是已经完成的全模态 decoder。

mu_x=E_q U_x，v_x=E_q[(U_x-mu_x)^2]，delta=1，beta=1/8，
R_x=mu_x-beta*delta*(sqrt(1+v_x/delta)-1)-cost_x，
J(theta)=sum_x rho_x R_x(theta)。

beta/delta/payoff/cost 与后文各界相同。如果它们随 theta 变化，后文省略的导数不再为零。

## H3. 全 head 空间的解析正则性

square-positive 分母全实域正，有限有理函数与 sqrt(1+v/delta) 相接；v>=0，故冻结 f 的实数 J 在全部有限实 head 参数上 C-infinity。此结论不用于浮点程序或 body reset/first-passage。

对任意单位 head 方向 u，a=A_x u 是十维 logit 方向。不同输出的九个 head 坐标不相交，因此
A_x A_x^T=cfeat_x I_10，cfeat_x=1+sum_j f_x,j²，
||a||²<=cfeat_x ||u||²=cfeat_x。

实际 f64 features 不自动在 [-1,1]。直接精确计算 cfeat_x，无须假定 cfeat_x<=9。

## H4. component 与 mixture 的完整二阶界

phi(l)=log(1+l²)，|phi'|<=1，|phi''|<=2。任一 binary 因子沿仿射 logit 方向 a 的 score 和 log Hessian 为
s=(1-p_i)(phi'_i a_i-phi'_j a_j)，
T=(1-p_i)(phi''_i a_i²-phi''_j a_j²)
  -p_i(1-p_i)(phi'_i a_i-phi'_j a_j)²。

所以 |s|<=sqrt(2)||a_pair||，|T|<=5||a_pair||²/2。
每个 latent component 含三个互不重叠的 binary pair；对单位 head 方向，
|s_h|²<=6 cfeat_x，|T_h|<=5 cfeat_x/2。

tau_h=q_h/q 的完整恒等式：
q''/q=E_tau[T_h+s_h²]，
(log q)''=E_tau[T_h]+Var_tau(s_h)。

故 S²=6 cfeat_x、C=17 cfeat_x/2 分别控制 |q'/q|² 和 |q''/q|。posterior covariance 没有删除，gate 参数导数包含在三个因子中。

## H5. NDU operator Hessian 与整段界

固定 U 的范围宽度至多 1。归一化给 E_q s=0、E_q(q''/q)=0，故
|mu'|<=S/2，|mu''|<=C/2，0<=v<=1/4，
v'=E_q[(U-mu)²s]，
v''=E_q[(U-mu)² q''/q]-2(mu')²。

于是 |v'|<=S/4、|v''|<=C/4+S²/2。D=1+v/delta>=1，且
R''=mu''-beta*v''/(2sqrt(D))+beta*(v')²/(4delta*D^(3/2))。

对 beta>=0、delta>0，
|R''|<=C/2+beta*C/8+beta*S²/4+beta*S²/(64delta)
       <=cfeat_x[17/4+41beta/16+3beta/(32delta)]。

本合同 beta=1/8、delta=1，L_x=(1173/256)cfeat_x。任意单位方向界成立，实对称 Hessian 的 operator norm 不超过 L_x。
L=(1173/256)max_x cfeat_x 是 J 的全 head 空间统一界。加权 L=(1173/256)sum_x rho_x cfeat_x 也有效；固定实现使用 max 版本。只有另外证明所有实际 cfeat_x<=9，才可用 10557/256。

这里不是把 p'=1/16 的方向二阶界当 operator 界，也不以点处 2-jet 替代整段 supremum。

## H6. 实际更新与逐坐标梯度误差

theta_0、theta_1 是 native 更新前后已存储 f64 head 参数的精确二进制实提升，
Delta_j=lift(theta_1,j_bits)-lift(theta_0,j_bits)。

不得先用 f64 减法再提升，也不得用原拟议步长代替实际差。前 76 参数必须逐 bit 不变；anchor/folding 若改变 body，则拒绝 head-only 合同。训练参数空间的 credit 需另有完整 p(theta_train) 一/二阶映射；本证明仅用 native head 坐标。

基点 theta_0 的有限 q、U、mu、v、partial mu、partial v 可精确有理计算。若 r_x^-<=1/sqrt(D_x)<=r_x^+，则
g_j=sum_x rho_x[mu_x,j-(beta/2)v_x,j/sqrt(D_x)]。

按每项有理系数符号取区间端点，得到 G_j^-<=g_j<=G_j^+。令
ghat_j=(G_j^-+G_j^+)/2，e_j=(G_j^+-G_j^-)/2，
则 |(ghat-g) dot Delta|<=sum_j e_j|Delta_j|。

本 e 只含这个精确有限目标的根式区间宽度，不是训练 critic residual。若加入 critic 或其他近似，要另外加已资格误差。

## H7. 固定精度的倒根区间

对 D=N/M>0，预先固定 p=128。A=2^(2p)M，B=N，k=isqrt(floor(A/B))。
整数关系 k²B<=A<(k+1)²B 给出
k/2^p<=1/sqrt(D)<(k+1)/2^p。
若 k²B=A，区间可缩为同一端点。

只检查整数关系，不用浮点 sqrt；p 预冻结，不能按是否正增益再选择精度并丢弃失败。本算法是 SOURCE_ONLY，尚未执行新根式资格。
f64 精确提升按 sign/exponent/fraction 位计算有理数，拒绝 exponent=2047。负零保留位身份，实值为零。

## H8. 冻结目标的 S23

Taylor 积分余项和 H5 给
J(theta_1)-J(theta_0)
 >=ghat dot Delta-sum_j e_j|Delta_j|-(L/2)||Delta||²
 =B_head。

不要求 Delta 是期望方向，也不要求 critic AD 等于真 credit。Delta=0 不会有严格正下界。没有正下界时保存 FAIL/INCONCLUSIVE，不更换标签或删除失败。

## H9. 每个 raw logit 的全实 Lipschitz 常数

每个 raw logit 只进入一个 binary pair。phi'=2l/(1+l²)，|phi'|<=1，
|partial p|=p(1-p)|phi'|<=1/4。

gate 有 partial q=(partial w)(q_0-q_1)，故 ||partial q||_1<=2|partial w|<=1/2。
decoder 槽有 ||partial q||_1=2w_h|partial p|<=1/2。

sum_y partial q(y)=0，且 U+1/2 位于 [-1/2,1/2]，故 |partial mu|<=1/4。
各 component 的同坐标 score 绝对值至多 1；未使用该槽者为零。posterior 平均给 |partial log q|<=1。
因此 |partial v|=|E_q[(U-mu)² partial log q]|<=v<=1/4。

对全部实 logits，
|partial R/partial l_o|<=1/4+beta/8=17/64。

原提议的 33/64 仍是有效较松界；本合同用 17/64。raw 坐标跨 pair alias、参数相关 payoff/cost、额外截断或换 link 时不能直接使用。

## H10. 两个 native 浮点端点

lbar_(k,x) 是成功 native forward 保存的十个有限 f64 logits 的精确提升，
l_(k,x)=l_x(theta_k) 是精确仿射 logits，
epsilon_(k,x)=lbar_(k,x)-l_(k,x)。

epsilon 用精确有理减法计算，不假定 native 点积舍入顺序、FMA 或 libm 导数。两端 native features 必须与基点 captured features 逐 bit 相同；输入、body 与计算源身份相同。

沿 raw-logit 连线积分 H9：
|R_x(lbar_(k,x))-R_x(l_(k,x))|<=(17/64)||epsilon_(k,x)||_1。

native-logit-evaluated objective 定义为这些 f64 logits 的精确实提升，再施加 H2 的数学 joint law/NDU。故
J_native,1-J_native,0
 >=B_head-(17/64)sum_x rho_x[||epsilon_(0,x)||_1+||epsilon_(1,x)||_1]
 =B_native。

六输入平均保留 rho=1/6。若用未加权拼接 L1，省略 1/6 是较松上界，不是同一 norm 约定。

只有实提升辅助函数被要求 C2。浮点程序本身没有被当 C2，body reset/first-passage 也没有被平滑。

## H11. 其他部署误差与策略变化

H10 用精确数学 square-positive link。若部署额外用浮点归一化、风险近似、量化、采样或不同 decoder，要为端点另给绝对目标误差 eta_0、eta_1，再扣 eta_0+eta_1。logit epsilon 不单独覆盖后处理偏差。

若比较最优 portfolio 或更换策略，另接 retained-policy gap/可行性合同。固定 U 内嵌的 portfolio 不在此证明中随 theta 优化。

## H12. 一次实际更新的严格接受条件

1. 同一 native 源/构建与六输入身份，两个成功且有限端点。
2. 模型 header 和前 76 参数逐 bit 相同，只允许最后 90 参数改变。
3. 六组 features 两端逐 bit 相同，精确 cfeat_x 已计算。
4. 更新前冻结的权重、人工 payoff 表、beta/delta/费用/link 槽位相同。
5. 梯度区间、实际 Delta、全部 epsilon、operator L 的精确检查通过。
6. B_native-eta_0-eta_1 严格为正。

否则拒绝或报告无正证书并保留产物。六输入是人工固定资格目标，不是多模态语义 holdout，也不给总体泛化或全模型收敛保证。

## H13. 闭合范围

本路线在冻结 head 子空间避免 full-body 巨大曲率，去掉 probability-floor 倒数放大，保留 shared-latent Hessian，以两个真实浮点端点连接实数证明与 native 输出；不需重训 critic或新增 oracle 标签。

它没有闭合 encoder/body 更新、参数相关 payoff/continuation、全 recursive NDU、controlled transition law、策略内部非光滑事件、真实全模态 decoder、正常 provider 或实际 head 更新结果。后续实现与报告必须保留这些范围。

## H14. 本批固定菜单及 RNE 算序

本批只用同一 trained_raw.hcsnq 的 body/head。六输入为 development sample 0、1494 各出现两次，再加 holdout16.golden 中两条输入序列。后者只提供输入；原 golden 输出和原数据标签不进入 payoff。重复输入如实计权，各位置 1/6；不声称六个独立样本或语义 holdout。

每条输入的人工固定目标均为 (0,0)，U(00),U(01),U(10),U(11)=(0,-1/2,-1/2,-1)。只做一步 alpha=1/128。先把有理 ghat 以 round-to-nearest ties-to-even (RNE) 转成 g64，再逐坐标执行独立的 RNE(g64*alpha)、RNE(theta0+step64)。不能融合为一次舍入。S23 始终用未舍入 ghat/e 与实际 Delta。

参考 RNE 对正有理 n/d 先找到二进制 binade，选择 normal 的 53-bit significand 单位或 subnormal 的 2^-1074 单位，再对缩放有理数作最近整数舍入；正好中点取偶数。significand 进位只作精确归一，超过最大有限值则拒绝。负值利用对称性；单独的 binary64 加/乘保留 IEEE 的带符号零规则。此参考代码尚未运行，正确舍入资格与 HIA bytes adapter 仍须正常构建/有限核验；S23 对实际有限 Delta 的定理本身不依赖提议算法恰好正确舍入。

预定完整菜单是 12 次 native forward、704 个完成 tick、6 次基点完整 law 一阶计算、18 次仅用于端点值的 law 计算、24 个固定 128-bit 倒根区间，以及 14 个不新增 native/law 调用的输入合同拒绝。90 个 ghat 转换加 90 乘法、90 加法构成唯一实际 head 提议。所有正性、失败和来源状态在真实执行前未知，完整 SOURCE_ONLY 包不预填 PASS。

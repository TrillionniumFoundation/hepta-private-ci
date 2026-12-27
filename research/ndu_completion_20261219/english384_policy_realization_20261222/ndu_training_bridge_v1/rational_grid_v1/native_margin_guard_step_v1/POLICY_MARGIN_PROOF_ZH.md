# 原梯度半余量保护域：最小后继证明

## 定义与两种舍入

本后继不改F、tau=1/64、delta=3/Q、rho=57/(2Q)、原C或k0=600。一次新的原梯度从原CAPTURE中的已接受theta0=p0/Q求出，绝不从被拒绝theta1继续。所有240个固定公开800+mask输入及400个合法pair均保留。

令phi=(x/Q,1)，m=(theta0_y−theta0_b)·phi，d=(g_y−g_b)·phi，T=3/Q+||phi||1/Q。参数更新先得到theta0−eta*g，再一次逐坐标RNE；每列参数误差≤1/(2Q)，两列pair误差≤||phi||1/Q。原三RNE Reader每action误差≤3/(2Q)，pair误差≤3/Q。原geometry保证原C和所有4列无clip，所以T覆盖两种误差，包含bias feature=1。

所有初始pair必须有m>T。d>0时取cap_pair=(m−T)/(2d)；d≤0不额外收紧。cap=min(原geometry cap,全部正d的cap_pair)，再用原directed32向下表示。任意0≤eta≤cap：
- d>0：m−eta*d≥(m+T)/2>T；
- d≤0：m−eta*d≥m>T。
因此实际参数RNE+原Reader后，target对每个合法竞争动作仍严格胜。目标3的unique3只是充分条件，不是原tie→3的必要条件；本固定240目标均为0/1/2，未偷改selector。

## 精确整数实现与计费

calculation提供gn和gd使g=gn/gd。对每行x_aug=(x,Q)，记录K=affine_y−affine_b、U=3Q+sum|x_aug|、D=sum_j(gn_yj−gn_bj)x_aug_j：
m=K/Q²，T=U/Q²，d=D/(gd Q)。

正D且K>U时：
cap_pair=(K−U)gd/(2Q D)。
比较用原Exact.cmp交叉乘积，不为每pair反复约分；仅最终被选cap进入原Exact.rational和directed32。每个原始分子/分母明确标unreduced或给共同分母，未把非规范分数冒充canonical有理输入。

最终cap=(a,b)的严格剩余分子为
(K−U)b gd−a D Q，
共同分母Q² b gd。实现逐400对核该分子>0，并保留完整pair记录。初始和cap端点均严格正也保证区间内所有较小eta严格正。

全部新增整数操作、guards、GCD归入原训练Exact对象R，不新建或清零计数器；profile仍使用原P。Exact源码/3200万整数操作/100万GCD/2048约分位/4097中间位帽原字不变。实际执行未开始，不能将结构计数写成实测CPU。

## 保证、no-op与实际接受

原COEFFICIENTS.json仍只报告几何cap。新POLICY_MARGIN_GUARD.json报告400pair、最小余量、限制pair、精确和32bit实际cap。返回fresh dict(coefficients)，只替其中cap；原系数字典/报告不修改。

scalar_profile随后继续原r=mlo−LBρ、C0=Rgρ+Lρ²/2、Delta=r*eta−Lmhi*eta²/2−C0。只有Delta>0才做一次候选。初始严格margin不足、cap下取整为0、r≤0或Delta≤0均保留原no-op，不称不可学。预算耗尽/invalid仍抛原异常、保留prefix，不伪装数学no-op。

原Reader返回后先完整保存READOUT_240，再要求same_policy且matches=240、mismatches=0；失败保留新参数/8HEAD/全部实际读出而不标complete。没有重拟合/重调cap/第二候选。

已接受缓存分析给预期cap=339/2147483648，Delta=74693021256190813891773981/2475880078570760549798248448>0；这是源码编写前的独立参考，不是代码硬编码答案。原失败候选和owner负NDU原件保持不变。

成功最多证明同固定公开表、同原law/任务头/操作状态/clock/费用下策略风险/NDU保持，以及固定surrogate下降。raw critic日志可变；没有严格NDU提高或真实泛化结论。Root负责独立owner生命周期与NDU再接合。

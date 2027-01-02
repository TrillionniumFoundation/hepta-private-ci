# unscaled full JVP v2 候选：精确矩与独立向外接受门

## 状态

这是针对 v1 三个实际反例的新版本候选及预运行协议。SOURCE_FREEZE 仅固定候选身份；是否执行、通过或拒绝须查另外保存的实际资格回执，不能从本协议推定。原 v1 3 源/180 根回执、R5 科学源和既有模型权重均不改变。输入仍是固定有限支持、固定 topology/策略/槽数的形式光滑方向；不证明全模态质量、Bellman 最优或任意参数更新可行。

## 1. 实数目标与输入词义

目标为
`(1+h*rho)u+h*lambda*logcosh(u)=mu-beta*(sqrt(1+v)-1)-h*c`，
h>0、rho>=lambda>=0、beta,c>=0、atoms<=0。

Python int/float 先转为有限 binary64 word（排除 bool；无法转为有限 word 则拒绝），然后 Fraction.from_float 精确取得该 word 的有理值。**不承诺保留大 Python int 转为 F64 前的整数。**

对 w>=0、W=sum(w)>0，精确计算 p=w/W、dp=(dw*W-w*dW)/W^2，以及
`mu=sum(p*y)`，
`E2=sum(p*y^2)`，
`v=E2-mu^2`，
`dmu=sum(p*dy+dp*y)`，
`dE2=sum(dp*y^2+2*p*y*dy)`，
`dv=dE2-2*mu*dmu`。
全部为 Fraction；v 精确非负、sum(p)=1、sum(dp)=0。

Euler 的 h*q、dh*q+h*dq、无事件质量、destination continuation 减一次事件 fee 也先在 Fraction 内精确计算，保留平行和同状态收费 marks；不会把 fee 另乘一次 h。此精确实数词义保持原方程目标，但**不同于 v1 的逐次普通 F64 舍入计算路径**。

一般 law 1–128 atoms，Euler 1–127 marks、1–128 states。source/destination 必须是排除 bool 的 Python int 且在范围内。形式方向的局部单侧/双侧可行性不由本接口认证；beta 没有因此获得任何额外的控制单调域或最优性资格。

## 2. 稳定组合

设
`m=1+h*(rho-lambda)`，`A=h*lambda`，
`dm=(rho-lambda)*dh+h*(drho-dlambda)`，
`dA=lambda*dh+h*dlambda`，
`d(hc)=c*dh+h*dc`；
全部 Fraction 精确取得，尤其不会先丢掉 m 中的 1。

u<=0 时
`L(u)=log((1+exp(2u))/2)=u+logcosh(u)`，
`H(u)=m*u+A*L(u)`，
`D(u)=m+2*A*exp(2u)/(1+exp(2u))>=m>=1`。

令 s=sqrt(1+v)、risk=v/(s+1)，稳定 JVP 分子为
`N(u)=dmu-beta*dv/(2*s)-risk*dbeta-d(hc)-u*dm-L(u)*dA`。
因此 profile 中 physical h/rho/lambda/c 的完整链以及矩中的 rate/fee/continuation 链均保留。

## 3. 向外计算

directed_decimal.py 使用显式 96 位 Decimal contexts（FLOOR/CEILING/HALF_EVEN，Emin=-999999、Emax=999999），不用环境默认 context 做 interval 算术、单目负号或 abs。Fraction→Decimal 两个端点分别向下/向上，四则每步向外。

Python Decimal 的 exp/ln/sqrt 是正确舍入的 HALF_EVEN；不能把 context 写 FLOOR 就误称它已定向。候选对非已知精确值的每个端点先求 HALF_EVEN，再用同一精度的 next_minus/next_plus 外扩。0/1 恒等值直接用精确端点；计数仅在实际超越函数调用处增加。

舍入契约来源为 [Python Decimal 官方文档](https://docs.python.org/3.12/library/decimal.html) 的 exp、ln、sqrt 与 next_minus/next_plus 条目；本文使用精确四则与正确舍入后的相邻端点包围，没有把通常浮点残差直接当证书。

u<=-2048 时不把 exp(2u)偷偷设为 0，而用由 e>2 得到的 `0<=exp(2u)<=2^-4096`，进而包围 L 与正项 D。接近 0 时再与 `u<=L(u)<=u+u^2/2` 的保守包围相交，以避免两个接近 log(2) 的数相减。交集不够紧则不能据此接受。

这些包含结论以 Python Decimal 的正确舍入契约为前提；没有继承 native backend 的区间身份、成本或资格。输出区间只针对输入 F64 words 的精确数学目标，不含未知条件律、测量或模型误差。

## 4. 提议与接受分离

96 位 point 提议最多 384 次残差/二分迭代。初始全局真根界来自 m*u<=0 与 `(m+A)u<=H(u)<=m*u`，即 RHS/m 为下界、RHS/(m+A)为上界，并向外处理 RHS/coefficient 区间。提议中的尾项近似、near-zero 截断、点残差为 0、相邻端点都不是成功资格。

每个有限 F64 候选 uhat 都重新用独立向外 H/RHS 算术计算 residual interval R。由 H'>=m 得到 `epsilon_u<=maxabs(R)/m_lower`；与初始全局根界及 u<=0 相交得到真实 root enclosure U。再直接包围 `N(U)/D(U)`，避免在大 A 情形使用过松的全局 Lipschitz 放大。

预声明接受门：
- value error upper <= `2^-45*(1+abs(uhat))`；
- JVP error upper <= `2^-42*(1+abs(zhat))`。

右侧也向下处理；左侧由向外的 point-minus-interval 取得上界。两门同时通过，才增加 accepted_roots。root/JVP 区间、误差界、容差下界、所有 guard 决策随返回值保留。最多一次初始 guard，加迭代中的 24 个 guard；每根最多 25 个 H guards、25 个 JVP guards、384 个 point residual evaluations。

## 5. 明确失败与计费

这是固定精度和预算能验证的**子域算法**，不承诺每个有限输入都成功。不可表示、算术异常、误差门无法判定、提议停滞或预算耗尽必须抛 NumericalBound，携带真实 work 与最后/全部 guard 决策；不给默认零梯度，不标成环境失败，不自动提高精度重试。

Work 区分 root attempts、accepted/rejected roots、point residual、interval H/JVP guards、实际 exp/log/sqrt 端点调用、尾界使用、Fraction word conversions/atom 数及实际时间。exact_moment_atoms 是参与精确矩的 atom 数，不是底层大整数乘法/GCD 指令数。模块载入和常数构造属于外层 host 时间，不能以 root_seconds 冒称整个进程成本。

为了审阅，返回 F64 概率/矩诊断并明确标记 underflow/unrepresentable；这些诊断从不反馈到计算。真正计算使用的精确矩另行保留，不能把诊断中舍入成 0 的概率当成被删去的原子。

## 6. 拟冻结资格

新资格拟重新调用 v2 的原五组基点（多时期共 10 根），对照已封存的原 Decimal80 forward/40 个差分记录，不重跑 v1 或那 170 个参考逆根。另调用 3 个反例并对照独立严格有理包围；验证真实修复而非修改旧门。保留 source/state/destination/形状域的零根拒绝。

另安排一个最终值越过 F64 范围的拒绝例，以及一个数学 JVP 为 0 但固定精度区间无法判定的大项抵消例；拒绝是有效数值域结果，不能为了全绿放松误差门。实际源、固定夹具、参考文件 hash、成功/拒绝数和真实工作须在运行前冻结。当前尚未启动该资格。

两项数值拒绝例提前固定如下。

- h=c=2^1023、rho=lambda=beta=0、单一 atom=0，真根为 -2^2046，不能输出有限 F64 值。
- A=2^1000，Profile(1,0,0,0,0)，atoms=[0,-A]，weights=[1/A,1/A]，dw=[-1,1]，只有 d(rho)=A。精确 mean=-A/2、dmean=-A^2/2、u=-A/2、dm=A，因此精确 JVP=0；独立 96 位区间中的大项相消仍可无法判定。测试检查带 work 的数值拒绝，不要求算法把未知区间强制变成 0。

qualify_v2.py 对 5 个历史 case（10 个节点）、3 个反例、2 个预声明数值拒绝分别保存完整 fixture、实际输出或异常、guard 决策及 work。预期共 15 个 root attempts，其中 13 个通过误差门、2 个合法数值拒绝；另 9 个形状/类型/概率质量拒绝在 0 root attempts 完成。源和两份参考文件运行前后核 hash；输出文件 create-only，60 秒闹钟停止资格且保留已收集记录，无自动重试。历史比较仍检查原 2e-14 forward 门、末三个差分的 2e-11*(1+abs(JVP)) 门与原收敛比例，参考 JSON 的 170 逆根不再调用。

**多时期的证书范围仅为每个节点当次给定的 F64 输入 words。** 夹具把上游返回的 F64 value/JVP 作为下一节点输入，没有对上游根/切向误差做跨层区间传播。末层 interval_certified 不构成理想实数整条递归链的证书；已封存 Decimal80 中央差分仅提供这条链的有限诊断。记录明确设置 upstream_rounding_error_propagation_certified=False 与 whole_recursive_chain_certificate_claimed=False。

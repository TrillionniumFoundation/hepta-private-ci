# FrozenPortfolioJetV1：固定二维 simplex 的求值与优化

状态：SOURCE_ONLY。本文和候选没有运行任何数值、原生叶、编译、模型或测试。
目标是已给定二阶 value jet 的有限维局部 Hamiltonian；不是求解 HJB、验证自由停止、重估物理 law 或重新训练 encoder。

## 1. 唯一实现域

状态维数、Brownian 公共噪声列数、控制维数均为 2；可行域严格为
`Q={u0>=0,u1>=0,u0+u1<=1}`。资源矩阵和余量由包中原字绑定，必须恰为 `(1,1)` 和 `1`。
所有入口数字为有限 canonical binary64 hex，绝对值不超过 16，输入 dyadic 分母不超过 2^32；拒绝负零、缺列、额外列、非对称 H/K。
v∈[-4,0]，rho>lambda>=0，beta>=0；c0>=0、dc>=0、K PSD 是本版成本非负的充分准入条件。
物理 drift 为 b0+B u，扩散为 sigma0+u0 S0+u1 S1，完整两个噪声列在每一步保留。

完整 public state/belief、remaining budget、clock/同 tick 顺序、合法动作、law/sigma 来源、偏好与单位、参数快照、jet producer、同一 forward 内容声明均序列化为不可替换的 context bytes；调用时必须与 expected_context 逐字相等。
本次只接纳 `truth_claim=declared_mathematical_fixture_only`。字段/哈希只绑定内容，不认证真实披露、同一模型图或真实环境 law；这是一项明确的资格域限制。

## 2. 保留全部漂移、扩散与协方差

给定梯度 p 和对称 Hessian H：

```
M_ij = sum_{r,j,k} S_i[j,r] H[j,k] S_j[k,r]
h_i  = sum_{r,j,k} S_i[j,r] H[j,k] sigma0[k,r]
R = K-M
ell = B^T p-dc+h
a = sigma0^T p
G[:,i] = S_i^T p
kappa_without_reaction = b0.p + tr(sigma0^T H sigma0)/2-c0
```

组装用 exact Fraction，即原 binary64 输入所代表的精确 dyadic，不用浮点 PSD 判别或容差对称化。
全部主/交叉项都有；`direct_physical` 独立从原 sigma(u)、b(u)、c(u) 收缩，在三个固定点逐式对照常数、投影和梯度。

令 r(v)=rho v+lambda logcosh(v)，则最小化

`F(u)=u^T R u/2-ell.u+beta*(sqrt(1+||a+Gu||^2)-1)`

等价于最大化完整 Hamiltonian `kappa_without_reaction-r(v)-F(u)`。
本版要求 exact R PSD。它是完整目标凸性的充分条件，不是所有可能凸实例的必要条件；不通过时明确拒绝，不宣称一般非凸或通用 SOCP 已实现。

梯度为 `R u-ell+beta G^T x/s`，其中 `x=a+Gu,s=sqrt(1+||x||^2)`。
Hessian 为 `R+beta G^T(I/s-xx^T/s^3)G`，括号矩阵 PSD。
若 R 正定，可用新局部常数 `m_H=det(R)/trace(R)>0`，它不大于 lambda_min(R)。
一个可计算光滑上界为 `max_i sum_j |R_ij|+beta*||G||_F^2`。
这些是本二维问题的常数，未套用前两期 20D 控制的 mu。

## 3. 提案与真实接纳分开

beta=0：exact 二维 QP 候选包括三个顶点、三条边的精确一维极小值，以及 R 正定时可行的内部驻点。
若 R 奇异且有内部极小值，沿零曲率方向目标恒定直到边界，因此边界候选仍包含一个最优点。
候选向下量化到 P48；量化可能改变最优性，不能凭原精确 QP 标签发布。

beta>0：host 使用三顶点的 FW/away 一阶增益比较和有界线搜索，最多 256 次 outer、每次 32 二分、总浮点查询最多 10000。
每步向下投到固定 P48 网格，重新计算真实非负 barycentric 权重，因此可行性保持。
这是有界提案过程；不借用无量化 AFW 的收敛定理保证 256 次成功。IterationLimit/GridStagnation/任何拒绝都保留原前缀且不发布动作。

最终 P160 包围从精确 packet/coefficient/q 重新计算 F、完整二维梯度、logcosh、反应项和 Hamiltonian；继承的是两个已审整数区间模块，未重放其旧菜单。
对三个顶点分别做带符号的区间乘加 `g_i*(u_i-v_i)`，最后取完整 support gap

`Gamma = max_{v in {(0,0),(1,0),(0,1)}} g(u).(u-v)`。

严格检查 exact q>=0、sum q<=1；绝不把不真实可行的点夹回后称原点可行。
只在外向 Gamma 上端 <=1/100000000 时发布。
凸性给 `0<=F(u)-F*<=Gamma`。若 m_H>0 且其 P160 下端为正，则强单调与最优点 KKT 给
`Gamma>=g(u).(u-u*)>=m_H||u-u*||^2`，故距离上界 sqrt(Gamma_upper/m_lower)，无需再加因子 2。
退化情形只报值间隙，距离字段为 null；未证明额外 norm 风险所带来的正曲率。
诊断 lambda/nu 保留真实互补 slack，未用于接受或抹掉 residual。

P160 只围住精确输入所定义的真实数目标；真实 value jet、law 或 critic 校准误差没有提供。没有据此宣称真实全局控制 regret 或媒体/encoder 收益。

## 4. 共享噪声抵消反例

取 p=(1,-1)，H=[[-1,1],[1,-1]]，sigma0=0，S0 的同一噪声列为 (1,1)，S1=0，K=2I，ell=(1,-1)，beta=1。
完整 M 和 G 都为 0，故最优 u=(1/2,0)。第二个控制不会被奖励。
错误地把同一噪声拆成独立对角列得到 M00=-2、G[:,0]=(1,-1)。其一维导数为
`4u-1+2u/sqrt(1+2u^2)`，根严格位于 (1/6,1/4)，与 1/2 不同。
资格菜单把后者当单独错误模型反例，不把其 action 当原模型的可用近似。

## 5. native / host 边界与账户

NativeLeaves、NodeOwner、identity、原 root/pullback 源逐字继承已资格 parent。
本次实际只调用 residual affine 叶 8 次和 positive division 叶 8 次（成功完整菜单）；slope、scale7 虽同绑定加载但调用 0 次。
residual 在此计算给定 v 的 rho*v+lambda*logcosh_witness，rhs=0；它不是隐式方程求根，非零 residual 不被伪装为 root convergence。
host logcosh/hypot、矩阵/归约、QP/AFW、区间 series/isqrt 都明确是 host。
最终 mixed 数值的误差直接对 P160 包围端点报告；实际接纳只依完整实数 support certificate。

FrozenJetOwner 不创建账户；接收 caller 原 charge/checkpoint/reject port。资格程序才创建明确 15 个独立验证 episode 和同一 200M aggregate，并将每个同一 port 对象同时交原 NodeOwner 和新 JetOwner；原 NodeOwner forward/backward 为 0。
这不冒充 Rust EpisodeCounter 已接生产控制器。预收费是有界 host 结构工作报价，不是 CPU 指令数、每条 bigint 指令或真实物理服务费。
完整 phase 在 parse/copy/assembly/interval 或 native leaf 前预付；成功 charge 立即反映 spent。后失败不退费，owner 单次消费；报告独立深拷贝。
V2 将 construct 扣费、binding 校验、retain 扣费及 owner 状态建立置于同一异常保护内；构造中失败也 poison 同一个 meter，原异常重抛；若 reject 自己失败，cleanup 另附原异常，不返回半构造 owner。run_case 仍保留外层保障。构造成功前没有可取得的 owner row；调用者保留异常及原 meter 的费用/首错。两项独立 constructor-only stub 回归另附，不加入8+7科学菜单。
P160 原 hit 有时在 bigint 构造后检查，因此本版提前支付整个有界 certificate phase，hit 只报告显式 interval/series checkpoint 和整数参数规模。

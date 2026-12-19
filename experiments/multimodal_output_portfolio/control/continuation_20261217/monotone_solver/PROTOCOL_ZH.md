# 有限联合行的两个单调参考算子

本实现严格取自上级目录 MONOTONE_TILTED_NDU_SOLVER_ZH.md 的 §4、§5。
规范 SHA256 为 df91464393bbbe3b173a7a5a8552f408ea32b26f532b5462e5b81a32aa354081。
这是新的确定性参考实现；不修改既有证明、Euler 结果、训练、模型或生产接口。

## 1. 两种目标与 API

`polyhedral(row, facets, h=..., a=..., d=..., identities=...)` 的固定 driver 是
g(y,z)=a y+d+max_j(beta_j·z-c_j)，并要求 κ=1-ha>0。
每个有限面片对声明行作 q_ji∝p_i exp(beta_j·W_i)，返回
y=[max_j(Σ_i q_ji X_i-hc_j)+hd]/κ，X_i=r_i+C_i。
它是 `finite_joint_row.finite_facets.normalized_tilt.v1`；不是完整 Fenchel 求解器、旧 Euler 或 Gaussian 积分。
函数没有搜索 beta、迭代解根或近似未给出的 driver。

`entropic(row, eta=..., identities=...)` 返回
y=−log(Σ_i p_i exp(−eta X_i))/eta，eta>0。
它是 `finite_joint_row.fixed_eta_entropic.v1`；不支持一般 g_y、g_z 或可变 eta。
两者都只返回 binary64/libm 点估计：`rigorous_interval=false`、`operator_error_bound=null`、`accepted=false`。
这些字段不会因工程验证通过而转成真实闭环改善或数值包络已经成立。

## 2. 联合输入的准确边界

Atom 明确保留 probability、net reward、continuation、paired innovation、next_state、cost、reset、terminal。
reward 必须已经按调用者合同包含真实净费用；cost 是保留的资源元数据，不在求值器中再扣一次。
continuation 是调用者提供的冻结值；标签和哈希只说明本次给了哪些字，不证明它来自真实模型或满足信息态条件。
identities 必须是三个有界非空字符串，依次声明 row、continuation、target 身份。
对所有原子（包括概率零原子）验证类型、有限值、元数据和形状；不丢失零概率原子的输出位置。
支持 1–256 个原子、1–32 个面片、1–16 维 innovation。标识字符串最长 128 字符。
只接受 Python int/float 数值；bool、非有限数和无法转成有限 float 的大整数拒绝。
输入是在独占稳定调用期间的有限 list/tuple；逐层复制后求值，不宣称对恶意并发或 Python 反射提供隔离。

概率采用刻意收窄的合同：转换后的每个 float 是精确二进制有理数，Fraction 精确求和必须等于 1。
不自动归一化用户输入，因此常见的 `[0.1,0.9]` 会因其精确机器字之和不等于 1 被拒绝。
这是受限参考域；未来若支持有理概率或有误差归一化，须另立目标/误差合同。
polyhedral 必须有真实配对 innovation，维数全一致；没有 W 时拒绝，不能补造 W=0。
entropic 不需要 innovation；若调用者仍提供它，仍检查其形状和有限性。
κ 用输入机器字的 Fraction 值精确检验正性；其浮点计算也必须正且有限。

求值器不检查生产合法 mask、decoder reserve、真实预算或时钟 filtration。
它不执行 STOP、decoder、reset 或任何物理动作；调用者必须先按原 completion/计费合同产生要评价的 X。
已完成/零时长吸收分支不调用 polyhedral 的 h>0 方程。h 不被解释成 CPU 时间或费用单位。
状态/费用/时间/创新联合 law 的充分性，以及真实 law 与本行之间的误差，仍是外部前提。

## 3. 算术与敏感权重

采用减最大值的 logsumexp，正概率的指数/归一化权重若下溢到零就 NumericalFailure，不裁剪、不重采样。
entropic 以最小正质量 X 为中心；partition 接近 1 时使用 expm1/log1p，避免小 eta 的基准抵消。
非零 entropic exponent 或其概率加权扰动下溢到零也拒绝。
所有已执行中间算术必须有限；发生这些拒绝只说明当前有限数值域不能评价该输入，不说明真实算子没有定义。
输出的 q 是近似归一化权重，实际 F64 质量和另行输出；不强行把最后一个权重改成补差。
敏感度固定 p、W、driver 和元数据，仅对 X_i=r_i+C_i 求导：entropic 为 q，polyhedral 为选定 q/κ。
返回全部“计算分数逐位数值相等”的活动面片和规范首面片；这不证明真实活动集或唯一梯度。
真实并列处首面片仅给一个次梯度；不得忽略这个分支后把一般训练梯度称为光滑。
这些输出没有含 law 导数、beta/eta/clock 导数或 encoder/generator 的链式项。
LSE 稳定、小测试误差和正权都不是浮点严格区间证明；未知误差没有被填成 0。

## 4. 首次运行前固定的验证

全部 stdlib，6 组；18 次成功 backup 调用，43 个指定原因的拒绝输入。
无 RNG、Monte Carlo、优化搜索、CDF/LP、模型 import、训练、H、Git 或网络。
固定比较容差 absolute=relative=2e−13，仅供工程解析案例比较，不提升成全域误差界。

| 组 | 固定验证 |
| --- | --- |
| G1 | h=1、W=±1、beta=2、X=(1,0)：旧 Euler 精确 −1/2，新有限正倾斜 1/(1+exp(4))>0 |
| G2 | 非零 a 的平移 t/κ、逐原子保序/Lipschitz、敏感度；真实解析并列；entropic 平移、常量、保序及 eta=10^-12 |
| G3 | 反相关两结果同时各半得到 0；四原子动作彩票得到 −log(cosh(1))<0，冻结同零成本 |
| G4 | p=(1/4,1/2,1/4)、W=(-1,0,1)、X=(-1,0,-1)，两个与三个面片表示同 g(z)=abs(z)，有限步值不同 |
| G5 | 概率零位置保留，两个算子与去掉该零质量原子的解析等价 |
| G6 | 概率、类型、维数、κ、eta、身份/规模、不有限、算术溢出及正权/小 eta 下溢的 43 个拒绝 |

G4 有 A(beta)=−cosh(beta)/(1+cosh(beta))，故 [-1,1] 连续对偶域最大值在 beta=0 为 −1/2。
±1 两面片值是 −cosh(1)/(1+cosh(1))<−1/2；加入冗余的 0 面片后为 −1/2。
这只用一个有解析全局解的有限行说明“同 driver 表示不等于同离散 scheme”；没有实现或验证一般 Fenchel 优化。
G1/G4 不套用 Gaussian 正规化或规范中的 Gaussian 一致性误差式。

## 5. 本地执行、失败与原件

唯一固定命令在此目录执行：`python3 -I -B verify_finite_monotone.py`。
run_01 必须新建；已存在则拒绝覆盖。源码原字同次读、hash、compile；前后哈希必须相等。
先核完整规范 SHA，再执行上述固定案例。逐组保留结果；任何异常保留当前 pending 名称及已完成组并非零退出。
全套只有一个本地 Linux Python 进程；CPU RLIMIT 5/6 秒、AS 256 MiB、CORE 0，无子进程。
source admission 前启动 10 秒 alarm，写报告后取消；这是进程内保护，不声称硬实时 OS 返回或 cgroup/RSS 隔离。
报告上限 256 KiB；保存 actual argv/cwd、源码前后 SHA、数值结果、拒绝原因、真实 self CPU 与 Linux maxrss。
外部还保存实际 tool 命令、退出码与 stdout/stderr；失败原件不得被后续成功替换。
本次是新的确定性机制验证，没有重新执行旧科学或旧门。

# Moment-risk V2：显式标量数值接口与本地回归

源参照固定为 17bc5b840e93e931f7163784ef8764cffd7c4472。本候选只新增 moment_risk_v2.py、同目录 sibling tests 及本证据目录；不修改或隐式替换 V1，不改旧 freeze/manifest/128 例结果和 LATE_MOMENT_RISK_INCREMENT.md。没有 commit/push，提交由 root 独立复核后执行。

## 1. 可采用的结果

已实际复现 V1 的默认 mean=1.5e308、variance=0：value=inf、implicit_residual=inf。[V1 原始输出](v1_reproduction/stdout.log)

V2 显式入口为 DriverV2 和 from_moments_v2，返回 schema=hepta.moment-risk-numerics.v2。默认同一输入现在返回 value=1.176470588235294e308、implicit_residual=8.001672841766396e291；负侧 mean=−1.5e308 返回 −1.3333333333333333e308。大数的绝对残差不是通常域的 1e−12 级；必须结合尺度及下述残差定义解释。[V2 原始结果](compatibility_v2_run1/SUMMARY.json)

12 个本地单位回归通过，128 个重生分布案例通过，均为首轮执行，未发现失败案例。本结论关闭新增 V2 接口中的该 midpoint P2；原冻结 V1 仍保留原缺陷，调用方必须显式选择 V2。

## 2. 支持域和不变接口

输入为有限实数标量，转换为 binary64；bool、非实数和非有限值拒绝。要求 dt>0、rho>=curvature>=0、beta>=0、variance>=0。

用标准库 Fraction 保留输入浮点数的精确比值及乘加中间量。设 a=1+dt*rho、b=dt*curvature、ell=1+dt*(rho−curvature)、upper=1+dt*(rho+curvature)。这些系数须可舍入为有限 binary64，非零量不能舍入为零；其中 ell 的 1 不通过大数相减恢复。系数越界明确 ValueError。

variance/dt、penalty、最终 RHS 也须在上述数值范围内。根若非零却只能舍入为零，或最终残差不能有限表示，同样 ValueError。此保守支持域可以拒绝某些数学上可解的输入，不承诺接受全部有限参数组合。

penalty 使用 beta*variance/(sqrt(1+variance/dt)+1)。乘积及 RHS=mean+dt*reward−penalty 使用精确有理中间量，允许中间乘积/部分和超过 F64 后再消去，只在需要返回或进入浮点求根的最终量上做范围检查。没有截断到最大数，也没有静默丢弃非零风险。

返回字段为 value、implicit_residual、rhs、risk_scale、mean、variance、penalty 及 schema。成功返回的数值字段全部有限。接受已经提供的 mean/variance，不提供或修复原 evaluate 的方差聚合、gradient、概率检查或 monotonicity 辅助 API，也不自动执行 policy admission。

## 3. 中点与 logcosh 的处理

正 RHS 的实数根夹逼为 [RHS/upper,RHS/a]；负 RHS 为 [RHS/ell,RHS/a]。端点按方向向外舍入，仍在同一侧；零 RHS 单独返回零。

在这个不跨零的区间上，hi−lo 的幅度不超过端点最大幅度，因此 lo+(hi−lo)/2 不会触发反向的区间宽度溢出。私有 midpoint 明确拒绝 lo<0<hi，而不是宣称该表达式对任意异号端点安全。最多 2150 次折半，遇到相邻可表示端点即选择近似 H 残差较小者；不把未收敛默认为成功。

记 kappa(x)=x−logcosh(x)。x<1 使用 log1p(2*sinh(x/2)^2) 构造小量；较大 x 使用 log(2)−log1p(exp(−x)^2)，避免直接 cosh、大的 2*x 和负侧两个巨项的浮点抵消。

正 u 用 H=upper*u−b*kappa(|u|)，负 u 用 H=ell*u−b*kappa(|u|)。这些乘加与探测比较使用 Fraction，即使某个探测点的 H 超过 F64，也可以比较，不提前生成 inf。库仅依赖 Python 标准库；NumPy/SciPy/mpmath 只用于资格与参考。

## 4. 残差与精度边界

sqrt、sinh、log1p、exp、log(2) 仍使用 binary64。最终 RHS 在精确乘加后舍入一次；根比较使用该 RHS，以及上述超越函数形成的近似 H。

implicit_residual 是该近似 H 在返回值处与所返回 RHS 的差的绝对值，向上舍入到 binary64。它不包含超越函数误差、RHS 舍入误差、输入矩估计误差，也不是一般 NDU 的完整值误差证书。普通域不承诺与 V1 逐 bit 相同。

本候选以 450 位高精度原始 H(u)=(1+dt*rho)u+dt*curvature*log(cosh(u)) 及其导数做 Newton 参考；候选值只用作初始点，独立原始方程残差用于收敛判断。参考没有调用 V2 的符号分支、有理 H、二分或舍入 RHS。允许根误差最多 8 ULP；通常域另与 SciPy Brent 对照。

## 5. 实际执行身份与结果

本地 CPU，Python 3.12.16、NumPy 2.3.5、SciPy 1.17.0、mpmath 1.3.0。不是旧 ROG 环境、Colab、GPU 或训练。没有安装依赖，training_steps=0。

| 实际执行 | 结果 | 原始命令和输出 |
|---|---|---|
| 冻结 V1 溢出复现 | exit 0；成功复现两个 inf | [receipt](v1_reproduction/EXECUTION.json)、[stdout](v1_reproduction/stdout.log) |
| V2 单位回归 | 12 methods passed，0 failed，0 skipped | [receipt](unit_v2_run1/EXECUTION.json)、[unittest 输出](unit_v2_run1/stderr.log) |
| 旧分布限定兼容 | 128/128 passed；无失败索引 | [receipt](compatibility_v2_run1/EXECUTION.json)、[完整 128 行](compatibility_v2_run1/CASES.jsonl)、[summary](compatibility_v2_run1/SUMMARY.json) |

单位回归覆盖正负最大有限数、原 P2、零/次正规数、rho=curvature 且系数巨大时的下界、正常数值域、penalty 中间乘积溢出、RHS 部分和溢出后消去，以及非法参数、非有限派生量和非零量下溢的明确拒绝。通常域独立 Brent 允许差 2e−13。

128 例严格沿用旧 seed=29471、事件数 3/5/8/13、dt=.05/.5/1、factor=.7、收益/奖励范围，并消耗旧两个矩扰动的随机数。V1 生成的 mean/variance 与投影后矩作为两种实现共同输入，避免把方差聚合变化冒充求值修复。每行保存完整生成输入与 SHA。

| 128 例观测指标 | 最大值 |
|---|---:|
| V2 / V1 值差 | 8.881784197001252e−16 |
| V2 / 独立 Brent 值差 | 6.217248937900877e−15 |
| 扰动矩 V2 / V1 值差 | 8.881784197001252e−16 |
| V2 近似隐式残差 | 2.53866650843994e−16 |

重生输入序列 SHA-256 为 b90607f74c2d2dd4b54a322ca9f02ec2bd064a8b1b53a50729e42f0c91308637。旧执行没有保存全部输入数组，所以这里称旧分布/生成流程兼容，不称历史原始数组逐字重放或新的旧版资格通过。

## 6. 冻结及提交候选

生产源码 SHA-256：d23410f7ce8738e3ea7677d923977f9eb083056bfc0d88ab17dd5c772e23c24c，172 行。
Sibling tests SHA-256：770045a61b3bafd6d2270157be0704ed27c1e88811a43ffb74de72f738095385，160 行。

测试后源码未改。SOURCE_MANIFEST.json 记录精确路径、字节、行数、SHA 和小于 500 changed lines 的阶段分组；全部为新增文件，未创建提交。旧九项产物身份在兼容 SUMMARY 中重新核对；旧审计仍为 d2d04bc711da5e8e8f21a15cad7ee1d70abe2efec56b270883852cdd7eff6042。

现有 .gitignore 忽略原始 .log；root 发布时需按 manifest 的明确清单加入这些原始日志，不能只提交成功摘要。本地没有 just、cargo 或 codex-rs/justfile，故未运行或宣称通过 just fmt；没有修改 Rust，也没有执行 cargo test。其余 review/fix/fmt 和发布由 root 处理，后续源码若改变需重新绑定其实际资格。


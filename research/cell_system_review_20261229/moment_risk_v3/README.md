# Moment-risk V3：两个精度反例后的有界参考实现

## 1. 结果与版本边界

新增显式 `DriverV3`／`from_moments_v3`，以标准库 Decimal 800位贯穿 sqrt、风险惩罚、RHS、ln2／κ及求根比较。它是较慢的标量参考路径；不是任意 NDU API、训练路径或生产采用。V2 已发布在 `1475073bd1d1262860d016f28a4cbc3aeee1d30d`，原19文件与所有run1结果保持原字节，没有覆盖或隐式迁移。

两个指定反例均先对冻结 V2 实测并归档，随后 V3 首轮有界验证完成：**9个测试方法、0失败、0错误、0跳过；7个保存的900位参考观察均在预登记8 ULP阈值内，观测最大约0.474354 ULP**。没有重跑V2的12方法或旧128例，也没有运行Rust、训练或云资源。[预注册](PRE_RUN_PROTOCOL.json)、[实际回执](unit_v3_run1/EXECUTION.json)、[完整数值输出](unit_v3_run1/stdout.log)、[原始测试日志](unit_v3_run1/stderr.log)

| 指定输入 | 冻结V2返回根 | 独立原方程根（截取） | V3返回根 | V3根误差／ULP |
|---|---:|---:|---:|---:|
| `dt=beta=1, rho=curvature=reward=0, mean=2^-54, variance=2^-53` | 0 | 1.5407439555097885969…e-33 | 1.5407439555097887e-33 | 0.25 |
| `dt=1, rho=curvature=5e307, beta=variance=reward=0, mean=float(-rho*log(2))` | -18.714973875118524 | -18.587761158159571492… | -18.587761158159573 | 0.4164789745 |

V2第二点的实际根差为0.12721271695895246，不是预想的1e291量级根；其近似delta与真实delta都为正，约2.42017e291和3.57969e291。V2诊断residual为2.42017e291，并非绝对很小。它说明的是大系数放大超越函数／κ量化误差会造成实质根差，不能把有限性等同于准确性。[V2单点原件与归档方式](v2_counterexamples/README.md)

## 2. 800位的选择及稳定公式

输入仍是有限实数标量转换为binary64，不向调用者提供任意精度实数API。所有系数先以Fraction保存输入float的精确比值，尤其保留 `ell=1+dt*(rho-curvature)` 中的1。内部求值才进入固定800位、最近偶数舍入的独立Decimal context；库不依赖mpmath、NumPy或SciPy。

800位是本参考实现的工作精度，不是证明出来的全域正确舍入位数。选择依据包括：binary64最大值约1e308、最小非零值约5e-324，跨越约632个十进制位；小量logcosh可能涉及约1e-648的平方量；系数最大约1e308还会放大κ舍入。800位为这两个实际反例和这些尺度提供余量，参考测试另用900位mpmath重算原方程。没有用提高精度代替新的全域误差证明。

关键顺序如下：

1. `variance/dt` 由Fraction形成并做保守的binary64范围检查，但后续sqrt使用其高精度Decimal值，不先把比值舍入为binary64。
2. 在Decimal中计算 `sqrt(1+variance/dt)` 和稳定惩罚 `beta*variance/(sqrt+1)`；mean与dt×reward先以Fraction精确相加，再减高精度惩罚，得到内部RHS。
3. 内部RHS不先舍入到输出float再求根；返回的`rhs`、`penalty`、`risk_scale`只是显示用binary64字段。
4. 小量用 `log(1+2*sinh(x/2)^2)`，其中exp、log及乘加全部在800位context中；大负侧使用 `ell*u-b*kappa(abs(u))`，避免两个大线性项先抵消。
5. κ使用高精度ln2和 `log(1+exp(-2*x))`。`x>1600`时省略tail，避免对巨大负指数调用exp。此时遗漏项小于exp(-3200)，乘以允许的b仍小于约1e-1080；这一tail估计不包括其他Decimal舍入误差，也不构成整个算法的正确舍入证明。
6. 非线性根保留同号括区间，在binary64端点间细化；最后在精确有理中点处用Decimal方程决定取哪一端，Decimal方程恰好并列时用最近偶数tie。无收敛则拒绝，不回退到V2或binary64 κ。

源码为[191行独立V3](../../../experiments/multimodal_output_portfolio/moment_ndu_risk_20261229/moment_risk_v3.py)。没有引入系数b或rho的额外精度阈值来排除反例，也没有修改V2接受域来隐藏结果。

## 3. 支持域、下溢政策与残差

仍要求 `dt>0, rho>=curvature>=0, beta>=0, variance>=0`。bool、非实数、非有限输入拒绝。派生系数、variance/dt、penalty、显示RHS须在有限binary64支持范围内，非零量不能舍入为零；诊断残差不能超过最大有限值。保守检查会拒绝某些数学可解组合，不承诺接受所有有限输入。

零风险线性分支（curvature为0且beta或variance为0）直接用精确Fraction根转换为float。因此 `H(u)=2u`、RHS为正负最小次正规数的两种half-min-subnormal ties，均按最近偶数舍入为零并明确拒绝。恒等H的正负最小次正规数则准确保留。一般非线性分支的舍入选择依据800位近似方程，不能称为真实超越方程的全域正确舍入。

`implicit_residual` 在**返回的float根**处重算800位H，与**未舍入到float的内部Decimal RHS**比较，再将该非负Decimal诊断向上转换为float。它不包括Decimal算术、超越函数或tail省略的严格总误差界；不是误差证书。`rhs_display_rounding_error` 单列内部RHS与显示float RHS的差，也只是相应Decimal诊断。所有这些解释都写入源码docstring；结果另带 `working_precision_decimal_digits=800` 与 `residual_scope`。

大系数反例中，V3根误差只有约0.41648 ULP，绝对隐式residual仍约1.0593e277：该方程局部斜率很大，极小根舍入误差会产生大函数残差。不能据绝对residual大小单独比较不同尺度的根质量。sqrt反例的V3根非零，诊断残差约8.55285e-50；它解决了V2先舍入scale／RHS后恰好返回零的特定问题。

## 4. 实际首轮验证与独立性

本地Python3.12.16；运行起始UTC为2026-12-29 09:48:06.266308，外层耗时8.827992502秒，unittest框架计时5.678秒，exit0且未超时。该耗时包含启动与独立参考，不能当作单次API延迟基准，也不与V2不同测试集合直接比较。

单位参考用900位mpmath、原始 `H=(1+dt*rho)*u+dt*curvature*log(cosh(u))` 和原始sqrt惩罚，Newton配合解析导数。它不调用V3的κ、Decimal内部RHS或二分；候选只作初值，误差随后与独立参考比较。三组普通域另用SciPy Brent，阈值2e-13。900位是资格用参考精度，V3库本身只依赖标准库。[127行sibling tests](../../../experiments/multimodal_output_portfolio/moment_ndu_risk_20261229/moment_risk_v3_tests.py)

| 保存的高精度观察 | 根误差／ULP |
|---|---:|
| 大系数ln2／κ抵消点 | 0.4164789745 |
| 普通域mean=-2 | 0.4743537839 |
| 普通域mean=0 | 0.2576420935 |
| 普通域mean=2 | 0.2823137468 |
| 原overflow mean=+1.5e308 | 0.3144450890 |
| 原overflow mean=-1.5e308 | 0.2509231904 |
| sqrt-RHS抵消点 | 0.25 |

其余方法验证正负half-min-subnormal拒绝、恒等零／次正规／最大值、可消去部分和、输入与版本拒绝、派生域拒绝。9是方法数，7是保留完整根／误差的高精度观察数，不能混成16个独立实验或全域覆盖。

运行器在执行前保存4份源码／协议快照，完整stdout、stderr和回执另存于`unit_v3_run1/`。本阶段只有这一轮V3执行，没有失败轮次被删除或覆盖；若后续源码有改动，应使用新label保留新快照和结果，原run1不动。[运行器](record_run.py)、[源快照](unit_v3_run1/sources/experiments/multimodal_output_portfolio/moment_ndu_risk_20261229/moment_risk_v3.py)

## 5. 冻结身份与移交

| 对象 | SHA256 |
|---|---|
| V3生产源码 | `551b60f98814a07afba7eca21091462718440791ff8532e98c3143c31a2bc850` |
| V3 sibling tests | `a4439a47ade154693e2b76fbc36bf28a6212bc78bee8fb7b239fa6c6e220ddb0` |
| PRE_RUN_PROTOCOL | `117fbaf68fd25d9816a1f04c842499870743fd4d31803650a4314c1a64db602e` |
| record_run.py | `e9bb8f4271f325f04af42323a241cf98b94dabc1e2f22b48123b6974efc43285` |
| unit_v3_run1/EXECUTION.json | `943ee0f939405c0d3760aaf4c921be3dc8c1406129b9a9e60253c7ffa73e447d` |
| unit_v3_run1/stdout.log | `05ab7e763a4b0fb1720739d331bcb13d56a33f23507160bce7ec6a8dee39c48f` |
| unit_v3_run1/stderr.log | `ba41e8346bbb230251f1256d407b0f111e447b3377f8031d9fe85627e3ff7188` |

全交付路径、行数与分组见[SOURCE_MANIFEST.json](SOURCE_MANIFEST.json)。每个拟议分组少于500行，生产改动独立于归档快照。原始`.log`可能受现有gitignore影响，发布时应按manifest显式保留；不改gitignore。本任务未commit或push，未修改V2的19个已发布对象。旧静态复核保留，并在其末尾追加这两次实际反例和V3移交。[复核追加段](../validation/MOMENT_RISK_V2_REVIEW.md)

这次完成的是两个已发现精度缺口的有界版本修复和相应验证，不是全域正确舍入、全误差证书或所有moment-risk API闭合。聚合、gradient、概率、policy admission、训练与部署均在范围外。

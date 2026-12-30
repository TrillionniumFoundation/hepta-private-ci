# Moment-risk V3 独立静态复核

## 结论与审查边界

**未发现阻止本次有界 V3 参考实现发布的确认缺陷；未发现新的 P1/P2 算术错误。**
该结论绑定下面的实际 SHA，允许的声称是“两个已知精度反例的显式版本修复＋已记录的有限测试”。它不是全支持域正确舍入、统一 8 ULP 上界、严格根误差证书或生产采用批准。源码与 README 已明确保留这些限制，没有发现需要据此阻断的过度声称。

本次逐行审阅生产源码、sibling tests、协议、运行器、README，读取 unit_v3_run1 原始 stdout/stderr/回执及两个既有 V2 反例原件；只做文件读取、JSON 解析、字节/SHA 核对和数学静态推导。**没有导入或执行 V2/V3 数值 API，没有重跑测试、科学实验、训练、Brent、Newton、SLSQP 或 DP。** 唯一新增文件为本报告。

本报告的 source 行号以此处 SHA 所标识的文件为准：
- P：[moment_risk_v3.py](../../../experiments/multimodal_output_portfolio/moment_ndu_risk_20261229/moment_risk_v3.py)
- T：[moment_risk_v3_tests.py](../../../experiments/multimodal_output_portfolio/moment_ndu_risk_20261229/moment_risk_v3_tests.py)
- D：[README.md](../moment_risk_v3/README.md)
- E：[EXECUTION.json](../moment_risk_v3/unit_v3_run1/EXECUTION.json)

## 1. 实际身份与证据完整性

| 文件 | SHA-256 |
| --- | --- |
| P，191 行、8164 字节 | 551b60f98814a07afba7eca21091462718440791ff8532e98c3143c31a2bc850 |
| T，127 行、6604 字节 | a4439a47ade154693e2b76fbc36bf28a6212bc78bee8fb7b239fa6c6e220ddb0 |
| PRE_RUN_PROTOCOL.json | 117fbaf68fd25d9816a1f04c842499870743fd4d31803650a4314c1a64db602e |
| record_run.py | e9bb8f4271f325f04af42323a241cf98b94dabc1e2f22b48123b6974efc43285 |
| D | f3782ea039a2da091492a7f0ca8a62d2bfac27fd81d266f420d4da807eb7e9e1 |
| SOURCE_MANIFEST.json | 9d42af5ad1e4eb8ec4093da59adbb06cab68feec9a2005409fd9564b185ce883 |
| E | 943ee0f939405c0d3760aaf4c921be3dc8c1406129b9a9e60253c7ffa73e447d |
| unit_v3_run1/stdout.log | 05ab7e763a4b0fb1720739d331bcb13d56a33f23507160bce7ec6a8dee39c48f |
| unit_v3_run1/stderr.log | ba41e8346bbb230251f1256d407b0f111e447b3377f8031d9fe85627e3ff7188 |

独立重新计算的 16 个 manifest 条目均与实际文件的 SHA/字节数匹配；加上 manifest 本身为既有 17 文件。4 份 run1 源码/协议/运行器快照与当前文件逐字节一致，也与回执声明身份一致。日志内容与回执哈希一致。实际阅读的是这些本地冻结对象，未把尚未更新远端 ref 的候选当成已发布 main。

V2 源码仍为 d23410f7ce8738e3ea7677d923977f9eb083056bfc0d88ab17dd5c772e23c24c。P3 reader 的 13 文件与其冻结 manifest 逐项匹配，manifest SHA 仍为 75c8545bd65fe938eeebd1695ada133813728f5187ba11ec79b21e35d6b4072b；本审查未改其中任何文件。

## 2. 数学上可确认的部分

令 t=dt>0，rho>=c=curvature>=0，beta>=0，v=variance>=0，并令
a=1+t*rho，b=t*c，ell=a-b=1+t*(rho-c)，U=a+b。

原方程为 H(u)=a*u+b*log(cosh(u))=R。在精确实数意义下，
ell <= H'(u)=a+b*tanh(u) <= U，且 ell>=1；因此 H 严格递增、覆盖实数轴，每个实数 R 有唯一实根。
这是原方程的性质，不是浮点实现全域正确性的证明。P:77、P:78 先用 Fraction 构造四个系数，避免以两个已经舍入的大系数相减恢复 ell；P:81 的范围检查是保守支持域限制。

### 2.1 sqrt 有理化与 RHS

令 s=sqrt(1+v/t)。因 s+1>=2，
beta*t*(s-1)=beta*v/(s+1)。
P:172、P:173 正确实现后式；P:175 先用 Fraction 精确形成输入 binary64 对应的 mean+t*reward，再在 Decimal 中减惩罚。显示用 penalty/rhs 的 float 转换没有反馈到求根分支（P:174、P:177、P:181）。

对已记录的 q=2^-53、mean=q/2、t=beta=1、a=1、b=0：
R=q/2-q/(sqrt(1+q)+1)=q^2/[2*(sqrt(1+q)+1)^2]>0。
因此原方程的根确实不为零；保存的 V3 根 1.5407439555097887e-33 与该结构一致。返回 risk_scale=1.0、penalty=mean 并不矛盾：它们是显示值，不能重建内部 RHS。D:26、D:39 已说明此区别。

### 2.2 小量 logcosh 与巨大系数乘 ln2

P:91 的变量等于 sinh(x/2)，P:92 使用
log(cosh(x))=log(1+2*sinh(x/2)^2)，代数正确。
对 x>=1，令 kappa(x)=ln(2)-ln(1+exp(-2*x))。则
H(u)=U*u-b*kappa(u)（u>=0），
H(u)=ell*u-b*kappa(-u)（u<0）。
P:97 正确区分正负侧。负侧直接用 ell，不先计算再抵消 a*u 与 b*abs(u)。

P:95 仅在 x>1600 时显式省略 tail。该分支的真实函数省略量满足
0<=b*ln(1+exp(-2*x))<b*exp(-3200)。
因 U<=binary64_max 且 ell>=1，可得 b<binary64_max/2，D:28 给出的“小于约 1e-1080”是安全的宽松数量级界。**该界只约束这一显式省略项**，不覆盖较小 x 时 1+exp(-2*x) 的 Decimal 舍入或其余运算；README 已作此限制。

已记录大系数反例中，binary64 ln2 的绝对误差经 b=5e307 放大到约 1e291 的方程量级。V3 改用 800 位 ln2/尾项，可解释已保存反例的改善；输入 mean 本身仍按提供的 binary64 定义，没有“恢复”输入舍入前的实数。真实根约 -18.587761158159571492，并非约 1e291 的根；D:14 的修正与原件一致。

### 2.3 正负极大值、括区间与半舍入

在精确方程和正确比较的条件下：
- R>0：R/U <= u* <= R/a。
- R<0：R/ell <= u* <= R/a。

P:115、P:116 使用这些同号端点并向外转成 float。P:118 检查顺序和严格异号跨零；P:120 的 lo+(hi-lo)*0.5 在有限同号区间内避免旧式 (lo+hi)/2 的溢出。正负 1.5e308 的记录均通过，但没有据此穷举所有极值组合。

P:132 用 Fraction 形成端点中点，P:133 以 Decimal H 比较；若这些比较是精确的、端点确实夹住实根且相邻，则此选择对应最近端点，精确并列时最近偶数。**实现比较的是 800 位近似方程，因此此条件推导不能升级为全域正确舍入。** 2150 次上限后明确拒绝，未找到静默回退到旧公式的路径。

零风险线性分支 P:178、P:179 直接转换精确 Fraction 根。对 H(u)=2u、R=正负最小次正规数，精确根均在 half-min-subnormal tie，最近偶数为零，P:41 将该非零根明确拒绝。对 H(u)=u 的正负最小次正规数则保留。前述精确 Fraction 分支的论证不扩张到有风险惩罚的线性分支或一般非线性半舍入边界；T:62、T:68 的实际覆盖也限于所列构造。

## 3. 800 位的真实作用域与有限性

P:20 建立 800 位有效数字、ROUND_HALF_EVEN context；P:168 的 localcontext 覆盖系数转 Decimal、sqrt、惩罚、RHS、ln2、H、求根比较及残差。显示 float 除外。没有发现某一条上述运算偷跑到通常 28 位当前 context 后再进入 800 位的路径。

800 是十进制有效数字精度，不是固定绝对误差 1e-800。Fraction 精确保留输入 float 所代表的有理数；转成 Decimal 后仍可能舍入。很小的 exp 差、小量平方、巨大系数放大和 RHS 抵消都仍属于需要分析的数值运算。D:20 将 800 位解释为尺度余量而非全域证明，措辞恰当。

派生 a/b/ell/U、v/t、penalty、显示 RHS 均有保守的有限范围及非零下溢拒绝。root 和向上转换的 diagnostic 也检查有限性。beta*v 和 mean+t*reward 的中间量先由 Fraction/Decimal 处理，不先形成可能溢出的 binary64 乘积。P:190 将 DecimalException 转为 ValueError。这里的承诺仍是受支持路径返回有限字段或明确拒绝，不是接受全部有限输入；例如非零派生量舍入为零、部分中间量不在约定范围内的数学可解组合可以被拒绝（D:35）。

## 4. residual 的语义核对

P:182 在最终返回的 float value 处重新求 Decimal H，与内部、未转成 float 的 Decimal RHS 相减。P:140 的 _upward 将这个已计算的非负 Decimal 诊断转换到不小于它的有限 float；若正诊断小于最小次正规数，也会向上到最小正 float。无法有限表达时拒绝。

这可确认“对所计算 Decimal 诊断向上转换”，不能确认“对真实方程残差向上包围”。内部 H/RHS 的 Decimal 运算误差、超越函数误差、减法舍入和 tail 省略未给出联合严格预算；内部计算若得到零，输出零也不证明真实残差为零。P:6、P:189、D:39 均明确保留这一限制。

对精确 H，确有 |value-u*|<=|H(value)-R|/ell；但不能把返回 implicit_residual 直接代入右端作为证书。rhs_display_rounding_error 仅诊断内部 RHS 到显示 float RHS 的差，不补足全部内部误差。

保存的大系数输入根误差约 0.416479 ULP，而 implicit_residual 约 1.059324668035044e277，并不矛盾：该根附近斜率很大。sqrt 反例根非零、诊断约 8.552847072295026e-50；value 与显示 rhs 相等仍可有这个内部 RHS 残差。文稿没有将这些残差泛化为其他统计量、策略 regret 或完整误差预算。

## 5. 实际运行能够支持的结论

E 记录本地 Python 3.12.16，2026-12-29T09:48:06.266308Z 开始，外层 8.827992502 秒，exit 0、未超时；stderr 记录 unittest 5.678 秒。stdout 与 stderr 一致：**9 个测试方法，0 failure、0 error、0 skipped**。9 个方法包含多个 subTest；7 是其中保存高精度观察的数量，不能与 9 相加作独立实验数。

| 保存观察 | 根误差 / ULP |
| --- | ---: |
| 大系数 ln2 抵消 | 0.4164789744507532 |
| 普通域 mean=-2 | 0.4743537839108023 |
| 普通域 mean=0 | 0.2576420934898441 |
| 普通域 mean=2 | 0.2823137468193132 |
| mean=+1.5e308 | 0.3144450889531626 |
| mean=-1.5e308 | 0.2509231904256592 |
| sqrt-RHS 抵消 | 约 0.25 |

最大观测值约 0.474354 ULP，预登记验收阈值是 **8 ULP**，并非 0.5 ULP 的统一保证。三组普通域另外通过与 SciPy Brent 的差值 <2e-13 检查。这些数值来自 Kepler 的既有 run1，本审查没有新增执行。

参考在 T:19 使用 mpmath 900 位工作精度，直接重算原始 log(cosh) 和原始 sqrt RHS，配解析导数 Newton；未调用 V3 的 Decimal/κ/二分内部实现。候选只作初值，所以是公式和数值后端独立的对照，但不是独立区间证书。stdout 的 reference_root 保存 80 位显示字符串、误差保存 40 位显示字符串；“900 位”指参考运算工作精度。

非阻断证据限制：run1 回执仅记录 Python 版本，没有记录该次 mpmath/SciPy 版本。另两个 V2 反例记录的 mpmath 1.3.0 不能自动充当 run1 的依赖身份，当前环境版本也不能回填成当时记录。此缺口不推翻实际 9 方法通过与源身份匹配，不要求为此重跑或重写原始回执。

既有两个 V2 单点负结果原件仍在，分别 SHA：
- large_coefficients.json：858dd549726a2bb46ff79b61354568ba7129cbfba788ed3695170c834f2e241f
- sqrt_cancellation.json：cd06c85a74e2efbc83a79d79917cbc7e8d69915a3901a5f178b35fe5386741b3

没有把 V2 旧 12 方法、旧 128 例或其他阶段的测试算作 V3 新通过；没有训练或云运行、吞吐基准或全 moment-risk API 资格的新增证据。

## 6. 发布判断

可沿用现有明确限定的发布表述：V3 是显式、较慢的标量 Decimal 参考路径；解决两个已保存精度反例，实际有 9 方法及 7 个高精度观察的有限资格。V1/V2、原训练和其他 gradient/aggregation/probability/policy API 不因此改变资格。

本次没有提出必须先完成的额外扩展。保持当前“非全域正确舍入、非误差证书、非生产采用”的限制即可发布这份候选。若生产源码、测试或协议随后变化，本报告的 SHA 结论仅适用于当前冻结对象，需按实际 diff 和新证据复核；不得把 run1 的通过套用到改变后的源码。

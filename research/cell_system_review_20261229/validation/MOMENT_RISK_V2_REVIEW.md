# Moment-risk V2 独立静态复核

## 1. 结论与声明范围

**未发现阻断本次限定声明的源码缺陷。** 本次声明是显式 `DriverV2`／`from_moments_v2` 标量入口成功时返回有限数值字段，否则对其不支持的数值域显式拒绝；已经保存的12个单位测试方法与128个普通分布案例支持各自已测范围。原 V1 默认正大数输入的同号中点溢出在 V2 中有具体、有效的修复。**8 ULP 是指定单位案例的断言阈值，不是整个接受域的准确度承诺。** 近似隐式残差也不被解释为原始实数方程的全误差证书。[V2 源码][src]、[sibling tests][tests]、[实现说明][implementation]、[预注册协议][protocol]

本次还静态推导出一个精确的下溢端点选择差异，以及两个有信息量的精度边界。它们均不产生本合同禁止的非有限成功返回，也不推翻已有执行结果；只有扩大为“最近偶数舍入下的对称根下溢拒绝”或“全接受域8 ULP准确度”等更强合同，才需要据此新增定向验证。详见第7节，不将这些未执行的案例记作通过或失败运行。

本报告只新增自身。未执行 V2、V1、参考求根或测试脚本，未重生128个输入，未安装依赖，未改源码、原 V1、冻结 manifest 或原始日志，未提交。对保存 JSON 的哈希、计数和既有数值差进行标准库静态核对，不属于新的数值实验。

## 2. 审计对象与原始证据身份

V2 是工作区中的新增版本，审计以文件字节 SHA256 为准，不将 V1 参照提交冒充 V2 的代码提交。原 V1 固定在 `17bc5b840e93e931f7163784ef8764cffd7c4472`，源码 SHA256 为 `a03626e97176fd46bdc49c9015b261cbb04daf948514992f5e7b7fac9b74dbec`。V2 核心172行，sibling tests160行，三个 harness 分别为兼容运行、V1复现和运行记录器。[V1 固定源码][v1]、[保存源清单][manifest]

| 对象 | SHA256 |
|---|---|
| `moment_risk_v2.py` | `d23410f7ce8738e3ea7677d923977f9eb083056bfc0d88ab17dd5c772e23c24c` |
| `moment_risk_v2_tests.py` | `770045a61b3bafd6d2270157be0704ed27c1e88811a43ffb74de72f738095385` |
| `IMPLEMENTATION.md` | `046deab78e8a5ba248d6165180dcdb1330e0925f7e327a5243fbb695bf1a2a45` |
| `PRE_RUN_PROTOCOL.json` | `69c4ededebc10dcb4999b7e971e08b151af22c1201849a44202da0e9e2c36bda` |
| `SOURCE_MANIFEST.json` | `7284c4b0c7f26597b2f2fb55135e703196ee38c8d9f172527c06c5ecdabefd4f` |
| `qualify_compatibility_v2.py` | `ba8c37531158caaec55885f27f3349cbf989ef719ba88c2077ed9cd0da57980a` |
| `record_run.py` | `59e1b55a75fd9b83f8c72270837e2eb7a6cba81717e126b1eb054368cafaa373` |
| `reproduce_v1.py` | `3e25bfba8e4178dd79616d590f897e46f4d98b1fab987188a4fe5b770781be20` |

逐项复核 manifest 的18个条目，其 bytes、lines、SHA256 均与实际文件一致；加上清单自身共19文件。三个 `EXECUTION.json` 的 before-execution 源身份和 stdout／stderr 身份也均匹配当前保存字节。兼容摘要列出的9个 V1 固定产物与 `git show` 对象一致；旧 `LATE_MOMENT_RISK_INCREMENT.md` 仍为 `d2d04bc711da5e8e8f21a15cad7ee1d70abe2efec56b270883852cdd7eff6042`。[源清单][manifest]、[兼容摘要][summary]

运行器记录的是执行前的源快照、命令、退出码与完整 streams；末次 manifest 又绑定当前源。它提供可复核的保存证据，没有给出超出这些记录的远程运行证明。本审计也不把发布端的 Git／格式化核验计为额外的 Python 数值资格。

## 3. 有限支持域与 Fraction 的真实作用

`_scalar` 先拒绝 bool、非 `numbers.Real`、不能转换为有限 float 的值；随后条件作用于**转换后的 binary64**：`dt>0`、`rho>=curvature>=0`、`beta>=0`、`variance>=0`。这不是任意精度实数输入接口：例如传入 Fraction 并不意味着原始分数精度会一直保留；精确 Fraction 中间量来自转换后的浮点值。[V2 源码：`_scalar`、`DriverV2.__post_init__`][src]

定义精确有理系数：

```text
a = 1 + dt*rho
b = dt*curvature
ell = 1 + dt*(rho-curvature) = a-b >= 1
upper = 1 + dt*(rho+curvature) = a+b
```

这些式子用 Fraction 形成并保留。特别是 `ell` 的1不是通过两个已经舍入的大浮点系数相减来恢复，所以 `rho=curvature` 很大时仍准确保留 `ell=1`。对 `_a/_b/_lower/_upper` 都做表示范围检查；零的 b 合法，非零 b 若转为0则拒绝。精确值超过最大有限 binary64 也拒绝，即便其最近舍入值可能仍落在最大有限数上；这是允许的保守域，而非全部数学可解输入的接纳承诺。

| 阶段 | 实现保证 | 不应外推的含义 |
|---|---|---|
| 输入转换 | 保存有限 binary64；不接受 bool／复数／非有限量 | 不保留输入任意精度，也不保证转换前非零仍非零 |
| 派生系数 | Fraction 乘加，有限范围及非零表示检查 | 不是所有有限参数组合都接受 |
| `variance/dt` | 精确比值后检查并舍入一次 | beta为0也不绕过这一域检查 |
| penalty | `beta*variance/(scale+1)` 的乘积与除法保留为 Fraction，再检查可返回性 | 不能消除先前 sqrt／加法／比例舍入误差 |
| RHS | mean、dt×reward、未舍入 penalty 先作精确有理乘加，再舍入一次 | 输出 penalty 的浮点值不是 RHS 计算中重新使用的值 |
| 根 | 同号有限括区间，端点选择后拒绝零的非零-RHS结果 | 不承诺正确舍入、全域8 ULP或对所有下溢边界采用相同舍入策略 |
| residual | 对近似 H 与已舍入 RHS 的差，向上舍入且必须有限 | 不覆盖原始方程、RHS或输入估计的总误差 |

`Fraction(beta)*Fraction(variance)` 或 `mean+dt*reward` 的中间量可以超过 binary64 最大值；只要最终需要的量回到支持域，就不会提前制造 inf。这正是已有“penalty 中间乘积超范围”和“RHS 部分和超范围后抵消”测试的作用。它没有把越界量截断为最大数。[V2 源码][src]、[相关单位测试][tests]

成功返回字段的有限性路径完整：输入字段先验证，risk scale 检查 finite，penalty／RHS 经过 `_representable`，根与 residual 最后再次检查；零 RHS 的特例返回有限的 `(0,0)`。未发现该公开路径会在这些已验证条件下漏出 inf／NaN 的具体分支。私有 helper 不被扩展成任意输入 API。

## 4. 正负 H、同号 bracket 与 midpoint

原始标量方程是 `H(u)=a*u+b*log(cosh(u))=R`。由于 `H'(u)=a+b*tanh(u)>=ell>=1`，实数根唯一，且与 R 同号。这是标量逆映射的性质，不能据此宣称原 V1 的概率／完整效用 monotonicity gate 获得了资格。

由 `0<=log(cosh(u))<=abs(u)` 可直接得到：

| RHS | 根的实数括区间 |
|---|---|
| `R>0` | `[R/upper, R/a]` |
| `R<0` | `[R/ell, R/a]` |
| `R=0` | 根为0，单独处理 |

`_outward` 将每个精确有理端点向对应外侧舍入；由于 `a,ell,upper>=1`，端点幅度不会超过已接受的 `abs(R)`。端点可能含有带符号的零，但不会跨过零形成负到正的区间。

在这个不跨零的有限区间，`hi-lo` 的数学幅度不超过端点最大幅度，故 `lo+(hi-lo)*0.5` 避免了 V1 的 `(lo+hi)/2` 同号加法溢出。`_midpoint` 显式拒绝 `lo<0<hi`，因此没有将同一表达式错误地推广到任意异号大端点。二分至浮点中点停滞后比较两个端点的近似 H 残差；2150次上限也不是固定64次后无条件宣称收敛。未发现这条调用路径保留原 P2 的中点溢出。[V2 源码：`_outward/_midpoint/_inverse_h`][src]、[V1 固定源码][v1]

令 `kappa(x)=x-log(cosh(x))`。符号拆分正确：

```text
u >= 0: H(u) = upper*u - b*kappa(abs(u))
u <  0: H(u) = ell*u   - b*kappa(abs(u))
```

负侧修正同样是减号；没有遗漏使负大数失真的 `b*kappa` 项。

小量分支 `x<1` 使用 `log1p(2*sinh(x/2)^2)` 计算 logcosh，随后以 Fraction 做 `x-logcosh_hat`；半参数 sinh 不会溢出，且避免直接 `cosh(x)-1` 的小量丢失。把该表达式代入正负 H，精确有理乘加等价于 `a*u+b*logcosh_hat`，不会先在浮点中抵消 `upper*u` 与 `b*abs(u)`。极小的平方仍可能下溢，不能把这条改进称为精确超越函数。

大分支使用 `log(2)-log1p(exp(-x)^2)`，避免直接 cosh、大的 `2*x`，以及负侧两个巨项的浮点相减。exp 或其平方趋近零是近似 κ 趋于 log2 的有限饱和路径；不过 κ 误差会被 b 放大，其影响不能由 Fraction 消除，尤其负侧 `ell` 很小而 b 很大时。第7节给出有针对性的输入族。[V2 源码：`_kappa/_h`][src]

## 5. residual：确实向上取界，但只界定指定的近似方程

令 `scale_hat` 为实现已舍入的 scale；先在 Fraction 中形成 `P_hat=beta*variance/(scale_hat+1)`，然后将 `mean+dt*reward-P_hat` 舍入为 `R_hat`。令 `H_tilde` 表示使用当前 binary64 超越函数结果、其余乘加为 Fraction 的 H。返回诊断的精确目标为：

```text
residual_exact = abs(H_tilde(value) - Fraction(R_hat))
```

代码先转 float，若结果比该非负 Fraction 小，再 `nextafter(...,+inf)`。这包括极小非零 residual 先舍入为0的情形：向上推进后得到最小次正规数，而不是静默报告0。超过有限范围则拒绝。故其“向上取界”语义是实质实现，不是单纯 `abs(float_expression)`。[V2 源码：`_inverse_h`][src]

但该上界没有包括 `H_tilde-H`、RHS舍入、sqrt近似、比例／加法舍入或输入矩估计误差。即使原始 H 的逆 Lipschitz 常数不超过 `1/ell`，总根误差仍需要另外两项：

```text
|value - true_root|
 <= ( |H_tilde(value)-R_hat|
      + |H_tilde(value)-H(value)|
      + |R_hat-R_true| ) / ell
```

输出 residual 只提供第一项。本实现和文稿明确不承诺另外两项的严格界，因而不能把很小、甚至为0的 residual 解释成原始方程的全精度证明。已有极大数样例的绝对 residual 达到约1e292也不与有限合同冲突；不得把普通128例的1e-12级阈值套到整个数值域。[实现说明：残差与精度边界][implementation]

## 6. 已有执行与独立参考的证明力

| 保存运行 | UTC起始时刻 | 外层耗时（秒） | 保存结果 |
|---|---|---:|---|
| `v1_reproduction` | 2026-12-29 09:15:53.511589 | 0.4555399270 | exit0；原默认 mean=1.5e308、variance=0 的 value／residual 均为inf |
| `unit_v2_run1` | 2026-12-29 09:19:14.278989 | 2.2563390920 | exit0；unittest原文为12 methods、OK，框架计时0.693秒 |
| `compatibility_v2_run1` | 2026-12-29 09:20:22.774294 | 2.2421183820 | exit0；128/128，无失败索引；兼容循环0.2720149580秒 |

这些是已有本地 CPU 原件，本次没有重跑。保存环境为 Python3.12.16、NumPy2.3.5、SciPy1.17.0、mpmath1.3.0；不是 Colab、ROG训练或新的 Rust 测试。[V1 receipt][v1-receipt]、[单位 receipt][unit-receipt]、[单位原始输出][unit-log]、[兼容 receipt][compat-receipt]、[兼容摘要][summary]

### 6.1 单位测试的高精度参考具有独立信息

`reference()` 在450 decimal digits 下，将输入 binary64 值转换为 mpmath 数，直接建立原始 `a*u+b*log(cosh(u))` 方程及 `a+b*tanh(u)` 导数；RHS 也从原始 sqrt表达式重算，没有调用 V2 的 κ、符号分支、有理 H、二分或已舍入 RHS。Newton 以候选值作初值、归一化方程、`tol=1e-70`、最多50步；随后测试比较候选与该独立参考的根差是否不超过8个候选 ULP。因此候选作初值不使该比较变为与自身结果的同义比较。[sibling tests：`reference/assert_reference`][tests]

覆盖包括：原正大数缺陷、正负最大有限输入、零和次正规数、默认小量及分支附近值、`rho=curvature=5e307` 的若干输入、超范围中间乘积／部分和抵消，以及明确拒绝的域。12是测试方法数，若干方法含多个 subTest；不把它包装成对有限支持域的穷尽。普通6组 mean／variance／reward 另用直接 logcosh 的 SciPy Brent，差阈值2e-13。

这足以支持“所列案例在既定参考与阈值下通过”的有限声明。它仍不是区间算术证书或全域误差上界：没有为任意 RHS抵消、极端 b／ell 比、所有下溢 ties 提供保证；普通测试输出也没有逐例保存高精度根与误差值，审计能核对的是绑定源码的断言与原始通过记录。8 ULP不应从该证据提升为API后置条件。

### 6.2 128例证明普通分布兼容，不是历史原数组重放或全面修复

兼容器沿用 seed29471、事件数3/5/8/13、dt为0.05/0.5/1、全局factor0.7、successor范围[-4,0]与reward范围[-0.2,0]，并消耗旧的两个矩扰动随机数。它让 V1 聚合与投影得到的 mean／variance 同时作为 V1、V2 的输入；这把标量值路径与方差聚合分开。Brent 使用独立求根流程，但普通域的 binary64 RHS与同一输入分布不等于第二套高精度资格。[兼容 harness][compat-source]

静态读取全部128行后，case编号连续，每行输入哈希与完整序列哈希匹配；事件数各32例，dt计数43／43／42。保存的 V1值差、Brent值差可由每行已存值重算，四个最大值与摘要一致；全部保存阈值与 passed 字段一致。没有重新采样、计算模型或重求根。

| 128例保存指标 | 最大值 |
|---|---:|
| V2／V1 值差 | 8.881784197001252e-16 |
| V2／Brent 值差 | 6.217248937900877e-15 |
| 扰动矩 V2／V1 值差 | 8.881784197001252e-16 |
| V2 近似隐式 residual | 2.53866650843994e-16 |

输入序列 SHA256 为 `b90607f74c2d2dd4b54a322ca9f02ec2bd064a8b1b53a50729e42f0c91308637`。旧运行未保存全部历史数组，因此恰当声明是“相同生成流程／分布的128例兼容”，不是历史逐字重放。尤其这不能认证 V1 的 `evaluate` 方差聚合、gradient、概率检查、monotonicity helper 或 policy admission 已被修复。[完整案例][cases]、[兼容摘要][summary]

## 7. 三个具体语义边界：当前不阻断，不混入实际运行计数

以下均来自代码与数学的静态分析；**本次未执行这些新输入**。它们回答“有限返回合同还排除了什么”，不被提升为已有资格失败。

### 7.1 最小次正规数的一半：端点 tie 造成正负处理不同

令 `delta=2**-1074`，使用 `DriverV2(dt=1,rho=1,curvature=0,beta=0)`、variance=reward=0。此时 `H(u)=2u`，mean为 `±delta`，真根为 `±delta/2`。两者按 binary64 最近偶数舍入均为带符号零。

| mean | 向外括区间 | 两端近似 H residual | `min((lo,hi), key=...)` 的选择 | 代码可推导的路径 |
|---|---|---|---|---|
| `+delta` | `[0,delta]` | 都为delta | `lo=0` | 因选中零而 ValueError |
| `-delta` | `[-delta,-0]` | 都为delta | `lo=-delta` | 返回 `value=-delta, residual=delta` |

这里没有超越函数误差，也不依赖随机输入；并列键时选择第一个端点足以解释差异。当前“有限结果或显式拒绝”合同允许这两条路径，不是本次发布阻断。精确语义应读成“**非零RHS下最终选中零端点则拒绝**”，不能再增加一个代码未实现的保证，称它独立验证了真根的最近偶数舍入下溢、并对正负对称拒绝。

若后续确实需要后一种更强合同，最小有信息量的验证就是这对正负输入，并明确 tie 政策；不需要重跑128例或扩大随机扫描。本次不修改端点选择，也不据此推翻原 midpoint 修复。[V2 源码：`_inverse_h`][src]、[现有下溢测试][tests]

### 7.2 sqrt 的先行舍入可使非零原始根对应零诊断

取 `DriverV2(dt=1,rho=0,curvature=0,beta=1)`，`s=variance=2**-53`，`mean=s/2=2**-54`，reward=0。这些输入与所有被检查系数均在有限支持域。binary64 的 `1+s` 在此 tie 处舍入为1，故实现得到 `scale_hat=1`、`P_hat=s/2`、`R_hat=0`，沿零 RHS 分支返回 value=0、residual=0。

原始实数方程在该 driver 下是恒等 H，其 RHS 却为：

```text
R_true = s/2 - (sqrt(1+s)-1)
       = s*s / (2*(sqrt(1+s)+1)**2)
       > 0, 约为 2**-109。
```

该根非零且在 binary64正常范围；差异来自先行 sqrt尺度舍入后的抵消，并非 Fraction 乘加失败。这是“近似 residual为0不等于原方程精确”以及“8 ULP不覆盖全部接受域”的具体说明。实现文稿已经排除了这些误差项，所以当前有限合同不因这个静态例子失效；只有要承诺近抵消输入的原方程准确度时，才值得增加这一单点参考验证。[V2 源码：`from_moments_v2`][src]

### 7.3 极端 b 与小 ell：κ 误差可能被放大

一个比现有巨大等系数测试更有区分度的输入族是 `B=2**1000`、`DriverV2(dt=1,rho=B,curvature=B,beta=0)`、variance=reward=0，以及 mean接近 `-B*log(2)`。其 `ell=1`、upper=`1+2B` 仍在所检查范围内；Fraction 确实保住了那个1。

但较大负 u 上的 H 采用 `ell*u-b*kappa(abs(u))`。当 κ中的 log2与log1p减法已舍入为同一个常量时，极小的真实 κ 差仍可能被 B放大；对该输入族，近似残差和原方程残差可能相差很大。现有 `rho=curvature=5e307` 的四个 mean 并未专门对准这一抵消区。

本报告不填造这个新输入的运行输出或8 ULP失败数字；它是明确、可定位的未覆盖精度风险。若以后扩展到整个接受域的数值精度保证，优先在这一族用原始高精度 H 与导数检查，而不是增加无针对性的普通域案例。当前声明未承诺该界，因此无需为发布本次有限结论增开运行。[V2 源码：`_kappa/_h`][src]、[等系数单位测试][tests]

## 8. 可发布表述与剩余边界

可保留的结论是：显式 V2 在受检的有限标量路径上修复了 V1 同号大数 midpoint 溢出，用精确有理中间量避免若干可消去乘加过早溢出；12个单位测试方法及128个指定分布兼容案例已有真实、源身份绑定的本地通过记录。成功返回字段有限，unsupported数值域可显式拒绝；残差针对近似 H和舍入RHS，不是原始递归效用的全误差证书。

应继续保留的边界是：未承诺所有有限输入都可接受、输出正确舍入、对称的最近偶数根下溢政策或全域8 ULP；未资格化原 V1的聚合、gradient、概率与policy gate；未把方程数值改进当成训练、策略收益或生产采用。静态边界7.1–7.3不改变已有通过计数。本审计不建议为当前有限声明重复测试或扩大实验。

## 9. 执行证据关键身份

| 原件 | SHA256 |
|---|---|
| `v1_reproduction/EXECUTION.json` | `ff8a90bacfbcff33d8a1166670c92ad2096ae46752d9cad7985dc4c14f792c33` |
| `v1_reproduction/stdout.log` | `9c12c8975ef9fd98d9b82b596f653a5f35700233f30a20133b8dea703fc07dec` |
| `unit_v2_run1/EXECUTION.json` | `c733737bc9df1b81acc33e902db0ddc340114ac7253e1c7a2f3f0cd39c4328b8` |
| `unit_v2_run1/stderr.log` | `c058021c6c66ff549fcda6df5e2022d075eabf5c9cf043af951c3840018eb4f9` |
| `compatibility_v2_run1/EXECUTION.json` | `befa79c038d3c46784cdc86c0372b2488073e04adaf500600f539cd214cb296a` |
| `compatibility_v2_run1/CASES.jsonl` | `7233f5140786677e895dba49d383841c343cd06b6529e66d63870a9f72f8b5c5` |
| `compatibility_v2_run1/SUMMARY.json`（与stdout字节相同） | `33f0ef2b0dd26d16b8c097c9ffd96472cde86ea40f144b61713abfde20aaac9a` |

[src]: ../../../experiments/multimodal_output_portfolio/moment_ndu_risk_20261229/moment_risk_v2.py
[tests]: ../../../experiments/multimodal_output_portfolio/moment_ndu_risk_20261229/moment_risk_v2_tests.py
[implementation]: ../moment_risk_v2/IMPLEMENTATION.md
[protocol]: ../moment_risk_v2/PRE_RUN_PROTOCOL.json
[manifest]: ../moment_risk_v2/SOURCE_MANIFEST.json
[compat-source]: ../moment_risk_v2/qualify_compatibility_v2.py
[summary]: ../moment_risk_v2/compatibility_v2_run1/SUMMARY.json
[cases]: ../moment_risk_v2/compatibility_v2_run1/CASES.jsonl
[v1-receipt]: ../moment_risk_v2/v1_reproduction/EXECUTION.json
[unit-receipt]: ../moment_risk_v2/unit_v2_run1/EXECUTION.json
[unit-log]: ../moment_risk_v2/unit_v2_run1/stderr.log
[compat-receipt]: ../moment_risk_v2/compatibility_v2_run1/EXECUTION.json
[v1]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/17bc5b840e93e931f7163784ef8764cffd7c4472/experiments/multimodal_output_portfolio/moment_ndu_risk_20261229/moment_risk.py

## 10. 后续授权的实际反例与 V3 移交

**时点说明：** 上述第1–9节保留首轮静态复核原文，其原字节SHA256为 `f80a3d2bd9d807cd09a69da75fec15485570325678d29de5b5618d214b03af6e`。其中“未执行新输入”描述的是当时审计阶段；随后root明确授权针对7.2、7.3各执行一个输入，并开发独立V3。本追加段更新实际执行范围，不改写V2历史结果。V2的19文件已固定发布于 `1475073bd1d1262860d016f28a4cbc3aeee1d30d`。

两次冻结V2单点核查均使用450位mpmath原方程，结果保留在[V3证据目录的反例原件](../moment_risk_v3/v2_counterexamples/README.md)。sqrt点的H为恒等函数，原始RHS另与有理化正表达式核对；大系数点使用固定[-25,-15]区间的256次高精度二分，并与负侧tail公式核对。

| 输入 | 冻结V2返回 | 独立原方程根 | 实际发现 |
|---|---:|---:|---|
| 第7.2节 `variance=2^-53, mean=2^-54` | value=rhs=residual=0 | 1.5407439555097885969…e-33 | 非零真实根被sqrt／RHS先行舍入抵消 |
| `dt=1, rho=curvature=5e307, beta=variance=reward=0, mean=float(-rho*log(2))` | -18.714973875118524 | -18.587761158159571492… | 根差0.12721271695895246，约3.58e13个参考根ULP |

第二点近似delta和真实delta实际均为正，约2.42017e291和3.57969e291；未出现推测的1e291量级根。V2的诊断residual为2.42017e291，真实原方程在该候选处的有符号残差约-8.04136e290，不能将这个具体观察描述成“绝对诊断残差很小”。它仍确认了实质准确性缺口，不能仅以有限返回来替代真值准确性。

随后新增[标准库Decimal 800位V3](../../../experiments/multimodal_output_portfolio/moment_ndu_risk_20261229/moment_risk_v3.py)及[sibling tests](../../../experiments/multimodal_output_portfolio/moment_ndu_risk_20261229/moment_risk_v3_tests.py)，保留全部V2字节。V3内部sqrt、惩罚、RHS与ln2／κ不再先舍入为binary64；零风险线性分支用Fraction精确处理正负half-min-subnormal ties，两侧都拒绝舍入为零的非零根。实现是显式较慢参考路径，没有以排除大b输入来隐藏该反例，也不承诺全域正确舍入。

V3首轮已有真实执行：9个方法、0失败／错误／跳过，外层8.827992502秒；7个保存的900位独立参考观察最大根差约0.474354 ULP。两个反例的V3结果分别为 `1.5407439555097887e-33`（约0.25 ULP）和 `-18.587761158159573`（约0.41648 ULP）。原overflow、三个普通域Brent／高精度对照、正负tiny tie和输入拒绝亦在该有界套件内。没有重复旧128例或V2单位套件。[实际回执](../moment_risk_v3/unit_v3_run1/EXECUTION.json)、[完整观察](../moment_risk_v3/unit_v3_run1/stdout.log)

V3生产源SHA256为 `551b60f98814a07afba7eca21091462718440791ff8532e98c3143c31a2bc850`；tests为 `a4439a47ade154693e2b76fbc36bf28a6212bc78bee8fb7b239fa6c6e220ddb0`。每次执行前的源码快照与完整输出均已另存；本阶段只有首轮V3，无失败原件被覆盖。V2原19文件在两个反例及V3执行前后哈希均未变。

当前可提升的结论是“已确认并在新显式版本中修复这两个有界精度反例”。V3 residual针对800位H与内部未舍入RHS，仍不包含Decimal／超越函数总误差界；800位与900位参考观察不能变成全域正确舍入定理。详细支持域、tail处理、残差与较慢参考用途见[V3实现说明](../moment_risk_v3/README.md)，所有交付身份见[V3源清单](../moment_risk_v3/SOURCE_MANIFEST.json)。未修改聚合／gradient／概率／policy API，未commit或push。

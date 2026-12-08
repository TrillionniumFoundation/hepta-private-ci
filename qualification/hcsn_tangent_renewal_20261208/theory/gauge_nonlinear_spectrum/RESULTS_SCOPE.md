# 首次固定非零 alpha 谱证书：范围与保留的负项

## 1. 结果身份

本记录只解释一次预注册执行，不重算科学结果、不替换失败项。

| 对象 | SHA256 |
|---|---|
| 冻结 protocol | `28237aceaf11dd719733a89972db1f900e4ea9c6ea066dee80224da5705b9a55` |
| 冻结数学 scheme | `5d67c876eaf574b7365530698b50dda83a9c25145dddb036f8f25e561ad9156b` |
| 首次且未改的 producer | `f5fe7870a2e58ae9c6137dd5c6d3d8878e3a982c27f34f18c33f2e5b5a7ab1ec` |
| 原始 RESULTS.json | `5ebe16591591669592d147b6e71082be457dbc83de1be903a53c7474983f709c` |

首run正常完成、退出码 0、没有未捕获异常；`complete=true` 表示预设工作均已
执行完毕，**不表示所有 gate 通过**。原始总标志为 `all_gates_pass=false`。
未修改初始 root brackets、alpha、精度、细分预算、BVP 网格上限或误差门。
没有第二次科学运行。

## 2. 三个根是完整计数，不是有限扫描结果

令

\[
Q=1511157274518286468382720.
\]

三个 exact rational 根包络分别为

\[
[-1430333059380797955849061/Q,
 -1430333059380797955849060/Q],
\]

\[
[-26241232566164123040459/Q,
 -26241232566164123040458/Q],
\]

\[
[756823997452915680816900/Q,
 756823997452915680816901/Q].
\]

每个区间宽度为 1/Q，小于冻结的 `1e-24` 目标。原始 JSON 保留了全部二分
轨迹、严格 endpoint/midpoint 符号与参数 interval。它们分别位于预定的
`[-1.2,-.8],[-.1,.1],[.4,.6]`。结合 scheme 中覆盖整个 guard 的解析
unimodality/Rolle 证明，guard 内恰有这三个根。

近似值和 DC gain 为：

| 根 | b（近似） | J（近似） | `w Φ_b`（近似） |
|---|---:|---:|---:|
| 低支 | −0.9465150209707637 | 0.27617510738297535 | 0.8144961171547382 |
| 中支 | −0.017364991062580878 | 0.44135733492220786 | 1.1071119479392695 |
| 高支 | 0.5008241102463471 | 0.5334798418215728 | 0.7977947865639290 |

数学对象是 interval 内的唯一真实根；表中 binary64 数只用于阅读及规定的
浮点 BVP 对照，没有被当成 interval 证书的精确边界。

## 3. 两外支的全频证书确实通过

低支使用 171 个 accepted intervals，高支使用 108 个。它们的 exact Fraction
端点分别无缝覆盖 `[1/100,64]`；加上独立的低频矩界与全 RHP 高频尾界，得到
比较 loop `w χ(s)/(1+50s)` 的以下有理上界：

\[
U_-={487829534798595330836794756307\over
              500000000000000000000000000000}
 <0.975660<0.99,
\]

\[
U_+={236392180443369698999207865833\over
              250000000000000000000000000000}
 <0.945569<0.99.
\]

低频界分别约 `0.8336174742`、`0.8053763531`；高频界分别约 `0.0038982734`、
`0.0132746437`。完整上界受中频段的保守 enclosure 限制，并非实际 H-infinity
norm 的精确值。所有不等式依赖冻结 scheme 的概率表示、解析尾界、最大模
论证，以及明确的 interval-library outward-rounding contract。

实际 logit guard 系数为 tau=50，而线性化的有效系数为 `50/m(b)`，至少为
50；正 transmission delay 的因子在 RHP 的模不超过 1。因此这些比较 loop
界排除相应实际 delayed-population equilibrium 的闭右半平面 characteristic
roots。该陈述在归一化质量空间中，已去除原 renewal 表达式的可去质量零根。

这是新的非零 alpha=0.01 generator 的完整区间计算。旧 alpha=0 的数值证书
没有被直接冒充为此处的全频证书。

## 4. 中支存在真实正实特征根

对实际 guarded/delayed characteristic

\[
C(s)=1+[50/m(b)]s-(45/8)e^{-s/10}\chi(s),
\]

严格区间计算给出

\[
C(0)<-0.107111<0,\qquad C(1/100)>0.748721>0.
\]

这里 C(0) 使用 `χ(0)=Φ_b` 的可去极限。连续性证明有一个正实 characteristic
root 位于 `(0,1/100)`，与 mass-direction 的伪零根无关。没有搜索其他 pole
或声称全部谱已被枚举。

## 5. 预设 physical BVP 对照有一项失败

三个根上全部五个预设频率 `{1/20,1/5,1,4,16}` 均执行并保留，共 15 项。
这组独立检查直接求解 physical forward `L*`，包含 nonzero-mu 的导数项、
moving-boundary flux 项和 reset derivative jump，未用解析 response 作初猜。

14 项求解达到预设精度，最大 scaled response error 为
`2.0962289007098344e-13`。高支、`ω=16` 是明确保留的失败：

| 项 | 首run记录 |
|---|---|
| SciPy status | 1 |
| 返回消息 | The maximum number of mesh nodes is exceeded. |
| 返回网格节点 | 2561 |
| 固定 max_nodes | 5000 |
| 解析 response | `0.6829361143605596 + 1.6859215283152025 i` |
| 返回的 BVP response | `0.5378283293241612 + 1.3277030456561776 i` |
| scaled response error | `0.13710320527484005` |
| boundary residual | `0.11335185906579437` |
| 预设 scaled error 门 | `1e-6` |

该返回值的边界残差也很大，因此它不是一个已经满足同一 BVP 的反例解；但它
确实没有完成要求的独立数值验证。没有在本包中猜测失败原因、增加节点、切换
初猜、重新求解或用另外一种数值方法覆盖这个结果。

这里必须区分两个命题：解析推导加完整 interval 证书支持上述 stationary/
characteristic-spectrum 结论；预设的额外 physical BVP 验证并未全部通过。
两者同时保存。总体四个 gate 中前三项 true，第四项 false，总体 false 保持。

## 6. 成本、版本与解释边界

记录 CPU `2.875353407 s`，wall `1.6298681099979149 s`；版本 mpmath 1.3.0、
NumPy 2.3.5、SciPy 1.17.0。这只是一次小数学核验的成本，不涉及训练加速。

全频谱排除不自动等于全局非线性吸引、稳定极限环或任意输入网络的学习保证。
本例与父目录的正 transmission delay global theorem、finite-time Fréchet
和同 generator frozen C/h/N 在物理定义上统一，但未来动态 value 仍不能用
静态 U 替代。当前没有新 audio fit、历史 test、额外 alpha 扫描或谱网格。

独立 post-run 审计已完成 7,906 项 identity 和只读算术断言：全部根二分日志、
279 个中频段的有理端点覆盖、保存界的保守重算，以及全部 15 个保存的复数
response 误差与 gate 均与原始记录一致。它没有导入 producer、调用 mpmath、
重求根或重跑 BVP，也没有重新评估超越函数的区间值。所存界的有效性仍依赖
执行前已审的 producer、解析 scheme 和 interval library 的 rounding contract。

原始 binary interval tuples 与完整 BVP collocation states 没有保存，因而
该重计不能独立重放端点舍入过程或从响应对重建边界残差。它验证的是记录中
有理界的逻辑使用、覆盖、算术及完整聚合，不应称为第二次独立的全频超越
区间计算。全部审计通过不改变原始科学总 gate=false。重计程序、JSON 和
报告保存在 `INDEPENDENT_RESULT_RECOUNT.*`。

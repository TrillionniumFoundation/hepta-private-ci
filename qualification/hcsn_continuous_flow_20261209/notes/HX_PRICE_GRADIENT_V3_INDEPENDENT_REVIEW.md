# HX 全价格导数 v3：独立只读复核

2026-12-09（用户日期）。复核对象为 `hx_price_gradient_v3.py`、固定协议、资格脚本、已保存结果，以及复用的 `hx_exact_reference.py`/`verify_hx_stabilization.py`。没有修改冻结源、重跑 evaluator、调整输入域或阈值。

## 结论

在预声明的参数及输入语义范围内，源码确实实现了九个参数方向加一个输入方向的 forward-mode chain rule，覆盖完整有限期限价格、自由边界、局部八点 Gauss–Legendre 计算与平滑混合。固定 V 路径包含 `−b_θ/b`，没有把边界视为常量。已保存 66 个主案例、594 个参数比较通过其归一化绝对误差门；18 个超近边界固定 V 压力点及其相对误差必须另列保留。

此结论支持“有限范围内的可微价格参考实现”，不支持全域相对精度、所有正 smooth-fit root 的经济可容许性、梯度免费训练、GPU kernel 吞吐或全网 BP 替换。

## 1. 源与结果身份

结果内列出的五个 SHA 均与当前文件逐字匹配：

| 文件 | SHA256 |
|---|---|
| HX_PRICE_GRADIENT_V3_PROTOCOL.md | fcf134a0fd5f634c3900cbf02fde6ba2ea746f16effd0e1e246f5643a7a9bdd6 |
| hx_price_gradient_v3.py | 574c70882f45d8b5adaeb5edc0367754c00e867887b08bebb08512145618bc98 |
| qualify_hx_price_gradient_v3.py | 2a6473d950663ad66eb5d7847c88f13569100d1b9e8d28772dcccfb09f6fcb93 |
| hx_exact_reference.py | 076a03c558e1667c4ac68c3f2675b4d14bb056ac01610316018195963664ae18 |
| verify_hx_stabilization.py | e668a50514b10bee3cb44fc0c2acc7902c24eeaa20b8bb055958284f51398234 |

以下数字重新从 `hx_price_gradient_v3_results.json` 的明细读取、聚合，未重新求价格或导数。

## 2. 十方向链是否完整

`NAMES` 直接来自九字段 Parameters 的定义顺序，维度为九加一。参数分别使用单位方向前九列，输入使用最后一列。加、减、乘、除、exp、expm1、log1p、sqrt 和 log-CDF 均传播 tangent；log-CDF 使用 `phi/Phi` 的稳定对数表达。补偿求和同时覆盖 value 和每个 tangent。

自由边界调用已核对的显式 quotient 与 CDF moment 梯度；返回的九个梯度被装入同一个十方向对象，输入列为零。随后 coupon、face、折现、根、宽度、回收值和边界 source 都使用这些 dual 对象，未发现中途将需导变量替换为仅值计算的路径。

### 固定 log-margin

输入 x 与金融参数独立；九个价格参数导数是固定 x 的偏导，最后一列为 E_x。

### 固定物理 V

实现使用

\[
x=\log1p\left(\frac{V-b(\theta)}{b(\theta)}\right).
\]

由 dual 除法及 log1p 链可得

\[
\partial_\theta x\big|_V=-\frac{b_\theta}{b},\qquad
\partial_Vx=\frac1V.
\]

因此价格参数导数确实为 `E_θ|x − E_x b_θ/b`，最后一列为 E_V，而输出 `log_margin_derivative` 将该列乘 V 恢复 E_x。资格脚本在相同数值 margin 上另行组装上述链式等式；保存的最大归一化差为 `2.730364011965597e−13`。

## 3. 局部求积与平滑开关的导数

八点局部公式写成映射后固定节点的形式。每个节点位置 `y=f*x`、距离 `(1−f)*x`、外层 `x/2`、kernel 根与指数、cash source 都是 dual 运算。因此导数包含移动节点、移动区间、kernel/source 以及外层缩放，没有仅对被积函数做局部求导而漏掉区间变化。

harmonic cutoff 为

\[
c(\theta)=\frac1{50+10/\text{width}+10(\text{pos}-\text{neg})},
\]

它是 dual 对象。混合区 `[c/2,c]` 内，`u=(x−c/2)/(c/2)` 也为 dual，quintic 权重 `10u³−15u⁴+6u⁵` 包含 cutoff 的参数导数。权重在端点的一阶、二阶导数均为零，所以对于各自光滑的两个价格近似，拼接公式在端点具有相应的 C² 连续性；不能漏掉混合区内 `w_θ(E_closed−E_local)` 的项。

此实现确实包含该项。保存样本覆盖 local 36 个、blend 12 个、closed 36 个；该次 v3 样本没有落入 `x<=0` 的 stopping-extension 分支，也没有特意命中两个混合端点。因此源级的端点连续性论证与此次经验样本覆盖是两个不同证据。

零 discount 的 passage 使用 reflection 的两个解析项，避免把 `sqrt(drift²)` 作为需微分的绝对值；这一结构正确处理公式层面的零漂移可去分支。然而当前六个期限/流动性配置共享同一正 log-drift，不能把此次结果描述成负漂移、零漂移或任意极端金融参数的全面测试。

## 4. 主案例的实际误差

| 指标 | 已保存最大值 |
|---|---:|
| 主案例数 | 66 |
| 主参数导数比较 | 594 |
| 归一化价格绝对误差 | 1.0622368400119306e−11 |
| 归一化 E_x 绝对误差 | 1.8879980349250555e−9 |
| 归一化参数导数绝对误差 | 1.942609539717175e−9 |
| 主案例参数导数相对误差 | 8.87326424166197e−9 |
| 固定 x 价格相对误差 | 4.609391891887784e−10 |
| 固定 V 价格相对误差 | 8.218145950723779e−10 |
| 固定 x 的 E_x 相对误差 | 1.306732000696572e−9 |
| 固定 V 的 E_x 相对误差 | 2.0061854081135485e−9 |

这些相对指标是在参考量非零时计算，不把零附近指标的定义问题隐藏进一个总数。最大主参数归一化误差出现在 maturity=.02、liquidity=.01、固定 V 的 baseline margin=`.75*cutoff=0.0019013287046215543`，liquidity 方向。它位于 blend 区，结果约为 −9.990174506210126，80 位参考约为 −9.990174484860508。

固定 protocol 的 price 门为2e−9、导数门为2e−7，均满足。这里的 `1+|reference|` 归一化是绝对误差式标准，不应简写成“所有导数相对误差低于2e−7”。

## 5. 超近边界固定 V 压力点必须保留

最明显压力点是 maturity=.2、liquidity=.01、baseline margin=1e−14：实现实际 margin 为 `9.984747532980013e−15`，80 位参考 margin 为约 `7.188324512005539e−15`；价格相对误差约 **92.9385%**，E_x 相对误差约 **38.9023%**，最大参数方向相对误差约 **38.9023%**。主报告不能只列归一化绝对误差小而忽略这些数值。

其他 1e−14 固定 V 点同样有明显相对误差：例如 maturity=.02、liquidity=.01 的价格约49.8702%、E_x约29.1976%；maturity=2、liquidity=.02 的价格约13.8616%、E_x约7.1892%。1e−12 的同类误差已降至百分之一以下，但仍明显大于普通区域的误差。全部18点都在原协议中预先列为诊断，不是观察失败后移出主门。

原因应谨慎表述：接近边界时 E≈const·x²、E_x≈const·x，F64 的 b 误差会通过 `log(V/b)` 大幅改变极小 x 的相对值。资格 oracle 同时把 F64 输入和参数经 `str` 转为精确十进制，而非把二进制 F64 bit pattern 原样转成高精度值；在如此小的距离上，二者的输入语义差也可能可见。因此不能把压力误差全部归因于 GL 求积，也不能声称这已证明 exact-binary-input 的超近边界相对精度。当前协议披露 margin 并保留压力点，足以避免此误读；不修改已冻结实验。

## 6. 仍需准确限定的实现术语

外层局部 GL 与 blend 确实按一个数值程序传播导数，但 `j_integral` 采用独立写出的 CDF integral 数学偏导。其复用 value primitive 包含近零 moment 展开、部分 quad 回退与数值截断；偏导 primitive 在可去奇点附近也使用数值 quadrature。因此不宜将“every path differentiated”扩大为“所有底层数值分支的逐位机器函数都已自动微分”，更不能称无数值积分的纯 closed-form GPU kernel。

这不否定当前参考实现：以原数学函数的解析偏导配合稳定近似值是合理做法，且本次80位 oracle 直接检验了所得价格/导数精度。需要保留的是该资格的具体域及误差定义。

maturity=.02、liquidity=.2 的已知不容许 smooth-fit 候选在明细中保留11个负价格输出，未被clip成零。正边界根不自动等于合法最优停止值的结论在代码输出和protocol中都已明确，复核通过。

## 7. 审阅后的独立 exact-binary 附录

随后只读检查了 `hx_price_gradient_v3_exact_binary_appendix.md` 与对应结果。作者没有修改冻结 v3 candidate/主门，而是对原84个输入、756个参数方向使用精确 binary64 输入点的80位 oracle；名义十进制参考与原压力结果仍保留。

新参考的主价格/参数最大归一化误差为约 `1.06234e−11` / `1.94264e−9`，因此主结论不变。1e−14 固定 V 压力点仍有最大约 **92.3632%** 价格相对误差、**38.6951%** 参数相对误差，输入语义修正没有解决极贴边问题。最差例的有符号 margin 分解为：边界求值约 `+2.7856822063e−15`、输入语义约 `+1.0740814709e−17`、log1p坐标运算约 `−7e−31`。该例因此主要由边界求值误差驱动，不能归咎于GL或log1p。

附录也准确区分解析 J primitive 的数学 JVP 与底层 moment/asymptotic/quad/min 分支的字面 AD。这闭合本审阅指出的输入与实现术语歧义，同时保留当前数值域的真实限制。

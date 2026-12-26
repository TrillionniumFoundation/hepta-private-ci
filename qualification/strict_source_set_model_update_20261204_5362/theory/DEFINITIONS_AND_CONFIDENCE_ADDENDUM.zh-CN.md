# PoUW 可识别性重建稿：定义域与置信度附录

本附录补充原 `POUW_IDENTIFIABILITY_AND_FOUNDATION_CRITERIA.RECONSTRUCTED.zh-CN.md`（21,087 bytes，SHA256 `8d1af0b493dcf89446b958bad97f88e8567c7e8bcb4d8febd660f69f5bc99c54`）。原稿不覆写。本附录是在 strict SourceSet + Agentd 47 文件 native gate 结束后形成的独立理论材料，不属于其测试输入，也不增加任何模型/训练实验证据。

独立审阅原件为 `/home/qian-qi/hepta-pouw-independent-review-5362/01-POUW_RECONSTRUCTION_INDEPENDENT_REVIEW.zh-CN.md`，SHA256 `6e973541ba4eed8acc93e695289689907f189c4641c5e16b55c61f22e7863428`。本附录接受以下三个定义域修正；两世界不可识别性、重复轨迹不等于新增独立信息，以及 finite-action 与自由文本表示/标签之间的结论不变。

## 1. 有效样本数不是无条件公式

对 n 个等方差、等相关的标量观测，假设 n≥2、共同方差 σ²>0，且它们实际具有合法协方差矩阵。若任意两个不同观测的相关系数为 ρ，则

\[
\operatorname{Var}(\bar X)
 = \frac{\sigma^2}{n}\,[1+(n-1)\rho].
\]

把该均值方差与 σ²/n_eff 对齐，只有在

\[
1+(n-1)\rho>0
\]

时才定义

\[
n_{\rm eff}=\frac{n}{1+(n-1)\rho}.
\]

等相关协方差矩阵半正定还要求 \(-1/(n-1)\leq\rho\leq1\)。常见的非负相关假设 \(0\leq\rho\leq1\) 已保证上述非零分母，且 \(1\leq n_{\rm eff}\leq n\)。n=1 时相关参数没有意义，正方差下相应值直接是 1。

若 σ²=0，所有观测本来没有随机波动，不能通过此方差匹配商式解释“有效样本数”。若 \(\rho=-1/(n-1)\)，均值方差是 0，此式的分母也为 0；应直接说明退化协方差/精确抵消，不能把公式当作有限信息量证明。合法负相关的非退化情形可给 n_eff>n，但仍只是这个均值方差模型的数值，不是超过实际用户人数的独立用户或通用可学信息计量。

这项限定不改变“复制同一已知轨迹不创造新的独立数据”反例。真实独立噪声观测、不同标签或独立需求可以带来新信息；不能在数值核心中一概禁止相同 input。

## 2. 占用分布误差闭式在 ε=0 时用原有限和或连续极限

在原稿明确构造的吸收错误状态模型中，T 是非负整数，每个尚未出错步骤以概率 ε 进入错误状态。累计错误状态占用的期望为原有限和：

\[
L_T(\varepsilon)=\sum_{t=1}^{T}[1-(1-\varepsilon)^t],
\qquad 0\leq\varepsilon\leq1.
\]

当 \(0<\varepsilon\leq1\) 时，几何级数可写为

\[
L_T(\varepsilon)
 = T-\frac{(1-\varepsilon)\,[1-(1-\varepsilon)^T]}{\varepsilon}.
\]

在 ε=0 不能直接代入带除法的表达式；原有限和明确给出 \(L_T(0)=0\)，闭式的连续极限也等于 0。ε=1 时每步均在错误状态，得到 \(L_T(1)=T\)。

在 \(T\varepsilon\) 小的展开区间，首项为 \(\varepsilon T(T+1)/2\)，余项阶为 \(O(\varepsilon^2T^3)\)。原精确有限和对全区间满足

\[
0\leq L_T(\varepsilon)
 \leq \min\!\left\{T,\frac{\varepsilon T(T+1)}2\right\}.
\]

该构造证明 teacher occupancy 上的小误差不能无条件控制学生自身 rollout 的总误差；它不是对任意环境或实际 Hepta agent 的已测损失估计。

## 3. 成本上界的随机性必须进入总置信预算

对事先固定的候选、正确配对且独立同分布的独立 heldout 样本，令收益差 \(D_i\in[-1,1]\)，均值为 \(\mu_D\)。Hoeffding 下界可以写为

\[
L_D=\bar D-\sqrt{\frac{2\log(1/\delta_D)}{n}},
\quad
\Pr(\mu_D\ge L_D)\ge1-\delta_D.
\]

净效益定义为 \(\mu_D-C\)，其中 C 必须与收益采用同一评价单位和明确的比较对象。使用 \(L_D-C_{\rm upper}\) 作为下界，有两种可区分情况。

1. 若 C_upper 是确定有效的成本上界，且对被评价场景确实满足 C≤C_upper，则净效益下界保持置信度至少 \(1-\delta_D\)。没有证明有效的预估或“预算看起来足够”不属于此情形。
2. 若 C_upper 来自随机测量或估计，必须另证明 \(\Pr(C\le C_{\rm upper})\ge1-\delta_C\)。联合界给出

\[
\Pr(\mu_D-C \ge L_D-C_{\rm upper})
 \ge 1-\delta_D-\delta_C.
\]

两事件不需要相互独立，但两条边际界本身都必须有效。若希望总失败概率至多 δ，应事先分配 \(\delta_D+\delta_C\le\delta\)，而不是把成本估计的风险默认为 0。

例如 C 被明确界定为同一分布下的期望非负成本，独立固定样本中的成本观测 \(Z_j\in[0,c_{\max}]\) 时，可用

\[
C_{\rm upper}
 = \bar Z+c_{\max}
   \sqrt{\frac{\log(1/\delta_C)}{2m}}.
\]

这是一个需要其独立采样、同分布和真实范围假设的例子；不能把平均成本上界当作每次运行的最坏耗时/RSS 上界。对有正负的配对成本差应重新使用正确取值区间宽度，不能复用上式系数。

事先固定 K 个候选还需把收益与成本的多个比较共同纳入总置信预算，例如各自分配至多 δ_D/K、δ_C/K。反复根据同一 heldout 结果自适应造候选，再使用固定候选界的做法仍不成立；需要新的独立样本或适配该查询过程的有效程序。

本附录只补齐概率声明的前提。它没有将内部数值拟合/正确执行证明升级为未知真实需求下的有用性证明，也没有改变 PoUW 需要独立需求、可信 baseline、明确成本与身份/采样假设的结论。

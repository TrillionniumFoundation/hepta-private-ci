# Population harmonic 梯度：独立 Neumann 归一化、方差与有限预算偏差证书

## 结论及已有工作的范围

对 `H=1/q, q=E[X], X=1/V`，如果X有已登记的严格正有界域，则可以用独立的随机截断正级数无偏估计 `1/q²`，再乘独立的无偏 `q_theta` 估计。该结论是**理想条件分布下**的总体梯度公式，不是同一批粒子 plug-in 倒数的无偏性，也不是有限精度 kernel/codec 的全域实现资格。

严格有限的样本预算与对任意未知分布都精确无偏通常不能同时保证。固定K项给出有确定尾界的偏差版本，适合另行登记的预算受限候选；不能把随机N截断后仍称为无偏。

已查本地 `theory_notes.md`、当前研究的 harmonic stability/jump 材料，以及仓库 [f3a1725 的非entropic规范](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f3a172526a895a1d87f50a9832be9932b1d88458/experiments/multimodal_output_portfolio/recursive_ndu_20261208/portfolio_math/NON_ENTROPIC_RECURSIVE_NDU_SPEC.zh-CN.md)（Git blob `0dc8fbeb0e02c8a558d6838af45bbb2b3fcf8924`）。旧§7已有 plug-in 偏差及固定粒子confidence interval，§8已有已知有限law的完整梯度；没有发现这里的随机 Neumann `q^-2` normalizer/独立乘积/有限K尾证书。检索范围的缺失不能被表述为整个历史仓库绝无相关代码。

随机截断与倒数期望估计本身是既有研究方法，参见 [Rhee–Glynn (2015)](https://web.stanford.edu/~glynn/papers/2015/RheeG15.pdf)、[Lyne 等 (2015)](https://arxiv.org/abs/1306.4032)、[Moka–Kroese–Juneja (WSC 2019)](https://www.informs-sim.org/wsc19papers/035.pdf)。下面针对 Hepta harmonic 梯度所需的平方倒数、条件独立、精确二阶矩和硬预算给出自包含推导，不宣称发明一种新的通用无偏估计法。

## 1. 固定条件与符号

先固定一个真实可见prefix、状态s、动作或完整政策、生成器参数θ快照、critic版本、observer/codeclaw及objective/profile。所有期望均可理解为给定该前缀信息 `F_0` 的条件期望。要求

\[
0<m\le V\le M<\infty,
\quad X=1/V\in[a,b],
\quad a=1/M,\quad b=1/m.
\]

定义

\[
q=\mathbb E X,\quad H=q^{-1},\quad
B=1-X/b,\quad
\rho=1-a/b\in[0,1),
\]

\[
\alpha=\mathbb E B=1-q/b\in[0,\rho],
\qquad \gamma=\mathbb E B^2\le\rho\alpha\le\rho^2.
\]

这些m、M必须在抽样前固定并对整个条件law有效；不是用当前batch的最小/最大值代替。各 `X_j` 从同一前缀独立重启完整suffix。不能沿一条不断变化的轨迹取样后假定iid，也不能把有限缓存粒子无放回抽取后的乘积当成独立期望的乘积。

另有随机向量D，满足

\[
\mathbb E D=\nabla_\theta q,
\qquad \mathbb E\|D\|^2<\infty.
\]

D须包含其实际计算图的合法path/score/CV项；此条件不能由有限且非零的某次gradient自动推出。**给定F0，D与整个normalizer stream、截断N独立。**

## 2. 正的随机 Neumann 估计器

取 `rho²<r<1`。N独立于全部X与D，满足

\[
\Pr(N\ge n)=r^n,\quad n=0,1,\ldots,
\quad \Pr(N=n)=(1-r)r^n.
\]

令 `P_0=1, P_n=prod_(j=1)^n B_j`，定义

\[
\boxed{A=\frac1{b^2}\sum_{n=0}^N
\frac{(n+1)P_n}{r^n}.}
\tag{1}
\]

所有项非负，且 `A≥b^-2>0`。N有限几乎处处，但没有确定上界。需要的X数量是N，求和项数量是N+1，不能把两者混报。

由Tonelli及独立性，

\[
\mathbb EA=\frac1{b^2}\sum_{n=0}^\infty
\frac{(n+1)\Pr(N\ge n)\mathbb EP_n}{r^n}
=\frac1{b^2}\sum_{n=0}^\infty(n+1)\alpha^n
=\frac1{q^2}.
\tag{2}
\]

若rho=0，则X恒等于b，直接取 `A=b^-2, N=0` 即可，无需随机化。

## 3. 二阶矩的精确公式

令 `c=gamma/r<1`。对 `m≥n`，iid与截断独立给出

\[
\mathbb E\left[
\frac{1\{N\ge n\}1\{N\ge m\}P_nP_m}{r^{n+m}}
\right]
=c^n\alpha^{m-n}.
\]

因此

\[
\mathbb EA^2=\frac1{b^4}\sum_{n,m\ge0}
(n+1)(m+1)c^{\min(n,m)}\alpha^{|m-n|}.
\]

把对角与两侧分开，并用

`sum(n+1)c^n=(1-c)^-2`、
`sum(n+1)^2c^n=(1+c)/(1-c)^3`，得到

\[
\boxed{\mathbb EA^2=\frac1{b^4}\left[
\frac{1+\alpha}{1-\alpha}\frac{1+c}{(1-c)^3}
+\frac{2\alpha}{(1-\alpha)^2(1-c)^2}
\right].}
\tag{3}
\]

这也是该理想估计器的精确二阶矩，而非只给一个宽界。若仅知道rho，代入 `alpha≤rho,c≤rho²/r` 即得统一上界；两个方向单调可直接从非负双级数看出。当X恒等于a时同时取到这两个上界。

更简单但通常较松的Minkowski界是

\[
\|A\|_2\le\frac1{b^2}
\sum_{n\ge0}(n+1)(\rho/\sqrt r)^n
=\frac1{b^2(1-\rho/\sqrt r)^2}.
\tag{4}
\]

`r>rho²`是只使用a、b时足够的统一L2条件。已知gamma时只需 `r>gamma`，但不能用未经保证的pilot点估计替代gamma上界后宣称严格证书。

### 一个方便的成本/方差选择：r=rho

当 `0<rho<1` 时，选 `r=rho` 合法。利用 `gamma≤rho*alpha` 得 `c≤alpha`，把(3)中的c替换成alpha，得到

\[
\boxed{\mathbb EA^2\le
\frac{1+4\alpha+\alpha^2}{q^4}
\le\frac{1+4\rho+\rho^2}{q^4}<\frac6{q^4}.}
\tag{5}
\]

所以normalizer的相对方差至多 `4rho+rho²<5`。这不意味着最终神经gradient具有同样相对方差；D自身可能高方差、近零均值或不满足L2条件。

期望样本数为

\[
\mathbb EN=\frac r{1-r}.
\tag{6}
\]

以 `kappa=b/a=M/m` 表示条件数，r=rho时 `E N=kappa−1`。仅要求统一L2的最小可行期望成本满足

\[
\mathbb EN>\frac{\rho^2}{1-\rho^2}
=\frac{(\kappa-1)^2}{2\kappa-1}.
\]

靠近这个下界会使(3)中的方差急剧增大。r=rho是有清楚界的方便选择，未被证明是实际gradient方差×成本的最优选择。

若另选 `r>rho`，(1)本身还有确定幅值界

\[
A\le b^{-2}(1-\rho/r)^{-2},
\]

但N仍无确定上界；幅值有界不能替代计算预算有界。

## 4. 独立乘积给出总体梯度

在上述条件下，

\[
G_\theta=-AD,
\qquad
\mathbb E G_\theta=-q^{-2}\nabla q=\nabla H.
\tag{7}
\]

二阶矩满足

\[
\mathbb E\|G_\theta\|^2
=(\mathbb EA^2)(\mathbb E\|D\|^2).
\]

因而r=rho时，其上界为 `(1+4rho+rho²)q^-4 E||D||²`。当 `nabla q` 近0时，gradient相对方差仍可很大；当D没有有限二阶矩时，本normalizer不能补救它。

实现时A作为一阶gradient系数必须 `stop_gradient/detach`。如果 `loss_D` 的一阶导数是D，可用 `-stopgrad(A)*loss_D` 产生(7)。不能再对A本身或随机截断选择反传，否则已不是上述估计器。θ改变会改变A的law并不妨碍(7)逐θ成立；这里要估计的是已推导出的 `-q^-2 q_theta`，不是对随机A再求导。

动作/政策必须先按已声明时序固定。若先用某个A挑选动作，再把被挑中的同一个A乘D，会产生选择条件化偏差。多步递归各节点的adjoint及actor/codec/STOP项仍需独立推导，不能把(7)直接升级为完整root NDU gradient。

## 5. 共享样本的显式反例

令 `X_theta=theta*X0`，其中X0以各半概率取1、2，theta位于 `[3/4,5/4]`。取统一合法界 `a=1/2,b=3`，则所有theta都在所声明域内。theta=1时

\[
q=3/2,\quad D=X0,\quad \mathbb ED=q_\theta=3/2,
\quad \nabla H=-2/3.
\]

若normalizer的第一粒子使用同一个X0，虽A单独无偏且D单独无偏，但二者不独立。此时 `alpha=1/2`、`E[XB]=2/3`，并且

\[
\sum_{n=1}^\infty(n+1)\alpha^{n-1}
=\frac{2-\alpha}{(1-\alpha)^2}=6.
\]

所以对任一合法r，

\[
\mathbb E[AD]=\frac1{9}\left[\frac32+\frac23\cdot6\right]
=\frac{11}{18},
\]

而 `(EA)(ED)=2/3=12/18`。gradient变为 `-11/18`，偏差为 `+1/18`。独立normalizer/D随机流是公式条件，不是可随意省掉的实现偏好。

## 6. 固定K的正估计器及精确尾证书

对在抽样前固定的整数 `K≥0`，定义

\[
A_K=\frac1{b^2}\sum_{n=0}^K(n+1)P_n.
\tag{8}
\]

此式**没有r的inverse-survival权重**。它使用最多K个X，有

\[
\mathbb EA_K=T_K=
\frac1{b^2}\sum_{n=0}^K(n+1)\alpha^n,
\qquad b^{-2}\le A_K\le a^{-2}.
\]

精确尾为

\[
\boxed{R_K=q^{-2}-T_K=
\frac1{b^2}\frac{\alpha^{K+1}[(K+2)-(K+1)\alpha]}
{(1-\alpha)^2}.}
\tag{9}
\]

相对尾为

\[
\varepsilon_K(\alpha)=q^2R_K
=\alpha^{K+1}[(K+2)-(K+1)\alpha].
\]

对 `[0,1)`，

\[
\varepsilon'_K(\alpha)
=(K+1)(K+2)\alpha^K(1-\alpha)\ge0.
\]

因此可在抽样前登记严格uniform证书

\[
\boxed{0\le q^2R_K\le
\rho^{K+1}[(K+2)-(K+1)\rho].}
\tag{10}
\]

这不是根据样本碰巧小而事后缩短的尾界。K可依已固定的prefix预算、域常数及过去资格耗时决定，但不能依本批X或科学结果自适应缩小后继续套用同一公式。

### 独立D时的向量bias

令 `G_K=-A_KD`，且D仍无偏、独立。则

\[
\mathbb EG_K-\nabla H=R_K\nabla q,
\quad
\mathbb EG_K=(1-\varepsilon_K(\alpha))\nabla H.
\tag{11}
\]

单个H的平均gradient方向没有被旋转，只是幅度收缩；其norm bias满足

\[
\|\mathbb EG_K-\nabla H\|
\le\varepsilon_K(\rho)\|\nabla H\|
\le\frac{\varepsilon_K(\rho)}{a^2}
\sqrt{\mathbb E\|D\|^2}.
\tag{12}
\]

若 `ED=nabla q+e_D`，则额外有

\[
\|\mathbb EG_K-\nabla H\|
\le R_K\|\nabla q\|+T_K\|e_D\|.
\]

当objective还含 `nabla i`、`H nabla beta`，或多节点不同归一化因子时，不能再声称整个总gradient仍同向；需将各项bias按真正的adjoint关系传播。

### 固定K估计器确实对应一个明确primitive

在b固定时定义

\[
\widetilde H_K(q)=\frac1b\sum_{n=0}^{K+1}(1-q/b)^n
=\frac{1-\alpha^{K+2}}q.
\]

则 `d Htilde_K/dq=−T_K`，故独立的 `−A_KD` 是这个明确有限多项式objective对θ的无偏gradient；相对于原H则具有(9)–(12)的偏差。其value gap为

\[
H-\widetilde H_K=\alpha^{K+2}/q,
\quad (H-\widetilde H_K)/H\le\rho^{K+2}.
\]

当K=12、rho=.5时，相对value gap至多 `1/16384`，绝对uniform value gap至多 `1/8192`，相对gradient系数bias至多 `15/16384`，三者不能混用。若b随θ变化，primitive还会有b的导数；这里的域上界b必须按接口冻结。

**这个primitive不是常数保持的certainty equivalent，不能作为原harmonic递归NDU的精确替代。** 对确定的 `V=v`，原harmonic值严格等于v，而在 `b=1/m` 下

\[
\widetilde H_K(1/v)
=v\big[1-(1-m/v)^{K+2}\big].
\]

当 `v>m` 且K有限时，该值严格小于v。例如 `v=2,m=1,K=12` 时，得到 `2-1/8192`，不是2。故独立的 `-A_KD` 应明确表述为原目标H的有界偏差gradient，或者这个另行定义、非归一化primitive的无偏gradient。直接把primitive插入每层continuation会改变动态偏好/价值profile，不能仍称为exact recursive harmonic NDU；本节的单层尾证书也没有自动证明多层替换后的总偏差。

### 同样有硬K上限的随机节省版本

如果希望减少平均X数量，可单独注册

\[
A_{r,K}=\frac1{b^2}\sum_{n=0}^{\min(N,K)}
\frac{(n+1)P_n}{r^n}.
\]

它与(8)有相同均值T_K及相同偏差证书，但不再无偏于 `q^-2`。X数量的期望为 `r(1-r^K)/(1-r)`，最大K。给定全部K个X，`E_N[A_(r,K)|X]=A_K`，所以不随机截断的A_K是它对N的Rao–Blackwell化、方差不会更大；两者比较的是成本/方差取舍。

## 7. 为什么硬bounded samples不能普遍精确无偏

这是**未知分布的黑箱抽样模型**中的不可能性，不涵盖已知q的解析oracle。

假定某算法对任何 `[a,b]` 上的未知分布最多用K个样本，可以自适应停止，可以使用与未知分布参数无关的内部随机数R，并且输出可积。限制到Bernoulli子族：X以概率p取b，以概率1−p取a，其中 `a<b`、p未知。

把未使用样本预先补齐到K个，算法输出可写为 `T(X_1,...,X_K,R)`。对每个二进制样本序列先对R取期望，得到与p无关的有限系数。故

\[
\mathbb E_pT=\sum_{x\in\{a,b\}^K}
t_x p^{n_b(x)}(1-p)^{K-n_b(x)},
\]

必是p的次数不超过K的多项式。但目标

\[
[a+(b-a)p]^{-2}
\]

不可能在一个开区间上等于有限次多项式：乘以该非退化二次分母后不可能得到常数1的多项式恒等式。因此没有满足上述接口的、对这个子族都精确无偏的硬K估计器。随机化输出、带负号权重、自适应停止都不会绕开这个次数结论。

如果算法直接获得p或可精确计算q，这个黑箱假设失效，当然可以直接返回 `q^-2`；不能把不可能性夸成所有已知模型都无解。

## 8. 对600秒及真实Hepta执行的含义

无偏方案(1)以有限**期望**样本量换取随机无上限的总工作量。将N硬cap、超时后丢弃/重抽，或只统计成功完成的估计器，一般改变其期望。因耗时可能与输出相关，“只接纳600秒内完成者”的选择偏差不能由几何尾概率自动控制。

固定K方案只保证生成调用数上界。真实wall time还取决于每次调用的资源上界、host调度、codec及持久化开销；没有每次调用的确定上界，就不能仅由K宣称600秒路径级保证。应按现有平台规则记录超时/失败，而不是将它们排除后继续引用无偏结论。

理论上允许所有长N在新声明的durable逻辑任务中完整续算，可以保留随机总成本的无偏目标，但这不等于总预算有确定上界，也不授权绕过当前study的失败prefix规则。本附录不改变当前 temporal protocol。

梯度裁剪也会改变无偏性；可以作为预登记optimizer操作，但应把“裁剪前的理想gradient estimator”与“实际optimizer更新”分别报告。

## 9. 当前候选的便利正值域及最小接口

对于拟议的独立局部资格 `V=1+joint_kernel∈[1,2]`，有 `a=.5,b=1,rho=.5`。选r=.5时，期望normalizer粒子数为1，且

\[
\mathbb EA^2\le3.25/q^4,
\qquad \operatorname{Var}(A)/(\mathbb EA)^2\le2.25.
\]

有限K的uniform相对尾为 `(K+3)/2^(K+2)`：

| K | 最大normalizer粒子数 | uniform相对系数bias上界 |
|---:|---:|---:|
| 8 | 8 | 11/1024 = 1.07421875% |
| 12 | 12 | 15/16384 = .091552734375% |
| 16 | 16 | 19/262144 = .0072479248046875% |

具体接口须绑定prefix、schedule/action、θ hash、critic/V函数id、target/observer、codec、m/M与N或K规则。normalizer、D、N使用独立owned streams；记录每个X、product P_n、权重、term、A、RNG前后身份，以及实际生成/codec/文件/CPU成本。每个normalizer粒子由同一prefix独立重启。

文本Rao–Blackwell化必须计算 `E_text[1/(1+joint_kernel)]`，而不是 `1/(1+E_text joint_kernel)`。模型的全部文本law质量都必须保留；只枚举任务target support不能代表整个decoder分布。若核只依赖target匹配/不匹配，可在证明充分统计量后对这些组精确求和，并与完整decoder支持枚举核对。

局部D的native first-passage path/score、raw Gaussian emission score、CV恒等式、完整文本law、actual media读回仍是另一组gate。此处只说明**若D有效**，normalizer怎样接入；不会把独立系数定理变成完整神经、codec、controller或一般root NDU已经闭合的声明。

## 10. 已实际执行的独立纯数学reference

`harmonic_normalizer_reference.py` 只用Python标准库与Fraction，结果为 `harmonic_normalizer_results.json`，SHA256 `8663799f0532f24e032576107df8e372066ace090283bcce1ef58c1870752acd`。它没有神经、kernel、codec、optimizer、Monte Carlo或随机抽样调用。

无上限随机估计器的EA和EA²没有用截断Monte Carlo冒充精确值。reference独立利用几何law的memoryless递归：

\[
S=1+LS',\qquad T=1+L(S'+T'),
\quad L=C B/r,\quad C\sim\mathrm{Bernoulli}(r),
\]

其中primed pair与L独立。对 `E S,E T,E S²,E ST,E T²` 建立5个线性方程，用有理数Gaussian elimination求解，再与(2)(3)逐项精确比较。6组有理数分布（含端点mixture、退化sharp例、不同域、接近uniform L2阈值）全部相同；另对明确有偏的capped估计器做完整有限树枚举，验证其T_K和尾项。

reference还完成360组精确尾/primitive检查、polynomial导数系数恒等、共享样本 `11/18 vs 2/3` 反例、rho=0直接常数分支、rho趋1尾界失效边界及chosen K12证书。在sharp例 `X=.5,b=1,r=.5` 中，精确得到 `EA=4,EA²=52,relative variance=9/4`。

该reference资格数学恒等与有限加权算法，不资格实际几何RNG的浮点law；没有把某次有限运行解释成随机N算法具有确定总预算。完整命令：

```bash
python harmonic_normalizer_reference.py --output harmonic_normalizer_results.json
```

结果文件create-only；已执行结果不得覆盖。

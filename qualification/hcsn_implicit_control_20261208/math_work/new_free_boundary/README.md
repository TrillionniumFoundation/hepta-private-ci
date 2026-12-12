# 真正由目标导出的内生 reset 自由边界：一个完整可解的神经控制基准

这里构造并解出一个明确的连续时间神经元控制问题。其阈值由无限时域
目标和 intervention 条件共同决定，包含 reset 与 refractory；它不再只是
一个可学习阈值或原金融 default 边界的重命名。

**本轮具体结果：**可解 QVI、两种参数区域、正确 Lambert-W 分支、全局
verification、事件通道与最优价值的包络关系、边界梯度，以及从目标边界
直接反解 reset cost 的编译式。`model.py` 是该闭式解，`oracle.py` 用独立
continuous killed-Brownian kernel 和 first-passage 积分定价，`qualify.py`
记录 48 个合同的数值验证。它提供严格的最小模型，供后续更复杂的 Hepta
局部目标和全网 NDU 对照。

## 1. 声明的神经目标、状态与 refractory 约定

active 状态采用实际物理坐标 \(X\in\mathbb R\)，满足

\[
dX_t=\mu\,dt+\sigma\,dW_t,\qquad \sigma>0.
\]

神经元在 active 时取得 running reward \(qX_t\)，其中 \(q>0\)。每次
触发 reset 立即支付净成本 \(c>0\)，随后进入长度 \(\tau\geq0\) 的
refractory；期间 reward 为零，结束时从**固定物理状态** \(a\) 恢复。
这与将 reset 点固定在 boundary 相对坐标的模型不同。

对折现率 \(r>0\)，优化

\[
U(x)=\sup_\pi\mathbb E_x\left[
\int_0^\infty e^{-rt}qX_t\,\mathbf 1_{\mathrm{active}}dt
-c\sum_n e^{-rT_n}\right].
\]

\(T_n\) 是仅能在 active 时选取的非预知 intervention 时刻。refractory
期间不允许再次 intervention。\(\tau=0\) 时采用无有限时间聚集的
admissible policies；正成本使无限次同时 reset 的目标为负无穷，无法
优于所构造的策略。模型没有额外的永久退出动作。

设 \(\delta=e^{-r\tau}\)。active intervention 算子为

\[
\mathcal MU=-c+\delta U(a),
\]

refractory 尚余 \(s\in[0,\tau]\) 时的价值为
\(V_{\mathrm{ref}}(s)=e^{-rs}U(a)\)。因此成本在进入 refractory 时
支付一次，后续等待及恢复价值没有隐含的额外 tick。

完整 active QVI 为

\[
\boxed{\max\{\mathcal LU-rU+qx,\;\mathcal MU-U\}=0,
\qquad \mathcal L=\mu\partial_x+\tfrac12\sigma^2\partial_{xx}.}
\]

这是此处定义的新神经 reward/reset 问题。原 He–Xiong 金融模型在 default
终止，而这里的 repeated intervention 需要上述新条件。原论文的公式
不能不加修改地作为这个生命周期价值。

## 2. 两种参数区域及闭式自由边界

定义正根、等待折现和一个稳定的偏移量

\[
\kappa=\frac{\mu+\sqrt{\mu^2+2r\sigma^2}}{\sigma^2}>0,
\qquad
h_0=\frac\mu r+\frac1\kappa=\frac{\sigma^2\kappa}{2r}>0.
\]

它满足 \(\frac12\sigma^2\kappa^2-\mu\kappa-r=0\)。数值实现对负
\(\mu\) 用等价的 \(2r/(\sqrt{\mu^2+2r\sigma^2}-\mu)\)，避免消差。
再定义

\[
B=(1-\delta)(a+h_0)+\frac{rc}{q}.
\]

### 区域一：\(B>0\)，恢复后有正 active gap

唯一正 gap \(g=a-b>0\) 满足

\[
g+\frac\delta\kappa(e^{-\kappa g}-1)=B.
\tag{1}
\]

左端在 \(g>0\) 的导数为 \(1-\delta e^{-\kappa g}>0\)，起点为零且
无界增长，因此正解存在且唯一。设 \(s=\delta+\kappa B\)，则

\[
\boxed{g=\frac{s+W_0(-\delta e^{-s})}{\kappa},\qquad b=a-g.}
\tag{2}
\]

\(W_0\) 是实数主分支。由于 \(s>\delta\) 且
\(\log\delta-\delta\leq-1\)，其自变量位于 \((-e^{-1},0)\)。主分支
产生唯一正 gap；另一个实分支 \(W_{-1}\leq-1\) 满足
\(\kappa g=\log\delta-\log(-W_{-1})\leq0\)，不属于本区域。

当 \(\tau=0\) 时 \(B=rc/q>0\)，所以正成本合同必在此区域。
\(a\geq0\) 时，任何正成本也在此区域。

### 区域二：\(B\leq0\)，恢复即进入 stopping region

这个区域要求 \(\tau>0\)。最优策略在 refractory 结束时从 \(a\) 恢复，
随即再次 reset。两次事件相隔 \(\tau>0\)，所以不是 Zeno 行为。设

\[
\boxed{I=-\frac c{1-\delta},\qquad
b=-\frac{rc}{q(1-\delta)}-h_0.}
\tag{3}
\]

有 \(b-a=-B/(1-\delta)\geq0\)，并且
\(-c+\delta I=I\)。这是真实的最优循环停用区域，不能删去后继续声称
所有正参数都对应正 active gap。

两区域在 \(B=0\) 处有 \(b=a\)，边界及本文给出的成本、reset-level
一阶导数相接。浮点运算可能把精确交点分类为极小正 gap；数值结果同时
保存 gap 和 residual，而不只保存字符串分支名。

## 3. 价值、continuation obstacle 与 smooth fit

两区域都定义

\[
I=\frac q r(b+h_0),\qquad y=(x-b)_+.
\]

完整 active 最优价值为

\[
\boxed{U(x)=I+\frac q{r\kappa}
\left[\kappa y+e^{-\kappa y}-1\right].}
\tag{4}
\]

对 \(x>b\)，它也可写成

\[
U(x)=\frac q r x+\frac{q\mu}{r^2}
+\frac q{r\kappa}e^{-\kappa(x-b)}.
\]

定义 Call-like **continuation advantage**

\[
C(x)=U(x)-\mathcal MU=U(x)-I.
\]

由 \(z+e^{-z}-1\geq0\) 对 \(z\geq0\) 成立，得到
\(C\geq0\)、\(C=0\) 当且仅当 \(x\leq b\)。该 \(C\) 的非负性不
要求净价值 \(U\) 非负；running reward \(qx\) 可以为负。

在 active continuation 区

\[
U_x=\frac q r(1-e^{-\kappa(x-b)}),\qquad
U_{xx}=\frac{q\kappa}{r}e^{-\kappa(x-b)}.
\]

所以 \(U(b)=I=-c+\delta U(a)\)，且
\(U_x(b-)=U_x(b+)=0\)。\(U\) 与 \(C\) 是 \(C^1\)、分片 \(C^2\)。

将上述式子代入 continuation 区，利用 \(\kappa\) 的根方程可得
\(\mathcal LU-rU+qx=0\)。在 stopping 区 \(U=I\)，故

\[
\mathcal LU-rU+qx=q(x-b)-qh_0
\leq-\frac{q\sigma^2\kappa}{2r}<0.
\]

同时 intervention residual 为 \(\mathcal MU-U=-C\leq0\)，在
stopping 区等于零。因此 QVI、obstacle、value matching 和 smooth fit
都被逐项验证。

## 4. 为什么这是对全部 admissible 策略的最优解

仅有 smooth fit 不能保证最优。本解还有如下 verification。

首先 \(U\) 有至多线性增长且有下界；\(U_x\) 有界。对任意 admissible
reset 策略，在 active 段内，当前状态可以写为初始值或 \(a\) 加上
最后一次释放之后的 Brownian 增量。因此统一有

\[
X_t^+\leq |x|+|a|+|\mu|t+2\sigma\sup_{s\leq t}|W_s|.
\]

这给出 \(\mathbb E X_t^+=O(1+t+\sqrt t)\)，故折现 terminal value 的
绝对期望趋于零。refractory value 本身有界，具有相同结论。

其次，\(U\) 的左右一阶导数在 \(b\) 相同。分片 \(C^2\) 的广义
Itô 公式因此没有导数跳跃所产生的 local-time 项。由
\(\mathcal LU-rU\leq-qx\)，每个 active 段的 discounted value 加
已收 running reward 是超鞅；每次 intervention 又有
\(U(X_{T_n-})\geq-c+e^{-r\tau}U(a)\)。求和、局部化并令 horizon
趋于无穷，得到任意 admissible 策略的目标不超过 \(U(x)\)。无限
discounted intervention cost 的策略目标为负无穷，也不能优于它。

最后，首次到达 \(b\) 时 reset 的策略只在 obstacle 等号处干预，其
active 轨迹全部位于 continuation 等号区。由上面的 transversality，
超鞅论证对该策略处处取等号，因此它达到 \(U(x)\)。在区域二，
恢复点位于 stopping 区，每个 refractory 结束后再干预同样取等号。

这证明的是所声明的单神经元连续控制目标的全局最优性，包含非阈值
admissible 策略作为比较对象。它没有将神经网络全部未来输入或多模态
任务的未知 reward 假设为已解。

## 5. 两条通道由同一目标联系起来

令

\[
H_b(x)=e^{-\kappa(x-b)_+},\qquad
d=1-\delta H_b(a)>0.
\]

最优策略下的折现事件总数是

\[
\boxed{J(x)=\mathbb E_x\sum_n e^{-rT_n}
=\frac{H_b(x)}{1-\delta H_b(a)}.}
\tag{5}
\]

这是 first-passage 与 reset renewal 的直接结果，包含之后所有事件。
\(J\) 可大于一；\(H_b\) 是折现 first-hit transform，它们都不应叫作
普通 European put。

两条价值与目标参数的关系比任选两个激活函数更强：

\[
\boxed{\frac{\partial U(x)}{\partial c}=-J(x).}
\tag{6}
\]

一方面它是最优控制的包络含义：增加单位 event cost，最优价值的一阶
损失就是折现事件数。另一方面，将后面的 \(b_c\) 直接代入 (4) 即可
独立证明。设 \(R\) 是未乘 \(q\) 的折现 active-state occupation，
则

\[
U=qR-cJ,\qquad R=\frac{U+cJ}{q},\qquad U_q=R.
\]

\(R\) 可以为负，不能把它叫作非负 call value。

**必须保留的可微性区别：**\(C\) 是 \(C^1\)，而真实事件通道 \(J\)
只有连续。它在边界左导数为零、右导数为
\(-\kappa/d\)。原用户设想的两条独立通道自动具有相同 smooth-pasting
性质，在这个完整 reset 模型中也不成立。\(qR-cJ\) 的导数抵消产生
最优净价值的 smooth fit。

如果网络对正则 population density 积分 \(C,J\)，连续函数在 moving
boundary 上的 value jump 为零，积分梯度可以合法地由分片导数构成；
有恰好位于边界的原子质量时仍需单独说明方向导数。这是采用完整概率流
及其真实 adjoint 的理由。

## 6. 边界梯度和直接 cost 编译

两区域统一有

\[
\boxed{b_c=-\frac r{q[1-\delta H_b(a)]},\qquad
b_q=\frac{rc}{q^2[1-\delta H_b(a)]}.}
\]

在正 gap 区

\[
b_a=\frac{\delta[1-H_b(a)]}{1-\delta H_b(a)},
\]

在释放即 stopping 区 \(b_a=0\)。两式在 \(a=b\) 相接。

给定目标边界 \(\widehat b<a\)，\(\widehat g=a-\widehat b\)，可以
直接写入唯一 compatible cost

\[
\boxed{
\widehat c=\frac q r\left[
\widehat g+\frac\delta\kappa(e^{-\kappa\widehat g}-1)
-(1-\delta)(a+h_0)\right].}
\tag{7}
\]

只有 \(\widehat c>0\) 属于声明模型。对 \(\widehat b\geq a\) 且
\(\tau>0\)，另一分支是

\[
\widehat c=-(1-\delta)\frac q r(\widehat b+h_0)>0.
\]

这允许从已给定的最优边界 target 直接编译一个真正改变内部触发策略
的参数，并由 QVI 重验。它没有自动提供 target boundary、reward
或跨 context 共享参数；这些仍由任务学习决定。

当 \(\tau=0,c\downarrow0\)，式 (1) 给出

\[
g\sim\sqrt{\frac{2rc}{q\kappa}},\qquad |b_c|\asymp c^{-1/2}.
\]

所以即使 value smooth-fit 完全成立，边界梯度仍可病态。本次
\(c=10^{-14}\) 的例子有 \(g=7.98977\times10^{-8}\)、
\(b_c=-3.99489\times10^6\)。删除 spike step function 本身不会消除
这种条件数问题。正 gap、正成本或正 refractory 的具体域约束需要进入
实际网络参数化。

## 7. 独立连续过程核验

`oracle.py` 不调用 Lambert-W、最优边界代码或其导数。它对任意指定
threshold policy 从两条独立积分计算：

1. Brownian first-hit density 的折现积分；
2. absorbing-image Gaussian kernel 的存活一阶矩，对时间再积分以取得
   单周期 running reward。

随后用真实 deterministic delay 组成 renewal value。该 oracle 没有
离散 time step、finite-grid transition 或 surrogate spike。

| 预先声明的检验 | 结果 |
|---|---:|
| 合同数 | 48：32 正 gap，16 释放即 stopping |
| 独立连续积分初态 | 144 |
| 边界/包络敏感度检查 | 288 |
| 竞争 threshold policies | 144 |
| QVI 最大 residual | 1.7764e−15 |
| reset condition 最大误差 | 1.7764e−15 |
| 独立 continuous oracle 最大误差 | 5.6026e−12 |
| 边界梯度最大有限差分误差 | 7.0124e−9 |
| 价值包络导数最大有限差分误差 | 3.7204e−8 |
| cost→boundary→cost 最大误差 | 3.3307e−16 |
| 竞争策略超过候选的最大数值差 | 2.6645e−15 |

数值检验包括 branch junction 和近零成本病态例。全局最优性来自上面的
verification，不来自有限竞争策略样本。该脚本 CPU wall time 为 .63 秒；
它不属于神经网络任务训练或同质量加速实验。

## 8. 持续发放条件与目标频率的无 BP 内部参数编译

折现 QVI 的可解性不意味着每个参数组合都持续发放。正 gap 区的长期
renewal 行为取决于漂移：

- \(\mu<0\)：平均 active first-passage 时间为 \(g/(-\mu)\)，长期事件率
  \(\nu=1/(\tau+g/(-\mu))>0\)。
- \(\mu=0\)：虽然单周期几乎必然命中边界，平均 first-passage 时间为
  无穷，长期每单位时间事件率为零。
- \(\mu>0\)：每周期有不再命中的正概率；重复周期最终逃逸，长期事件率
  为零。

释放即 stopping 区的事件间隔固定为 \(\tau\)，事件率为 \(1/\tau\)。
其神经语义与有 active 演化的 tonic 模式不同。

`rate_compiler.py` 提供负漂移、正 gap 的直接内部参数编辑：给定目标
\(\widehat\nu>0\)，先计算

\[
\widehat g=(-\mu)(\widehat\nu^{-1}-\tau),
\qquad \widehat b=a-\widehat g,
\]

然后用 (7) 直接写入 compatible \(\widehat c\)。要求正 gap、正成本，
并低于 refractory 频率上限；源码对不可行 target 明确拒绝。这条链
改变神经元内部最优触发策略，不是只修改输出 head，也无需梯度训练。
任务应当要求什么频率仍须外部目标确定。

本轮对 24 个 target contracts 从统一旧成本 .8 直接改写成本。独立
oracle 对 \(t\) 乘 first-passage density 的连续积分求平均周期，最大
目标频率误差为 `4.88498e−15`，最大目标边界误差为 `2.22045e−16`。
`RATE_RESULTS.json` 同时保存零/正漂移、不满足 refractory 上限及需
非正成本的拒绝实例。该结果是受约束 intrinsic-parameter 编译，不是
全网无 BP 表示学习的性能实验。

## 9. 对 Hepta Continuous Spiking Network 的直接启示

这一基准给出了实际可实现的路径：encoder 提供满足约束的局部目标和
过程参数，解析 QVI 层计算内生 boundary，再以完整 population law
传播连续 boundary/event flow，并将 \(C\)、\(J\) 及边界敏感度用于
真实梯度或已知 target 下的参数编译。它把“内生”明确为 reward 与
intervention 的最优性，而非仅仅把 \(b\) 写成某个可微函数。

任意状态依赖 drift、任意多模态 reward、持续变动的输入、跨细胞反馈
与共同 NDU 会改变 QVI 的状态空间和方程；本基准可用来检验近似控制器，
不提供这些情形仍有同一 Lambert-W 解的理由。下一步应将这里的最优
boundary/value 对照接入实际 reset law，并逐项量化新增任务收益与求解成本。

复现：在本目录执行 `python qualify.py`。现有 `RESULTS.json` 受到防覆盖
保护；新实验需使用独立结果目录。依赖为 NumPy、SciPy 和 mpmath。

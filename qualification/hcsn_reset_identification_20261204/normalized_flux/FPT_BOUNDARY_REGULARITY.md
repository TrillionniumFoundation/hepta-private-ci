# 首达概率跨 default wall 的正则性边界

本附录是解析推导，没有增加数值实验，也不修改已封存 indexed moving-price/FPT oracle 的正安全余量网格或门槛。

## 1. 正余量内的解析性

固定 T>0、σ>0，relative diffusion 为 X_t=x+μt+σW_t，首次到达 0 的事件概率为
\[
F(x,T;\mu,\sigma)=
\Phi\!\left(\frac{-x-\mu T}{\sigma\sqrt T}\right)
+e^{-2\mu x/\sigma^2}
\Phi\!\left(\frac{-x+\mu T}{\sigma\sqrt T}\right),\qquad x>0.
\]
它在 x>0、T>0、σ>0 的参数域中解析。该结论只涉及这个 constant-coefficient、无上反射的首达合同。

若已经触壁/越壁代表立即 default，则自然延拓为
\[
\overline F(x,T)=1,\qquad x\le0.
\]
x↓0 时两个 Gaussian CDF 相加为 1，因此该延拓连续。

## 2. 右导数严格不为零

令
\[
a=\frac{\mu\sqrt T}{\sigma}.
\]
使用
\[
e^{-2\mu x/\sigma^2}\varphi\!\left(\frac{-x+\mu T}{\sigma\sqrt T}\right)
=\varphi\!\left(\frac{-x-\mu T}{\sigma\sqrt T}\right),
\]
可得
\[
F_x(x,T)
=-\frac{2}{\sigma\sqrt T}
 \varphi\!\left(\frac{-x-\mu T}{\sigma\sqrt T}\right)
-\frac{2\mu}{\sigma^2}e^{-2\mu x/\sigma^2}
 \Phi\!\left(\frac{-x+\mu T}{\sigma\sqrt T}\right).
\]
因而
\[
F_x(0+,T)
=-\frac{2[\varphi(a)+a\Phi(a)]}{\sigma\sqrt T}<0.
\]
严格不等号来自
\[
\varphi(a)+a\Phi(a)
=\int_{-a}^{\infty}(z+a)\varphi(z)\,dz>0
\]
对每个有限 a 都成立。左侧常值延拓的导数却为 0。因此在任何有限 μ、T>0、σ>0 下，这个自然 default-probability 延拓都是 C⁰、非 C¹。

进一步，固定 μ、σ 而 T↓0 时，
\[
F_x(0+,T)
=-\frac{\sqrt{2/\pi}}{\sigma\sqrt T}
-\frac{\mu}{\sigma^2}+O(\sqrt T).
\]
短时极限的空间梯度不具有与 T 无关的统一有限界。它与 fixed-margin 的边界速度导数界 |∂cF|≤sqrt(T)/(2σ) 不矛盾：二者是不同变量的导数。

## 3. 对双通道与 BP 的准确含义

原股权最优停止的 value matching 与 smooth pasting 约束的是 equity value。满足 E(B)=0、E_V(B+)=0 的股权价值，可在适当原模型正则条件下与 stopping 区域的零值作 C¹ 延拓。default-event CDF 是另一个函数，不自动继承该 derivative matching；上式已给出反例。

这不禁止一般 BP 或自动微分。类似 ReLU，连续的分段光滑算子可在可微点使用普通导数，在 kink 处采用事先声明的单侧/广义梯度约定。那种实现不能被描述为边界处存在唯一经典导数，也不能把 event-CDF 的 kink 当成 equity 的 smooth fit 已经消掉。

有三种不同的建模合同需要分清：

- 仅用 x>0、T>0、σ>0 内的解析事件算子时，可对参数采用通常的链式求导。若明确要求留在 continuation 域，例如 x=ε+softplus(s)、ε>0，那是额外的参数化合同，并未覆盖有限 s 下的真实 x=0 边界点。
- 在真实路径上，absorbing hit、reset 与 refractory 仍然定义 spike 事件。连续的概率输出并不把样本路径事件改成不存在，也不提供逐路径首达时刻的无条件导数。
- 本研究已提出的 normalized drift-input stationary kernel 以及完整 active-density / refractory-age law 训练合同，不需要把输入 margin 的这个常值延拓当作全域 C¹ 激活。前者的输入是 drift 的无量纲参数；后者对合适固定初态/可微 law 的 drift 依赖求导，仍须保留其噪声、反馈与初态条件。

## 4. 对当前资格检查的范围

已封存 indexed oracle 全部首达 fixtures 使用 x∈{.08,.3,.7}、T∈{.25,1,2}、σ=.23，且固定 V₀ 的微扰若越过 stopping wall 会判真实失败。因此本附录不改变该轮合法的正余量解析与链式求导检查。它排除的是“equity smooth-pasting 已证明 default-probability channel 全域 C¹”的额外跳步。

原金融合同见 [He–Xiong 2012 作者正式论文](https://www.princeton.edu/~wxiong/papers/rollover.pdf)，[Journal of Finance DOI](https://doi.org/10.1111/j.1540-6261.2012.01721.x)。本附录的 C⁰/非 C¹ 结论由上面的显式首达公式直接证明；未将其作为原论文声称的神经网络结论。

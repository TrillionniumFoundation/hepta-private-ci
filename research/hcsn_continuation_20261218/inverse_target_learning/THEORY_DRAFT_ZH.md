# 从标签到 HCSN encoder 的解析逆目标编辑（草案）

状态：理论和实验设计，尚无本模块科学执行。本文把已发布的
[四通道逆结构](../affine_identification/THEORY_ZH.md)用于一个受限的标签监督
encoder。算法由解析逆结构、一维单调求根、SVD/最小二乘及 forward 验收组成，
不用 BP。P 风险反解使用 Brent 求根；不能把整个流程称为有限次基本运算的纯闭式。

## 1. 与既有仓库工作及文献的关系

已检索当前本地研究树的 target propagation、目标传播、inverse target、标签目标、
伪逆、满列秩与受保护编辑相关内容，并阅读以下邻近模块。这是对当前已同步研究树
的去重检查，不是对未同步历史或全网文献的完备性证明。

| 已有工作 | 已有输入及结论 | 本模块增加的环节 |
|---|---|---|
| [固定 C1 风险 margin 编辑](../../hcsn_moving_boundary_20261218/c1_margin_edit/THEORY_ZH.md) | 已知风险目标和固定曲线，反解 margin 后保护编辑 | 由类别标签构造四维 raw 目标；encoder 的物理参数映射随更新改变 |
| [控制器辨识](../controller_learning/THEORY_ZH.md) | 已知物理量、初态、输入与边界历史，反演观测增量并回归控制器 | 不使用教师隐藏轨迹或控制器参数；学习依据只有输入及标签 |
| [权重编辑更新](../WEIGHT_EDITING_UPDATE_ZH.md) | 给定键和目标后的投影、伪逆与可行性条件 | 把明确的 CE 下降目标接到 HCSN 可逆特征，保留原来的容量限制 |

目标传播不是本模块的新发明。Meulemans 等研究了 TP 与 Gauss–Newton 的关系，
以及非可逆网络中 DTP 的局限；其典型层内更新仍使用局部损失梯度。[1]
Ernoult 等提出反馈权重训练方法，使 DTP 在其条件下逼近 BP；这不是无条件的全网络
精确逆。[2] Taylor 等已研究通过交替子问题训练而不使用梯度下降，不能把“用线性
求解更新权重”本身作为新颖性。[3] Ishikawa 等分析了 PC/TP 的宽度参数化与局部
学习稳定性；有限样本代数可行性并不回答这些尺度和优化问题。[4]

这里的具体贡献范围是：**在给定 HCSN 可逆子域和有限样本容量条件下，从真实类别
标签构造能改变 encoder 权重且降低训练 CE 的目标，并给出保护约束和失败判据。**
它是已有目标传播/局部学习思路的解析单元实例，不是一般深层 TP 或 LLM 训练结论。

## 2. 原始四通道的可逆域

固定零相对漂移、已知 T>0、重置距离 x_r>0，初始物理态为点质量。令

\[
\mathcal D=\{(x,\sigma,r,\kappa):x,\sigma,\kappa>0,\ T/2<r<T\}.
\]

记 u=x/σ、d=x_r/σ、s=T−r、w=u/√T、v=(u+d)/√s，φ 为标准正态密度。
只有前两次事件可以进入窗口，原始特征为

\[
F(\theta)=(C,P,M,J),\quad C=\kappa x^2,
\quad P=g(w)=(1-w^2)\operatorname{erfc}(w/\sqrt2)+2w\phi(w),
\]
\[
M=\operatorname{erfc}(w/\sqrt2)+\operatorname{erfc}(v/\sqrt2),\qquad
J=\frac{w\phi(w)}T+\frac{v\phi(v)}s.
\]

J 是窗口终端强度；本模块使用 J，未乘 T。g'(w)=−2w erfc(w/√2)<0。
P 唯一确定 w；再令 q=M−erfc(w/√2)、j=J−wφ(w)/T，得到

\[
v=\sqrt2\operatorname{erfc}^{-1}(q),\quad
s=v\phi(v)/j,\quad d=v\sqrt s-u,
\quad \sigma=x_r/d,\quad x=u\sigma,\quad r=T-s,\quad\kappa=C/x^2.
\]

可行性要求 C>0、0<P<1、0<q<1、j>0、0<s<T/2、d>0。这些条件和代回验证
给出全局唯一逆；不是仅凭局部隐函数定理宣称全局可逆。已发布推导同时给出

\[
\det DF=-x^2P_u\,\frac{2v\phi(v)^2}{s^{5/2}}\,\frac{x_r}{\sigma^3}>0,
\qquad P_u=-\frac{2u}{T}\operatorname{erfc}(u/\sqrt{2T}).
\]

因此 F 在 D 上是到其开像的光滑一一映射。接触端、稀有第二事件和浮点残差消去会
导致逆病态；行列式非零不提供全域统一稳定性。实现继续使用已有 inverse.py 的
w≤12、第二事件残差精度门，并额外检查恢复参数严格处于本模块盒内；不裁剪目标。

## 3. 可逆特征 encoder 与固定读出

有 p 个群体，m=4p。选开盒 Ω⊂D，并以每坐标 logistic 映射

\[
\psi_j(z)=l_j+(h_j-l_j)\operatorname{sigmoid}(z),\qquad
\psi_j^{-1}(\theta)=\log\frac{\theta-l_j}{h_j-\theta}
\]

把 R⁴ 光滑一一映射到 Ω。按群体分块定义 G=F∘ψ：Rᵐ→O，其中 O 是开集。
输入列为 X=[x₁,…,xₙ]∈R^(d×n)，encoder A∈R^(m×d)，标签 y_i∈{1,…,c}，

\[
Z=AX,\quad Y=G(Z),\quad L=BY+b\mathbf1^T,
\qquad B\in\mathbb R^{c\times m},\quad\operatorname{rank}B=c.
\]

G 按样本列作用。B、b 保持固定。本模型没有 LayerNorm，也不观察教师隐藏状态。
它只用标签来定义下一节的目标；F 的值在当前模型内计算，不是额外监督。

## 4. 从标签产生严格下降目标

令 E_y 的第 i 列为 e_{y_i}，选择 η>0，定义

\[
Y'=Y+\eta B^\dagger E_y,\qquad L'=L+\eta E_y.
\]

满行秩给 BB†=I，所以 BY'+b1ᵀ=L'。有限 logits、c≥2 时，单样本交叉熵为

\[
\ell_i(L')=\log\left(1+e^{-\eta}
\sum_{c\ne y_i}e^{L_{ci}-L_{y_i i}}\right)<\ell_i(L).
\]

这不是调用反向传播得到输出梯度；增加正确类 logit 本身就是可验证的下降方向。
由于样本数有限、每列 Y_i 位于开像 O 内，存在 η₀>0，使 0<η<η₀ 时所有
Y'_i 仍在 O。于是可以逐群体求逆得到 Z'=G⁻¹(Y')，并定义 ΔZ=Z'−AX。

该存在性是点态的。它没有给所有训练状态统一的 η₀，也没有说明一组大步长必定
可行。数值实现对预定 η 网格逐一检查逆像、矩阵兼容性和实际 CE，保存全部失败。

### 4.1 等范数读出：类别数可以大于 raw 宽度

还可不用 B 满行秩。设 B 的行向量 b_j 都有同一范数 s>0，且两两不同，改取

\[
Y'_i=Y_i+\eta b_{y_i}^{T}/s^2.
\]

正确类 logit 增加 η，其余类增加 ηρ_{jy}，其中 ρ_{jy}=b_j·b_y/s²<1。
严格不等号来自 Cauchy–Schwarz 的取等条件：同范数下只有相同行会有 ρ=1。
因而每个正确类相对其他类的 margin 都增加 η(1−ρ_{jy})，且

\[
\ell_i(L')=\log\left(1+\sum_{j\ne y_i}
\exp[L_{ji}-L_{y_i i}-\eta(1-\rho_{jy_i})]\right)<\ell_i(L).
\]

G 开像中的小步存在性、下文的 latent 逆解、保护和残差证明不变。B 可以是
32×16 而 rank(B)≤16，故此路线不被“类别数大于 raw 宽度”直接排除。它不需 B†，
并不满足所有其他 logit 不变；数值验收必须使用实际的 B(Y'−Y) 作为理想增量。

若某两行相同，无法严格改善它们之间的 margin；两行越近，1−ρ 越小，下降可能
越慢。高类别数、近邻类别几何、raw 像的有限范围和共享 encoder 容量仍是限制。
这里不把等范数读出或类别原型方向本身称为新发明。

## 5. 满列秩输入的精确 encoder 更新

若 rank(X)=n，则

\[
\boxed{\Delta A=\Delta Z X^\dagger},\qquad (A+\Delta A)X=Z'.
\]

证明由 X†X=I 直接得到；所有满足 ΔAX=ΔZ 的解中，这是唯一最小 Frobenius
范数解。更新后每个训练样本的 raw 目标和理想 logits 都精确实现，故所有样本 CE
严格下降。一般 ΔZ≠0，因而 encoder 实际改变；并非只解读出权重。

在精确算术下，固定满列秩 X 时，每个有限参数状态都存在可行的小步 η。无穷的
几何回退网格最终能找到一步；有限 FP64 网格可能拒绝、饱和或停滞，必须如实报告。
有限步下降本身不证明得到最大间隔、得到最优泛化或总成本优于 BP。本轮物理盒的
闭包仍严格位于正参数、r<T 的域，故 raw 特征有界；固定有限 B、b 后，所有
正确类相对其他类的 logit margin 有一个有限共同上界 D_max。因此
CE≥log(1+(c−1)exp(−D_max))>0，这个固定模型实际上不能令 CE 趋零。允许改变
读出尺度是另一模型，不是本轮算法悄悄具有的能力。

## 6. 受保护子空间及必要充分条件

给定正交列 Q∈R^(d×q)，令 P=I−QQᵀ、S=PX，要求 ΔAQ=0。任何受保护更新
满足 ΔA=ΔAP，故训练约束等价于 ΔAS=ΔZ。它可行当且仅当

\[
\boxed{\Delta Z=\Delta ZS^\dagger S}.
\]

可行时唯一最小 Frobenius 范数更新是

\[
\boxed{\Delta A=\Delta ZS^\dagger}.
\]

S 的列空间与 Q 正交，所以 S†Q=0，更新确实保护 Q。又因 S†X=S†S，给出的
解实现 ΔAX=ΔZ。其余可行解与最小范数解的行空间部分正交，故不能有更小范数。
若 S 满列秩，兼容性自动成立；必要的维数条件为 n≤d−q。这个维数条件针对
任意目标的满列秩充分路线；秩不足时，特别兼容的 ΔZ 仍可能可行。

固定 B、b 和 G 后，ΔAQ=0 保护整个 span(Q) 上的函数值。它不保证未知旧数据
落在该空间内，也不保护更换 B、b、物理核或输入预处理后的函数。

## 7. 不满秩时的残差和下降充分条件

若仍取最小二乘更新 ΔA=ΔZS†，实际 latent 为 Z'+E_Z，其中

\[
E_Z=\Delta Z(S^\dagger S-I).
\]

设 G 在第 i 列从 Z'_i 到 Z'_i+e_i 的线段上 Lipschitz 常数为 K_i，则 logit
误差不超过 ||B||₂ K_i ||e_i||₂。CE 对 logits 全局 √2-Lipschitz，因为
梯度 softmax(L)−e_y 的二范数至多 √2。故实际单样本下降的充分条件为

\[
\ell_i(L)-\ell_i(L')>\sqrt2\,\|B\|_2 K_i\|e_i\|_2.
\]

平均 CE 的一项充分条件是理想平均下降大于
√(2/n)||B||₂ K_max ||E_Z||_F。紧线段上存在有限 K_i，但若不给可验证数值上界，
就不能把这个式子当作自动数值保证。本轮原型使用实际 forward CE 验收；不把局部
导数值冒充整条线段的 Lipschitz 上界。

η 缩小时，理想下降和投影残差都可能是 O(η)，相对障碍未必消失。把正则化后的
近似解称为精确解、或用固定绝对容差让极小目标“通过”，都会掩盖这个问题。

## 8. 两个结构性拒绝对照

**重复输入、冲突标签。** 若 x₀=x₁ 且 y₀≠y₁，初始 raw 特征相同。对 η>0，
B†e_{y₀}≠B†e_{y₁}，因为 B† 在 Rᶜ 上单射。因此两个目标 raw 值不同，G 的
单射性进一步给出不同 latent 目标；同一线性 encoder 无法同时实现它们。

**保护碰撞。** 若 x₀∈span(Q)，其 latent 在保护约束下不变；而 ηB†e_{y₀}≠0
要求它的 raw 特征改变。因此目标不可行。这一失败来自保护约束，而不是求根速度。

原型保留数值秩、相对行空间残差、求逆失败及全部 η 候选，不在失败后放宽容差、
改变标签或加正则化冒充精确实现。最后一项候选仍失败即记录 stall，未执行的剩余
更新步不重复生成相同工作。

## 9. 实验边界与完整成本

拟定主实验为 d=32、n=12、四群体/16 latent、三类、保护秩 8；另加 32 类的
normalized_overcomplete case，B 每行独立 Gaussian 后归一化为范数 20，使用
§4.1 的方向，且不加保护。三 seed、每 case 最多八次更新，共十五 case；另有
128 个独立同分布 heldout 样本，仅最后评价。三类 case 固定 B 为 20 倍正交行，
b 抵消中心 raw 特征。线性标签教师只存在于数据构造器，优化器收到 X 和标签，
没有教师权重、隐藏态、目标物理参数或 heldout 标签。

上述小样本条件适合检验一个有限容量的构造，不是数据规模优势。若把大训练集
切成小批单独精确编辑，后来编辑通常会改变旧批；保护空间随之增长，最终可能
耗尽 d−q 容量。深层网络中的键也会随前层更新改变，本定理不能直接逐层拼接。

成本包括数据和标签构造、B 与 S 的 SVD、输入投影、当前 forward、所有候选的
raw 目标构造、全部群体逆调用、一维求根及失败、矩阵更新、验收 forward、保存
和最后 heldout。除了墙钟总时，按实际调用计数；失败候选的时间不会删掉。
本轮不制造未经同质量/同保护目标验证的 BP 时间比较。

本模型不等于已经冻结的 HAR 模型：后者使用 LayerNorm，且 r 域含 r<T/2。
原始四通道的逆不能绕过 LayerNorm 的共同平移歧义，也不能从标签辨识唯一物理真值。
训练目标只选取能降低 CE 的一种表征，并没有证明它具有真实神经生理参数含义。

## 参考文献

1. Meulemans et al. (NeurIPS 2020), [A Theoretical Framework for Target Propagation](https://proceedings.neurips.cc/paper/2020/hash/e7a425c6ece20cbc9056f98699b53c6f-Abstract.html).
2. Ernoult et al. (ICML 2022), [Towards Scaling Difference Target Propagation by Learning Backprop Targets](https://proceedings.mlr.press/v162/ernoult22a.html).
3. Taylor et al. (ICML 2016), [Training Neural Networks Without Gradients: A Scalable ADMM Approach](https://proceedings.mlr.press/v48/taylor16.html).
4. Ishikawa et al. (ICLR 2025), [Local Loss Optimization in the Infinite Width: Stable Parameterization of Predictive Coding Networks and Target Propagation](https://proceedings.iclr.cc/paper_files/paper/2025/hash/7ab63a5314680e2f083cb288abeaeb8e-Abstract-Conference.html).

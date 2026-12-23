# 固定文本头的凸性、矩阵梯度与直接编辑边界

本说明是对已冻结实现的前瞻数学分析，未读取新的资格结果、训练结果、自然输入或标签，未执行模型、导数、优化器或新实验，也不改变原 32 步 Adam、两个监督端点、两个 joint 提案与实际输出接受规则。

**结论先行：固定特征时，真实 token 加 EOS 的交叉熵与理想 softplus 首位 margin 之和是凸函数，但一般不强凸。原源码的 `threshold=20` softplus 分支必须另行讨论；它的逐式实数解释在可达阈值处存在微小向下跳变，不能无条件沿用理想目标的全局凸性。** 以下给出可计算光滑常数、精确投影梯度的收敛界，以及这些结论为何不自动证明 F32 Adam、实际序列化输出或全模型 NDU 的最优性。

## 1. 本说明绑定的源码与范围

| 标记 | 已审文件 | SHA256 |
| --- | --- | --- |
| S1 | [proposal_numerics.py](proposal_numerics.py) | `0d67355e10cc9e9303f873ccb7b4c206554273ca2d6b58e5df0e7ea1c30986e3` |
| S2 | [proposal_training.py](proposal_training.py) | `0ac42e85c12271e3893a758d4e5227ad93832c283f1f3f2f01df9754a7f03e77` |
| S3 | [proposal_sites.py](proposal_sites.py) | `106d42de7407dc49d6206911833384184bb2d2c22ff9ead3f3da160da9134a54` |
| S4 | [proposal_constraints.py](proposal_constraints.py) | `2fe4f0a2eb755be4d1591d56d63f90a305eb76883f210ca4e6dcc94dd6d59c82` |
| S5 | [IMPLEMENTATION_SPEC.json](IMPLEMENTATION_SPEC.json) | `2a57301a430bea579746555765323a69ecc9a7f0b7e5703d9c16d6b60d9be6c7` |
| S6 | [IMPLEMENTATION_SOURCE_MANIFEST.json](IMPLEMENTATION_SOURCE_MANIFEST.json) | `52b121eb7d8b556dbd6a6c9a1af296f8376caedaddc53f0d7ad2cb534fc36f0e` |

本文件不进入或修改 S6 的原 13 文件科学闭包。数学对象来自 S1 的 `site_tensors`、`batched_logits`、`text_loss` 与 S2 的固定头阶段；一般凸优化论证在文内证明，不主张新算法或新定理。

S3 固定每个训练 context 的 19 个 site，共 152 个；导数资格只用其中前两个 context 的 38 个 site。标签独立于 site 记录保存。S1 对 sign=0 保留原 16 维状态，对 sign=±1 使用固定偏移后的 `tanh`；这些映射在固定头阶段都不依赖待更新的头参数。这里不能把 152 个 site 当作 152 个统计独立样本，也不能把用于标签寻址的 context index 加入部署 actor 的输入。[S1–S3]

## 2. 精确的固定特征实数模型

令位置数 \(T=64\)、类别数 \(K=257\)，EOS 类别为 256；增广特征

\[
x_i=(u_i,1)\in\mathbb R^{17},\qquad
\Theta_t\in\mathbb R^{257\times17},\qquad z_{it}=\Theta_t x_i.
\]

其中第 17 列是 bias。源中的两块参数 `(16448,16)` 和 `(16448,)` 正好等价于这 64 个增广矩阵，总维数

\[
D=64\cdot257\cdot17=279616,\qquad C=[-4,4]^D.
\]

每个 site 的标签是非空 UTF-8 原字节序列再加 EOS，长度 \(\ell_i\in\{2,\ldots,64\}\)。只有 \(0\le t<\ell_i\) 的位置参与 token 交叉熵；EOS 后的 padding 不参与。记第一字节类别 \(a_i=y_{i0}<256\)，

\[
v_i=e_{256}-e_{a_i},\quad \|v_i\|_2^2=2,\quad
s_i=1+v_i^\top\Theta_0x_i,
\quad \phi(s)=\log(1+e^s).
\]

将实数 softplus 与实数 log-sum-exp 作为理想函数，目标是

\[
F(\Theta)=\frac1N\sum_{i=1}^N\left[
\frac1{\ell_i}\sum_{t<\ell_i}
\left(\log\sum_{j=0}^{256}e^{z_{itj}}-z_{it,y_{it}}\right)
+\phi(s_i)\right]. \tag{1}
\]

这保留了源码的“先对每个 site 的有效 token 平均，再对 site 平均”和独立权重为 1 的 margin；不是把所有 token 不加权混在一个平均里。[S1]

可以把已生成的 F32 特征字逐个嵌入实数，作为这里精确的常数 \(x_i\)；也可以讨论理想实数特征生成的常数。两者都满足下面的凸性证明，但二者不因此获得字节相同或数值相同的保证。这里的实数参数在整个 box 上连续变化，亦不同于实际 F32 参数集合。

## 3. 显式矩阵梯度与 Hessian 半正定

令 \(p_{it}=\operatorname{softmax}(\Theta_tx_i)\)，\(\sigma(s)=(1+e^{-s})^{-1}\)。直接微分 (1) 得

\[
\nabla_{\Theta_t}F=
\frac1N\sum_i\left[
\frac{\mathbf1_{t<\ell_i}}{\ell_i}(p_{it}-e_{y_{it}})
+\mathbf1_{t=0}\sigma(s_i)v_i\right]x_i^\top. \tag{2}
\]

把 \(x_i^\top\) 堆成 \(X\in\mathbb R^{N\times17}\)，把方括号除以 \(N\) 后堆成 \(R_t\in\mathbb R^{N\times257}\)，就是

\[
\nabla_{\Theta_t}F=R_t^\top X. \tag{3}
\]

因此固定头可以用显式矩阵运算计算同一理想目标的梯度，不必调用自动微分引擎。式 (3) 仍在计算梯度；其中 \(R_t\) 仍依赖当前参数，不能把它解释成一次与参数无关的矩阵求逆。

对于任意扰动 \(\Delta=(\Delta\Theta_t)_t\)，令
\(C(p)=\operatorname{diag}(p)-pp^\top\)，有

\[
\begin{aligned}
D^2F(\Theta)[\Delta,\Delta]
={}&\frac1N\sum_i\sum_{t<\ell_i}\frac1{\ell_i}
(\Delta\Theta_tx_i)^\top C(p_{it})(\Delta\Theta_tx_i)\\
&+\frac1N\sum_i\sigma(s_i)(1-\sigma(s_i))
(v_i^\top\Delta\Theta_0x_i)^2\ \ge0. \tag{4}
\end{aligned}
\]

第一项是类别随机变量对应线性值的方差，第二项是非负系数乘平方。所以理想 \(F\) 在整个实数空间凸，在 box \(C\) 上亦凸。不同位置的 Hessian 块之间没有交叉项；margin 只作用于位置 0。这个结论依赖 \(X\) 固定，不能移用于 encoder、phase body 和特征一起变化的 joint 阶段。

## 4. 一个只需 17×17 Gram 矩阵的光滑常数

多类 softmax 的正确通用谱界是

\[
0\preceq C(p)\preceq\tfrac12 I_K. \tag{5}
\]

证明：若随机变量 \(Y\in[m,M]\) 的均值为 \(\mu\)，由 \(\mathbb E[(Y-m)(M-Y)]\ge0\) 得 \(\operatorname{Var}(Y)\le(M-\mu)(\mu-m)\le(M-m)^2/4\)。对类别值 \(w_j\) 应用此界，而两个坐标之差的平方至多 \(2\|w\|_2^2\)，即得 (5)。二分类均匀概率可达到 \(1/2\)；不能把单个 Bernoulli 标量方差的 \(1/4\) 直接当作多类 logits Hessian 的谱界。另有 \(0<\phi''\le1/4\)、\(\|v_i\|^2=2\)。

定义

\[
A_t=\frac1N\sum_i\frac{\mathbf1_{t<\ell_i}}{\ell_i}x_ix_i^\top,
\qquad B=\frac1N\sum_i x_ix_i^\top,
\qquad S=\tfrac12(A_0+B).
\]

由于所有 site 的位置 0 有效且 \(A_t\preceq A_0\)，式 (4) 给出

\[
\|\nabla F(\Theta)-\nabla F(\Theta')\|_F
\le L\|\Theta-\Theta'\|_F,
\quad L=\lambda_{\max}(S). \tag{6}
\]

这里的 \(L\) 是有效的上界，不声称一定是最小全局常数。无需构造 \(279616\times279616\) Hessian。可采用容易核验的更保守界

\[
L\le\min\left\{\operatorname{tr}S,
\max_j\sum_k|S_{jk}|\right\}
\le\frac3{4N}\sum_i\|x_i\|_2^2. \tag{7}
\]

若把原 F32 特征视为精确实数，Gram 元素和式 (7) 的有理上界可用原字与整数长度直接计算；浮点估计最大特征值本身不构成严格上界，除非另给舍入误差界。

若另已证明所有 \(|u_{ij}|\le B_0\)，则 \(L\le\tfrac34(16B_0^2+1)\)。只有在全部特征确实位于 \([-1,1]^{16}\) 时，才能代入 \(L\le51/4\)。sign=±1 的 `tanh` 有该范围，但 sign=0 保留的 phase readout 不自动满足；本说明未读取实际特征来补上这个条件。[S1]

## 5. Gauge、特征秩与 padding：为何一般不强凸

对每个位置选择任意 \(b_t\in\mathbb R^{17}\)，变换

\[
\Theta_t\longmapsto\Theta_t+\mathbf1_K b_t^\top \tag{8}
\]

会给该位置所有类别增加同一 logit。交叉熵不变，EOS 与第一目标类别之差也不变。box 内部存在非零的这类小扰动，因此 \(F\) 在整个 \(C\) 上既不严格凸，也不强凸；至少有 \(64\cdot17=1088\) 个共同 logit 的全局平坦方向。

更精确地，令 \(X_t\) 包含所有在位置 \(t\) 有效的特征行，秩为 \(r_t\le17\)。有限实数 logits 下每个 softmax 概率均正，式 (4) 在该位置为零，当且仅当每个有效 \(x_i\) 上的 \(\Delta\Theta_tx_i\) 都是类别常数。因而该位置交叉熵 Hessian 的秩是 \((K-1)r_t\)。位置 0 的 margin 不移除这些零方向：共同类别增量会被 \(v_i\) 消去，特征零方向也不会进入 margin。

若 \(t\ge\max_i\ell_i\)，这一位置完全是 padding，其全部 \(257\cdot17\) 个参数都不出现在目标中。是否存在完全未用的位置取决于标签长度，不能在未读标签时断言。即使每个位置都有标签，gauge 仍足以排除全参数强凸。

为全部增广参数新增 \(\lambda\|\Theta\|_F^2/2\)、\(\lambda>0\)，可使新的理想目标至少 \(\lambda\)-强凸并在 box 上有唯一最小点；这改变了原目标。只惩罚 weight 而不惩罚 bias，仍保留共同 bias 的平坦方向。简单按类别去均值也不自动保持 box：某坐标一类为 4、其他类为 −4 时，去均值后第一类接近 8；再裁剪会改变类别差和原损失。

## 6. 源码的 threshold=20 分支：不能略去的定理条件

S1 实际调用 `functional.softplus(..., beta=1.0, threshold=20.0)`。[PyTorch 2.14 官方 API 文档](https://docs.pytorch.org/docs/2.14/generated/torch.nn.functional.softplus.html) 说明超过阈值时改用线性函数。这里引用的是 API 分支语义，不声称已经独立重放或证明具体二进制内核。

暂时去掉浮点舍入，仅把这个分支逐式解释为实数函数，得到

\[
\phi_{20}(s)=
\begin{cases}
\log(1+e^s),&s\le20,\\
s,&s>20.
\end{cases} \tag{9}
\]

记把 (1) 中 \(\phi\) 换成 \(\phi_{20}\) 的函数为 \(F_{20}\)。在 \(s=20\)，右极限比函数值小

\[
\epsilon=\log(1+e^{-20})>0.
\]

因此 (9) 不是全局连续凸函数。跳变很小不能消除这个数学条件。固定分支区域内，每个高 margin 项是仿射函数，其他项有式 (4) 的半正定 Hessian；这只能证明这些区域内部的凸性，不能跨跳变推出全局凸性。

**阈值是否可达，可以由固定特征和 box 直接判定。** 每个第一目标类别都不同于 EOS，所以

\[
\max_{\Theta\in C}s_i=1+8\|x_i\|_1. \tag{10}
\]

若每个 \(\|x_i\|_1\le19/8\)，整个 box 上都没有 \(s_i>20\)，于是 \(F_{20}=F\)，式 (4)–(7) 的全局结论成立。

若某个 \(\|x_i\|_1>19/8\)，令 \(t_*=19/(8\|x_i\|_1)<1\)，把位置 0 的 EOS 行设为 \(4t_*\operatorname{sign}(x_i)^\top\)，第一目标类别行设为其相反数，其他参数设在 box 内部。此时 \(s_i=20\)，整个参数点在 box 内部。微小增加 EOS bias 会使**所有** site 的 \(s_j\) 同向增加：恰好在阈值上的 margin 一起向下跳，其他 margin 与所有 token 交叉熵沿该方向连续。由于有限凸函数在开集内部连续，\(F_{20}\) 在这个 box 上不凸。本说明没有读取实际 \(x_i\)，因此不判定当前 cohort 属于哪种情况。

仍可给出有用的目标误差界：

\[
0\le F(\Theta)-F_{20}(\Theta)\le\epsilon<e^{-20}. \tag{11}
\]

这是平均 margin 的界，不再乘 site 数。若某点是理想 \(F\) 的 \(\delta\)-近似最小点，那么它对 \(F_{20}\) 的**下确界**误差至多 \(\delta+\epsilon\)；反向亦然。证明只用 \(\inf F-\epsilon\le\inf F_{20}\le\inf F\)。这里使用“下确界”，因为带向下右跳的 \(F_{20}\) 未必下半连续，不能只靠 box 紧致就断言它取得最小值。

在没有任何 \(s_i=20\) 的点上，分支梯度与理想梯度之差满足

\[
\|\nabla F_{20}-\nabla F\|_F
\le\frac{\sqrt2\,e^{-20}}N\sum_i\|x_i\|_2. \tag{12}
\]

这是因为在线性分支 \(1-\sigma(s_i)<e^{-20}\)。式 (12) 不覆盖阈值处，也不把 \(F_{20}\) 变成全局光滑函数。

**实际 F32 程序是第三个对象。** 它还包含特征生成、矩阵乘法、log-softmax、比较与逐步舍入；参数字集合是有限离散集合。特定字上的微小实数跳变可能被舍入掩盖，但本说明未证明其机器行为。故不能把 (4) 的实数 Hessian、(6) 的连续梯度 Lipschitz 性或下节的精确迭代证明直接标注为实际程序已经具备的性质。原固定源、资格容差和 32 步计划均保持不变。

## 7. 理想目标的精确投影梯度：可证明什么

现在只考虑理想 \(F\)，或已经证明 \(F_{20}=F\) 的整个 box。\(F\) 连续、\(C\) 非空紧致，故至少存在一个最小点 \(\Theta^*\)。从 \(\Theta_0\in C\) 出发，取任意有效上界 \(L>0\) 和固定步长 \(0<\gamma\le1/L\)，考虑精确实数迭代

\[
\Theta_{k+1}=\Pi_C\bigl(\Theta_k-\gamma\nabla F(\Theta_k)\bigr). \tag{13}
\]

\(\Pi_C\) 是 Euclidean 投影，即逐坐标裁剪到 \([-4,4]\)。这里的最优化保证来自反复投影梯度步，并不意味着“任意无约束优化解裁剪一次就是约束最优解”。

令 \(d_k=\|\Theta_k-\Theta^*\|_F\)、\(s_k=\Theta_{k+1}-\Theta_k\)。凸性、光滑上界及投影的变分不等式依次给出

\[
F(\Theta_{k+1})-F(\Theta^*)
\le\frac{d_k^2-d_{k+1}^2}{2\gamma}
-\left(\frac1{2\gamma}-\frac L2\right)\|s_k\|_F^2. \tag{14}
\]

简证：凸性把 \(F(\Theta_k)-F(\Theta^*)\) 上界为
\(\langle\nabla F(\Theta_k),\Theta_k-\Theta^*\rangle\)；光滑性把本步增加上界为 \(\langle\nabla F,s_k\rangle+L\|s_k\|^2/2\)；投影条件给出
\(\langle\nabla F,\Theta_{k+1}-\Theta^*\rangle\le(d_k^2-d_{k+1}^2-\|s_k\|^2)/(2\gamma)\)。合并即得 (14)。另以 \(\Theta_k\) 代入投影条件可知每步目标非增。

累加 (14)，并利用目标非增，得到对 \(k\ge1\)

\[
0\le F(\Theta_k)-F(\Theta^*)
\le\frac{\|\Theta_0-\Theta^*\|_F^2}{2\gamma k}
\le\frac{32D}{\gamma k}. \tag{15}
\]

最后一步只用 box 直径平方 \(64D\)。它很保守，却不依赖强凸性：所有迭代点有界、目标收敛到全局最小值、每个聚点均为最小点。它不指定唯一参数解，也不把 32 步解释成已经接近最优。

对**没有 Adam 动量的理想梯度裁剪**也可写出条件化结论。由 (2) 有全局梯度界

\[
\|\nabla F\|_F\le G_{\max}:=
\frac{\sqrt2}{N}\sum_i(1+\ell_i^{-1/2})\|x_i\|_2. \tag{16}
\]

其中 token 部分用 \(\|p-e_y\|\le\sqrt2\) 和跨位置平方求和，margin 部分用 \(\sigma\le1\)。如果算法仅把梯度乘 \(1/\max(1,\|\nabla F\|)\)，再采用固定 \(0<\alpha\le1/L\) 的 Euclidean 投影步，则有效步长
\(\gamma_k\in[\alpha/\max(1,G_{\max}),\alpha]\)。同样证明可得

\[
F(\Theta_k)-F^*
\le\frac{\|\Theta_0-\Theta^*\|^2}{2\sum_{j<k}\gamma_j}
\le\frac{\|\Theta_0-\Theta^*\|^2\max(1,G_{\max})}{2\alpha k}. \tag{17}
\]

**S1–S2 的实际更新不是 (13) 或 (17)。** 它先按 F64 汇总两块梯度的 norm，再把 scale 转为 F32；随后使用 F32 的一、二阶 Adam moment、bias correction、逐坐标除法、学习率 \(1/32\) 和 box 裁剪，固定执行 32 步，moment 不因投影重置。凸目标本身不足以让这种具体有限步程序继承 (15)，也没有证据允许把实际 rounded norm cap 当作精确实数约束。需要保留既定资格和原实际接受门，而不是由凸性补发算法保证。[S1、S2、S5]

## 8. 显式矩阵梯度、岭回归与直接参数编辑

### 8.1 相同理想目标可以不用自动微分引擎算头梯度

式 (2)–(3) 直接给出两块 head gradient。固定 \(X\) 时，不需要对 encoder 或 HCSN 轨迹反向传播，也不需要为这些冻结运算保留计算图。这是计算范围缩小带来的性质；它仍使用损失的解析导数，若要与冻结 F32 程序替换执行，还需证明运算顺序、dtype、分支、归约和全部原字的契约，而不是只证明实数公式相等。

当 encoder、phase 初态或 body 可训练时，\(X=X(\theta)\)；若仍用这个目标的精确梯度更新，还需要
\(\partial F/\partial X\) 与该 forward process 的 VJP/链式法则。固定头的显式梯度既不消除这条链，也不证明一般神经网络训练不需要反向信用分配。

### 8.2 另一种可直接解的目标：固定 target logits 的岭回归

另外选择固定目标 logit 矩阵 \(T_t\in\mathbb R^{N\times K}\)、非负对角权重 \(D_t\)，考虑

\[
J(\Theta)=\frac12\sum_t
\|D_t^{1/2}(X\Theta_t^\top-T_t)\|_F^2
+\frac\lambda2\sum_t\|\Theta_t\|_F^2. \tag{18}
\]

例如 \((D_t)_{ii}=\mathbf1_{t<\ell_i}/(N\ell_i)\)，但 \(T_t\) 本身是新设计选择，不是交叉熵标签自动唯一指定的实数 logits。**对不带 box 的 (18)**，若 \(\lambda>0\)，直接微分得正规方程

\[
(X^\top D_tX+\lambda I_{17})\Theta_t^\top
=X^\top D_tT_t. \tag{19}
\]

每个位置只需解一个 17×17 正定矩阵的 257 个右端，实际应采用分解与线性方程求解，不必显式形成逆矩阵。可用对应的 Cholesky 分解，或用增广最小二乘的 QR 等成熟线性代数方法；重复的权重矩阵也可复用分解。这里只给计算结构，没有新增实现或速度测量。

若 \(\lambda=0\)，需要有效特征满列秩才能直接得到唯一系数；否则只能在多个解中另定例如最小范数的选择。若 bias 不正则化，或者位置完全没有有效 token，还必须重新检查矩阵的可逆条件，不能沿用 \(\lambda I_{17}\) 的结论。

式 (18) 与 (1) 是不同目标。平方 logit 误差、类别概率的交叉熵和 EOS margin 不相同；target logits 的尺度与共同平移也影响 (18)。若改拟合 softmax 后的概率，模型已非 \(X\Theta^\top\) 的线性最小二乘，式 (19) 就不适用。原交叉熵残差中的 \(p_{it}(\Theta)\) 随参数变化，一般不能一次套用 (19) 得到其精确解。迭代二阶法或其他凸优化算法也属于另一更新协议，本说明不把它们替换进当前 32 步。

### 8.3 无约束解再裁剪，一般不是 box 下的最优编辑

给一个精确二维例子。令

\[
H=\begin{pmatrix}2&1\\1&2\end{pmatrix},\quad
\widehat\theta=(8,0),\quad
q(\theta)=\tfrac12(\theta-\widehat\theta)^\top H(\theta-\widehat\theta),
\quad\theta\in[-4,4]^2.
\]

无约束解是 \(\widehat\theta\)。逐坐标裁剪给 \((4,0)\)，但其梯度是 \((-8,-4)\)，第二个坐标仍在内部却有非零梯度，所以不是约束最优。真正的 box 最小点是 \((4,2)\)，梯度 \((-6,0)\) 满足边界 KKT 条件；两点目标分别为 16 和 12。

岭回归二次型的受约束最优点相当于相应 Hessian 度量下的投影，通常不是 Euclidean 逐坐标裁剪。只有对角可分等附加条件才能直接这样做。故“线性方程解出 head 后裁剪”不能继承无约束解的最优性；也不能由投影梯度 (13) 的正确性倒推出这种一次裁剪正确。

## 9. 完成可行性与实际 NDU：凸代理仍需要接受门

### 9.1 固定 site 的正确解码可写成线性可行性问题

若只问固定 \(x_i\) 上能否令每个真实字节和 EOS 都以至少 \(m>0\) 的 margin 胜出，可以要求

\[
(\theta_{t,y_{it}}-\theta_{t,j})^\top x_i\ge m,
\quad t<\ell_i,\quad j\ne y_{it},\quad\Theta\in C. \tag{20}
\]

这是有限线性不等式的可行性问题。若可行，则这些固定 site 在理想实数 argmax 下生成相应真实字节，最后生成 EOS；原标签本身为合法 UTF-8，因而这些 site 的文本完整且正确。如果两个相同特征在同一位置要求不同标签，将两条相反的 margin 不等式相加就得到 \(0\ge2m\)，因此不可行。其他特征关系与 box 也可能阻塞可行性，不能由参数个数多于 site 数推断必定能拟合。

式 (20) 没有在本任务中求解，也不新增训练协议。将其正确性搬到 F32 decoder 还需独立控制 logit 舍入误差：若每个 logit 的绝对误差可证明不超过 \(E\)，则 \(m>2E\) 才能通过这个简单界保持赢家。当前没有给出这项机器误差证明。

### 9.2 平均代理最优不等于硬完成或语义能力

代理损失是平均值；其全局最小点也可能仍在少数 site 上错误，尤其在共享特征冲突或 box 限制下。仅排除首位 EOS 也不保证后续字节合法 UTF-8、正确终止或语义符合目标。通过固定 bias 输出同一个合法文本可以改善 completion，却不提供输入条件语义能力，相关边界已在 [CONSTANT_TEXT_NEGATIVE_CONTROL_ZH.md](CONSTANT_TEXT_NEGATIVE_CONTROL_ZH.md) 说明。

当前实际评价采用完整序列化输出树的 terminal-only entropic certainty equivalent：

\[
U=-\log\sum_{\omega}p_\omega
\exp\bigl(-(G_\omega-\mathrm{fee}_\omega)\bigr). \tag{21}
\]

这里的 \(p_\omega\) 来自实际整数政策概率质量与创新分支，\(G_\omega\) 来自实际 UTF-8/图像/声音/视频质量，而不是 (1) 的 token 交叉熵。原 S4 对完整 584 叶的完成、模态质量及严格 CE 改善设门。两种式子都涉及对数或指数，不因此拥有相同最小点。[S4]

在所有序列化字节、argmax/EOS 选择和整数 policy counts 不变的参数开区域，(21) 可严格不变，而 (1) 仍可连续变化。反之跨某个离散边界时，实际质量、费用与分支可能跳变。无论用 Adam、显式矩阵梯度还是 (18) 的直接编辑，都必须重新满足原实际接受条件，不能把凸代理改善本身记成实际 NDU 改善。

当前固定 site 的有效性还依赖源中冻结非头参数、零反馈列及逐端点不变量检查；这些是具体实现条件。根节点文本头恢复也不自动覆盖一切未来公开反馈状态或其他 refinement 机制。进入两个 joint 提案时，encoder/phase/body 与后续特征可改变，式 (4) 的固定特征凸性即不再覆盖全参数目标。[S2–S4]

## 10. 可复用的数学接口与本文件不改变的契约

| 数学接口 | 能给出的结果 | 不能附带的结论 |
| --- | --- | --- |
| `head_loss_and_gradient(X, labels, lengths, theta)` | 理想 (1) 的值与 (2) 的显式梯度 | 未经独立契约验证的 F32 字节等价、全模型无需 VJP |
| `gram_smoothness_bound(X, lengths)` | (6)–(7) 的可计算全局上界 | 单凭浮点特征值估计得到严格上界；实际 Adam 自动满足 PG 条件 |
| `ridge_target_logits(X, targets, weights, lambda)` | 满足条件时 (18)–(19) 的无约束解 | 原 CE/margin 的解、裁剪后的 box 最优或实际输出质量保证 |
| `fixed_site_margin_feasibility(X, labels, margin, box)` | (20) 指定有限 site 的可行或不可行结论 | 未见输入泛化、机器精度赢家保证、原共享模型全局最优 |

这些是接口级数学角色，不是本轮新代码、运行计划或新增候选选择。已冻结的全部原始提案、完整成功/失败证据、两个监督端点的 first-pass 选择、两个 joint 端点及实际接受门保持原样。

本说明收窄并闭合的是一个固定特征头的可分析子问题。其理想凸性既不是一般递归 Duffie–Epstein NDU 的完成证明，也不是 Hepta Neuron 全模态参数联合训练的全局最优证明；HIA 的算术实现与反向信用分配仍需各自的语义、精度和性能证据。

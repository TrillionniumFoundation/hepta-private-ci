# 每上下文的无梯度 logit 保留门：能证明什么，代价是什么

状态：数学推导与确切有理数参考控制。没有重新运行原 80 题，没有改变四个候选，没有产生或评价 clipped child，也没有选择新的训练超参数。本模块不读取原 80 题或 fresh96 数组。示例 KL 预算 1/1000 来自已存在的保留阈值，控制场景是明写的数学反例，不是新的盲测。

## 1. 首先固定比较对象

对同一个上下文 \(x\)，设父模型完整词表为 \(V\)，父 logits 为有限实数 \(\ell_i\)，父分布为

\[
p_i=\frac{e^{\ell_i}}{\sum_j e^{\ell_j}}.
\]

某个已经计算出的 Cell 或 Circuit 给出有限 logit 改变量 \(\delta_i\)。这里只沿这个固定方向缩放，不重新训练它：

\[
q_{\eta,i}=\frac{p_i e^{\eta\delta_i}}{Z(\eta)},\qquad
Z(\eta)=\sum_j p_j e^{\eta\delta_j},\qquad 0\leq\eta\leq1.
\]

门的保证针对同一上下文、同一父模型身份和实际应用的完整 logit 差。它不要求该方向由 BP 产生，也不要求 hidden→Cell 映射连续。即使量化特征在新上下文跳变，下面的界仍可检查当次实际 \(\delta(x)\)。但这不会生成有用的新方向，也不证明修复用户任务。

这是一种运行时输出缩放。一般情况下 \(\eta\) 依赖上下文，因此不能假装它必然等价于把一份固定线性读出权重乘一个全局常数。它也不是全部可行权重空间中的最优投影。

## 2. 完整 token 分组与 logit gauge

若词表被不相交且穷尽的集合 \(G_g\) 划分，且每组内改变量相同，令

\[
P_g=\sum_{i\in G_g}p_i,\qquad
\delta_i=\Delta_g\quad (i\in G_g).
\]

则

\[
Z(\eta)=\sum_gP_g e^{\eta\Delta_g},\qquad
D_{\rm KL}(p\|q_\eta)
=\log Z(\eta)-\eta\sum_gP_g\Delta_g.
\]

组内条件分布保持不变，所以完整词表 KL 与组分布 KL **完全相等**。这要求所有 token 都被覆盖；未改动的其余词表也必须作为 \(\Delta=0\) 的组，不能丢掉后重新归一化。当前实验的九个 singleton 与其余词表构成十组，这种压缩与上述条件一致；未来不同 tokenizer 或语义端口仍须另行绑定身份。

控制中的反例是 \(p=(1/2,1/2)\)、\(\delta=(2,0)\)。完整 KL 约为 0.43378；如果只留被编辑 token 并归一化成概率 1，会错误地得到 0。参考代码拒绝遗漏 token、重复覆盖和越界索引。

对所有 token 同时加一个常数 \(c\)，

\[
\delta'_i=\delta_i+c
\quad\Longrightarrow\quad
q'_\eta=q_\eta.
\]

因此最大绝对 shift 不是 gauge 不变的尺度；合适的量是

\[
r=\max_i\delta_i-\min_i\delta_i.
\]

完整平移不改变 \(r\)、KL、两 token 的相对 logodds 或 argmax。数值参考为稳定计算减去正概率支持上的最大 shift；这只是 gauge 消去，没有改变输出分布。仅平移编辑组而不平移背景 token 则不是 gauge。

## 3. 分布无关的 KL 保证及直接证明

定义

\[
A(\eta)=\log Z(\eta),\qquad
f(\eta)=D_{\rm KL}(p\|q_\eta)=A(\eta)-\eta\mathbb E_p[\delta].
\]

对有限词表直接求导：

\[
A'(\eta)=\mathbb E_{q_\eta}[\delta],
\qquad
f''(\eta)=A''(\eta)=\operatorname{Var}_{q_\eta}(\delta)\geq0.
\]

同时 \(f(0)=f'(0)=0\)。令 \(a=\min\delta_i,b=\max\delta_i\)，以中点 \(c=(a+b)/2\) 展开：

\[
\operatorname{Var}_{q_\eta}(\delta)
=\mathbb E_{q_\eta}[(\delta-c)^2]
-(\mathbb E_{q_\eta}\delta-c)^2
\leq (b-a)^2/4.
\]

二次积分得到

\[
\boxed{
D_{\rm KL}(p\|q_\eta)
=\int_0^\eta(\eta-t)f''(t)\,dt
\leq\frac{\eta^2r^2}{8}.}
\]

这就是所需的分布无关 range 界。对任何有限 \(\delta\) 和任意父分布成立，不依赖训练集、隐藏特征距离、样本独立性或新上下文落在校准点附近。常数 1/8 不能普遍改善：两个端点各取概率 1/2 时，KL 为 \(\log\cosh(\eta r/2)\)，其零点附近二阶项恰为 \(\eta^2r^2/8\)。

因此预算为 \(\varepsilon\geq0\) 时，可以使用

\[
\eta_{\rm range}=
\begin{cases}
1,&r=0,\\
\min(1,\sqrt{8\varepsilon}/r),&r>0.
\end{cases}
\]

参考代码不把浮点 sqrt 结果直接当证书。它用整数 isqrt 求最大的安全 \(2^{-b}\) 网格点，并用确切有理数重新检查 \(\eta^2r^2/8\leq\varepsilon\)。这只是安全的充分门，可能明显保守。

## 4. 精确 KL 沿固定方向凸且单调，可做确定性径向缩放

由 \(f''\geq0,f'(0)=0\)，有 \(f'(\eta)\geq0\) 对所有 \(\eta\geq0\) 成立。若 shift 在正概率支持上不恒定，则方差严格正，\(f\) 在正半轴严格增加。故

\[
\eta^*_{\rm KL}
=\max\{\eta\in[0,1]:f(\eta)\leq\varepsilon\}
\]

存在，且可行集合是 \([0,\eta^*_{\rm KL}]\)。若 \(f(1)\leq\varepsilon\)，无需缩小；若 \(0<\varepsilon<f(1)\)，存在唯一边界根。预算为零且方向不恒定时，唯一可行点为零。

可以逐上下文在固定方向上二分，无需导数、autograd 或训练 optimizer。每个 KL 计算只需完整 token 质量，若满足上一节分组条件则为 \(O(G)\) 个项；不能只凭 top-k 概率猜剩余质量。此过程是约束求解，没有训练新的表征，也没有最优效用声明。

参考实现使用有理数区间包住 exp/log：exp 的正 Taylor 部分和几何尾界先包住 \(e^t\)，再取倒数包住 \(e^{-t}\)；log 用二进制缩放及

\[
\log z=2\sum_{j\geq0}\frac{u^{2j+1}}{2j+1},
\qquad u=(z-1)/(z+1)
\]

的有理数尾界。只有 KL 区间上界不超过预算，才推进可行下端；只有区间下界大于预算，才降低上端。若预先固定的精度仍无法判定，会明确停止并返回已证明安全的下端与较宽区间，绝不把不确定中点当安全或宣称已找到精确最大值。

这里的概率是调用者声明的确切有理数质量。普通 FP32/FP64 softmax 的近似值不能不加说明地塞进来，再称作真实实数 softmax 的精确证书。

## 5. Argmax 需要另外的 margin 条件

小 KL 不保证 argmax 相同。控制给出 \(p=(0.499,0.501)\)、\(\delta=(0.01,0)\)：KL 远小于 0.001，但新 argmax 变为第一个 token。

令父模型在固定 tie 顺序下选出的 token 为 \(w\)。要保留该 winner，对每个 \(j\ne w\) 要求

\[
\ell_w-\ell_j\ \geq\ \eta(\delta_j-\delta_w).
\]

若在等号处 \(j\) 的 tie 优先级高于 \(w\)，该不等式必须严格。若 \(\delta_j\leq\delta_w\)，这条约束自动成立；否则它给出

\[
\eta\leq
\frac{\ell_w-\ell_j}{\delta_j-\delta_w},
\]

并按真实 tie 规则处理端点。一个更简便但保守的充分条件是父 winner 有严格 margin
\[
m=\ell_w-\max_{j\ne w}\ell_j>0,\qquad \eta r<m.
\]

完整分组时，可以预先求每组内最高 logit 与 tie 先后，随后在组之间检查；背景组仍不能遗漏。参考采用“相同 logit 时较小 token index 优先”的明示规则。严格端点没有最大可行实数、只有上确界的情况，会选其下方的 dyadic 点；代码不会把这种开端点误称成已达到最大值。

KL 和 argmax 约束都随 \(\eta\) 向零缩小而保持可行，因此取两个安全门的较小值即可同时保证它们。实际产品的 token tie 规则或输出标签顺序若不同，必须改成实际合同并重新核验。

## 6. 保留保证与目标大幅 logodds 改善的取舍

两 token 的精确相对 logodds 改变量为

\[
\log\frac{q_{\eta,i}}{q_{\eta,j}}
-\log\frac{p_i}{p_j}
=\eta(\delta_i-\delta_j).
\]

如果对该上下文应用上面的分布无关 range 门，那么

\[
\left|\Delta\log\frac{p_i}{p_j}\right|
\leq\eta r\leq\sqrt{8\varepsilon}.
\]

当 \(\varepsilon=0.001\) 时，右侧约为 **0.0894427 nats**。因此对同一个上下文，既使用这个全局充分门，又要求任意目标 logodds 提升至少 2 nats，是不相容的。原 target 门中的 2 与这里的 0.001 不能被不同计量单位掩盖。

但不能把这个充分界误写成“KL≤0.001 必然禁止 +2 logodds”。若目标父概率只有 \(10^{-9}\)，对它增加 2 nats 的 shift，精确 KL 约 \(4.3891\times10^{-9}\)，仍很小；参考精确 KL 门允许 \(\eta=1\)，range 门则会保守地缩小。高概率质量处的相同改变量可能很昂贵。统一的 range 门牺牲了这种概率信息。

更直接的冲突是 argmax：如果父模型首 token 本来就不正确，那么在该上下文强制保留父 winner，就不可能修正这个首 token。固定 tie 规则、确定性 greedy 解码及相同其他流程下，如果每个后续上下文都保持 argmax，整条 greedy token 轨迹也不变。这样的门可以限制退化，却不能同时宣称得到新的 greedy 能力。

可以事先定义哪些合法编辑域允许改变 winner、哪些域要求保留，但域判断本身需要独立验证。不能在已经看到评测答案后，把成功题放宽、失败题收紧，再宣称统一保证；本参考没有这样的选择器。

## 7. 从一步到多步，以及数值部署边界

如果对所有可能出现的共同历史 \(h_t\) 都有

\[
D_{\rm KL}(P(\cdot\mid h_t)\|Q(\cdot\mid h_t))\leq\varepsilon_t,
\]

且比较相同外部环境和固定有限 horizon，那么按序列概率的乘积分解，

\[
D_{\rm KL}(P_{1:T}\|Q_{1:T})
=\sum_{t=1}^T\mathbb E_{h_t\sim P}
D_{\rm KL}(P(\cdot\mid h_t)\|Q(\cdot\mid h_t))
\leq\sum_t\varepsilon_t.
\]

只在保存的有限前缀上满足门，不能推出这条全历史保证。随机停止、环境变化、工具结果和不同 tokenizer 也不能被一句“每步 KL 小”自动省略。这里仍没有任务 reward、用户体验或 PoUW 净价值保证。

数学式使用精确实数。若实际应用的 logit 差是 \(\eta\delta_i+e_i\)，且已经证明每个误差 \(|e_i|\leq\tau\)，则

\[
\operatorname{range}(\eta\delta+e)\leq\eta r+2\tau,
\qquad
D_{\rm KL}\leq(\eta r+2\tau)^2/8.
\]

相应 argmax margin 还要覆盖最坏的 \(2\tau\) 差值。即使计划给一组 token 加相同 offset，逐 token 的浮点加法也可能产生不同的实际舍入差；此时组内完全相同 shift 的等式不能直接当作部署证明。可以对实际应用后的完整 logit 差作检查，或给出经证明的区间误差，但本参考尚未实现 native 浮点合同。

原量化 Cell 的实数扩展可能不连续，这不妨碍逐次范围门的数学证明。实际 FP32 输入域有限，也不能据此夸张成实际实现有“无限 Lipschitz 常数”。本门不依赖这类未经认证的全局平滑性假设。

## 8. 参考控制、成本和接入要求

参考只使用 Python 标准库的 Fraction 和整数算术；不导入 Torch/NumPy，不读取任何新题，所有 exp/log 区间都有显式尾界。控制覆盖 gauge、完整分组、遗漏背景反例、1/8 的局部紧性、dyadic 安全界、精确径向区间、稀有质量反例、小 KL 改变 argmax、严格 tie 边界及未知区间拒绝乐观放行。

这不是生产安全边界或性能 benchmark。确切有理数分子分母可能增长，未给出敌对输入的运行资源界；原生实现也需要独立误差、时延和实际任务净效用评估。所谓“无 BP”只表示门的计算无需梯度；它没有替代基础模型表征学习，也没有证明比训练更省总成本。

合理的接入对象是已经拥有完整父 logits 与 Cell 输出的学生运行时。其他 agent 仅提供文本轨迹时，不能假设拿得到它的完整概率分布或 hidden。精确 KL 门需要这些质量信息；分布无关 range 门虽不需要 \(p\)，仍保护的是实际可观察并可应用 shift 的那个父模型，而非任意黑盒教师。

代码与数学当前闭合的是：给定固定父分布、完整且正确的 logit shift、声明的预算和数值语义，构造逐上下文安全的缩放。能否在保留后仍获得足够目标改进，必须另有未使用的任务证据；本次没有重新评价原 80 题来回答它。

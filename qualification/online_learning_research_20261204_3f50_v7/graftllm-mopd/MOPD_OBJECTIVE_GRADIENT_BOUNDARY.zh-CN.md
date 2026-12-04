# MOPD Eq.1→Eq.2：完整生成分布与固定已访问状态的区别

## 结论

**在固定长度、teacher 固定且所有 token 概率为正的条件下，若 Eq.1 的外层学生生成分布也随参数求导，Eq.2 的单 token 即时项一般少了未来 prefix 访问概率的贡献。给出的两步例子成立。**

若训练意图是在当前学生采到的 prefix 上做局部 distillation，并把这些 prefix 的访问分布 stop-gradient，Eq.2 则对应一个明确的局部 surrogate。这个区别不证明作者训练程序没有作用、不反驳其实验成绩，也不预设哪个目标更适合实际能力迁移。

来源是固定 [MOPD arXiv:2606.30406v1 §3.2](https://arxiv.org/html/2606.30406v1)：正文把外层生成分布写为学生策略，随后称即时 log-ratio 项为其梯度；下一式又显式 stop-gradient token advantage，并进一步 clip。本次只针对上述数学解释读 §3.1–3.3，没有作者实现审计或模型运行。以下推导和小程序均为本次独立构造。

## 1. 明列条件，避免把不同目标混为一个

固定 prompt x，不对 prompt 分布求导。序列长度固定为 T，有限词表；学生条件概率处处正且可微；teacher 条件概率处处正，不含学生参数。令：

\[
s_t=(x,y_{<t}),\quad
d_t(\theta,s_t)=\sum_v p_\theta(v\mid s_t)
\log\frac{p_\theta(v\mid s_t)}{q(v\mid s_t)},
\]

\[
L(\theta)=\frac1T\mathbb E_{y\sim p_\theta}
\sum_{t=1}^T d_t(\theta,s_t).
\]

记实际采样 token 的 log ratio 和 score 为：

\[
r_t=\log\frac{p_\theta(y_t\mid s_t)}{q(y_t\mid s_t)},
\qquad g_t=\nabla_\theta\log p_\theta(y_t\mid s_t).
\]

这里是固定 T，故没有 EOS/随机长度分母的额外依赖；也没有 top-k、clipping、离策略采样或 importance-ratio 修正。反例在这个更简单子域已经成立，无需借助这些其它差别。

## 2. 全导数中必有两项

先按状态访问分布展开，对每个 prefix 同时求导“访问它的概率”和“在它上面的局部 KL”：

\[
\nabla L
=\frac1T\mathbb E\sum_t\left[
\nabla_\theta d_t(\theta,s_t)\big|_{s_t\;\mathrm{fixed}}
+d_t(\theta,s_t)\sum_{u<t}g_u\right].
\]

固定 prefix 的局部项满足：

\[
\nabla d_t\big|_{s_t\;\mathrm{fixed}}
=\sum_v p_\theta(v\mid s_t)
\log\frac{p_\theta(v\mid s_t)}{q(v\mid s_t)}
\nabla\log p_\theta(v\mid s_t).
\]

求导中额外的常数 1 项因 \(\sum_v\nabla p_\theta(v\mid s_t)=0\) 消失。这只消除了局部归一化项，**没有**消除上一式的 prefix 访问项。

用采样 token 表示并交换有限求和，得到：

\[
\boxed{\nabla L=\frac1T\mathbb E\sum_{u=1}^T
g_u\sum_{t\ge u}r_t.}
\]

与即时项比较：

\[
G_{\rm instant}=\frac1T\mathbb E\sum_u g_u r_u,
\qquad
\nabla L-G_{\rm instant}
=\frac1T\mathbb E\sum_{u<t}g_u r_t.
\]

future score 与已发生损失的项可由条件期望消掉；**过去 score 与未来 conditional KL 的项一般不能**。等价地，固定长度下，L 是整条序列 reverse-KL 的 1/T；全序列 score-function 梯度给出同一个 reward-to-go 公式。

## 3. 两步精确反例

第一 token \(a\in\{0,1\}\) 的学生概率为 \(p=\sigma(\theta)\)，teacher 为 1/2。第二 token \(b\) 的学生概率在两种 prefix 下都为 1/2，并与 θ 无关；teacher 在 a=0 时为 1/2，在 a=1 时令 \(q(b=1\mid a=1)=9/10\)。所有四条序列概率都严格正。

令 \(c=\log(5/3)>0\)。第二步的 conditional KL 分别是 0 与 c，所以：

\[
L(p)=\frac12\left[p\log(2p)+(1-p)\log(2(1-p))+pc\right].
\]

\[
\boxed{\frac{dL}{d\theta}
=\frac{p(1-p)}2\left[\log\frac p{1-p}+c\right].}
\]

在 p=1/2：

\[
\frac{dL}{d\theta}=\frac18\log(5/3)
\approx0.06385320297>0.
\]

而即时项逐条为零：第一步学生与 teacher 相等，log ratio 为零；第二步的学生条件分布不依赖 θ，score 为零。这不是 Monte Carlo 误差，也不是有限 batch 中恰好抵消。缺项恰好是第一步改变 a=1 的访问概率后，后续 c 损失的变化。

这个例子还揭示两种目标的实际差别：完整目标对 p 的唯一内部最优点为 3/8；固定访问分布的局部第一步目标在 p=1/2 最优。完整目标可以通过降低进入“当前学生无法匹配 teacher 的 prefix”的概率而降损；局部目标则继续模仿 teacher 的第一步概率。后者并非荒谬策略，因而不应把两者差异直接写成训练无效。

## 4. 对候选的反驳检查

| 可能的解释或反驳 | 对该反例的影响 |
|---|---|
| 采样 token 被当作离散数据，不对 sampler 自动微分 | 正是固定访问分布的 surrogate 解释；不等于字面完整生成分布的全导数 |
| teacher 参数冻结 | 本例已冻结 teacher；缺项来自学生改变 prefix 访问率 |
| 同一个网络在所有位置共享参数 | 一般不会使访问项恒为零；一个合法参数方向仅改变第一步已足以反驳普遍恒等式。不能由共享参数直接删去该项 |
| advantage 已 stop-gradient | 使局部 surrogate 可实现；不会自动补回 reward-to-go/prefix 访问项 |
| teacher 与学生来自同一初始化 | 这不是后续 conditional KL 对所有 prefix 恒定的数学约束 |
| 将第一步 advantage 换为后续 log ratio 的累计回报 | 在所列固定长度、on-policy、未裁剪条件下可恢复全梯度；但它已不再是被比较的即时式 |
| 后续 conditional KL 与第一步选项无关 | 缺项可为零；脚本保留此正控制，没有声称两者处处不同 |

本次没有检查作者训练器是否在其它位置补了累计回报，也没有读取其 optimizer reduction、PPO clipping 或生成器实现；所以结论限于论文公式的两种解释。

## 5. 怎样明确写出可成立的局部 surrogate

设 \(\bar\theta\) 是生成当前 prefix batch 的固定策略参数。定义：

\[
J(\theta;\bar\theta)=\frac1T
\sum_t\mathbb E_{s_t\sim d_t^{\bar\theta}}
D_{\rm KL}\big(p_\theta(\cdot\mid s_t)\Vert q(\cdot\mid s_t)\big).
\]

对 θ 求导时保持 \(\bar\theta\) 不变。在 \(\theta=\bar\theta\) 且 token 也由该当前策略采样处，其局部梯度的无偏 token 估计就是即时 log-ratio 乘 score。随后若复用旧 batch、改变策略、clip advantage 或改变 reduction，还要逐项说明这些额外近似，不能由这里自动继承完整目标的全梯度性质。

## 6. 一次有界自编核验

`check_mopd_occupancy.py` 只用标准库。对四条有限序列逐条枚举，把有理概率的对数写成 log(prime) 的 **Fraction 精确系数**；所以核心等式判断不靠浮点近似。Decimal 值只供人读。

一次执行包括三项有意义的控制：p=1/2 的差异、p=3/8 的完整目标驻点、第二步 teacher 不随 prefix 改变时的相等。结果见 `MOPD_EXACT_CHECK_RESULT.json`；运行约 0.00237 秒。未调用 autograd、有限差分、随机模拟、作者代码、模型或项目测试。

这是一项数学边界检查，不是 MOPD 训练复现、LLM 效果分数或 Hepta 的学习收益。对于 Hepta，直接可用的要求是：新 teacher/candidate 训练接口要明列所优化的是固定来源监督目标、当前访问分布局部目标，还是完整交互效用；相应证书不能在这些目标之间无条件换名。

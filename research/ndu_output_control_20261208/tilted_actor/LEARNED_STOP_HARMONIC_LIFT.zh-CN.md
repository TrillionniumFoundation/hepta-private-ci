# 把可学习 STOP 纳入 harmonic actor 路径

日期：2026-12-08。这是对已发布辅助轨迹梯度的独立扩展：在正效用条件下，为含 STOP 的纯控制 Bellman 问题构造一个最优值一致的可微随机策略松弛。尚未接入原生神经训练，也没有把现有 runtime 的随机 STOP 目标重新命名为本目标。

## 1. 必须先统一 STOP 与 continuation 的效用单位

在状态 \(s\)，原有限时域 Bellman 问题为

\[
U_t^*(s)=\max\left\{F_t(s),\ \sup_{a\in\mathcal A_t(s)}\left[i_t(s)+
\frac{\beta_t(s)}{\mathbb E_{K_a}[1/U_{t+1}^*]}\right]\right\}.
\]

\(F_t(s)\) 是当前停止并交付的条件效用，\(i_t\ge0,\beta_t>0\) 是同一状态所有 continuation 动作共用、与 actor 参数无关的系数。可行动作集合和状态转移固定。假设

\[
F_t(s)>i_t(s).
\]

定义一个仅用于辅助控制问题的 STOP 后继值

\[
W_t^{\rm stop}(s)=\frac{F_t(s)-i_t(s)}{\beta_t(s)}>0.
\]

纯 STOP 经同一聚合器计算，恰好返回原单位的 \(i_t+\beta_tW_t^{\rm stop}=F_t\)。直接将 \(F_t\) 本身当成后继值，会多施加一次即时流和缩放，所得纯 STOP 值为 \(i_t+\beta_tF_t\)，通常不等于 \(F_t\)。

这不仅会改变数值，也会改变动作选择。例如 \(i=\beta=1/2\)、正确 STOP 值为 \(8/5\)、continuation 值为 \(3/2\)。正确选择是 STOP；错误的未转换 STOP 值为 \(13/10\)，反而使 continuation 获胜。

## 2. 一个与原纯控制最优值一致的随机策略松弛

让 actor 在 \(\{\mathrm{stop}\}\cup\mathcal A_t(s)\) 上给出概率 \(\pi_\phi\)。定义

\[
q_t^\pi(s)=\frac{\pi_\phi(\mathrm{stop}\mid s)}{W_t^{\rm stop}(s)}
+\sum_{a\in\mathcal A_t(s)}\pi_\phi(a\mid s)
\mathbb E_{K_a}\frac1{U_{t+1}^\pi},
\qquad U_t^\pi=i_t+\frac{\beta_t}{q_t^\pi}.
\]

每个 STOP edge 进入一个固定正值为 \(W_t^{\rm stop}(s)\) 的吸收后继；其它 edge 进入原下一状态。该定义明确规定了随机动作在非线性效用中的位置，不应声称所有其它随机 STOP 约定都与它相同。

固定 continuation 值时，令 \(C_a=(\mathbb E_{K_a}1/U_{t+1})^{-1}\)，则

\[
\frac1{q_t^\pi}\le\max\{W_t^{\rm stop},\sup_a C_a\}.
\]

有限动作时，选择相应纯动作可达到右侧；一般动作空间需要可测选择或适当的 supremum 近似条件。于是最大化 \(U_t^\pi\) 与原 Bellman 节点最大化具有相同值。有限时域反向归纳给出全局最优值一致性。

这说明的是**在声明动作之间抽签**不必优于最优纯动作。一个动作本身仍可以表示多模态同时计算的连续分配向量；该向量内的最优分配可以在内部。这里没有证明所有模态资源都应集中到某一模态，也没有消除相关噪声、共享 latent 或非线性计算收益。

严格正 softmax 在有限参数下不能恰好达到概率单纯形的纯顶点。可逼近纯策略或以明确的 greedy 提取产生纯控制器，但有限梯度更新不因此保证达到 Bellman 最优值。

## 3. 含 learned STOP 的辅助梯度

以上 lifted 联合核仍是一个 \(\pi_\phi K\) 的概率核。STOP 的后继值与 actor 参数无关，因此已发布递推逐字适用：

\[
\nabla_\phi\log U_0^\pi
=\mathbb E\left[-\sum_{\text{存活且返回的 edge}}\nabla_\phi\log\pi_\phi(a_t\mid s_t)\right],
\quad \kappa_t=\frac\beta{\beta+iq_t^\pi}.
\]

必须区分两种终止：

- 即时效用引起的辅助吸收：本轮不返回 edge，没有 actor 奖励。
- 接受且存活的 STOP edge：**先计入该 STOP 的负 log-score，再终止**；其后继没有继续求导项。

将第二种 STOP 当成第一种吸收会漏掉 learned STOP 的导数。实际部署 STOP 的动作概率也不等于辅助吸收概率。

有限候选采样沿用 race/alive 实现，STOP proposal 的接受概率是 \(m/W_t^{\rm stop}\)，continuation proposal 的接受概率是 \(m/V_{t+1}\)。一个当前冻结状态内所有 proposal 使用同一原 actor/转移核。候选的拒绝、接受、辅助吸收和 STOP 返回均完整计费。

若 \(i=\beta=1/2\)，原 terminal 与条件 STOP 值均在 \([1,2]\)，则混合策略的值仍在 \([1,2]\)，但 lifted STOP 值在 \([1,3]\)。采样范围应扩大到 \(m=1,M=3\)，不能继续沿用仅含原 continuation 的上界 2。每个状态期望候选次数不超过 3，每步 cap \(R\) 的新增吸收 TV 不超过 \((2/3)^R\)，整条路径最多 \(HR\) 次候选。

此前仅含固定 STOP 边界时的 \(\kappa\le2/3\) 和特定 \(8/9\) 占用收缩常数也不能直接继承。这里可能有 \(U_t\) 接近 2，因而 \(\kappa_t\) 接近 \(3/4\)。使用最后一层 actor 的统一 score 界或重新推导相应矩界才是合法路径。

## 4. 随机交付不允许逐样本偷换单位

若实际停止后还要随机生成媒体、执行 codec 并由隐含 target 评分，原始交付 payoff \(G\) 可能是随机的。此时须先明确条件停止效用 \(F_t(s)\)，例如

\[
F_t(s)=\left(\mathbb E[1/G\mid\mathcal F_t]\right)^{-1}.
\]

\(F_t\) 是相对于 actor 当前可见信息的条件量。将每次随机得到的 \(G\) 都改成 \((G-i)/\beta\)，再经 harmonic 聚合，通常不会得到同一个 \(F_t\)。例如 \(G\) 等概率为 1 或 2、\(i=\beta=1/2\) 时，原 \(F=4/3\)，而逐样本变换后重新聚合得到 \(5/4\)。原因是 harmonic certainty equivalent 不具备平移等变性。

因此，实际接口需单独计算或学习条件 STOP 值，且只能以已到达的 public/feedback 状态为条件。离线 target 可以用于训练与交付评分，不能在动作选择前泄漏给 actor。本文的有限参考使用确定的条件 STOP 值，没有声称解决随机媒体交付的 critic 校准。

如果使用估计值 \(\widehat F\)，还需控制 lifted 值的误差。若 \(F-i\) 与 \(\widehat F-i\) 都不小于 \(d>0\)，则

\[
|\log\widehat W^{\rm stop}-\log W^{\rm stop}|
\le |\widehat F-F|/d.
\]

在 \(i=1/2\)、\(F,\widehat F\in[1,2]\) 时，该对数误差至多 \(2|\log\widehat F-\log F|\)。它可以并入已有完整核 TV 与路径梯度偏差界；正值参数化本身不证明误差足够小。

## 5. 正性边界与实际成本

若 \(F_t\le i_t\)，lift 不再是合法正 continuation，不能硬套倒数采样器。必须重新定义效用单位或使用适合该控制模型的求导方法；改变 \(i_t\) 或平移 utility 会改变非线性偏好，不是免费的数值修补。

动作相关 \(i_a,\beta_a\)、可学习效用与 actor 依赖的停止 payoff 也不在本式范围内。这些问题需保留新增的直接导数。把服务费用都隐藏到最后一个 payoff 而不声明偏好结构同样不可接受。

已知条件 STOP 值时，一个 STOP proposal 可能只需 critic 调用；真实部署交付仍需实际采样、四模态文件读回与评分。两类费用应分别测量。只有候选次数相同不能证明实际墙钟或能耗相同。

## 6. 实际有限参考

`learned_stop_harmonic_reference.py` 复用已发布的精确 Dual 算术，独立构造两状态、三个动作（STOP 与两个 continuation）、三步时域的 16 个有理数模型。每个 actor 有两个独立方向。它比较完整递归 Dual 梯度与辅助 edge 占用，并枚举全部确定 Markov 策略。

| 实际执行项 | 数量 |
| --- | ---: |
| 有限模型 | 16 |
| actor 方向 | 2 |
| 完整枚举的纯策略 | 11,664 |
| 四种 cap 的逐轮 race/alive 核对 | 384 |

全部梯度相等、纯策略 Bellman 最优值一致、候选成本和分布检查均为精确有理数。原始结果 SHA-256 为 `fc90fac1b4240645cbf43a99da5a7622202cc6b953f423a6c263b8e01b33a201`。完整结果保留所有模型和 cap，零神经调用、零随机抽样、零 optimizer 更新。一般结论来自上面的证明，而非从有限枚举外推。

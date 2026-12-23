# 严格接受规则的含义与量化误差保证

本说明解释已经冻结的规则，不改变模型、训练协议、原 codec、Q32 舍入、区间核心或接受阈值。讨论对象是固定八个训练上下文的**实际序列化输出 law**；连续 surrogate 只负责提出候选参数。

源码依据是固定 commit 0da0c244afc878464e9e68d2667eeb763213cf32 的 [neural_media_codecs.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0da0c244afc878464e9e68d2667eeb763213cf32/experiments/multimodal_output_portfolio/control/continuation_20261217/neural_media_worker_typed_v2/neural_media_codecs.py) 中的 joint_quality、fee、q32，以及 [neural_media_tree.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0da0c244afc878464e9e68d2667eeb763213cf32/experiments/multimodal_output_portfolio/control/continuation_20261217/neural_media_worker_typed_v2/neural_media_tree.py) 中的 build_tree、evaluate_tree、strict_batch、improvement。本轮 [run_worker.py](run_worker.py) 复用这些规则，保留四轮中的拒绝结果。

## 1. 被核验的是联合分布的 CE

对有限概率 law \(p=(p_a)_a\)、实数回报 \(R=(R_a)_a\) 和固定 \(\eta>0\)，定义
\[
C_{\eta,p}(R)
=-\frac{1}{\eta}\log\!\left(\sum_a p_a e^{-\eta R_a}\right),
\qquad p_a\ge0,\quad\sum_a p_a=1.
\]

本实验 \(\eta=1\)。每个上下文有 73 个实际叶，整数权重之和为 1024；八个上下文取均匀混合。因此参数 \(\theta\) 对应的训练目标是
\[
J(\theta)
=-\log\!\left[
\frac{1}{8192}
\sum_{i=1}^{8}\sum_{\ell=1}^{73}
n_{\theta,i,\ell}\,
e^{-R_{\theta,i,\ell}}
\right].
\]

这里的 \(n_{\theta,i,\ell}\) 来自该模型实际策略概率的原整数分配规则，\(R_{\theta,i,\ell}\) 来自该模型已经生成、序列化并解码的媒体。目标只交给后续 evaluator。strict_batch 将全部 \(8\times73=584\) 个原子及总权重 8192 交给区间核心；它没有先算八个 CE 再求算术平均。上述构造与计数见原 tree 源码。

若第 \(i\) 个上下文自身的 CE 为 \(J_i\)，则
\[
J=-\log\!\left(\frac18\sum_{i=1}^8 e^{-J_i}\right),
\]
一般不等于 \(\frac18\sum_i J_i\)。接受规则核验的是前一个联合目标。

## 2. 平移等变与 sup 范数下的 1-Lipschitz 性

**平移等变。** 对与原子无关的确定常数 \(c\)，
\[
C_{\eta,p}(R+c)
=-\frac1\eta\log\!\left(e^{-\eta c}
\sum_a p_a e^{-\eta R_a}\right)
=C_{\eta,p}(R)+c.
\]

**单调性。** 若全部原子都有 \(R_a\le S_a\)，则
\(e^{-\eta R_a}\ge e^{-\eta S_a}\)，从而
\(C_{\eta,p}(R)\le C_{\eta,p}(S)\)。

**1-Lipschitz 界。** 若
\[
\|R-S\|_\infty=\max_a|R_a-S_a|\le\delta,
\]
就有逐原子的 \(S-\delta\le R\le S+\delta\)。结合上面两条性质，
\[
C_{\eta,p}(S)-\delta
\le C_{\eta,p}(R)
\le C_{\eta,p}(S)+\delta,
\]
因此
\[
\boxed{|C_{\eta,p}(R)-C_{\eta,p}(S)|\le\delta.}
\]

该结论不要求各个原子独立，也不依赖原子数、概率的均匀性或本实验特定的 \(\eta=1\)。一次应用中的 \(R,S\) 使用同一个 law \(p\)：这里它们是**同一模型自己的实际回报与其舍入回报**。比较两个模型时，分别对各自 law 应用此界；不要求新旧模型概率相同。

## 3. 原 Q32 舍入的确切误差

原 codec 对已构造的有理数回报计算
\[
k_a=\operatorname{round}(2^{32}R_a),\qquad
\widehat R_a=k_a/2^{32}.
\]
证明直接使用原 q32 逐原子显式检查的界
\[
|R_a-\widehat R_a|\le2^{-33}=:\delta.
\]
这不是另设的经验容差，而是原 q32 直接执行的界。原质量和费用使回报落在其允许的 \([-1,1]\) 范围内。

令 \(\widehat J(\theta)=C_{1,p_\theta}(\widehat R_\theta)\)。上一节给出每个模型各自的
\[
|J(\theta)-\widehat J(\theta)|\le\delta.
\]
区间核心给出的 \([L_\theta,U_\theta]\) 包围的是 \(\widehat J(\theta)\)，因此
\[
J(\theta)\in[L_\theta-\delta,\ U_\theta+\delta].
\]
区间核心自身的 enclosure 宽度已包含在 \(L,U\) 中；这里额外计入的只是 Q32 回报舍入。

## 4. 原严格 gate 保证正的实际训练增益

令 old 表示当前保留模型，new 表示这轮候选。新旧概率、实际输出和回报都可以不同。分别使用上面的包围：
\[
\begin{aligned}
J_{\mathrm{new}}-J_{\mathrm{old}}
&\ge (L_{\mathrm{new}}-\delta)
      -(U_{\mathrm{old}}+\delta)\\
&=L_{\mathrm{new}}-U_{\mathrm{old}}-2^{-32}.
\end{aligned}
\]

原 improvement 的接受条件正是
\[
L_{\mathrm{new}}-U_{\mathrm{old}}>2^{-32}.
\]
因此对每个被接受候选，定义其保存的可验证增益下界
\[
\gamma
:=L_{\mathrm{new}}-U_{\mathrm{old}}-2^{-32}>0,
\]
就有
\[
\boxed{J_{\mathrm{new}}-J_{\mathrm{old}}\ge\gamma>0.}
\]

阈值 \(2^{-32}=2\delta\) 支付的是**两个模型各一次**的最坏 Q32 误差。不能把接受条件改述成“每次实际 CE 增益都大于 \(2^{-32}\)”：例如区间差只比该阈值大一个很小的 \(\varepsilon>0\) 时，得到的实际增益下界只是 \(\varepsilon\)。

这也不要求逐叶回报都改善。整体联合 CE 可以上升，而某些原子、某一模态或某个上下文变差；这些分项仍须如实报告。

## 5. 四轮保留、拒绝和累计增益

记第 \(t\) 轮保留模型为 \(\theta_t\)，候选为 \(\widetilde\theta_t\)。本轮 worker 的固定规则是：

- 接受：令 \(\theta_{t+1}=\widetilde\theta_t\)，同时把其严格区间保存为下一轮的当前区间。
- 拒绝：保留原 \(\theta_t\) 及其原区间；候选 checkpoint、完整梯度、实际输出和拒绝记录仍落盘。

在固定数据、费用、输出 law 定义与正确 enclosure 的条件下，四轮保留模型满足
\[
J(\theta_4)-J(\theta_0)
\ge\sum_{t\in\mathcal A}\gamma_t,
\]
其中 \(\mathcal A\) 是实际被接受的轮次集合。该式是逐轮增益的望远镜求和；被拒绝的一轮贡献为零。

若四轮全部拒绝，保留的参数字节与初始参数字节相同，保留区间也是初始区间。梯度计算、被拒绝候选及审计计数仍可能已产生工作和输出，不能把“零更新”表述成“没有执行计算”。四轮拒绝也不证明找到了全局最优：该规则只判断实际提出的四个候选。

## 6. 三条解释边界

**Surrogate 与实际 gate。** soft_partition 产生候选更新方向，但没有被证明等于实际整数策略和序列化媒体 law 的导数。训练单调性来自候选之后的实际生成、解码、严格区间比较与拒绝保留；它不依赖把 surrogate 宣称为无偏或精确梯度。保证仅适用于这八个训练上下文，不能推出 eval 改善、三臂优劣或总体泛化收益。

原 soft_partition 返回正的软分布配分函数 \(Z_{\rm soft}\)，而不是负 CE 本身。令 \(C_{\rm soft}=-\log Z_{\rm soft}\)，则在可微点
\[
\nabla C_{\rm soft}=-\frac{\nabla Z_{\rm soft}}{Z_{\rm soft}}.
\]
所以原减小 \(Z_{\rm soft}\) 的梯度方向与增大软 CE 的方向一致，差一个正的尺度；这解释了它与熵风险目标的关系。具体步长、全局范数缩放和投影仍按原代码执行。这一关系属于软输出分布，真实量化输出的接受保证仍由上面的 gate 给出。

**路径费用在 CE 内部。** 原叶回报是
\[
R=G-c_D,\qquad
G=(\operatorname{mean}_m q_m+\min_m q_m)/2,\qquad
c_D\in\{10/64,15/64,19/64\}.
\]
深度 \(D\) 是 law 中的路径变量，费用必须随每个叶进入 \(\exp[-(G-c_D)]\)。一般不能写成
\(C(G-c_D)=C(G)-\mathbb E[c_D]\)。
只有当另加费用 \(c\) 对全部原子是同一个确定常数时，平移等变才给出
\(C(R-c)=C(R)-c\)。

**Phase 工作尚未计入原 fee。** 原 fee 不包含额外 initial phase 的实际 RHS、channel、VJP、内存和墙钟工作。同样的 refinement 深度、同样四轮训练并不等于相同计算成本。某臂在当前 \(J\) 下胜出，也不能据此宣称计入全部成本后最优。费用函数若改变，必须按那个预先声明的目标重新计算对应 law 与保证。

以上保证针对固定、已记录的实际算法与经验 law。它不把编码器输出的语义质量、全神经实现或物理硬件的正确性当作已完成形式证明，也不把 target-informed oracle 诊断当成可部署策略。

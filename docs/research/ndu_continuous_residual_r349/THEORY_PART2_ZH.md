## 9. 直接策略残差强化：完整证明

设 T、T_π 是同一真实问题上的算子，分别在同一完备闭盒上以 q_*、q_π<1 收缩。终端和 STOP 使用相同合法 G。令其固定点分别为 V*、Vπ，冻结 W∈盒，且
\[
 \epsilon=\|W-TW\|_\infty,\qquad
 r_\pi=\|W-T_\pi W\|_\infty.
\]
由三角不等式和收缩性，
\[
 \|W-V^*\|\le\epsilon+q_*\|W-V^*\|,\qquad
 \|W-V^\pi\|\le r_\pi+q_\pi\|W-V^\pi\|.
\]
移项后再用三角不等式即得 (D3)。无需从 W 的值误差再估计一次 V* 上的 greedy 误差。

当共同 q 可用且
\[
 \delta=\|TW-T_\pi W\|_\infty
\]
时，\(r_\pi\le\epsilon+\delta\)。在 T 是全部合法动作的最大值时逐点 \(TW-T_\pi W\ge0\)。因此
\[
 \boxed{\|V^*-V^\pi\|_\infty\le\frac{2\epsilon+\delta}{1-q}.}
 \tag{D13}
\]
若直接得到更小的 \(r_\pi\) 上界，应优先使用 (D3)，不必先放大到 ε+δ。

历史界仍成立。具体地，
\[
 (1-q)\|V^*-V^\pi\|
 \le\|TV^*-T_\pi V^*\|
 \le2q\|W-V^*\|+\delta
 \le\frac{2q\epsilon}{1-q}+\delta.
\]
故可报告
\[
 \boxed{\|V^*-V^\pi\|
 \le\min\left\{
 \frac{\epsilon+r_\pi}{1-q},\
 \frac{2q\epsilon}{(1-q)^2}+\frac{\delta}{1-q}
 \right\}.}                                           \tag{D14}
\]
如果只使用 rπ≤ε+δ，新的 ε 系数在 q≥1/2 时不大于旧系数；q<1/2 时旧式可能更紧。不存在需要删除历史式子的理由。不同 q 时保留 (D3)，或用共同上界 q=max(q_*,q_π) 后再比较，不可把较小 q_π 冒充 T 的收缩率。

### 与 R349 已有同时区间的接合

设同一置信事件上真实每个动作 backup 属于 [L_a(s),U_a(s)]。对实际选定并冻结的策略 π，定义
\[
 \bar r_\pi=\sup_s\max\{|W(s)-L_{\pi(s)}(s)|,\,
                         |W(s)-U_{\pi(s)}(s)|\}.
\]
它直接包住真实 rπ；已校准的 ε_cal 同样包住 ε。于是新结论是
\[
 \|V^*-V^\pi\|
 \le\frac{\epsilon_{\rm cal}}{1-q_*}
      +\frac{\bar r_\pi}{1-q_\pi}.                     \tag{D15}
\]
可以再与历史 C8 使用共同 q 的上界取 min。π 可根据同一批事前冻结动作的同时区间选择；这是同一事件内的确定性后处理，不增加采样，也不授权事后新增动作／critic／目标。所有失败、STOP 和终端行都属于所保证集合。固定基线必须使用基线自己的 π 行，不能改用 max-lower 候选行。

定理不要求优化器或 actor 是神经网络。若拟部署 actor 不能逐状态实现该 π，必须改用它真实产生的策略算子及其 residual；不能借表格 π 的保证跨过蒸馏误差。

## 10. h→0 时的改进与有限 horizon

在本稿共同步长和 κ 下，q_h=(1+hκ)^{-1}。假设真正的统一残差满足
\[
 \epsilon_h\le h e,\qquad \delta_h\le h\eta.
\]
新式给出
\[
 \|V_h^*-V_h^\pi\|\le
 \frac{1+h\kappa}{\kappa}(2e+\eta),                    \tag{D16}
\]
其 h→0 极限有限。历史式给出的 ε 项则为
\(2e(1+h\kappa)/(h\kappa^2)\)，保守地爆炸为 1/h。这里改善的是证明中的放大因子，没有删除任何真实数据／模型／优化误差。

有限 horizon 可以不经无限期固定点。令 k=0,…,N，T_N 使用真实 G，W_N 的终端误差为 e_T。对每层定义
\[
 \epsilon_k=\|W_k-T_kW_{k+1}\|,\qquad
 r_{\pi,k}=\|W_k-T_{\pi,k}W_{k+1}\|,
 \quad Q_{k,\ell}=\prod_{j=k}^{\ell-1}q_j,\quad Q_{k,k}=1.
\]
逐层递推两种值误差，得到
\[
 \|V_k^*-V_k^\pi\|
 \le2Q_{k,N}e_T+
   \sum_{\ell=k}^{N-1}Q_{k,\ell}(\epsilon_\ell+r_{\pi,\ell}). \tag{D17}
\]
若终端直接赋 G，则 e_T=0。共同 q_h、n=N-k、ε_k≤he、rπ,k≤h(e+η) 时，
\[
 \|V_k^*-V_k^\pi\|
 \le2q_h^n e_T+
 \frac{(1+h\kappa)(1-q_h^n)}{\kappa}(2e+\eta).
\]
令 nh=T-t，极限为
\[
 2e^{-\kappa(T-t)}e_T+
 A_\kappa(T-t)(2e+\eta),\qquad
 A_\kappa(s)=\frac{1-e^{-\kappa s}}{\kappa}.             \tag{D18}
\]
若只有非扩张 q≤1，有限 horizon 的原递推仍有效，可用 A_0(s)=s；但无限期的 1/(1-q) 定理不适用。

以上 residual 必须包含 STOP 行。若 π 在 W 与 G 相差 O(1) 的状态错误停止，该行的 residual 就是 O(1)，不能因为 continuation PDE residual 很小而把它登记为 O(h)。状态依赖 h_j 的问题须沿实际 q_j 或 h_min 重新计界，不能用某个“平均步长”套 (D16)。

## 11. 直接 PDE residual 的条件性策略界

本节不是从有限样本拟合 loss 推出 PDE residual，而是在真实统一 residual 已知、相关 PDE 已有解且满足比较的前提下证明一个验证界。

记
\[
 \mathcal F^u[W]=W_t+\mathcal L^uW-c^u-r^u(W)
 -\beta^u(\sqrt{1+\|\sigma^{u\top}DW\|^2}-1),\quad
 \mathcal F^*[W]=\sup_u\mathcal F^u[W].
\]
先考虑没有空间边界的 continuation 问题；若有退出边界，要求 W 在该边界精确取同一 G，或将真实边界误差另外加入 barrier，不能只计终时误差。假设 W 光滑且
\[
 |\mathcal F^*[W]|\le e,\quad
 0\le\mathcal F^*[W]-\mathcal F^\pi[W]\le\eta,\quad
 |W(T,\cdot)-G|\le e_T.
\]
则 \(|\mathcal F^\pi[W]|\le e+\eta\)。定义
\[
 a_e(t)=e_T e^{-\kappa(T-t)}+eA_\kappa(T-t),\qquad
 a_e'=\kappa a_e-e.
\]
空间常数的加减不改变 DW、D²W 或平方根风险。由 r_v^u≥κ，
\[
 \mathcal F^u[W+a_e]\le\mathcal F^u[W]+a_e'-\kappa a_e
 =\mathcal F^u[W]-e,
\]
\[
 \mathcal F^u[W-a_e]\ge\mathcal F^u[W]-a_e'+\kappa a_e
 =\mathcal F^u[W]+e.
\]
故 W+a_e 是 proper 方程 \(-\mathcal F^*=0\) 的 supersolution，W-a_e 是 subsolution；终端顺序正确。比较给 \(|V^*-W|\le a_e\)。对 π 用 e+η 得 \(|V^\pi-W|\le a_{e+\eta}\)。因此
\[
 \boxed{\|V^*(t,\cdot)-V^\pi(t,\cdot)\|_\infty
 \le 2e_Te^{-\kappa(T-t)}+
 A_\kappa(T-t)(2e+\eta).}                             \tag{D19}
\]
这里假设比较适用于这些有界 barrier 的值域；若 barrier 越出原盒，须有相应的方程延拓／比较条件，不把离散盒内单调性偷换为盒外结论。

### 自由 STOP 的额外条件

可以给出一个明确的充分版本。设 W≥G，
\[
 \mathcal F^*[W]\le e\ \text{处处},\qquad
 \mathcal F^*[W]\ge-e\ \text{在}\ \{W>G\},
\]
并保留终端误差 e_T。上 barrier 仍在 obstacle 之上；对下 barrier，若 W-a_e≤G，则 subsolution 的 obstacle 条件自动成立；若 W-a_e>G，则 W>G，可用刚才的 continuation 下界。故 obstacle 比较同样给 \(|V^*-W|\le a_e\)。

固定策略还须在实际 continuation 区域有 \(|\mathcal F^\pi[W]|\le e+\eta\)，在其实际 STOP 区域有 \(|W-G|\le\zeta_\pi\)。对它可用
\[
 a_\pi(t)=\zeta_\pi+e_Te^{-\kappa(T-t)}
 +(e+\eta)A_\kappa(T-t).
\]
其导数满足 \(a_\pi'-\kappa a_\pi\le-(e+\eta)\)，边界与终端顺序成立。相同证明给 (D19) 右端再加 ζπ。特别地，若只在 W=G 停止、只在 W>G 继续，且 continuation 动作是 η-Hamiltonian-greedy，则 ζπ=0，continuation residual 条件由上述假设推出。

这些是额外的真实 obstacle／policy 条件，不是只检查 \(\mathcal F^*[W]\) 的平均训练误差。固定边界或停止集合的比较、策略 admissibility 亦须成立。

反例：单一确定状态、ρ>0、λ=β=c=0、终时 T、合法 STOP 值恒为 -1。函数 \(W(t)=-e^{-\rho(T-t)}\) 满足精确 continuation PDE 与正确终值；最优等待到 T 的值就是 W。若策略立即 STOP，则值为 -1，损失 \(1-e^{-\rho(T-t)}>0\)。仅 continuation residual=0 不控制该策略；其 STOP residual \(W-G\) 非零。这不需要无限等待或改变终端。

## 12. 采样尺度：改善全局因子不等于免费校准

对 R349 的事前冻结有限 K 个组合，使用同一个 \([-M,0]\) 取值范围和固定样本数。其已证明的同时事件给
\[
 e_\mu\le M a_n,\quad e_v\le3M^2a_n,\quad
 a_n=\sqrt{\log(4K/\delta)/(2n)}.
\]
对原 scaled-sqrt 风险，
\[
 \left|\frac{d}{dv}h\beta(\sqrt{1+v/h}-1)\right|
 =\frac{\beta}{2\sqrt{1+v/h}}\le\beta/2.
\]
所以在费用率误差为 e_c 时，单步 backup 误差至多
\[
 \frac{(M+\tfrac32\beta M^2)a_n+h e_c}{d_h}.            \tag{D20}
\]
h 没有额外乘在方差误差项前。若费用界另以失败概率 δ_c 成立，应把总失败概率记为 δ+δ_c，或预先共同分配一个总预算；直接 residual 后处理本身不增加新采样概率。若总费用而非费用率有误差 e_total，应将 he_c 换为 e_total。总费用误差不随 h 缩小会导致归一化残差发散；随机费用与结果相关时还必须使用原联合目标。

为把纯统计 backup 误差控制为 hξ，一个充分固定样本数为
\[
 n\ge
 \frac{(M+\tfrac32\beta M^2)^2}{2d_h^2h^2\xi^2}
 \log\frac{4K}{\delta}.                               \tag{D21}
\]
在其余量固定时为 O(h^{-2} log(K/δ))。这是每个被冻结组合的保守充分数，不是必要下界，也不是整个轨迹的总样本数。

若所有 ε、δ 中的统计项都按区间宽度 O(n^{-1/2}) 控制，旧 C8 的 \((1-q_h)^{-2}\) 项要求该误差缩到 O(h²) 才能维持固定全局预算，对应保守的 O(h^{-4}) 充分样本尺度；新 (D13) 只要求 O(h)，相应降为 O(h^{-2})。该比较假定同样的真实 critic 偏差与优化误差预算，不能只缩采样项而忽略其余 residual。若仅 δ 有误差而 ε 已为零，旧式原本就没有平方分母的那项，不能宣称同样的四次方改善。

利用增量结构还可能更紧，但属于新的条件定理。例如若事前证明对全部相关组合
\[
 |W(t+h,X_h)-W(t,x)|\le C\sqrt h \quad\text{几乎处处},
\]
则对增量 Z 使用 Hoeffding：均值误差 O(√h/√n)，二阶矩和方差误差 O(h/√n)，达到 O(h) 需要的保守均值样本尺度可为 O(h^{-1})。精确 Brownian 增量一般无这种确定支持界；W 有界也不使增量支持缩为 C√h。不能将这个条件直接写进真实扩散实验。若改用方差敏感的界／局部化截断，须另外证明尾项、同时事件和随机停止有效性。

在时间／状态／动作网格随 h 加密时，K=K_h、整条路径步数及外部生成费用也会变化；它们全部计入工作量。跨组合合法共享随机数不消除每个组合内部的样本条件。 同一 capture 的分组均值一般会改变原单次结果的方差和风险目标；必须证明所用一阶、二阶矩估计针对同一原联合 law，不能仅把相关样本先平均就宣称校准了原风险。事后根据效果增减 n、丢弃失败、重用调参集或随机停止，都不在固定 n 的同时事件内。

外部样本的真实取得需要时间和费用。若为估计一步而新增的生成／规划时间已超过 h，就不能同时声称这些调用属于同一个原 h-step。离线校准／跨请求摊销须在明确的新账上处理；样本数的渐近公式不是无成本或可在任意短物理时钟内完成的操作承诺。

## 13. 有限校准点、连续状态与 C0／C1 之间的缺口

有限 K 的同时事件只能保证被冻结的 K 个组合。要升级为连续状态 supnorm，需另证例如覆盖网格半径及真实 residual 的已知模连续性、可验证抽象误差，或可用的统一函数类置信界。encoder 的高维状态、不同可行动作边界和变动的 critic 都可能破坏这些条件。事后宣称网络“平滑”不是该证明。具体地，有限采样点之外可取一个不含任何采样点的小开球，在其中加入光滑 bump；它在所有采样点及其邻域均为零，supnorm 却非零。没有事前统一的模连续性或函数类约束时，有限点记录无法排除这样的 residual。

单纯 C0 接近不能推出梯度控制。取内点附近
\[
 W_\varepsilon(x)=W(x)+\varepsilon\sin(x/\varepsilon^2).
\]
其值误差≤ε，而导数差可达 1/ε；乘一个固定光滑局部 cutoff 仍有同样反例，并可把值保持在负盒内部。故小的均值重建损失／值区间／局部 C0 模型误差不自动控制 DV、D²V、actor gradient 或共享 encoder 的参数梯度。h 依赖 critic 若导数失控，也不能把固定测试函数的 o(h) 一致性直接套上它。

(D4) 的 Var=O(h) 也是对所声明光滑测试函数的结论；任意有界或 h 依赖 critic 并不自动满足这一尺度，不能仅靠取值在盒内来证明 ε_h=O(h)。

(D19) 使用的是含真实生成元、完整梯度风险和边界的统一 PDE residual；(D15) 使用的是真实离散 backup 的统一 residual。两者都不是训练集上的平均监督 loss。

## 14. encoder → 初态 → 多模态组合：同一数学对象的接线

一个不换目标的接线必须逐项绑定如下对象：

| 阶段 | 本稿对应对象 | 不能省略的前件 |
|---|---|---|
| 共同公开输入 | 观测 C、版本固定的 z₀=E_θ(C) | 同一请求、相同公开信息；隐藏目标不进入状态键 |
| 动态状态 | X=(z、实际输出／公共信念、剩余预算、时钟等) | 该状态对受控 law 足够；否则量化状态抽象误差 |
| 多模态控制 | u∈U(t,X) | 真正可执行的分配、COPY／生成／继续／STOP、完整成本和合法预算 |
| 共同后继 | b^u、σ^u 或相应联合核 | 同次联合输出、共享噪声及跨模态协方差；不是独立重排后的伪 law |
| 外部目标 | 完整终值 G 与真实 c | 使用输出 bytes／合法评价器／完成回执；内部置信度不代替真实质量 |
| critic／controller | 同一 V 的值、梯度、Hessian 及完整 Hamiltonian | jet、law、clock、budget 同一上下文，付费规划成本不移出账 |
| 采用与下一请求 | 实际部署版本及完整后续费用 | 保存权重不是已采用；相同输出也不代表执行费用相同 |

在同一固定 jet \((V,p,D^2V)\) 上，若真实漂移和成本具有适当仿射结构、扩散为
\(\sigma^u=\sigma_0+\sum_i u_i\sigma_i\)，则 Hamiltonian 的风险恰是
\[
 -\beta\{\sqrt{1+\|a+Gu\|^2}-1\},\qquad
 a=\sigma_0^\top p,\quad G_i=\sigma_i^\top p.           \tag{D22}
\]
漂移和完整二阶项必须另行组装；若它们确实可写为
\(k+\ell^\top u-\tfrac12u^\top Ru\) 且已证 R≥0，才得到一个凹的局部分配问题。R≥0 不由“是价值 Hessian”自动推出。不得删掉 σ₀ 的交叉项、将 G 的列正交化或将 (D22) 改为二次风险后仍沿用原问题名称。现有固定域的 FrozenJet 求值／支持 gap 可以作为这个局部接缝；它不证明 jet 真实、整个 PDE、一般 SOCP 或真实多模态 law 已闭合。

若 θ 只影响初态，且同一最优值确实可微，则
\[
 D_\theta J=(D_\theta E_\theta(C))^\top
             D_zV^*(t,E_\theta(C),\ldots).             \tag{D23}
\]
若 θ 还改变生成曲线、b、σ、费用、时钟、终值、策略类或条件 law，则还有相应直接项；只把 z 的 cotangent 传给 encoder 会漏项。STOP／动作并列处不应先假设唯一经典梯度，值收敛也不证明该梯度收敛。

一个固定 h 的可核说明是：ρ、λ、β、c 固定，下一随机值 X_θ 和同支持条件密度 p_θ 可微，满足交换微分的支配条件，记 \(S_\theta=\partial_\theta\log p_\theta\)、μ=EX、v=Var(X)、s=√(1+v/h)。则
\[
 \partial_\theta F_h
 =\mathbb E[(1-\beta(X-\mu)/s)\partial_\theta X]
 +\mathbb E[(X-\tfrac{\beta}{2s}(X-\mu)^2)S_\theta].
 \tag{D24}
\]
由 \(\partial_\theta\mu=E\partial_\theta X+E[XS_\theta]\)、
\(\partial_\theta v=2E[(X-\mu)\partial_\theta X]+E[(X-\mu)^2S_\theta]\)
及 E Sθ=0 直接得出。再除同一次 H′ 才是根的导数。系数改变时还须对原方程的系数项求导。这个式子只是条件性微分恒等式，不替代真实 density、共同支持、score／重参数化实现或独立数值资格。

对非马尔可夫公共历史、随机 prepay／partial signal、跳跃 decoder、异步完成和离散媒体 bytes，本稿不强行造一个扩散状态。应保留原有限历史树／事件模型，或先给出到连续模型的可验证近似及误差预算。单步浮点 forward、区间根、真实生成回执和外部任务质量分别是不同证据。

## 15. 本轮结论的资格边界

本稿证明并封存：

- 在明确条件下原 scaled-sqrt backup 的统一一阶测试函数一致性；
- 二次替代的确切模型误差与一个不随 h 消失的反例；
- 完整协方差的必要性及错误对角近似可反转动作的反例；
- 同一真实算子的直接 residual 策略界、不同 q 版本、旧新取 min、有限 horizon 版本；
- 以 PDE 比较为前件的 normalized residual／approximate-greedy 验证界及 STOP 附加条件；
- 既有固定范围 Hoeffding 充分样本尺度的改善与连续状态／C1 不可自动推广的范围。

本稿没有证明：实际自然 encoder 状态已 Markov、外部 law 已校准、共享神经类的可实现性、完整数值格式已通过 Barles–Souganidis 条件、实测控制收益、全系统 HIA 原生化或机器区间已覆盖新公式。没有新科学入口、没有复跑 R348/R349、没有更改旧失败或负结果。

## 来源与继承关系

[BS91] G. Barles and P. E. Souganidis, “Convergence of approximation schemes for fully nonlinear second order equations”, Asymptotic Analysis 4 (1991), 271–283。核读 §2、Theorem 2.1、边界讨论；原文链接：
https://benjaminmoll.com/wp-content/uploads/2021/04/barles-souganidis.pdf
本包只保留书目信息、定位和自写短摘要，不复制受版权保护的完整论文。

[R348] 本项目已审 23 式正文，Git blob 5ca24f39ef479e9cf38f1883293aa38e8921e85d；22,632 B，SHA256 337a40a09a40ce29e2aab7643fda38ffa5de14ca3860e9f1c688770b528eea5f。原字作为 lineage 保留。

[R349-original] 十二式原候选及独立纸面审阅，完整包 aca4e961312ac352e25bf44c2fb5cefecc804065；原候选 12,659 B，SHA256 ee7d454ab943c40b6fe7d0b8f6fb5204179eeedd27fc961d780cbbf4173d7d7e。原候选仍按原身份保留。Root 后续修订／发布另有身份，本稿不冒称该历史原件等于最新修订。

(D1)–(D24) 是本轮独立推导；仅 [BS91] 的条件性收敛框架归于该论文。所有纸面反例均未执行数值参考。

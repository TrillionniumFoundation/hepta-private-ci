# 编码、动力学与联合输出误差如何传递到 NDU 和策略损失

## 结论与用途

本文给出本项目的条件性推导，将 encoder 初值、forward dynamics、递归 NDU driver、终端 decoder 的误差连接到同一策略类中的真实效用损失。它补充 GENERAL_RECURSIVE_NDU_FORWARD_HJB_VARIATION_ZH.md（Git blob 36379dc312b6d3b3e73d632354f23522c8493995）的 HJB、伴随与局部改进公式。

连续情形得到显式误差上界 \(\mathcal E_T\)，以及模型内优化误差为 \(\delta_{\rm opt}\) 时的真实策略损失 \(2\mathcal E_T+\delta_{\rm opt}\)。离散 entropic 情形给出联合转移核总变差误差的传播界，保留风险参数、收益跨度及规划时域的作用。

以下是数学推导。误差常数和统一覆盖条件尚需用实际模型验证；当前重复前向、有限样本指标和源码检查不提供这些常数。连续结论适用于明确的连续 Lipschitz 系统；硬 STOP、first-passage/reset、量化和离散取样另有边界条件。

## 一、共同状态空间与可比较的策略

固定输入 \(o\)、有限时域 \(T\)、维数 \(d\) 的 Brownian motion \(W\)，取其通常增广自然过滤，使 Brownian 表示性质成立。初值在这里为确定量；随机输入可以在满足相应表示性质的条件框架逐输入处理，不能任意扩大过滤后仍遗漏正交鞅项。

真实状态与学习系统使用同一 \(W\) 耦合：

\[
dX_t=b(t,X_t,\pi(t,X_t))dt+\sigma(t,X_t,\pi(t,X_t))dW_t,
\qquad X_0=\phi(o),
\]

\[
d\widehat X_t=\widehat b(t,\widehat X_t,\pi(t,\widehat X_t))dt+
\widehat\sigma(t,\widehat X_t,\pi(t,\widehat X_t))dW_t,
\qquad \widehat X_0=LE_\omega(o).
\]

\(L\) 把 encoder 表示放入同一个可比较状态空间。没有真实决策状态 \(\phi\)、提升映射及误差关系，就不能把两个不同维数向量的距离直接称为初值误差。共同噪声是分析耦合，不要求部署时知道真实轨迹或共享模拟器的内部随机数。

固定策略类 \(\Pi\)，反馈策略有统一状态 Lipschitz 常数 \(L_\pi\)，控制集合与可行性约束一致。定义闭环 \(b_\pi(t,x)=b(t,x,\pi(t,x))\) 与 \(\sigma_\pi\)。假设各 \(\pi\) 的闭环系数分别满足统一 \(L_b,L_\sigma\) Lipschitz 界，扩散使用 Frobenius 范数；并有通常的可测性、线性增长和平方可积性，保证唯一强解。

同时假设学习 SDE 也有唯一平方可积强解，例如其闭环系数满足适当的 Lipschitz 与线性增长条件；无需强制其常数等于真实系统的 \(L_b,L_\sigma\)，以下误差界仅使用真实闭环常数和显式模型残差。

沿学习轨迹，假设

\[
\mathbb E\lVert b_\pi(t,\widehat X_t)-\widehat b_\pi(t,\widehat X_t)\rVert^2\leq\varepsilon_b(t)^2,
\quad
\mathbb E\lVert\sigma_\pi(t,\widehat X_t)-\widehat\sigma_\pi(t,\widehat X_t)\rVert_F^2\leq\varepsilon_\sigma(t)^2.
\]

逐点统一误差界足以推出这些条件，但不是唯一选择。期望分布随策略变化；单一旧策略的数据不足以证明对整个 \(\Pi\) 的统一界。

记 \(m_0=\lVert\phi(o)-LE_\omega(o)\rVert^2\)。任取 \(u,v>0\)，定义

\[
A=2L_b+u+(1+v)L_\sigma^2,\qquad
B(t)=\varepsilon_b(t)^2/u+(1+1/v)\varepsilon_\sigma(t)^2,
\]

\[
M_t=e^{At}m_0+\int_0^t e^{A(t-s)}B(s)ds.
\]

**命题 1（forward 耦合误差）。** 对每一 admissible \(\pi\)，有 \(\mathbb E\lVert X_t-\widehat X_t\rVert^2\leq M_t\)。

**证明。** 对 \(\Delta X=X-\widehat X\) 用 Itô 公式。drift 差拆成真实闭环状态差与同一学习状态处的模型残差。前者内积贡献至多 \(2L_b\mathbb E\lVert\Delta X\rVert^2\)，后者由 Young 不等式至多 \(u\mathbb E\lVert\Delta X\rVert^2+\varepsilon_b^2/u\)。扩散差用 \(\lVert a+c\rVert_F^2\leq(1+v)\lVert a\rVert_F^2+(1+1/v)\lVert c\rVert_F^2\)。因此 \(m'(t)\leq A m(t)+B(t)\) 几乎处处成立；局部化、平方可积性与 Grönwall 不等式给出结论。这控制固定时刻的均方误差，不自动控制 hitting time 或整个区间的最大误差。证毕。

## 二、一般递归 NDU 的 driver 与终端误差

真实与学习系统的标量 BSDE 为

\[
dY_t=-g(t,X_t,Y_t,Z_t,\pi(t,X_t))dt+Z_t\,dW_t,\quad Y_T=G(X_T),
\]

\[
d\widehat Y_t=-\widehat g(t,\widehat X_t,\widehat Y_t,\widehat Z_t,\pi(t,\widehat X_t))dt+
\widehat Z_t\,dW_t,\quad \widehat Y_T=\widehat G(\widehat X_T).
\]

\(J(\pi)=Y_0\)，\(\widehat J(\pi)=\widehat Y_0\)。假设两个 BSDE 存在平方可积解，真实 \(g\) 关于 \(y,z\) 分别 Lipschitz，常数 \(L_y,L_z\)；关于状态与动作的统一常数为 \(L_x,L_a\)。真实终端函数 \(G\) 的 Lipschitz 常数为 \(L_G\)。

这里平方可积明确指 \(Y,\widehat Y\in S^2\)、\(Z,\widehat Z\in H^2\)：前者是适应连续过程且 \(\mathbb E\sup_{t\leq T}|Y_t|^2<\infty\)，后者可预测且 \(\mathbb E\int_0^T\lVert Z_t\rVert^2dt<\infty\)。

decoder、终端评分和终端成本一起进入 \(G\)，而不是另加一个未计入效用的免费输出头。沿学习路径，假设

\[
\lVert G(\widehat X_T)-\widehat G(\widehat X_T)\rVert_{L^2}\leq\varepsilon_G,
\]

\[
\left\lVert g(t,\widehat X_t,\widehat Y_t,\widehat Z_t,\pi(t,\widehat X_t))-
\widehat g(t,\widehat X_t,\widehat Y_t,\widehat Z_t,\pi(t,\widehat X_t))\right\rVert_{L^2}
\leq\varepsilon_g(t).
\]

这些量可含 reward model、风险偏好、已建模计算成本及 driver 近似误差；未知失败成本不能代入零。令 \(k=L_y+L_z^2/2\)，定义

\[
\boxed{\mathcal E_T=e^{kT}(L_G\sqrt{M_T}+\varepsilon_G)
+\int_0^T e^{kt}\big[(L_x+L_aL_\pi)\sqrt{M_t}+\varepsilon_g(t)\big]dt.}
\]

**命题 2（递归效用误差）。** 有 \(\lvert J(\pi)-\widehat J(\pi)\rvert\leq\mathcal E_T\)。条件统一成立时，该界同时适用于所有 \(\pi\in\Pi\)。

**证明。** 令 \(\Delta Y=Y-\widehat Y\)、\(\Delta Z=Z-\widehat Z\)。对真实 driver 的 \(y,z\) 差依次取差商，得到 progressively measurable 系数 \(\alpha_t,\beta_t\)，满足 \(\lvert\alpha_t\rvert\leq L_y\)、\(\lVert\beta_t\rVert\leq L_z\)，使

\[
d\Delta Y_t=-(\alpha_t\Delta Y_t+\beta_t\cdot\Delta Z_t+\rho_t)dt+\Delta Z_t\,dW_t,
\]

\[
\rho_t=g(t,X_t,\widehat Y_t,\widehat Z_t,\pi(t,X_t))-
\widehat g(t,\widehat X_t,\widehat Y_t,\widehat Z_t,\pi(t,\widehat X_t)).
\]

分母为零处差商设为零；多维 \(z\) 差商可沿 \(Z-\widehat Z\) 的方向定义，仍有上述范数界。定义正 integrating factor

\[
d\Gamma_t=\Gamma_t\alpha_tdt+\Gamma_t\beta_t\,dW_t,\qquad\Gamma_0=1.
\]

Itô 乘积公式、局部化与有界系数的可积性给出

\[
\Delta Y_0=\mathbb E\left[\Gamma_T\Delta G+\int_0^T\Gamma_t\rho_tdt\right].
\]

特别地，\(d\Gamma_t^2=(2\alpha_t+\lVert\beta_t\rVert^2)\Gamma_t^2dt+2\Gamma_t^2\beta_t dW_t\)，所以 \(\mathbb E\Gamma_t^2\leq e^{(2L_y+L_z^2)t}\)。亦可由显式随机指数和有界 \(\alpha,\beta\) 得到此矩界，保证乘积推导的可积性。

更明确地，有界系数给出 \(\Gamma\in S^2\)。乘积局部鞅的 integrand 为 \(\Gamma(\Delta Z+\beta\Delta Y)\)，其平方变差平方根的期望至多 \(\|\sup\Gamma\|_{L^2}\|(\int_0^T\lVert\Delta Z+\beta\Delta Y\rVert^2dt)^{1/2}\|_{L^2}<\infty\)。因此该局部鞅是 \(H^1\) 鞅，取期望合法，无需额外假设 \(Y,Z\) 的更高阶矩。

终端三角不等式给出 \(\lVert\Delta G\rVert_{L^2}\leq L_G\sqrt{M_T}+\varepsilon_G\)；driver 三角不等式及反馈 Lipschitz 界给出 \(\lVert\rho_t\rVert_{L^2}\leq(L_x+L_aL_\pi)\sqrt{M_t}+\varepsilon_g(t)\)。逐项用 Cauchy–Schwarz 并积分，得到 \(\mathcal E_T\)。证毕。

这里保留了 \(g_z\) 对误差放大的作用。二次 entropic driver \(g\propto-\lVert z\rVert^2\) 不满足全局有界 \(g_z\)；应用本命题须另有已验证的 \(Z\) 范围或二次 BSDE 稳定性分析。不能把 \(L_z\) 当作未经证明的常数。下文有限离散 entropic 界不需要这个连续全局 Lipschitz 假设。

## 三、模型内优化如何转成真实策略保证

**命题 3（同一策略类中的真实 regret）。** 假设命题 2 对 \(\Pi\) 统一成立，实际输出策略 \(\widehat\pi\in\Pi\) 满足

\[
\sup_{\pi\in\Pi}\widehat J(\pi)-\widehat J(\widehat\pi)\leq\delta_{\rm opt}.
\]

不要求最优策略取到，也有

\[
\boxed{\sup_{\pi\in\Pi}J(\pi)-J(\widehat\pi)\leq2\mathcal E_T+\delta_{\rm opt}.}
\]

**证明。** 对任意 \(\pi\)，依次插入 \(\widehat J(\pi)\)、\(\widehat J(\widehat\pi)\)，得 \(J(\pi)-J(\widehat\pi)\leq\mathcal E_T+\delta_{\rm opt}+\mathcal E_T\)，再取上确界。证毕。

若比较对象是所有可行策略，还需加表示和策略类缺口 \(\Delta_\Pi=\sup_{\pi\in\mathcal A}J(\pi)-\sup_{\pi\in\Pi}J(\pi)\)。共享参数、固定投影、有限 decoder 菜单及动作限制都可能使它严格为正。有限菜单精确最优不会使该缺口消失。

两份已评估策略还满足
\[
J(\pi_1)-J(\pi_0)\geq\widehat J(\pi_1)-\widehat J(\pi_0)-2\mathcal E_T.
\]
若两次模型值另各有绝对数值误差界 \(\varepsilon_{\rm num}\)，观测提高严格大于 \(2\mathcal E_T+2\varepsilon_{\rm num}\) 才足以由本界推出真实严格提高。统计误差需要额外覆盖保证，不能与浮点舍入界混写。

## 四、有限离散 entropic Bellman 核误差

令 \(P,Q\) 是同一有限下一状态（或完整联合结果）空间上的概率核。采用 \(\operatorname{TV}(P,Q)=\tfrac12\sum_z|P(z)-Q(z)|\)。对有界同一 payoff \(q\)，令 \(W_q=\max q-\min q\)、\(\eta>0\)，

\[
\mathcal C_\eta(P,q)=-\eta^{-1}\log\sum_zP(z)e^{-\eta q(z)}.
\]

**命题 4（联合核误差）。** 若 \(\operatorname{TV}(P,Q)\leq\delta\leq1\)，则

\[
\boxed{|\mathcal C_\eta(P,q)-\mathcal C_\eta(Q,q)|
\leq {1\over\eta}\log\big[1+\delta(e^{\eta W_q}-1)\big].}
\]

**证明。** 写 \(f=e^{-\eta q}\)，\(m=\min f>0\)、\(M=\max f\)。两概率分布总质量相同，故 \(|\mathbb E_Pf-\mathbb E_Qf|\leq\delta(M-m)\)。两期望均至少为 \(m\)，较大者除以较小者至多 \(1+\delta(M/m-1)=1+\delta(e^{\eta W_q}-1)\)。取对数并除以 \(\eta\) 即得。证毕。

\(\delta=0\) 或 \(W_q=0\) 时界为零；\(\eta\downarrow0\) 的极限为 \(\delta W_q\)。\(\eta W_q\) 很大时，微小联合核误差也可能严重影响风险敏感价值，不能仅用平均 reward 误差代替。

这里的核必须描述同时产生文本、图像、音频、视频、跨模态一致性及随机成本的**联合分布**。四个准确边缘不足以控制该总变差；相关结构可以保持所有边缘而改变非线性组合效用。已有 joint-versus-marginal 排名翻转例子与本命题兼容。

### 有限时域递推

在共同合法动作集合下，定义

\[
(T_t v)(s)=\sup_{a\in A_t(s)}\mathcal C_{\eta_t}
\big(P_t(\cdot\mid s,a),r_t(s,a,\cdot)+\gamma_t v(\cdot)\big),\qquad\gamma_t\geq0.
\]

\(\widehat T_t\) 使用 \(\widehat P_t,\widehat r_t\)，但相同 \(A_t,\eta_t,\gamma_t\)。假设所有 \((s,a)\) 的 TV 误差至多 \(\delta_t\)，reward 误差至多 \(\varepsilon_{r,t}\)，真实 payoff \(r_t+\gamma_t v_{t+1}\) 的跨度至多 \(W_t\)。由 CE 单调性和现金平移性质，

\[
\|v_t-\widehat v_t\|_\infty\leq
\varepsilon_{r,t}+\gamma_t\|v_{t+1}-\widehat v_{t+1}\|_\infty+K_t,
\quad K_t={\log[1+\delta_t(e^{\eta_tW_t}-1)]\over\eta_t}.
\]

证明时先在共同真实 payoff 上只更换核，应用命题 4；再在学习核上更换 payoff，利用 CE 的 sup 范数 1-Lipschitz。对共同动作取上确界不会扩大统一误差。\(\eta_t=0\) 时用期望及上述连续极限。

若终端误差为 \(\varepsilon_T\)，则

\[
e_0\leq\left(\prod_{j=0}^{T-1}\gamma_j\right)\varepsilon_T+
\sum_{t=0}^{T-1}\left(\prod_{j=0}^{t-1}\gamma_j\right)(\varepsilon_{r,t}+K_t).
\]

空乘积为 1。该式也适用于固定策略；把共同有限历史作为状态即可覆盖同一 admissible 历史策略类。如果要对所有策略同时使用一个 \(e_0\)，跨度与局部误差界也须覆盖全部这些策略，不能只覆盖一个最优 value 表。

模型内 \(\delta_{\rm opt}\)-最优策略因而有真实 regret 至多 \(2e_0+\delta_{\rm opt}\)。这给出有限 joint-output portfolio 控制器的验收路径：验证联合核和 reward 范围，有界求解 Bellman 算子，保留数值与优化残差。

给定当前状态动作后确定的成本 \(c(s,a)\) 满足 \(\mathcal C_\eta(P,q-c)=\mathcal C_\eta(P,q)-c\)。随机耗时、失败及随机计算费用必须进入联合 payoff 分布；通常不能用平均成本移出风险算子。

## 五、硬决策与压缩的明确反例

令 \(T>0\)、\(b=\sigma=0\)、\(g=0\)，真实初值 \(X_0=\varepsilon\)，学习初值 \(\widehat X_0=-\varepsilon\)，终端分数 \(G(x)=\mathbf1\{x\geq0\}\)。每个 \(\varepsilon>0\) 下初值差为 \(2\varepsilon\)，效用差恒为 1。encoder 均方距离趋于零本身不足以控制硬阈值效用；这里违反了 \(G\) 的 Lipschitz 假设。

连续 first-passage/reset 还依赖边界附近路径的概率质量及 hitting-time 稳定性。仅把固定时刻 \(M_t\) 填进 STOP/reset QVI，不能补出边界误差定理。有限决策时刻可另引 margin 条件；连续触发须另证路径与边界性质。

固定线性 \(768\to16\) 映射秩至多 16，因此有非零核方向。更具体地，本研究每路 \(768\to4\) 投影秩至多 4。若两个观测只在该核方向不同而正确动作不同，同一投影初值便无法区分它们。有限样本的可分性只支持该样本范围；需要任务充分性假设、表示误差验证或增强状态。

量化亦如此：向量逐元素误差有界，不直接给出全局风险误差。需要算子 Lipschitz 常数及动态传播，或在冻结有限 codec 上直接穷举/验证。HIA 整数核可实现后一条路径中的精确有限算子；它不能替代遗漏的模型误差或信息充分性假设。

## 六、对训练与推理的具体要求

1. 明确状态：encoder 产生的决策初值还须包含预算、已生成历史、模态可用性及所需 belief。短向量是否足够，要由任务与误差验证决定。
2. 明确联合分布：四类输出与成本共同进入 forward state/decoder 和效用。独立边缘损失可作辅助训练项，但不能单独控制一般组合风险。
3. 明确训练目标：可训练 encoder、forward 模型、driver/critic 与 portfolio 策略；共享参数优化的 \(\delta_{\rm opt}\) 要靠实际算法及证据约束，局部梯度小不等于全局最优。
4. 明确推理预算：在已验证的有限状态动作范围运行受控推理，逐次记录真实费用与终止结果。模型误差大的状态需要保守动作、额外观察或更丰富状态。
5. 明确当前缺口：12 次多模态前向支持冻结编码路径的可运行性、重复性及受控输入响应。完整自然样本 bank、联合输出收益、学习策略改进、生产 Q24 接口投影误差及上述统一误差界仍待实际验证。

训练中的 driver/critic 始终以同一固定真实效用 \(g,G\) 为参照。更新学习 checkpoint 后，须在最终 checkpoint 或统一联合模型类上重新建立上述误差界；提高了学习评分器自身的偏置，不能当作真实效用改进。

这些界将金融类比推进为可审查的随机控制方法；它们没有从初末输入输出唯一反推出网络权重，也没有消除微分或优化工作。

## 参考范围与归属

- 本仓前序推导：GENERAL_RECURSIVE_NDU_FORWARD_HJB_VARIATION_ZH.md，Git blob 36379dc312b6d3b3e73d632354f23522c8493995。本文误差界及反例是本次直接推导。
- E. Pardoux and S. Peng (1990), Adapted solution of a backward stochastic differential equation, Systems & Control Letters 14(1), 55–61, DOI 10.1016/0167-6911(90)90082-6：标识 Lipschitz BSDE 框架，不将本文具体常数及项目结论归于该论文。
- R. C. Merton (1971), Optimum consumption and portfolio rules in a continuous-time model, Journal of Economic Theory 3(4), 373–413, DOI 10.1016/0022-0531(71)90038-X：标识动态组合控制思想来源，不将多模态生成等同于外生可交易收益的金融模型。

状态：独立数学复核已完成，最终字节身份另由同行记录绑定。未执行候选算法、模型、随机模拟、编译、AST 或科学实验；本文件不改变任何真实实验结果。

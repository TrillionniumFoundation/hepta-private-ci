# 全局 NDU 的两参数控制嵌入与训练接口

状态：推导稿，待独立审阅与新资格实验。本文的全局目标固定为当前全矩阵分支的均值—平方根方差核；所有等价式在此明确目标和同一策略类上成立。

## 1. 先固定整条生成轨迹的目标

输入为文字、声音、图片、视频及任务约束。编码器给出初值；完整控制状态还须包含足以预测未来的输出前缀、资源余额、已发生成本、可观测环境和必要的 belief。记一条可行生成策略为 \(\pi\)，其最终净任务价值为 \(Y^\pi\)。生成质量和全部执行成本使用预先固定的同一口径，假定对所有可行策略有 \(L\le Y^\pi\le U\)，\(D=U-L\)。

全局目标为
\[
J(\pi)=\mu_\pi-\beta\delta
 \left(\sqrt{1+\sigma_\pi^2/\delta}-1\right),\qquad
\mu_\pi=\mathbb E Y^\pi,\quad \sigma_\pi^2=\operatorname{Var}(Y^\pi),
\quad \beta\ge0,\quad\delta>0.
\]
若另有严格递增的公共读出 \(H^{-1}\)，最大化 \(H^{-1}(J)\) 的策略相同；只有在同一像域上 \(H'\ge m_H>0\) 时，才可把价值误差除以 \(m_H\)。不同策略的不同读出不享有这个结论。

Merton 的问题提供了“状态—动态控制—终值目标”的结构。方差依赖整条策略生成的分布，不能直接将普通期望目标的 Bellman 递推搬来。经典均值—方差控制已有辅助 LQ 嵌入方法 [1,2]；下面单独证明当前平方根方差核所需的等价式，不把经典模型的解析投资比例直接当作神经网络权重。

## 2. 逐层条件 NDU 会改变目标：精确反例

令第一阶段 \(S\) 为公平二点变量。策略 A 在 \(S=0\) 时输出净值 0，在 \(S=1\) 时再公平输出 \(-1,+1\)。取 \(\beta=1/2,\delta=1/3\)。最终净值的均值为 0，方差为 \(1/2\)，因此
\[
J(A)=\frac{2-\sqrt{10}}{12}.
\]
条件 NDU 在两个分支分别为 \(0,-1/6\)。再对这两个条件值计算一次同一 NDU，得到
\[
J_{\mathrm{nested}}(A)=\frac1{12}-\frac7{24\sqrt3}.
\]
策略 B 在所有状态输出固定净值 \(-9/100\)。于是
\[
J(A)<-\frac9{100}<J_{\mathrm{nested}}(A),\qquad
J(B)=J_{\mathrm{nested}}(B)=-\frac9{100}.
\]
第一不等式等价于 \(\sqrt{10}>77/25\)，可平方检查；第二不等式等价于 \(525<312\sqrt3\)，平方后是 \(275625<292032\)。这不是近似浮点现象。终值支持 \([-1,1]\) 上甚至满足 \(\beta D=1\)，所以局部单调条件并不能恢复缺失的塔式恒等式。两种目标会选择相反策略。

因此“动态最大化全局 NDU”必须选择明确含义。本稿保留整个 episode 起点的 \(J(\pi)\)，以预先承诺的全局目标求解；嵌套条件 NDU 是另一个可研究的目标，不能把它的闭合等同于前者。

## 3. 两个标量的精确等价式

令 \(\eta\in[L,U]\)，\(\lambda\in[1,\Lambda]\)，其中
\[
\Lambda\ge\sqrt{1+\frac{D^2}{4\delta}}.
\]
可取有理上界 \(\Lambda=1+D^2/(8\delta)\)。定义
\[
u_{\eta,\lambda}(y)=y-\frac{\beta}{2\lambda}(y-\eta)^2,\qquad
c_{\lambda}=\beta\delta-\frac{\beta\delta}{2}(\lambda+\lambda^{-1}),
\]
\[
G(\pi;\eta,\lambda)=\mathbb E[u_{\eta,\lambda}(Y^\pi)]+c_\lambda.
\]

**定理 1（精确嵌入）。** 对每个可行策略，
\[
J(\pi)=\max_{\eta\in[L,U],\,1\le\lambda\le\Lambda}G(\pi;\eta,\lambda).
\]
当 \(\beta>0\) 时，最优参数为
\(\eta_\pi^*=\mu_\pi\)，
\(\lambda_\pi^*=\sqrt{1+\sigma_\pi^2/\delta}\)；
当 \(\beta=0\) 时 \(G=J=\mu_\pi\)，不需要外层搜索。

**证明。** 利用
\(\mathbb E[(Y-\eta)^2]=\sigma^2+(\mu-\eta)^2\)，直接相减：
\[
J(\pi)-G(\pi;\eta,\lambda)
=\frac{\beta}{2\lambda}
 \left[\delta(\lambda-\lambda_\pi^*)^2+(\eta-\mu_\pi)^2\right]\ge0.
\tag{1}
\]
取上述最优参数，右端为零。其可行性来自 \(\mu_\pi\in[L,U]\) 和
\(\sigma_\pi^2\le D^2/4\)。后者由
\(\mathbb E[(Y-L)(U-Y)]\ge0\) 得到
\(\sigma^2\le(\mu-L)(U-\mu)\le D^2/4\)。有理上界来自
\(\sqrt{1+x}\le1+x/2\)。证毕。

**推论 1（同一策略类上的全局值）。**
\[
\sup_{\pi\in\Pi}J(\pi)
=\sup_{\eta,\lambda}\sup_{\pi\in\Pi}G(\pi;\eta,\lambda).
\tag{2}
\]
两边都是同一笛卡尔积上的上确界，不需要交换 max/min，也没有无依据的极小极大步骤。仅凭 (2) 不保证任意无限维策略类的最优策略取得。若扩展后的状态、动作和时域均有限，而且同一 \(\Pi\) 对可观测历史的可行策略拼接封闭、包含所使用的 Markov 选择，内层最优值才可由该类的有限 Bellman 递推取得。一般情形还须相应的可测选择、可积性和适当紧性等条件。

## 4. 内层可以真正使用动态规划

本节要求同一策略类对可观测历史的可行后继策略拼接封闭，并包含递推中所取的可测 Markov 选择。这是策略类的条件，有限状态/动作本身并不保证它。若一个共享参数神经网络仅能表示该类的真子集，逐状态自由选择的 Bellman 值通常只是放松上界；式 (5) 的 \(\varepsilon_{\mathrm{inner}}\) 仍须对原 \(\Pi\) 证明，不能用放松问题的求解误差代替。

具体反例：可观测状态 \(S\) 公平取 0/1，动作 \(a\in\{0,1\}\)，终值 \(Y=\mathbf1\{a=S\}\)，\(\beta=0\)。若共享参数类只有 \(a\equiv\theta\)、\(\theta\in\{0,1\}\) 两种常值策略，则 \(\sup_{\pi\in\Pi}J=1/2\)；逐状态 Bellman 选择 \(a=S\) 却得到 1。完整的 encoder 状态并不能单独消除这个策略类差距。

若 \(Y^\pi=A_T+g(Z_T)\)，其中 \(A_{t+1}=A_t+r_t\) 是已实现净价值/成本的累积状态，固定 \((\eta,\lambda)\) 后令
\[
V_T^{\eta,\lambda}(z,a)=u_{\eta,\lambda}(a+g(z)),
\]
\[
V_t^{\eta,\lambda}(z,a)
=\sup_{v\in\mathcal A_t(z,a)}
 \mathbb E\!\left[V_{t+1}^{\eta,\lambda}
       (Z_{t+1},a+r_t)\mid Z_t=z,A_t=a,v\right].
\tag{3}
\]
最终取 \(V_0^{\eta,\lambda}(z_0,a_0)+c_\lambda\) 的外层最大值。若价值只在最终输出评分，直接把完整输出前缀放入 \(Z_t\)，可取 \(r_t\) 为真实负成本并保留终值 \(g\)。动作、成本和后继状态之间的相关性均保留在同一个条件转移中。

式 (3) 的状态必须足够决定未来的可行控制和条件转移。仅有一个压缩向量并不自动证明这个条件；部分观测可以使用准确 belief 或完整可观测历史，近似 encoder/belief 的误差要另行量化。预算、工具结果、停止时间和 reset 若影响未来，都必须进入状态或合法的终止边界。

\((\eta,\lambda)\) 是 episode 初始目标的一部分。运行中按当前状态重算同一内层价值函数，仍保持目标一致；运行中重新用当前条件分布选择新的外层参数，一般改变初始目标。若产品需要后者，应明确采用重新规划的偏好或均衡概念。

## 5. 外层离散化有二阶误差界

采用包含端点的有限网格，\(\eta\) 最大相邻间距 \(h_\eta\)，\(\lambda\) 最大相邻间距 \(h_\lambda\)。每个最优参数都有距离至多半个间距的网格点。由 (1) 与 \(\lambda\ge1\)，
\[
0\le J(\pi)-\max_{(\eta,\lambda)\in\mathcal G}G(\pi;\eta,\lambda)
\le E_{\mathrm{grid}}
:=\frac{\beta}{8}(h_\eta^2+\delta h_\lambda^2).
\tag{4}
\]
对所有策略共同成立。零长度的 \(\eta\) 或 \(\lambda\) 区间使用单点网格，对应间距取零。

对每个网格点 \(g\)，内层返回策略 \(\pi_g\)，其真实 \(G\) 次优性至多 \(\varepsilon_{\mathrm{inner}}\)。若独立的同时有效估值满足
\(\lvert\widehat G(\pi_g;g)-G(\pi_g;g)\rvert\le E_{\mathrm{eval}}\)，按最大 \(\widehat G\) 选出 \((\hat\pi,\hat g)\)，则
\[
\sup_{\pi\in\Pi}J(\pi)-J(\hat\pi)
\le E_{\mathrm{grid}}+\varepsilon_{\mathrm{inner}}+2E_{\mathrm{eval}}.
\tag{5}
\]
证明：将任意近最优策略的最优参数投到网格，损失至多 \(E_{\mathrm{grid}}\)；内层求解再损失至多 \(\varepsilon_{\mathrm{inner}}\)；从该候选的真实值到估值、再从选中估值回到真实值，共损失至多 \(2E_{\mathrm{eval}}\)；最后 \(J(\hat\pi)\ge G(\hat\pi;\hat g)\)。若只取上确界，先用任意 \(\epsilon\)-最优策略，再令 \(\epsilon\downarrow0\)。

这要求估值覆盖训练后实际选中的全部候选，不能用单个预先固定策略的置信度代替。内层求解误差、估计偏差、encoder/belief 近似、物理成本缺失分别处理，不能均标为零。

给定同一策略的第一、第二原始矩误差 \(|\Delta\mu|\le e_\mu\)、\(|\Delta q|\le e_q\)，固定网格点有
\[
|\Delta G|\le
\left|1+\frac{\beta\eta}{\lambda}\right|e_\mu
+\frac{\beta}{2\lambda}e_q.
\tag{6}
\]
公共支持 \(|\eta|\le B=\max(|L|,|U|)\) 给出全网格上界
\((1+\beta B)e_\mu+\beta e_q/2\)。这不要求把对一个已固定输出组合得到的矩误差，擅自扩展到不同生成器参数或不同轨迹分布。

## 6. 与 Hepta neuron、模型训练和 HIA 的接口

1. **encoder 与状态初始化。** 保存输入来源、模态 mask、时间对齐和输出规格；生成初始状态 \(z_0\)。encoder 本身可训练，但模型更新改变转移律后，旧法则的统计资格不能直接继承。
2. **生成控制。** 控制变量包括实际可执行的通道组合、生成步分配、停止/reset 和工具调用。随机选一路、同时生成后融合、在潜空间共同演化有不同转移律；(2) 可对每种明确的可行策略类使用，但不把它们当作同一仿射输出。
3. **内层训练。** 固定 \((\eta,\lambda)\)，用 \(u_{\eta,\lambda}(Y)\) 的真实轨迹目标训练 critic/控制策略或模型。可采用合法的梯度训练，也可对 Hepta WSP 候选权重编辑进行实测比较；嵌入公式本身不提供全网络全局最优、免数据或免训练结论。
4. **外层更新。** 从可验证的真实轨迹矩更新参数候选；在有上界的网格或其他有误差控制的求解器上选择。最终同时记录内层误差、式 (4) 的网格误差及式 (5) 的估值项。
5. **HIA。** 适合实现二次终值核、精确有理参数网格、完整二阶状态、预算/所有权检查和可回滚的权重编辑执行。使用有理 \(\eta,\lambda,\beta,\delta\) 时，内层 \(G\) 无需开平方；只有原始 NDU 的报告/比较仍使用已有根区间。HIA 运行时的整数与内存资格不替代真实转移律、统计覆盖或 encoder 充分性。
6. **对照。** 最少并列比较原全局目标、嵌套目标、两参数嵌入、单生成器、实际可执行的联合生成；固定数据、费用、样本预算和可行策略类。上述反例应先通过精确算术资格，再接真实 multimodal rollout。

这里的“全局”首先指同一策略类、同一 episode 终值目标的精确等价。现有 full-matrix/N32 资格菜单没有运行本稿的内层 Bellman 或新外层网格，不能将其 133 项结果计作本稿实测。

## 7. 来源与适用关系

[1] R. C. Merton. Optimum consumption and portfolio rules in a continuous-time model. *Journal of Economic Theory* 3, 373–413 (1971). [Publisher / DOI](https://doi.org/10.1016/0022-0531(71)90038-X).

[2] X. Y. Zhou and D. Li. Continuous-Time Mean-Variance Portfolio Selection: A Stochastic LQ Framework. *Applied Mathematics & Optimization* 42, 19–33 (2000). [Publisher / DOI](https://link.springer.com/article/10.1007/s002450010003).

[1] 支持动态消费/投资控制的经典问题背景；[2] 支持非标准均值—方差目标嵌入辅助 LQ 问题的方法背景。本文式 (1)–(6) 和反例是对本仓指定平方根方差目标的显式推导，未声称上述原文已证明本仓神经网络、encoder、HIA 或两参数离散化结论。

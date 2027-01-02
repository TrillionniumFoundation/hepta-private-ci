# 终端 NDU 与动态输出组合：固定辅助参数的精确 Bellman 接口 V2

状态：解析推导待独立复核；本文没有新增两阶段程序、模型或 HIA 执行。本文连接现有终端 MM 接受核与动态控制，保持原目标、原费用和信息结构。

## 1. 当前两个目标需要明确区分

主仓 main 554cf8e37c88f82c3cb5f9df3b9216c7403ff2b1 的时间尺度 V2（blob 4ee867f0bc6d59eaf3628ccbf59ba887da86f5e8）已经定义沿同一滤过递归的 Phi/H 节点，并明确其与终端预承诺目标不同。[1]
本分支的 cell_global_mm_adapter.py 和 fixed_hia_mm_embedding.py 处理下面的固定终端目标：
\[
J(P)=\mu-b\delta\left(\sqrt{1+v/\delta}-1\right),\quad
\mu=E_PY,\quad v=\operatorname{Var}_P Y,\quad b\ge0,\ \delta>0.
\]
所有策略的净终值满足共同盒 \(Y\in[L,U]\)，费用已经按同一个合同进入 Y。本文用固定的 b、delta、信息与费用语义比较策略。

若另在起点对 J 应用同一个严格递增逆节点，最优策略的排序不变；数值增益下界的单位仍须重新转换。沿每个节点反复应用逆节点和条件风险则是另一个目标，不能由此同一化。

## 2. 紧致的两参数精确表示

令 \(D=U-L\)，
\[
\Lambda=\sqrt{1+D^2/(4\delta)},\qquad
R=[L,U]\times[1,\Lambda].
\]
对固定 \(\rho=(\eta,\lambda)\in R\)，定义
\[
f_\rho(y)=y-\frac b{2\lambda}(y-\eta)^2,\qquad
C_\rho=b\delta-\frac{b\delta}{2}(\lambda+\lambda^{-1}),
\quad G_\rho(P)=E_Pf_\rho(Y)+C_\rho.
\]

**命题 1。** 对任意上述有界终值 law，
\[
J(P)=\max_{\rho\in R}G_\rho(P).
\]
b>0 时一个最大点是
\(\eta^*=\mu,\ \lambda^*=\sqrt{1+v/\delta}\)；b=0 时所有 rho 给出同一个均值目标。

**证明。** 写 \(r=\sqrt{1+v/\delta}\)。直接展开得到
\[
J(P)-G_\rho(P)
=\frac b{2\lambda}\left[(\eta-\mu)^2+\delta(\lambda-r)^2\right]\ge0.
\]
同时 \(\mu\in[L,U]\)。由 \((Y-L)(U-Y)\ge0\)，
\[
v\le(\mu-L)(U-\mu)\le D^2/4,
\]
故 \(1\le r\le\Lambda\)。取上述 eta、lambda 使两平方同时为零，证明等式和可取得性。b=0 时无需除以 b。证毕。

若 L=U，R 的两个坐标都可能退化为单点，以上结论仍成立。该结果不要求 bD<=1；后者是其它单调传播结论的充分条件。

## 3. 动态策略可以在固定 rho 内做 Bellman

令 \(\Pi\) 为同一信息滤过下非前视的 admissible 策略集，各策略诱导完整终值 law \(P^\pi\)。无需交换极限或期望，仅交换同一个笛卡尔积上的两个上确界：
\[
\sup_{\pi\in\Pi}J(P^\pi)
=\sup_{\rho\in R}\left\{C_\rho+
\sup_{\pi\in\Pi}E^\pi[f_\rho(Y)]\right\}.                     (1)
\]
因此求解终端 NDU 的一种精确组织方式，是外层固定两个辅助参数，内层求解普通期望终端效用控制。

式(1)对同一个策略类始终成立，但不自动证明最大值取得。有限状态、有限动作、有限期限，并且策略类由逐路径可行的状态动作给出、包含所有相应纯历史策略时，可在有限个纯策略及紧 R 上取得最大值。一般连续系统还需内层动态规划、可测选择、紧性或相应存在性条件。

以下普通 Bellman 还要求策略类对已观察历史的拼接闭合，并包含所需的可测动作选择。预算等逐路径可行性已经进入状态与合法动作集。若策略被限制为共享参数的神经网络族或少数完整策略，逐状态自由选动作通常扩大了策略类，下面递推只给放松问题的值，不能直接认作原参数族最优值。

设完整受控状态为 S，且终值可写为 \(Y=g(S_T)\)。在上述策略类前件下，固定 rho 的有限期限 Bellman 为
\[
V_T^\rho(s)=f_\rho(g(s)),\qquad
V_t^\rho(s)=\sup_{a\in A_t(s)}
\int V_{t+1}^\rho(s')P_t(ds'\mid s,a).
\]
起点目标为 \(\sup_{\rho\in R}\{C_\rho+V_0^\rho(s_0)\}\)。
同一个 rho 随策略从起点传到所有后继节点，属于固定的规划合同。观察状态改变时可以重算这个固定 rho 的条件期望价值；不能把它悄悄改成每个节点新的条件 NDU。

若全局风险是给定一个用户输入 I 后的生成随机性，rho 可以在起点依赖已经观察到的 I。若目标是在整个输入分布上计算一个共同 J，则逐输入分别优化 rho 会改变目标。评价的样本轴必须和原 CommonContract 一致。

外层值函数不自动凹：对每个固定策略，G 的参数结构良好，也不能把多个策略值的上确界直接当作凹函数。交替 MM 或坐标搜索的单调改善不等于式(1)的全局解。

## 4. 随机费用应作为状态的一部分

若净终值是 \(Y=g(X_T)-C_T\)，其中 C 累积真正支付的随机费用，可取 \(S=(X,C,\text{budget},\ldots)\)。
终端条件必须是
\[
V_T^\rho(x,c,\ldots)=f_\rho(g(x)-c).
\]
例如 \(dC_t=k(S_t,a_t)\,dt\)，增广生成元包含 \(k\,\partial_c V^\rho\)。若存在费用跳跃、启动费、停止查询或回滚费用，也应进入同一个状态转移。

由于 f 一般为非线性函数，在固定 rho 的内层不能把随机费用直接搬到期望外，写成线性 \(-E C_T\) 就声称同一个问题。确定的额外终值扣减可利用 J 的现金平移性；一般随机额外费用的均值不足以界定风险变化。

若增广过程和价值满足通常的光滑动态规划条件，固定 rho 的形式 HJB 是
\[
\partial_tV^\rho+\sup_a\widetilde{\mathcal L}^aV^\rho=0.
\]
即时停止、即时净支付 \(g_{\rm stop}(s)\) 的情形相应为
\[
\max\{f_\rho(g_{\rm stop}(s))-V^\rho,\ 
\partial_tV^\rho+\sup_a\widetilde{\mathcal L}^aV^\rho\}=0.
\]
真实 STOP_QUERY 有运行时间或会推进神经状态时，应使用其实际延迟/转移合同，而不是上述即时障碍。

这与主仓递归 Phi 的 HJB 中出现的局部 \(-b\Gamma(V)/2\) 具有不同来源。[1] 本式的风险偏好在固定终端效用和外层参数中；把两个方程的风险项同时叠加会再次改变目标。

## 5. 同一有界、单调域内的精确时间不一致反例

取 \(b=1/2,\delta=4,[L,U]=[-2,0]\)，因此 bD=1。
起点以各 1/2 的概率到达可观察状态 A、B；B 的终值固定为 0。
在 A 可选：
- S：终值确定为 -1。
- R：终值 -2 的概率为 2/5，终值 0 的概率为 3/5。

所有随机性和动作都在明示的两阶段树内，不用未来标签选择动作。

在 A 条件下，R 的均值为 -4/5、方差为 24/25，所以
\[
J_A(R)=\frac{6-2\sqrt{31}}5<-1=J_A(S),
\]
因为 \(2\sqrt{31}>11\) 等价于 \(124>121\)。
沿途重新最大化条件 NDU 会选 S。

起点采用 S 的完整终值 law 是 \((-1,1/2),(0,1/2)\)；采用 R 的 law 是 \((-2,1/5),(0,4/5)\)。
分别有
\[
J_0(S)=\frac{3-\sqrt{17}}2,\qquad
J_0(R)=\frac{8-2\sqrt{29}}5.
\]
两者的差为
\[
J_0(R)-J_0(S)=\frac{1+5\sqrt{17}-4\sqrt{29}}{10}>0.
\]
严格正性可直接平方核对：两边正数，
\((1+5\sqrt{17})^2-(4\sqrt{29})^2=10\sqrt{17}-38>0\)，
因为 \(17>(19/5)^2\)。

因此起点预承诺选 R，到达 A 后若重新优化条件 NDU 则选 S。终值有界、bD=1、完整观察及有限动作均不能消除这一差别。

固定起点辅助参数却没有矛盾。例如取合法有理数
\(\eta=-2/5,\lambda=27/25\)，在 A 的固定 f 价值差为
\[
E[f_\rho(Y_R)\mid A]-f_\rho(-1)
=\frac15-\frac{19}{100\lambda}=\frac{13}{540}>0.
\]
同一个固定 rho 的 Bellman 仍选 R。这一有理数例只证明固定-rho 决策一致；它不是声称 lambda=27/25 是精确外层最大点。
R 的精确外层最大点是 \((-2/5,\sqrt{29}/5)\)，也保留这个严格选择。

## 6. 随机挑一个完整策略不会补上这个缺口

命题1把 J 写成终值 law 的一族仿射函数的上确界。因此 J 对混合法则是凸的：
\[
J(\alpha P+(1-\alpha)Q)\le
\alpha J(P)+(1-\alpha)J(Q)\le\max\{J(P),J(Q)\}.
\]
所以反例中在 A 独立随机选择 S 或 R 不能超过最好的端点。在有限历史树、合法动作逐路径定义、策略包含全部相应纯历史选择时，行为随机策略可视为可行纯策略的混合。因此没有额外期望约束的上述两阶段 R，也是该有限问题对随机策略的全局最优预承诺解。

纯策略取得不能推广到仅有期望预算的策略集。例如两纯策略的(cost,Y)分别为(0,-1)、(1,0)，约束 Ecost<=1/2。只有第一个纯策略可行；等概率混合却可行，且在同一个 b=1/2、delta=4 下有 J=(3-sqrt(17))/2>-1。混合中的较优纯策略不满足预算，所以前述凸性不产生可行纯解。此类约束需保留约束本身并采用相应增广/约束动态规划或另证对偶条件；不能只补一个普通剩余资源变量就自动消除期望约束。

这与在同一随机场景中同时分配多模态资源完全不同。后者改变每个场景的 Y，并涉及联合协方差和非线性的生成/解码接口；其 law 不是简单地独立抽取一个现成策略。主仓局部组合论文已经要求共同价值增量和生成元层面的接口。[2]

## 7. 现有 lambda<=64 与有限字长的明确影响

现有原 MM/adapter 对辅助 lambda 使用 [1,64]。对所有共同盒内 law 都保证精确接触的一个充分条件为
\[
\Lambda\le64
\quad\Longleftrightarrow\quad
\delta\ge\frac{D^2}{4(64^2-1)}=\frac{D^2}{16380}.
\]
这不是每个实例的必要条件：只要实际 r<=64，就仍可接触。

若某个固定 law 的 r>64，保留 eta=mu 并在当前辅助域优化，最大点为 lambda=64，精确损失为
\[
J(P)-\max_{\eta\in[L,U],\,1\le\lambda\le64}G_\rho(P)
=\frac{b\delta}{128}(r-64)^2.
\]
证明：gap 对 eta 在 mu 处最小；对 lambda 的剩余因子
\((\lambda-r)^2/\lambda=\lambda-2r+r^2/\lambda\)
在 lambda<r 时严格递减。b=0 时损失为零，最大点不唯一。

原适配器已经允许 root 大于64；带正确旧 gap 的单步改善下界仍有效。受限辅助域妨碍的是某些 law 的精确外层表示或渐近接触，不能把合法单步统一拒绝。
若需要扩大辅助域，应另行版本化参数合同、机器位宽和证明，而不是更改本次固定30菜单。

新直接系数嵌入的有向舍入损失小于35/(16S)，这里的整数 S 是量化尺度，区别于受控状态记号。固定 u64 可容许的尺度有限；固定精度不能冒充趋零的优化误差。可用误差必须与外层网格、Bellman/critic 近似和统计误差分开累计。

## 8. 对多模态训练与推理的具体接口

Encoder 可以产生初始上下文与快态；完整控制状态还须覆盖已发布的各模态前缀、同步/时钟、预算、真实累计费用、未完成操作、cell状态及必要的信念。是否充分由任务/转移合同验证。

训练时应固定原任务效用和所用目标族，再更新 encoder、生成动力学、critic、policy/decoder 的参数。式(1)给出一种精确目标分解，并未识别任意网络参数的全局最优值或替代所有梯度计算。
无BP坐标poll和权重编辑仍需真实候选 law、共同样本轴、误差界、费用与原子更新接口；固定-rho 的内层全局解也不能由局部 actor 步自动推出。

推理时，一个可实现路径是：起点冻结 rho与原任务合同，控制器根据新状态更新固定-rho的价值，选择生成资源/模态/停止动作；执行结果和费用返回同一状态。要使用递归 NDU，应选择主仓的递归目标和对应节点/时间缩放，明确它的评价标准。

HIA 的具体价值是保持编码状态、费用、版本、方向舍入和接受谓词的机器语义。现有五词核支持固定的整数比较，新host嵌入连接原终端 G 的数值；它没有自行提供真实 law、策略全局求解或生产权重更新。两阶段反例和精确分解为这些接口规定了可以验证的含义。

## 来源及审阅范围

[1] 主仓 NDU_MERTON_TIME_SCALE_V2_ZH.md，完整215行已读取；在 main554cf8e 上复核同blob：
https://github.com/TrillionniumFoundation/hepta-private-ci/blob/554cf8e37c88f82c3cb5f9df3b9216c7403ff2b1/research/ndu_portfolio_continuation_20261229/ndu_merton_time_scale_v2/basis/NDU_MERTON_TIME_SCALE_V2_ZH.md

[2] 主仓 LOCAL_MERTON_OUTPUT_PORTFOLIO_V1_ZH.md 修订原文，blob279e99fdf0ee99c0f82c35753846048b1864eda9，已全文读取：
https://github.com/TrillionniumFoundation/hepta-private-ci/blob/554cf8e37c88f82c3cb5f9df3b9216c7403ff2b1/research/ndu_portfolio_continuation_20261229/continuous_ndu_portfolio_v2/LOCAL_MERTON_OUTPUT_PORTFOLIO_V1_ZH.md

[3] 本分支直接系数 V2 独审及原gap恒等式，ordinary commit85363827a5856cc144eaf900e5eb566f7948bf9b：
https://github.com/TrillionniumFoundation/hepta-private-ci/blob/85363827a5856cc144eaf900e5eb566f7948bf9b/research/ndu_completion_20261219/global_ndu_mm_acceptance_r399/DIRECT_COEFFICIENT_PEER_V2_ZH.md

命题1、式(1)、本两阶段反例及lambda64损失由本文逐式推导；未把其它论文或仓库的条件性结果当作新模型已经满足的前件。

版本说明：V2 根据独立审阅补齐可观察历史拼接、共享网络策略类的Bellman放松边界和逐路径预算前件，并加入期望预算的纯策略反例。原V1 3a010fcfdc681edd6a018c8f175912d01dde1a89与所有原公式、主两阶段反例保持原历史。

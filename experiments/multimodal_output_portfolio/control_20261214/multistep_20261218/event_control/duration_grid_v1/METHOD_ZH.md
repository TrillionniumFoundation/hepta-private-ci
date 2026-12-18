# 固定时长动作：真实预算嵌套与两事件参考

这是 event_control v1/v2 以外的新控制器。旧模型每次选择 cell 后运行到最大可行 cap；新模型允许直接选择 cell 和固定时长 L。旧数值结果、失败记录、来源绑定保持不变。本页与代码在实验前冻结；此处不声称验收已经执行或控制器性能已经提高。

## 1. 最小控制合约

复用冻结 `contract.py` 的 action、state、risk、terminal。事件上限限于0至2；正时长是固定集合 `{q,2q,...,4}`，q只注册0.5或0.25；emit对应0。网格覆盖整个可能时长区间[0,4]，与当前B、t无关。可行性只mask：`t+L<=H`、`B-c_B L-k_B>=e_B`，以及同义的timeout escrow条件。禁止把网格项截成当前cap，禁止动态添加cap端点。

每个非emit动作在U=min(tau,L)结束：hit支付reset费用、更新进展并按实际t+U/B-c_BU-k_B进入下一事件；timeout直接emit；只有hit继续。hit后的原始全局H不变。风险在当前决策状态确定，进入后状态重新计算；D=exp(-delta U)保留在完整联合CE内部。物理work、elapsed、hits、terminal_reward仍用原概率测度。一个时刻只有一个运行cell，其他cell保留注册reset gap；这里没有并行相关模态分配或真实内容质量指标。

这实现的是按状态重置风险的递归NDU，不能称为任意参数下的单一静态全局entropic目标。后者在折扣下需要额外风险时钟；由独立研究路径处理。

## 2. 精确有限Bellman与预算单调命题

令Gq为上述固定网格，令g(s)=terminal(s)-emit_U。V0=g。对n>=1，Vn为emit和所有可行(a,L)的最大值，其中

\[
Q_n(s,a,L)=CE_{r(s)}[-c_UU-1_H k_U+D(U)(1_H V_{n-1}(s_H)+1_N g(s_N))].
\]

这里hit和timeout互斥，完整law是f(u)du (0<u<L)与timeout质量S(L)。有界payoff、有限cell/时长集、可测首达kernel和有限n保证可测最优确定性Markov选择；逐层有限最大值给出该递归偏好的最优值。未证明无限事件、连续时间同时配置或模型训练的全局收敛。

**预算单调。** 假定law、运行/reset/emit物理费用和效用费用在预算平移下不变；risk不依赖B；对应路径D相同且0<=D<=1；terminal对B非减；其他合约相同。较大预算可维护virtual_B=actual_B-Delta，复制较小预算的同一历史策略。每步cell、L、Brownian路径、t、进展及risk相同，实际剩余预算始终多Delta；固定网格的可行动作集嵌套，故每步仍合法。终值不低，CE单调，有限事件归纳即Vn(t,B+Delta,z)>=Vn(t,B,z)。当前注册模型满足这些前提。这个结论不是将负原子cap导数裁剪为0。

反例验收保留旧最大cap控制器：一个负漂移cell，gap=.75、mu=-.6、sigma=1、c_B=.5、k_B=.125、c_U=.125、k_U=.02、H=4、e_B=.25、rho=.7、hit奖励1.5，其余terminal费用/bonus为0。比较B=.875 (cap=1)与B=2.375 (cap=4)的原子及自由emit最大值。协议预注册严格下降比较；数值是否成立必须由冻结执行结果判定，不能把解析近似估算写成已观测数据。新固定网格可保留旧短时长，因而修复策略集合不嵌套的结构原因。

## 3. 覆盖所有可达状态的离散化界

详细时长推导见上两级 `CONTROLLED_DURATION_AND_BUDGET_ZH.md`。固定有限网格的子值可能在新时长变得可行处跳跃。因此本实现并不假定h(u)处处连续：有界可测h使原子指数积分绝对连续，时长导数公式在几乎处处成立，同一个统一导数界仍给出Lipschitz界。非末层积分显式加入所有后继时长的预算/时间mask断点；这些断点不是近似替换随机时长。

对注册初始预算上限Bmax及事件数N，所有可达状态满足0<=t<=H、e_B<=B<=Bmax和注册进展限制。令

\[
g_-=base-emit_U-lateness\,H,\quad
g_+=base-emit_U+\sum_m gain_m limit_m+bonus+credit(B_{max}-e_B),
\]
\[
m=\min(0,g_-)-N\max_a(k_{U,a}+c_{U,a}H),\quad M=\max(0,g_+),\quad R=M-m.
\]

CE保持最小/最大值，0<=D<=1，故这些量对所有层、所有可达状态及连续或网格控制都统一包住hit与timeout payoff。取rmax=rho_base+rho_time+rho_missing、G=max(|g_-|,|g_+|)。每个已注册cell的常数为

\[
\bar f_a=\frac{3^{3/2}\sigma_a^2 e^{\mu_a gap_a/\sigma_a^2}}{gap_a^2\sqrt{2\pi}e^{3/2}},\quad
C_a=c_{U,a}+lateness+c_{B,a}credit+\delta_a G,
\quad K=\max_a[\bar f_a A_{rmax}(R)+C_a],
\]
\[
A_r(R)=\operatorname{expm1}(rR)/r,\qquad A_0(R)=R.
\]

Action的gap∈[.25,3]、sigma∈[.5,2]、|mu|<=3给出正下界和有限上界；此处取有限已注册action的最大常数，覆盖所有可达状态，不用采样节点最大值替代统一界。代码进一步拒绝rmax*R>32的浮点域。

对任意可行连续L，向下取不超过L的最近固定网格点（允许0）距离小于等于q，且仍可行。因此在精确实数运算下，连续时长与网格最优值满足

\[
0\le V_N^{continuous}(s)-V_N^{grid}(s)\le N K q.
\]

归纳使用当前层的Kq和CE对续值的1-Lipschitz性质（D<=1）。这通常很松；这里没有把它称为实际误差或连续最优解。`uniform_bound`计算的是解析公式的普通浮点值，不是向外舍入的数值区间。积分误差、nested子问题误差、max选择误差、critic/law误差另算；quad_vec的最大报告误差不是整个Bellman的统一误差界。

## 4. 独立参考与最小验收

`grid_oracle.py`不调用数值控制器或浮点closed_leaf。单事件以80位mpmath计算显式L的首达变换和截断首矩；delta>0用独立mp积分。两事件参考刻意限于budget_credit=lateness=rho_time=0且delta=0，允许按进展改变risk；每个后继固定时长的值和物理指标在其可行区间内恒定。因此使用所有精确可行性端点分段，区间中点枚举完整子动作集，取子最大值，再用mp的CDF差、截断首矩差、指数倾斜CDF差精确积分每一段。此参考没有嵌套数值积分、网格化随机时间或数值搜索策略切换点。生产控制器的非末层仍积分完整连续hit law。

固定34项比较只针对五个一事件预算、一个网格细化、旧cap的两预算反例、两个真正两事件预算、一个全局H保留probe以及一个随机折扣case。N2检查全部五个值/物理指标，并单独检查短root时长之后的完整未来。q=.25包含q=.5，故细化值不低；不预设性能改进或实际工作相同。真实work独立报告。

依赖、源Gitblob、参数、容差、CPU/内存/节点/墙钟限额全部写入PROTOCOL。只在root发布并授权后一次执行；输出目录create-only，保存完整outer receipt/stdout/stderr以及部分失败结果，不自动重跑或事后调容差。旧v1/v2的结论与来源不被新实验覆盖。

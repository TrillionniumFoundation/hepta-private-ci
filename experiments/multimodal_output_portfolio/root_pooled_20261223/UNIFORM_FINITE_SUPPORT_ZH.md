# 有限总体支持下的统一递归误差：允许重用 continuation 数据

日期：2026-12-23。本文接续 main `8ff72549f6972c29fa4466e1b77be918ad353b83` 的
`experiments/multimodal_output_portfolio/native_joint_20261223/THEORY_ZH.md`
与 `FINITE_HORIZON_SPLIT_ZH.md`，同时复核了 continuation 分支
`ab86a98df6613e5dddca9e1b0479612c4f3a9d2b` 已有实际 score、递归 DAG、公开状态别名
和 mean/pooled 推导。本附录不重复那些梯度结果。

这里新增一个**互补的统计出口**：当每个 state/action 的完整总体联合支持事先已知且有限，
可以先对经验核建立与 continuation 无关的 TV 事件，再让 continuation 使用同一批数据。
原有分阶段独立定理仍有效；本结果以更强的支持假设及随支持数增长的统计代价，换取取消阶段独立。
同时给出比原线性 TV 界更紧的精确模量，以及共享 actor 的显式实现误差项。

## 1. 总体与学习对象必须先固定

有限阶段 `t=0,...,H-1`，每阶段完整有限状态表与合法动作表预先确定。
所有会改变合法动作或后继分布的预算、完成 mask、clock 与必要历史已在状态中。
每个随机单元 `j=(t,s,a)` 有**预先确定的完整总体联合字母表**

\[
\Omega_j=\{(r_{j,k},s'_{j,k}):k=1,\ldots,m_j\},\qquad
p_j\in\Delta^{m_j-1}.
\]

奖励与后继必须保持配对，奖励、state 编码、模型版本、合法菜单与固定风险参数
\(\eta>0\) 不由本批数据重新定义。真实零概率原子可以保留。
从单元 j 取得预先确定的 \(N_j\ge1\) 个 iid 样本，并形成经验质量 \(\widehat p_j\)。
**同一单元内部 iid 是前提；不同单元及不同阶段之间可以相关。**
普通轨迹拆行、相同模型版本、不同 row ID 或 artifact digest 都不能自行证明这个前提。
任意数据依赖采样停止、选择性漏报或在结果出现后改变 N，需要不同的集中论证。

总体支持不能用训练样本中出现的原子代替。经验中从未出现的真实原子仍属于支持；
其后继必须具有 continuation 定义。缺失合法动作或后继值不以零补齐。
自然媒体的海量/未知输出空间并不自动满足这个有限支持合同。

沿用既有附录的真实值范围 \([\ell_t,u_t]\) 及每层 payoff 范围
\([L_t,U_t]\)，记 \(D_t=U_t-L_t\)。它们是总体确定性界。
所有学习 continuation（含神经近似）均须落在相应整个状态表的范围内。
本附录可以允许 continuation 或 actor 依赖全部数据，因为下面的事件对所有这些有界函数统一成立。
它不允许直接把本批数据训练出的新 encoder/状态分箱，或已变更参数的真实生成核，当作原来的固定单元。

已知 STOP 直接使用其声明收益，不重复加入终端效用；吸收态固定为零。
它们不需统计采样。以下 K 只统计 \(m_j\ge2\) 的随机单元；若 K=0，统计残差全为零。

## 2. TV 到 entropic 值的锐界

令 \(x_k\in[L,U]\)、\(D=U-L\)，p、q 是同一有限字母表上的概率律，
\(d_{\rm TV}(p,q)=\frac12\sum_k|p_k-q_k|\le d\le1\)。定义

\[
C_\eta(x;p)=-\eta^{-1}\log\sum_k p_k e^{-\eta x_k},\qquad
\omega_\eta(D,d)=\eta^{-1}\log\bigl(1+d(e^{\eta D}-1)\bigr).
\]

**命题 1（锐的统一模量）。**

\[
|C_\eta(x;p)-C_\eta(x;q)|\le\omega_\eta(D,d)\le D.
\tag{1}
\]

**证明。** 取 \(f_k=e^{-\eta(x_k-L)}\in[a,1]\)，\(a=e^{-\eta D}>0\)。
有界函数的 TV 不等式给出 \(|p\cdot f-q\cdot f|\le(1-a)d\)。
若 \(p\cdot f\ge q\cdot f\)，因 \(q\cdot f\ge a\)，

\[
\frac{p\cdot f}{q\cdot f}\le1+(1-a)d/a
=1+d(e^{\eta D}-1).
\]

交换 p、q 处理另一方向，取对数即得第一界；d≤1 给第二界。
两点支持 \(x=(L,U)\)、\(p=(0,1)\)、\(q=(d,1-d)\) 取到等号，故仅凭 D 与 TV
不能统一改进此界。它也适用于具有共同支配测度的有界 payoff，但下一节的有限支持集中不因此推广到连续分布。

原文的 \(\min\{D,(e^{\eta D}-1)d/\eta\}\) 由 \(\log(1+x)\le x\) 得到，是有效的较松上界。
本式对所有 d 连续，d=0 时为0、d=1 时为D。
风险中性极限为 \(\omega_0(D,d)=Dd\)，应作为单独 profile 处理。
改变效用单位 a>0 时须同时把 \(\eta\) 改为 \(\eta/a\)，并有
\(\omega_{\eta/a}(aD,d)=a\omega_\eta(D,d)\)。只缩放奖励而保留 η 会改变风险偏好。

## 3. 不依赖 continuation 的同时 TV 事件

对 \(m_j\ge2\) 的单元，把其失败预算设为 \(\alpha_j>0\)，并要求
\(\sum_j\alpha_j\le\alpha<1\)。可以事先取 \(\alpha_j=\alpha/K\)。令

\[
d_j=\min\left\{1,
\sqrt{\frac{\log((2^{m_j}-2)/\alpha_j)}{2N_j}}\right\}.
\tag{2}
\]

**命题 2（全单元同时覆盖）。** 概率至少为 \(1-\alpha\) 时，对所有单元同时有
\(d_{\rm TV}(p_j,\widehat p_j)\le d_j\)。\(m_j=1\) 时取 \(d_j=0\)。

**证明。** 对每个非空真子集 \(A\subsetneq\Omega_j\)，指标样本
\(1\{X_n\in A\}\) 是 iid、有界于[0,1]。一侧 Hoeffding 界为

\[
\Pr\{\widehat p_j(A)-p_j(A)>d\}\le e^{-2N_jd^2}.
\]

有限概率律的 TV 等于 \(\max_A(\widehat p_j(A)-p_j(A))\)，不必再乘双侧系数。
非空真子集数量为 \(2^{m_j}-2\)，故 union bound 得到
\((2^{m_j}-2)e^{-2N_jd^2}\)。代入式(2)，再对单元 union bound 即得。
若未截断半径超过1，则 TV≤1 是确定事实；该项不会产生失败。
跨单元独立完全没有用于证明。计算 log 常数时使用
\(m_j\log2+\log(1-2^{1-m_j})\)，避免构造极大的 \(2^{m_j}\)。

该事件只涉及真实与经验核。对事件内的每一份数据，以及**任意**
\(v:\mathcal S_{t+1}\to[\ell_{t+1},u_{t+1}]\)，令

\[
T_t^a v(s)=C_\eta((r_k+v(s'_k))_k;p_j),\qquad
\widehat T_t^a v(s)=C_\eta((r_k+v(s'_k))_k;\widehat p_j).
\]

由命题1统一地有

\[
|T_t^a v(s)-\widehat T_t^a v(s)|\le
\delta_j:=\omega_\eta(D_t,d_j).
\tag{3}
\]

所以将 v 换成用了本层数据的 \(\widehat V_{t+1}\)，甚至在看到全部数据后选择的
任何有界 continuation，都不改变事件。这里没有在随机 target 条件下假装样本仍 iid。
这正是本结果与原分阶段独立证明的区别：原证明只在一个独立随机 target 处集中；
本结果先建立对全函数类统一的事件，支付 \(m_j\) 进入复杂度的代价。

## 4. 近似回扫、共享 actor 与策略损失

取 \(\delta_t=\max_{j\text{ in stage }t}\delta_j\)，空层为零。
真实和近似终端值有 \(\|\widetilde g-g\|_\infty\le\varepsilon_H\)。
所有后继值表的范围仍按第1节约束。允许实际实现具有三类**全表一致**误差：

\[
\begin{aligned}
|\widetilde Q_t(s,a)-\widehat T_t^a\widetilde V_{t+1}(s)|&\le e_t,\\
|\widetilde V_t(s)-\max_a\widetilde Q_t(s,a)|&\le b_t,\\
0\le\max_a\widetilde Q_t(s,a)
-C_\eta((\widetilde Q_t(s,a))_a;\pi_t(\cdot\mid s))&\le k_t.
\end{aligned}
\tag{4}
\]

\(e_t\) 可覆盖数值/拟合误差，\(b_t\) 覆盖值网络对 max 的拟合误差，
\(k_t\) 覆盖受限共享 actor 的实现/蒸馏差距。确定动作时第三行退化为普通近似 argmax。
每个 \(\pi_t(\cdot\mid s)\) 是该状态合法动作上的非负归一化概率律；
共享参数不能使不同状态使用了未被允许的动作。
随机 actor 的第三行必须使用 entropic 动作聚合，不能换成动作 Q 的算术平均。
固定正概率 floor、共享输入别名或有界 logits 造成的不可实现差距属于 \(k_t\)，不会因反传正确而自动为零。
这里 \(V^*\) 是允许逐状态自由选择合法动作的表格最优上界。
若部署协议强制正概率 floor 或共享参数，此上界未必可实现，式(6)仍是相对这个较大类的损失上界，
不能把它命名为受限共享网络已经达到的全局最优。

**命题 3（显式实现误差）。** 在命题2的事件上，对每个阶段所有状态同时有

\[
\|\widetilde V_t-V_t^*\|_\infty
\le\varepsilon_H+\sum_{h=t}^{H-1}(\delta_h+e_h+b_h),
\tag{5}
\]

\[
0\le V_t^*(s)-V_t^\pi(s)
\le2\varepsilon_H+
2\sum_{h=t}^{H-1}(\delta_h+e_h+b_h)+\sum_{h=t}^{H-1}k_h.
\tag{6}
\]

**证明。** entropic 聚合单调且平移等变，因此在 sup 范数下为1-Lipschitz；
有限动作 max 同样如此。先以真实最优 Bellman 算子与近似回扫比较，逐层损失至多
\(\delta_t+e_t+b_t\)，得式(5)。

固定全部学习数据后冻结整张可行策略 π，沿真实核评价。
固定 η 的策略算子满足

\[
T_t^{\pi}v(s)=C_\eta((T_t^a v(s))_a;\pi_t(\cdot\mid s)),
\]

因为对动作与下一步结果的指数矩先后求和相同。式(3)、式(4)及1-Lipschitz性给出
\(|\widetilde V_t-T_t^\pi\widetilde V_{t+1}|\le\delta_t+e_t+b_t+k_t\)。
再作一条策略价值归纳，末端误差仍为 \(\varepsilon_H\)，随后与式(5)相加即得式(6)。
统一事件使 data-dependent π 合法；策略评价的真实核及新轨迹仍须与训练合同相同。
没有把 actor 的平均训练 loss 当作全表 \(k_t\)。
若终端误差条件只以概率 \(1-\alpha_H\) 成立，联合成功概率至少为
\(1-\alpha-\alpha_H\)；这一步不要求两个成功事件独立。

若估值最优动作集合为 \(A_t^*(s)\)，actor 在该集合上的质量为 \(p_*\)，
且所有 \(\widetilde Q\) 落在宽度 \(D_t^Q\) 的范围内，则

\[
k_t(s)\le\omega_\eta(D_t^Q,1-p_*).
\tag{7}
\]

这是令全部非最优质量都承受最大 Q 损失得到的最坏界。
因此有全状态的点态 imitation loss 界时可以转成 k；平均交叉熵或少量验证点不足以建立它。
对同一固定初始 law ρ 做 root entropic 聚合仍为1-Lipschitz，式(5)、式(6)原样传到 root。
若只优化 mean-conditional，则是另一目标，不能据此换名为 root 最优。

## 5. 两个必须保留的反例

### 5.1 学得 target 不能直接套固定 target 的集中界

单步后继均匀分布在4096个状态，奖励为0，N=32。看过全部本层样本后定义
\(\widehat v(s)=1\) 当状态 s 出现在样本中，否则为−1。
经验 CE 恒为1。设出现了 m≤32 个不同状态，则真实 CE 为

\[
-\log\left[(m/4096)e^{-1}+(1-m/4096)e\right].
\]

因此经验与真实差至少
\(1+\log[(1/128)e^{-1}+(127/128)e]\)，接近2。
把这个适配样本的 target 当作预先冻结函数会得到错误的很小半径。
本附录的统一 TV 界在此参数下截断为1，CE半径为2，正确揭示信息不足。
这不表示统计分析失败，而是高维任意 target 类不能由32个样本统一学好。

### 5.2 共享参数可以让 mean 与 root 训练方向相反

两 context 各概率1/2，共享同一动作1概率 p；动作0/1净回报如下：

| context | 动作0 | 动作1 |
|---|---:|---:|
| easy | 4 | 5 |
| hard | 0 | −0.5 |

固定 η=1。条件指数矩分别为
\(M_e=(1-p)e^{-4}+pe^{-5}\)、\(M_h=(1-p)+pe^{0.5}\)。
mean 目标为 \(-[\log M_e+\log M_h]/2\)，root 为 \(-\log[(M_e+M_h)/2]\)。
前者关于p凸，端点比较给全局最优p=1（2.25>2）；后者因总指数矩严格随p增大，
全局最优p=0。在p=1/2时，两者对p的梯度分别约为 +0.21719849 与 −0.47658731。
本例为已知有限律的精确反例，不是自然任务测量，也不替代本仓最新实际训练。

## 6. 有用与无用的统计范围

为了让某单元的 CE 残差至多 ε∈(0,D)，式(1)、式(2)给一个充分样本量：

\[
N_j\ge\frac{\log((2^{m_j}-2)/\alpha_j)}2
\left[\frac{e^{\eta D}-1}{e^{\eta\epsilon}-1}\right]^2.
\tag{8}
\]

支持数进入 log(2^m−2)，因此其量级对m是线性的；强风险与长时域带来的payoff跨度又可能
使样本量呈指数增长。此结果不会消除维数或尾部问题。
固定三层、每层两个需估计单元、每单元四原子、N=10000、α=.05、η=.5，
阶段payoff宽度分别为3、2、1时可得到小于总范围的非空界；附带脚本保存精确采用的算术与残差预算。
把N降至32时，根策略上界可能超过总可实现效用范围，需要如实标记 vacuous。

`verify_uniform_finite_support.py` 使用标准库进行有限核验：穷举有限概率表的所有子集求TV、
核对共享后继的网格continuation、两点锐界、真实两层策略误差以及上述反例。
这些有限检查不是集中定理的证明、不是统计覆盖实验、不是外向浮点包络，也不是多模态训练。
其运行不调用生成器、远端算力或音视频生成。证明与脚本都不写入原生API的
`population_error_bound`；只有真实调用者持有本节的采样和支持合同，并另外满足数值界，才能将半径用于资格判断。

## 7. 与当前研究的具体连接

1. main 的联合经验律已经保存 outcome-successor 配对，可承载这里的有限字母表；
   frozen evidence membership 本身仍不证明总体支持与iid。
2. 现有分阶段独立附录无需撤回。已知小支持且需要重用数据时可采用本附录；
   大支持下原独立target路线通常更便宜。
3. 共享actor应报告式(4)的真实实现gap，不能把自由表格最优继承给有界神经策略。
4. 最新实际输出score、count16和持续Hepta状态理论已存在；本附录没有新造或替换那些合同。
   变更encoder、输出核、实际codec反馈或偏好clock后，必须重建对应的数据与误差分析。

来源为上述固定提交的仓内理论和当前接口。命题1–3在本文给出完整有限模型证明；
其中Hoeffding步骤也给出所需一侧事件和有限union结构，不依赖额外未经核验的文献定理。

经典集中步骤来源：[Hoeffding (1963), Probability Inequalities for Sums of Bounded Random Variables](https://www.tandfonline.com/doi/full/10.1080/01621459.1963.10500830)。本文给出了这里使用的事件、常数与组合证明，不声称经典有限支持集中原理为首次提出。

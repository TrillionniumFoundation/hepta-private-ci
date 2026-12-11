# 论文自身的反馈方程：端点不辨识、一个额外观测和直接求解

依据 [A Parameter Field Theory of LLMs 的固定修订版](https://github.com/TrillionniumFoundation/hepta-papers/blob/baf46dbfe1288ebdbb1e335d70e50cdc426b898c/papers/LLM_theory/source/PFT_JMLR_singlefile.tex)，尤其是第 2 节的 discrete_optimizer、field_definition、future_value 和第 3 节的 recursive-b、recursive-sigma、recursive-f、coercivity。以下反例、附加观测反演和分布式构造是本研究新增的推导。

## 一、不能把文本边界直接代入训练场边界

论文中 $X_k=(\mathcal U_k,M_k,\mathcal C_k)$ 是参数、优化器记忆和训练上下文。观测场 $Y_k^h=(H_k(X_k)-H_k(\bar x_k))/\sqrt h$；$H_k$ 可为面板损失和记忆投影。策略值是条件期望下的终端成本与后续运行成本。递归方程又区分参数 $U$、后向势 $\mathcal Y$ 和扩散项 $Z$。其终端条件是 $\mathcal Y_T=0$。在推理时的 prompt 和答案是解码映射的自变量和观测值，一般既不是 $U_0$，也不是 $\mathcal Y_T$。指定输出可以定义终端损失、可行集或约束的乘子；这些操作给出了**新的控制问题**，需要指定可选参数和作用方式。

## 二、严格嵌入原论文的两套耦合方程

固定 $\eta=1,\sigma_u=\sigma>0,\kappa=1$，令 $R=0$，取零控制，令非线性项与动作项系数为零。得到
$$
 dU=-(a_u U+a_v\mathcal Y)\,dt+(\sigma-Z)\,dW,\qquad
 d\mathcal Y=-(q_u U+q_v\mathcal Y)\,dt+Z\,dW,\qquad U_0=u,\ \mathcal Y_T=0.
$$
后向势仍反馈到正向漂移，且 $Z$ 仍反馈到扩散项。以下所有系数都为正，原文条件 $A_0=q_u>0,B_0=a_v>0,E_0=0$ 成立。没有通过选择不适定的正问题来制造歧义。

令 $\mu>\delta>0$，$0<c<1$。取
$$
 (a_u,a_v,q_u,q_v)=(\mu-c\delta,(1-c)\delta,c\delta,\mu-(1-c)\delta).
$$
定义
$$D(s)=(1-c)e^{\mu s}+ce^{(\mu-\delta)s},\quad N(s)=c(e^{\mu s}-e^{(\mu-\delta)s}).$$
于是 $D(0)=1,N(0)=0$，$D+N=e^{\mu s}$，并且 $D'=a_uD+a_vN,\ N'=q_uD+q_vN$。写 $s=T-t$，
$$
 M_t=\frac{u}{D(T)}+\sigma\int_0^t e^{-\mu(T-r)}\,dW_r,\qquad
 (U_t,\mathcal Y_t,Z_t)=\big(D(s)M_t,N(s)M_t,\sigma e^{-\mu s}N(s)\big).
$$
这里 $M_t$ 是为本证明定义的鞅，非优化器记忆。对两个乘积直接求微分：确定性因子给出上述负漂移，正向扩散系数 $\sigma e^{-\mu s} D(s)=\sigma-Z_t$，后向扩散系数为 $Z_t$。两个端点逐项成立，故为原方程的解。

取 $T=\log 2,\mu=3$。下列两行系数不同：

| 情形 | $\delta$ | $c$ | $a_u$ | $a_v$ | $q_u$ | $q_v$ |
|---|---:|---:|---:|---:|---:|---:|
| A | 1 | 1/2 | 5/2 | 1/2 | 1/2 | 5/2 |
| B | 2 | 1/3 | 7/3 | 4/3 | 2/3 | 5/3 |

在相同噪声和任意初始 $u$ 下，$D(T)=6,N(T)=2$，故 $U_0=u,\mathcal Y_0=u/3, U_T=u/6+\sigma\int_0^T e^{-3(T-r)}dW_r,\mathcal Y_T=0$ 逐路径相同，甚至 $Z_0=\sigma/4$ 也相同。但令 $x=e^s$，
$$D_A(s)-D_B(s)=x(x-1)(2-x)/6>0,\quad 1<x<2.$$
任意固定内点处 $M_t$ 是非退化高斯随机变量，等于零的概率为零，因此两条参数路径几乎必然不同。即使把观测增强到全部初值上的精确参数端点和后向端点，也不能在这个系数族上唯一确定动力学。若参数只是某个解码器的输入，观测还会更弱。

即使固定系数，只知道 $U_T$ 仍不能重建一条未观测的噪声历史。令 $v_t=\sigma^2\int_0^t e^{-2\mu(T-r)}dr$。高斯独立增量给出
$$\operatorname{Var}(U_t\mid U_T)=D(T-t)^2v_t(1-v_t/v_T)>0\quad(0<t<T).$$
所有系数、初值、控制、噪声实现均给定时，原文的正向适定性与上述逆问题结论完全相容。


## 三、增加什么信息才可直接反演

上例还有一个构造性逆定理。对 $\mu,T$ 已知、$u\ne0$ 的上述两参数子族，定义
$$r_s=\mathcal Y_{T-s}/(U_{T-s}+\mathcal Y_{T-s})=c(1-e^{-\delta s}).$$
端点 $s=T$ 和半程 $s=T/2$ 各取一次同步观测。分母非零时共同的随机量完全约去，半程分母为零是零概率事件。于是
$$z=r_T/r_{T/2}-1,\qquad \delta=-(2/T)\log z,\qquad c=r_{T/2}/(1-z).$$
须核验 $0<z,c<1$ 且 $0<\delta<\mu$。在此族内，这既给出唯一性，又是直接算法。若 $\mu$ 未知，额外用两次同噪声、不同初值的终端参数增益确定 $D(T)=(u_1-u_2)/(U_T^{(1)}-U_T^{(2)})$，从而 $\mu=T^{-1}\log[D(T)/(1-r_T)]$。若要确定 $\sigma$，还须观测扩散或终端方差，单个未知噪声样本不够。例如 $\mathrm{Var}(U_T)=\sigma^2(1-e^{-2\mu T})/(2\mu)$。

在 $0<z<1$ 时，精确分辨不等于数值稳定。若两个 $r$ 的误差均不超过 $\epsilon<r_{T/2}$，则
$$|\hat z-z|\le b=\epsilon(1+r_T/r_{T/2})/(r_{T/2}-\epsilon).$$
若 $b<\min(z,1-z)$，则 $|\hat\delta-\delta|\le 2b/[T(z-b)]$，且 $|\hat c-c|\le(\epsilon+c b)/(1-z-b)$。因此需要保留中间场、同步记录和误差余量；把最终答案复制成一个“中点”标签没有这个信息量。

## 四、给定输出反过来设计最小能量训练

以下是另一个可完全求解的模型：**已知可控的线性离散参数动力学**。它是独立的新问题，不把上述非线性原系统假定为全局线性。令
$$X_{k+1}=F_kX_k+\sum_i B_{ki}a_{ki}+w_{k+1},\qquad C X_N=b.$$
可把参数、动量和固定的上下文特征放入 $X$，把读出约束放入 $C$。给定无控制轨迹 $X^0$，令 $r=b-CX_N^0$ 及 $A_{ki}=CF_{N-1}\cdots F_{k+1}B_{ki}$（空乘积为单位阵）。各端只能按当时可用信息 $\mathcal I_{ki}$ 选择动作，目标是最小化 $\tfrac12\sum_{ki}\mathbb E\|a_{ki}\|^2$。在有限概率空间上、外生信息与确定矩阵下，定义
$$\mathscr T a=\sum_{ki}A_{ki}a_{ki},\qquad
   (\mathscr T^*\lambda)_{ki}=A_{ki}^\top\mathbb E[\lambda\mid\mathcal I_{ki}].$$
第二式来自条件期望是到可测子空间的正交投影。令 $\mathscr G=\mathscr T\mathscr T^*$。因为 $\ker\mathscr G=\ker\mathscr T^*$，有限维下 $\mathrm{im}\,\mathscr G=\mathrm{im}\,\mathscr T$。精确可达当且仅当 $r=\mathscr G\mathscr G^+r$；可达时
$$\lambda=\mathscr G^+ r,\qquad a_{ki}^*=A_{ki}^\top\mathbb E[\lambda\mid\mathcal I_{ki}].$$
它与所有零终端作用的控制正交，故是唯一最小能量控制。不可达时同一式求出最小二乘最小能量解，未消残差为 $(I-\mathscr G\mathscr G^+)r$。不同信息下不能把所有终端噪声事先交给节点，否则检验的是预知未来的另一道题。

共同信息 $\mathcal F_k$ 递增时，令 $r_0=\mathbb E_0r$，$r_j=\mathbb E_jr-\mathbb E_{j-1}r$，$1\le j\le N$，$r$ 为 $\mathcal F_N$ 可测。定义剩余可控矩阵 $G_j=\sum_{k\ge j,i}A_{ki}A_{ki}^\top$，$G_N=0$。逐个正交鞅增量，$\mathscr G$ 只在可见时刻及之后作用，等于 $G_j$。故可达等价于所有 $r_j\in\mathrm{im}\,G_j$ 几乎处处，特别是 $r_N=0$。解为
$$
 a_{ki}^*=A_{ki}^\top\sum_{j\le k}G_j^+r_j,\qquad
 J^*=\tfrac12\sum_j\mathbb E[r_j^\top G_j^+r_j].
$$
取 $p_N=C^\top\lambda$，$p_k=F_k^\top\mathbb E_k p_{k+1}$，得 $a_{ki}^*=B_{ki}^\top\mathbb E_k p_{k+1}$。正向状态与后向乘子因终端约束而耦合。乘子是用可控性方程解出来的，和生成文本不是同一对象。各端可自行算 $A_{ki}A_{ki}^\top$ 并在固定版本上交换求和，随后本地求动作。线性代数允许无指定参数服务器；网络成员一致、版本一致和可用性仍是独立问题。


## 五、连续布朗噪声：只检查秩仍然不够

在布朗自然滤过下考虑
$$\sum_i\int_0^T A_i(t)a_i(t)\,dt=r,\quad
r=m+\int_0^T Z(s)\,dW_s,\quad
G_s=\sum_i\int_s^T A_i(t)A_i(t)^\top dt.$$
$A_i$ 为有界确定矩阵，$r$ 平方可积，控制渐进可测、平方可积，维数有限。这里 $Z$ 是目标的鞅表示，勿与原论文后向势的扩散项混淆。存在精确有限能量解的充要条件是：

1. $m\in\mathrm{im}\,G_0$。
2. $Z(s)$ 的各列几乎处处属于 $\mathrm{im}\,G_s$。
3. $\mathbb E\int_0^T\mathrm{tr}(Z(s)^\top G_s^+Z(s))\,ds<\infty$。

唯一最小能量解在乘积测度下为
$$a_i(t)=A_i(t)^\top G_0^+m+
 \int_0^t A_i(t)^\top G_s^+Z(s)\,dW_s.$$
被积式须保留 $A_i(t)^\top$ 在积分内；单独的 $G_s^+Z(s)$ 可能非平方可积，不应先假设存在平方可积的全局终端乘子。最小能量为条件 3 的积分加 $m^\top G_0^+m$ 再除以二。

**证明。** 对每个适应控制作带参数的鞅表示 $a_i(t)=b_i(t)+\int_0^t K_i(t,s)dW_s$，其中 $b_i(t)=\mathbb E a_i(t)$。可先取有界适应阶梯过程，对每个随机系数作布朗表示，再由 Itô 等距和可预测过程的稠密性在三角域 $0\le s\le t$ 的 $L^2$ 中取极限。确定项必须满足 $\sum_i\int A_ib_i=m$。交换积分次序并应用鞅表示唯一性，随机项必须满足 $\sum_i\int_s^T A_i(t)K_i(t,s)dt=Z(s)$。有界 $A_i$、有限区间和平方可积核保证交换成立。每个 $s$ 上这是一个到有限维空间的线性最小范数问题，伴随为左乘 $A_i(t)^\top$，伴随复合即 $G_s$，故值域、最小范数核与积分下界如上。反过来，三个条件保证候选核的平方范数恰可积，矩阵伪逆作为矩阵的 Borel 函数可测，故可用相同交换重构目标。分量正交及严格凸性给出唯一最小能量解。

**连续极限反例与精确代价。** 取 $T=1,A=1,r=W_1$。每个 $s<1$ 都满秩，但 $\int_0^1(1-s)^{-1}ds=\infty$，所以不存在有限能量漂移精确抵消最终布朗噪声的办法。若允许均方根残差 $\varepsilon\in(0,1)$，取 $\alpha=\varepsilon^2/(1-\varepsilon^2)$，则
$$a(t)=\int_0^t \frac{dW_s}{1-s+\alpha},\qquad
 J_{\min}(\varepsilon)=\tfrac12[\log(1/\varepsilon^2)-1+\varepsilon^2].$$
证明：最小化残差平方加 $\alpha$ 倍控制平方。对固定 $s$，最优核沿常数方向，最小化 $(1-(1-s)k)^2+\alpha(1-s)k^2$ 给出 $k=(1-s+\alpha)^{-1}$。残差平方积分为 $\alpha/(1+\alpha)$；控制平方积分为 $\log((1+\alpha)/\alpha)-1/(1+\alpha)$。取上式 $\alpha$ 恰好达到容差；任一更低能量且符合容差的解均会违反罚函数最优性。若 $n$ 个等效节点均有同一可用信息，各自用相同漂移的 $1/n$，能量除以 $n$，有限 $n$ 仍不能去掉精确命中的无穷代价。若控制直接作用于扩散项或可观测完整未来，该结论不适用。

这个反例对真实任务的含义是需要区分**离线给定的目标向量**与**必须在线追踪的未揭示随机终值**。前者没有这笔未来创新的代价。不能把第二类不可能性套在第一类上。


## 六、随附的独立数值检查

boundary_check.cjs 先检查上面两个指数基底的整数系数等式，检查 $D(T),N(T)$，以及 $e^s=3/2$ 时 $16D=45,44$；半程观测反演另用双精度检查。离散例有两步、每步两端，四个终端作用列依次为 $(1,1),(1,-1),(1,0),(2,0)$。令 $w,v$ 为等概独立正负一，$w$ 仅在第二步前可见，$v$ 在最后一步后才可见。目标 $(7+5w,4)$ 时 $G_0=\mathrm{diag}(7,2), G_1=\mathrm{diag}(5,0)$，第一次动作 $(3,-1)$，第二次 $(1+w,2+2w)$。最小能量是 10。独立枚举 $[-6,6]$ 的整数控制，分阶段检查 57,122 个第二步候选，与解析结果相同；实数最优性来自上文证明。若改成 $(7+5w,4+w)$ 或 $(7+5w+v,4)$，各有一个方差为 1 的正交分量不可达。连续例使用四组容差的确定中点求积与闭式比较，不声称运行了布朗路径模拟。

复现：node -e "console.log(JSON.stringify(require('./boundary_check.cjs')(),null,2))"。对数等浮点末位可能随数学库变化，系数比对使用精确整数。结果见 boundary_result.json。

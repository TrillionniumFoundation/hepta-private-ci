# 共同逆稳定时钟、theta 核与可微 renewal 算子

本节选择一个明确的神经模型：在操作时间 renewal 过程上引入独立的逆 $1/2$-稳定时钟，将已有正谱 theta 核接到具体概率对象，并保留时钟带来的相关性。逆稳定过程与分数阶 Cauchy 方程是已有数学结果，来源为 Meerschaert–Straka, *Inverse Stable Subordinators*, 2013, DOI [10.1051/mmnp/20138201](https://doi.org/10.1051/mmnp/20138201)；[作者公开稿](https://www.stt.msu.edu/users/mcubed/hittingTime.pdf) 的式 (2.5)、(2.7)、(2.10) 和第 5.1 节给出一般框架。以下 renewal、相关性和实现接口是本任务的具体化。

theta-theory 固定快照 `7d2a1ea9d1ca09ed1bda8a4d90862fc3634acfcc` 的 [README](https://github.com/TrillionniumFoundation/theta-theory/blob/7d2a1ea9d1ca09ed1bda8a4d90862fc3634acfcc/README.md) 仍将同一自由反冲源的完整长期统计、非退化增强极限列为未闭合。本节不把外加独立时钟说成已从该机械源导出，也不把线性分数阶结果改称一般 theta-HJB 证明。

## 时钟与正谱核

令 $S_u$ 满足 $\mathbb Ee^{-sS_u}=e^{-u\sqrt s}$，$E_t=\inf\{u:S_u>t\}$。整个时钟过程须与原初态及全部 Poisson 驱动的联合体独立；分别独立不足以代替该假设。$t>0$ 的一日期密度为

$$f_t(u)=\frac1{\sqrt{\pi t}}e^{-u^2/(4t)},\quad u\ge0,\qquad\mathbb EE_t=2\sqrt{t/\pi}.$$

完成平方得到

$$r_\gamma(t):=\mathbb Ee^{-\gamma E_t}=e^{\gamma^2t}\operatorname{erfc}(\gamma\sqrt t)=\operatorname{erfcx}(\gamma\sqrt t).$$

这正是 `theta_memory_20261229/memory.py` 正谱构造所逼近的函数。稳定时钟标度使 $\gamma\sqrt t$ 无量纲；未经标定不能把这个日期直接解释为神经生理秒数。

对有限状态物理生成元 $A$ 和初始 law $p_0$，

$$p(t)=\int_0^\infty e^{uA}p_0f_t(u)\,du,\qquad
\widetilde p(s)=s^{-1/2}(\sqrt s I-A)^{-1}p_0.$$

因此 $p$ 满足 Caputo 方程 ${}^CD_t^{1/2}p=Ap$、$p(0)=p_0$。若操作时间半群有上一节的 $W_{1,d_w}$ 收缩率 $\gamma$，对同一独立时钟条件化就有

$$W_{1,d_w}(\mu Q_t,\nu Q_t)\le r_\gamma(t)W_{1,d_w}(\mu,\nu).$$

指数收缩变为平方根长尾 $r_\gamma(t)\sim1/(\gamma\sqrt{\pi t})$。这是记忆保持的数学机制；任务收益、吞吐和能耗仍须测量。

## 一日期算子不是可重启的 Markov step

一般 $r_\gamma(t+s)\ne r_\gamma(t)r_\gamma(s)$。只携带 ready 概率再调用一日期公式，会重新制备时钟历史。单日期半正态密度也不允许独立重采样不同日期，或用同一半正态变量的平方根缩放冒充完整逆时钟过程。

API `one_time_mean`、`common_clock_pair` 均从同一次零日期制备出发，不提供可迭代的 `step`。多日期控制须保留适当年龄或等价历史；输入依赖、随机反馈、非线性 NDU 不能直接与时钟混合交换。四状态反馈核的数值资格只到操作时间 20，本节没有用它积分无界 $E_t$；实际计算使用全有限操作时间都成立的两状态闭式。

## 单细胞均值、计数与参数导数

设发放率 $h$、恢复率 $\rho>0$、初始 ready 概率 $a_0$，记 $s=h+\rho$、$a_*=\rho/s$、$d=a_0-a_*$。操作时间的精确式是 $a(u)=a_*+de^{-su}$ 和 $n(u)=h[a_*u+d(1-e^{-su})/s]$。对共同独立时钟条件化得

$$\mathbb ER(E_t)=a_*+d r_s(t),\qquad
\mathbb EN(E_t)=h\left[2a_*\sqrt{t/\pi}+\frac d s(1-r_s(t))\right].$$

生产接口返回这两值及 $h,\rho,a_0$ 三方向 Jacobian。$\partial_\gamma r_\gamma(t)=\sqrt t[2\gamma\sqrt t\,r_\gamma(t)-2/\sqrt\pi]$；大参数以固定渐近导数分支避免相消，小参数以固定 Taylor 余项计算。若 $a_0=0$ 且 $t$ 极小，直接相减两个 $O(\sqrt t)$ 项会破坏 $O(t)$ 计数，因此实现改用

$$R(z)=\operatorname{erfcx}(z)-1+2z/\sqrt\pi,\qquad
\mathbb EN(E_t)=h\left[2a_0\sqrt{t/\pi}-\frac d sR(s\sqrt t)\right].$$

$R(z)$ 从 $z^2$ 起，固定 Taylor 系数满足 $c_0=1,c_1=-2/\sqrt\pi,c_k=2c_{k-2}/k$。物理日期在零点有平方根奇性，所以本接口不返回日期零点的普通导数。解析参数导数不等于逐条随机 spike 路径可微。

## 共同 clock 的细胞相关性

两个操作时间上独立的细胞，初态 Bernoulli 独立，使用同一个独立时钟。记各自的 $s_i,a_{*,i},d_i$，则

$$\operatorname{Cov}(R_1(E_t),R_2(E_t))
=d_1d_2\{r_{s_1+s_2}(t)-r_{s_1}(t)r_{s_2}(t)\}.$$

括号非负，因为它是同一随机时钟的两个同向递减函数之协方差；$d_1d_2$ 决定总符号。边际乘积会遗漏这个真实相关性。`common_clock_pair` 计算完整四概率，用初始状态的非负混合和 $\mathbb E[(1-e^{-s_1E_t})(1-e^{-s_2E_t})]$ 避免极小日期的常数相消。它的状态顺序是 00、01、10、11；与另一个反馈模块的 bit 顺序不同，接线时必须显式置换。

## 正谱低通状态对应的受迫分数阶动力学

考虑确定 BV 输入 $u$ 的模型 ${}^CD_t^{1/2}y=-\gamma(y-u)$、$y(0)=y_0$。Laplace 变换给出

$$y(t)=y_0r_\gamma(t)+\int_0^t[-r_\gamma'(t-s)]u(s)\,ds.$$

因此驱动核是 $-r_\gamma'$，而不是 $r_\gamma$。对正权重、总质量为 1 的指数近似 $r_N=\sum_jw_je^{-\lambda_jt}$，状态

$$q_j'=\lambda_j(u-q_j),\quad q_j(0)=y_0,\quad y_N=\sum_jw_jq_j$$

恰是仓库已有 `lowpass_step` 的连续模型。逐段保持状态可携带输入历史；将模式重置或用 `step` 的原始卷积会改变方程。若 $y_0,u\in[0,1]$，各模式和输出都留在该区间。

Stieltjes 分部积分给 $y=u(t)+(y_0-u(0))r_\gamma-\int_0^t r_\gamma(t-s)du(s)$，同式适用于 $y_N$。若在全区间有 $\|r_N-r_\gamma\|_\infty\le\epsilon$，则

$$\sup_{t\le T}|y_N(t)-y(t)|\le\epsilon\{|y_0-u(0)|+\operatorname{TV}(u;[0,T])\}.$$

这是确定 BV 输入的实数算术界。$-r'_\gamma(t)\sim\gamma/(\sqrt{\pi t})$，其平方在零点不可积，不能由此直接接普通白噪声 Itô 输入。有限指数近似的光滑原点也不等于原奇异核获得同一随机极限。

## 实际资格与入口加固

首次运行有 1,713 项门通过：243 组单细胞值和完整参数 Jacobian、243 组共同时钟联合 law、80 位独立计算、6 组矩阵指数积分、完整受迫低通历史，以及四项负对照。主体耗时 7.897 秒。最大 count 非零相对误差 $1.44\times10^{-14}$，最大 scaled Jacobian 误差 $7.26\times10^{-15}$。日期网格包含 $10^{-24}$，不是只检验普通尺度。

四个错误模型的偏差依次为：边际乘积 0.0335928760、平均时钟替代 0.0916928459、错误重启 0.1014684566、原始卷积替代低通 1.1610531455。它们是不同机制的反例，不能据此计算模型性能提升百分比。

执行后独审指出资格入口会覆盖同名结果、且应显式拒绝非有限值。原执行入口已逐字保存到 `archive_v1/qualify.py`，与原结果中的 SHA256 一致；严格 JSON 回读确认原件 7,213 个浮点字段全部有限。当前入口新增有限值门和 exclusive 新版本写入；生产 `model.py`、冻结协议、容差及已执行科学结果不变。此次入口加固没有重复科学网格，也不把修订后的额外门冒充已经执行。完整关系在 `RUNNER_HARDENING_V2.json`。

# 连续动态偏好、验证不等式与事件近似

这里直接处理随前向状态变化的风险系数 $\gamma$。把常系数的终端指数公式换成随机终端 $\gamma_T$，一般得不到下述递归偏好。

## 一般验证命题

在有限时域的布朗滤过上，令 $X$ 包含可见信念、生成状态、偏好以及连续资源状态。令 $Q$ 是已累积的可加分数。用同一个标准布朗运动 $W$ 表示共享噪声与正交噪声，

$$
 dX=b(t,X,a)dt+L(t,X,a)dW,\qquad
 dQ=r(t,X,a)dt+s(t,X,a)^\top dW,\qquad
 U_T=Q_T+g(X_T).
$$

假设系数与 $g$ 有界，$0<\underline\gamma\le\gamma(t,X,a)\le\bar\gamma$，行动可预测、可行集紧、受控过程适定。所有被比较的行动须满足路径预算。以下只处理无跳变的连续演化，若有提交边界还需提交值匹配及相应的停止不等式。允许固定输入条件下的状态相关系数，$P$ 可为 $X$ 的有界函数。指定

$$
 f(t,X,a,z)=\min_{\|\theta\|\le R}
 \left\{\theta^\top z+\frac{\|\theta\|^2}{2\gamma(t,X,a)}\right\}.
\tag{1}
$$

内点给 $f=-\gamma\|z\|^2/2$，外侧以有界斜率延伸。固定控制的效用满足 $dU=-f(t,X,a,Z)dt+Z^\top dW$。给定控制后该方程在平方可积解中适定。事实上，给定 $\tilde Z$ 时，用 $U_T+\int_0^T f(\tilde Z)dt$ 的条件期望和布朗表示构造输出 $Z$。对两次输出的差使用 $e^{\beta t}|\Delta U|^2$ 的伊藤公式及 $2xy\le(\beta/2)x^2+(2/\beta)y^2$，得加权平方范数

$$
 \|\Delta Z\|_\beta^2 \le (2R^2/\beta)\|\Delta\tilde Z\|_\beta^2,\quad
 \|D\|_\beta^2=E\int_0^T e^{\beta t}\|D_t\|^2dt.
$$

取 $\beta>2R^2$ 即收缩。无界二次驱动需要额外可积性条件，本命题不依赖该扩展。

对有界光滑候选 $w(t,x)$ 定义

$$
 z_a=s+L^\top\nabla w,\qquad
 H_a[w]=r+b^\top\nabla w+\tfrac12\operatorname{tr}(LL^\top\nabla^2 w)+f(t,x,a,z_a).
$$

**命题**　设 $w$ 具备有界的一阶时间导数和前两阶空间导数。若 $\|w(T,\cdot)-g\|_\infty\le e_T$，$|w_t+\max_a H_a[w]|\le e(t)$，可行反馈 $\hat a$ 的缺口 $\max_a H_a[w]-H_{\hat a}[w]\le d(t)$，则

$$
 0\le\sup_a U_0^a-U_0^{\hat a}
 \le 2 e_T+\int_0^T(2 e(t)+d(t))dt.
\tag{2}
$$

若残差及缺口为零且可测最大化反馈诱导适定解，该反馈在全体可行可预测策略中最优。点态 Hamiltonian 缺口只需在各自的可达状态上受控。

**证明**　定义 $d\mathbb P^\theta/d\mathbb P=\mathcal E(\int\theta^\top dW)_T$，则 $dW^\theta=dW-\theta dt$。有界 $\theta$ 给出真鞅和任意有限阶密度矩。对固定策略，将效用方程在 $\mathbb P^\theta$ 下积分，并加入 $\|\theta\|^2/(2\gamma)$。由 (1) 得

$$
 U_0^a=\inf_{\theta}E^\theta
 \left[Q_T+g(X_T)+\int_0^T\frac{\|\theta_t\|^2}{2\gamma(t,X_t,a_t)}dt\right].
$$

等号由投影 $\theta=\Pi_{\|\cdot\|\le R}(-\gamma Z)$ 取得。随机积分可先局部化，再用密度二阶矩与 $E\int\|Z\|^2dt<\infty$ 得 $E^\theta(\int\|Z\|^2dt)^{1/2}<\infty$，故可取期望。

对 $Q+w$ 做同样的伊藤展开。含惩罚的漂移在任意 $\theta$ 下至少为 $w_t+H_a[w]$，在 $\theta=\Pi(-\gamma z_a)$ 下恰等于它。对任意 $a$ 取后一漂移得上界，对 $\hat a$ 取前一漂移得下界，相减即 (2)。当 $w$ 精确时，令 $D_a=\max H-H_a$，同理得

$$
 E^{\Pi(-\gamma z_a)}\int D_a\,dt
 \le Q_0+w(0,X_0)-U_0^a
 \le \sup_{\|\theta\|\le R}E^\theta\int D_a\,dt .
\tag{3}
$$

这解释了为何仅以原物理分布上的均方控制误差替代效用损失并不充分。

## 一个可解析的四头非恒偏好实例

取四维 $W$，$a_i\ge0,\ \sum_i a_i=1$。每单位时间花一单位已预留的可选额度。以 $X$ 为圆周相位，$dX=C^\top dW$，偏好 $P=\cos X$ 满足

$$
 dP=-P\,dt/2-\sin X\, C^\top dW.
$$

相位与生成头共享冲击。令

$$
 C=(1,-1,2,-2)^\top/\sqrt{10},\quad
 B=.08(1,1,-1,-1)^\top,\quad e=\mathbf1/4,\quad
 \epsilon=.5,\quad
 h(x)=1+\epsilon\cos x,\quad\gamma(x)=1/h(x).
$$

令 $dQ=a^\top(\mu\,dt+dW)$，$\mu=(.25+\gamma/8)\mathbf1+B$，$g(x)=.1\sin x$，$T=\pi^2/10$，$R=3$。以剩余时间 $\tau$ 表示解，$K=\|B\|^2/2$。则

$$
 v(\tau,x)=(.25+K)\tau+.1e^{-\tau/2}\sin x
 +2K\epsilon(1-e^{-\tau/2})\cos x,\qquad
 a^*=e+h(x)B-Cv_x .
\tag{4}
$$

**推导**　$C$ 为单位向量，且 $C^\top e=C^\top B=0$。即使在单纯形顶点，$\gamma\|a+C v_x\|\le2(1+.1+2K\epsilon)<3$，故所有候选控制都使用二次驱动内段。配方得到

$$
 \mu^\top a-\tfrac{\gamma}2\|a+C v_x\|^2
 =.25+Kh(x)-\tfrac{\gamma}2\|a-a^*\|^2 .
$$

由 $\|v_x\|_\infty\le .1+2K\epsilon$，最小份额至少 $.25-.12-(2/\sqrt{10})(.1+2K\epsilon)>0$。第一项为即时最优，剩余方程 $v_\tau=\tfrac12 v_{xx}+.25+Kh(x)$ 逐 Fourier 模直接积出 (4)。令 $w(t,x)=v(T-t,x)$，由 (2) 验证最优性，(3) 和等价测度给出除零测集外唯一性。最优效用噪声 $Z^*=a^*+C v_x=e+h(x)B$ 随偏好变化。完整对冲的方向及补偿项是为取得可检查闭式解而选的结构。一般情形可验证残差，未保证有解析解。

## 一步事件近似与收敛

取 $n=l^2$，时间步 $\Delta=T/n$，相位格点 $10l$ 个，$\xi$ 等概率取 $\pm2e_j$，这里 $e_j$ 为坐标基。各分支精确落在相邻一格或两格。一次更新为

$$
 \max_{a\in\Delta_4}
 T_{\pi,\gamma(x)}
 \left(v_{k-1}(x+\sqrt{\Delta}\,C^\top\xi)
       +\Delta\,\mu(x)^\top a+\sqrt{\Delta}\,a^\top\xi\right).
\tag{5}
$$

这里 $T$ 为[非负条件权重算子](VERIFICATION.md)。八分支的完整表示可用七个对比量。四维 $\xi$ 对应物理驱动的弱近似，通常不足以精确表示离散非线性子值。

若先忽略权重非负约束，最大化是将 $\mu/\gamma-E[\xi v_{k-1}(x+\sqrt{\Delta} C^\top\xi)]/\sqrt{\Delta}$ 欧氏投影到单纯形。对该候选重新计算 (5) 的完整权重 $q_i=\pi_i r_i$。凹性给出严格的优化误差上界

$$
 \max_j d_j-d^\top a,\qquad d=\Delta\mu+\sqrt{\Delta}\sum_i q_i\xi_i .
$$

若权重约束生效且此界不够小，需要继续优化或报告未解。各层残差可利用非扩张性相加。代码强制最小权重为正且每层误差小于 $10^{-12}$。

**值误差阶**　沿光滑解 (4)，所有子值的振幅为 $O(\sqrt{\Delta})$，故足够小的步长下给定 $a$ 的内层恰为均值减 $\gamma/2$ 倍方差。对称噪声的三阶矩为零，协方差为单位阵。由有界四阶空间导数、二阶时间导数及混合导数的 Taylor 展开，均值为

$$
 v+\Delta(-v_\tau+v_{xx}/2+\mu^\top a)+O(\Delta^2)
$$

且方差为 $\Delta\|a+C v_x\|^2+O(\Delta^2)$。余项在所有份额上一致。最大化后方程首阶抵消，一步截断为 $O(\Delta^2)$，从而总值误差 $O(\Delta)$ 加所有优化残差。此论证适用于该平滑、对齐网格的实例。它不自动给出同阶动作误差，后者为数值测量。

| 步数 | 相位点 | 最大值误差 | 最大逐头份额误差 | 初值相对去掉直接偏好项的增益 |
|---:|---:|---:|---:|---:|
| 25 | 50 | 1.774e-4 | 5.938e-4 | .00158347 |
| 100 | 100 | 4.415e-5 | 1.504e-4 | .00157701 |
| 400 | 200 | 1.102e-5 | 3.771e-5 | .00157547 |
| 1600 | 400 | 2.754e-6 | 9.437e-6 | .00157508 |

对照策略固定为 $e+B-Cv_x$，保留相同对冲项和动态真实偏好评价。最细网格累计一阶最优性上界 $2.04\times10^{-15}$，未包含浮点舍入。$x_0=0$ 的连续解析初值为 $0.264358829$，离散求解为 $0.264359457$。复现实现在 [diffusion.py](diffusion.py)，全部指标见 [diffusion.json](diffusion.json)。

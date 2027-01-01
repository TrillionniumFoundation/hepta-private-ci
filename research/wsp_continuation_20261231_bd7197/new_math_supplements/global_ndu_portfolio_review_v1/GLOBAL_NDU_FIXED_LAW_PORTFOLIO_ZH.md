# 固定联合收益 law 下的 NDU 组合控制

## 对象与凹性

固定初始信息与联合收益向量 $X\in\mathbb R^K$ 的真实条件 law，二阶矩有限，$\mu=E[X]$、$\Sigma=\operatorname{Cov}(X)\succeq0$。在看到未来实现之前选择确定性权重 $w$，实际收益必须为 $G_w=w^\top X$。固定 $\beta\ge0,\Delta>0$，则

$$
F(w)=\mu^\top w-\beta\Delta\left(\sqrt{1+w^\top\Sigma w/\Delta}-1\right)
=\mu^\top w+\beta\Delta-\beta\sqrt\Delta
\left\|\begin{pmatrix}\sqrt\Delta\\\Sigma^{1/2}w\end{pmatrix}\right\|_2 .
$$

范数与仿射映射复合为凸，故 $F$ 对 $w$ 凹。非空紧凸域 $\mathcal W$ 上最大值存在，且这是一个凸优化问题。该结论适用于声明的组合权重，不自动适用于神经网络任意参数。

令 $s=\sqrt{1+w^\top\Sigma w/\Delta}$，有

$$
\nabla F=\mu-\beta\Sigma w/s,\qquad
\nabla^2F=-\beta\Sigma/s+
\beta(\Sigma w)(\Sigma w)^\top/(\Delta s^3).
$$

由半正定内积的 Cauchy–Schwarz，

$$
z^\top\nabla^2Fz\le-\beta\,z^\top\Sigma z/s^3\le0.
$$

若 $\beta>0$ 且 $\Sigma$ 在可行域每个非零差方向上正定，则严格凹、最优组合唯一。奇异协方差或 $\beta=0$ 不自动有唯一性。

## 二阶锥形式与费用

可写为

$$
\max_{w,t}\ \mu^\top w-\beta\sqrt\Delta\,t+\beta\Delta,\qquad
\left\|\begin{pmatrix}\sqrt\Delta\\\Sigma^{1/2}w\end{pmatrix}\right\|_2\le t,\quad w\in\mathcal W .
$$

若 $\mathcal W$ 有线性/二阶锥约束表示，这就是 SOCP。$\beta>0$ 时最优 $t$ 取范数值；$\beta=0$ 时变为线性目标。

若已知费用 $c(w)$ 由初始权重确定、对所有未来路径相同且为凸函数，减去它保持凹性；要仍为 SOCP，费用上图还须有二阶锥表示。任意路径相关费用、市场冲击、权重依赖的观察/停止机制、离散非凸执行约束不自动继承上述结构。

矩阵平方根和求解器是数学对象。估计 law、PSD 修补、数值分解、最优性差、F32 编译、编辑预算及真实费用须另行核验。本稿没有运行分解或求解器。

## 无约束时可能不存在有限最优值

设 $\Sigma\succ0,\ \mathcal W=\mathbb R^K,\ \beta>0$，并令 $A=\mu^\top\Sigma^{-1}\mu$。

- $A<\beta^2\Delta$ 时唯一解为

$$
w^\star=\frac{\Sigma^{-1}\mu}{\sqrt{\beta^2-A/\Delta}}.
$$

- $A>\beta^2\Delta$ 时目标沿 $\Sigma^{-1}\mu$ 正方向无上界。
- $A=\beta^2\Delta$ 时上确界为 $\beta\Delta$，没有有限权重达到。

证明：固定 $v=w^\top\Sigma w$ 时，$\mu^\top w\le\sqrt{Av}$；当 $A>0$，非负倍数的 $\Sigma^{-1}\mu$ 达到等号，故只需分析
$\sqrt{Av}-\beta\sqrt\Delta\sqrt{\Delta+v}+\beta\Delta$ 的导数与极限。$A=0$ 意味 $\mu=0$，最优 $w=0$，也符合第一式。有限解还可从 $\mu=\beta\Sigma w/s$ 与 $s^2=1+v/\Delta$ 联立求得。

若 $\Sigma$ 有零空间且某个 $z$ 满足 $\Sigma z=0,\mu^\top z\ne0$，沿适当符号的 $z$ 目标无界。仓位、杠杆、费用和编辑约束不能作为无关实现细节省略。

## 策略抽签与同时持仓使用不同映射

固定联合 law 后，组合是同一路径上的线性收益。独立抽签执行一个策略会得到分布混合。原始矩目标对分布混合为凸，与此处对组合权重凹并不矛盾。

例如两个等概率状态中，$X_1=+1,-1$，$X_2=-X_1$。单独或独立抽签执行任一通道，均值零、方差一，

$$
F=-\beta\Delta\left(\sqrt{1+1/\Delta}-1\right).
$$

同时持有 $w=(1/2,1/2)$ 则收益恒零、$F=0$；$\beta>0$ 时严格改善。核心是交叉协方差为 $-1$。两个边际矩头不包含此信息。例子不声称真实 Call/Put 具有该 law。

## 权重空间规划接口

Agent 只有在实际可修改参数确实表示上述线性组合、消费者与约束已绑定时，才能做此归约。若 $\theta$ 非线性决定 $w(\theta)$，或改变 belief、状态、环境 law、停止或费用，$F(w(\theta))$ 一般不再凹。

具体路线为：定位输出到真实执行组合的映射；固定同一初始信息的联合 law 与约束；求组合解；检查是否能在既定编辑预算内编译成真实参数；再验证真实消费者。没有参数可达性结论时，组合解不是可部署权重。

隐式 NDU 若通过严格递增函数输出，其排序最优点与 $F$ 相同；变换后目标本身的凹性须另行判断。

## 本次状态

纯推导，无新数据、矩阵分解、SOCP、模型、head、梯度、native、样本或真实参数修改。Pocket4 的金融收益与仓位映射尚未绑定，因此没有新的 HeptaTrader 全局最优或收益改善结论。

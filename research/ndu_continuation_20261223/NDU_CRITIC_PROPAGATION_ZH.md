# 正则风险递归中的 critic 跨度误差与闭环损失

本文接续 [策略正则接口](NDU_POLICY_REGULARIZATION_ZH.md)，限定于路径对数概率代价放在熵确定性等价内部的有限控制问题。仓内旧理论已给出逐层 critic 误差的 `2 Σε` 闭环界、一般递归算子的 Lipschitz 传播和停止吸收；这些不是本节的新成果。这里补齐该正则接口的精确局部差、对动作间误差跨度的二次界，以及不同合法路径长度下的传播条件。不作数学首创声明，不改变冻结实验。

## 1. 固定对象

状态 $h$ 可以取完整公开历史，精确保留时间、载荷、预算与完成状态，不预先假定 encoder 的压缩表示充分。考虑深度至多 $H$ 的有限合法历史树，每个活动节点有非空菜单 $A_t(h)$；真实与估计菜单相同。参考策略 $\pi_0(a\mid h)$ 在菜单上归一化且严格为正。条件核 $P_t(dh'\mid h,a)$、即时净回报 $r_t(h,a,h')$ 和折扣 $0\le\beta_t(h,a,h')\le1$ 固定，不随当前待优化动作分布改变。

固定 $\kappa,\tau>0$，终端值为有限的 $G(h)$，所有 critic 值有限。停止锁定交付、已付费用和时钟，后续填充为没有新误差、没有新费用的单动作吸收节点。也可把 STOP 写成当前交付值加零 continuation，但必须保持同一任务语义，不能在停止后继续折扣已交付的值。

定义动作条件值、固定策略算子和最优算子：

$$
Q_t[v](h,a)=-\kappa^{-1}\log\int
e^{-\kappa(r_t+\beta_t v(h'))}\,P_t(dh'\mid h,a),
$$

$$
T_t^\pi v(h)=-\kappa^{-1}\log\sum_{a\in A_t(h)}
\pi(a\mid h)^{1+\kappa\tau}\pi_0(a\mid h)^{-\kappa\tau}
e^{-\kappa Q_t[v](h,a)},
\tag{C1}
$$

$$
B_t v(h)=\tau\log\sum_a\pi_0(a\mid h)e^{Q_t[v](h,a)/\tau}.
\tag{C2}
$$

零概率项取连续延拓值零。令 $V_H^*=V_H^\pi=G$、$V_t^*=B_tV_{t+1}^*$、$V_t^\pi=T_t^\pi V_{t+1}^\pi$。折扣放在条件 CE 内部；除非另行使用旧理论的风险时钟变换，不能将此递归改名为固定初始风险参数下折扣总回报的一次 CE。

(C1) 对动作值单调，且共同加常数 $c$ 时输出加 $c$，因此对动作值的无穷范数误差系数为一。对 continuation 的传播还带上实际 $\beta_t$。这些性质不要求正概率分支有统一概率下界，但误差假设必须覆盖全部有关合法动作及正概率后继。

## 2. 精确 softmax actor 的跨度界

在一个节点省略下标，令 $Q^*=Q[V_{t+1}^*]$，估计值为 $\widehat Q$，定义

$$
q_a^*=\frac{\pi_{0a}e^{Q_a^*/\tau}}{\sum_b\pi_{0b}e^{Q_b^*/\tau}},
\qquad
\widehat q_a=\frac{\pi_{0a}e^{\widehat Q_a/\tau}}{\sum_b\pi_{0b}e^{\widehat Q_b/\tau}},
\qquad \alpha=1+\kappa\tau.
$$

令 $e_a=\widehat Q_a-Q_a^*$、$\omega=\max_a e_a-\min_a e_a$。局部真实损失指当前执行 $\widehat q$，但下一步暂时保留最优 continuation：$d=V_t^*-T_t^{\widehat q}V_{t+1}^*$。

**命题 C1。** 在上述固定 prior、固定条件核和完整合法菜单下，

$$
d=\tau D_\alpha(\widehat q\Vert q^*)
\le\min\left\{\omega,\frac{(1+\kappa\tau)\omega^2}{8\tau}\right\}.
\tag{C3}
$$

若逐动作统一误差 $|\widehat Q-Q^*|\le\varepsilon$，则

$$
d\le\min\left\{2\varepsilon,
\frac{(1+\kappa\tau)\varepsilon^2}{2\tau}\right\}.
\tag{C4}
$$

**证明。** 等号来自策略正则接口的 Rényi 精确次优差。令 $\psi(u)=\log\sum_a q_a^*e^{u e_a/\tau}$，则 $\psi(0)=0$，且

$$
d=\frac\tau{\alpha-1}\{\psi(\alpha)-\alpha\psi(1)\}.
$$

$\psi''(u)$ 是指数倾斜后 $e/\tau$ 的方差。对落在 $[l,u]$ 的随机变量 $X$，$E[(X-l)(u-X)]\ge0$ 给出 $\operatorname{Var}(X)\le(u-E X)(E X-l)\le(u-l)^2/4$。这里区间宽度为 $\omega/\tau$，故 $0\le\psi''(u)\le C=\omega^2/(4\tau^2)$。于是 $\psi(u)-Cu^2/2$ 在 $[0,\alpha]$ 凹；把 $1$ 写成 $\alpha$ 与 $0$ 的凸组合，得到

$$
\psi(\alpha)-\alpha\psi(1)\le C\alpha(\alpha-1)/2,
$$

即二次界。再令 $m=\min e$、$M=\max e$。固定策略目标与其最大值都单调并对共同平移等变；将 $Q^*+m\le\widehat Q\le Q^*+M$ 分别应用于真实最优值和估计最优策略的真实值，损失不超过 $M-m=\omega$。证毕。

共同常数偏差不改变 softmax，所以 $\omega=0$ 时损失为零。二次界只针对精确 $\widehat q$；$\tau$ 很小或 $\kappa$ 很大时应保留线性界，二次项未必更紧。

## 3. 有限容量 actor

实际 actor 若为 $\widetilde\pi$，记其在估计动作值上的优化差 $\xi=\tau D_\alpha(\widetilde\pi\Vert\widehat q)$。同样的单调性和平移论证给出

$$
0\le V_t^*-T_t^{\widetilde\pi}V_{t+1}^*
\le\omega+\xi\le2\varepsilon+\xi.
\tag{C5}
$$

这没有证明“(C3) 的二次项加 $\xi$”也是上界。Rényi 散度不具有可直接使用的距离三角不等式；有限容量 KL 或交叉熵拟合误差也不自动等于 $\xi$。部署若含量化、截断、额外探索或不同 prior，须按实际分布另行界定 actor 差。

## 4. 不同预算路径的闭环传播

固定部署策略 $\pi$，令 $d_t=V_t^*-T_t^\pi V_{t+1}^*\ge0$、$\Delta_t=V_t^*-V_t^\pi\ge0$。设 $b_t(h)$ 是 (C3)、(C4) 或 (C5) 的有效上界；吸收节点设 $b=0$。在同一合法历史树上定义

$$
U_H=0,\qquad
U_t(h)=b_t(h)+\max_{\substack{a:\pi(a\mid h)>0\\h':P_t(h'\mid h,a)>0}}
\beta_t(h,a,h')U_{t+1}(h').
\tag{C6}
$$

终止分支后续项为零。则

$$
0\le\Delta_0(h_0)\le U_0(h_0)
=\max_{\text{合法部署路径}}\sum_{t<N}
\left(\prod_{j<t}\beta_j\right)b_t(h_t).
\tag{C7}
$$

**证明。** 将 $T_t^\pi V_{t+1}^*$ 插入 $\Delta_t$，由单调性和分支续接值的无穷范数界，$\Delta_t\le d_t+\max_{a,h'}\beta_t\Delta_{t+1}$。从相同终端值向后归纳得到 (C6)–(C7)。若每层误差是统一 $\varepsilon_t$、没有折扣，精确 softmax 给出 $\sum_t\min\{2\varepsilon_t,(1+\kappa\tau)\varepsilon_t^2/(2\tau)\}$；仅使用线性项即退回旧 $2\sum_t\varepsilon_t$ 界。

有限预算本身不保证路径长度有限：还需要每次非终止动作消耗严格正的最小资源量、一个严格递减的有限排名，或独立规定决策次数上限。零费用循环不满足这一条件。硬菜单、实际费用 admission 或 STOP 合约改变后，不能继续把 (C7) 当成原问题的误差保证。

## 5. 精确加权使用风险扭曲核

可以精确加权局部损失，但权重通常不是物理采样分布。令 $v_\theta=V_{t+1}^\pi+\theta\Delta_{t+1}$，$0\le\theta\le1$；在节点 $h$ 定义归一化概率核

$$
\mu_{t,\theta}(a,dh'\mid h)\ \propto
\pi(a\mid h)^{1+\kappa\tau}\pi_0(a\mid h)^{-\kappa\tau}
e^{-\kappa(r_t+\beta_t v_\theta(h'))}P_t(dh'\mid h,a),
\qquad\bar\mu_t=\int_0^1\mu_{t,\theta}\,d\theta.
\tag{C8}
$$

有限性允许直接求导，得到

$$
\frac d{d\theta}T_t^\pi v_\theta(h)
=E_{\mu_{t,\theta}}[\beta_t\Delta_{t+1}].
$$

积分并递归展开即有精确恒等式

$$
\Delta_t=d_t+E_{\bar\mu_t}[\beta_t\Delta_{t+1}],\qquad
\Delta_0=E_{\bar\mu}\left[\sum_{t<N}
\left(\prod_{j<t}\beta_j\right)d_t(h_t)\right].
\tag{C9}
$$

$\bar\mu_t$ 与实际部署核具有相同的相关支持，但一般给出不同概率，并依赖未知 $V^*$ 与 $V^\pi$。(C9) 是证明恒等式，不是可从部署日志直接得到的误差估计器。不能用日志中普通平均路径长度乘节点误差来替代 (C7)，也不能将旧语义桥在另一目标下的物理占用望远镜公式原样套到策略依赖路径费用。

## 6. 误差对象与当前证据范围

(C3)–(C5) 的误差比较 $\widehat Q_t$ 与真实最优 continuation 的 $Q_t[V_{t+1}^*]$。对自身估计 continuation 的 Bellman 残差 $|\widehat Q_t-Q_t[\widehat V_{t+1}]|$ 是另一对象，不能直接放进 (C4)。对后者，可按旧 THEORY §8 的证明分别比较最优值与近似值、近似值与部署值，得到折扣加权的 `2D + actor gap`；不应把相同未来残差在每层重复累计成额外的二次时域因子。一般 NDU driver 须用其真实 Lipschitz 常数，不能沿用这里的单位常数。

平均训练 MSE、validation 均值和只对已选动作记录的结果均不证明本文的统一误差假设。误差对象须绑定同一 encoder、条件生成核、菜单、prior、评分、费用与目标版本。encoder 丢失的公开决策信息不能靠重新拟合同一压缩输入消除；共享生成参数与 actor 同时更新时，固定 $Q$ 的局部解析解也不等于联合参数全局最优。

当前 continuation 与三臂训练各自保持冻结目标。三臂程序执行固定四步、零资源费的 $E[G]$；本文未将其改成风险递归，也未声称实际神经 critic 满足统一界。本文没有新训练、轨迹 toy 或额外数据读取。

已核对的旧来源：

- [模型和状态误差 §6](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c11481263abbf48c01b4b5ae5c928df5b2810f0b/research/ndu_completion_20261219/conditional_bridge_20261219/MODEL_AND_STATE_ERROR_ZH.md)：最优动作 critic 的统一误差、闭环 `2 Σε` 及信息损失。
- [既有 THEORY §8](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c11481263abbf48c01b4b5ae5c928df5b2810f0b/research/ndu_completion_20261219/THEORY_ZH.md)：算子误差、乘积 Lipschitz 因子及 `2D+η`。
- [递归输出组合复核 §4](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c11481263abbf48c01b4b5ae5c928df5b2810f0b/research/ndu_completion_20261219/continuation_theory/RECURSIVE_PORTFOLIO_REVIEW_20261220_ZH.md)：一般递归的误差系数不必为一。
- [NDU 语义桥 §3](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c11481263abbf48c01b4b5ae5c928df5b2810f0b/research/ndu_completion_20261219/continuation_theory/NDU_SEMANTIC_BRIDGE_ZH.md)：其原定目标下的完整历史、费用权重和占用恒等式。

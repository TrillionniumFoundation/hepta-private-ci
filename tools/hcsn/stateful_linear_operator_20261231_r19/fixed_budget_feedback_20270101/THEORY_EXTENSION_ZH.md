# 固定 dual 反馈的执行增量：条件业务值与动作幅度

本文承接[冻结 V2 理论](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8403ecd72bcc57559ac3b1a6cea24184d46dd1c1/research/hcsn_fbsde_review_20261231/shared_budget_feedback_20270101/THEORY_ZH.md)。下文式 (7)、(10)、(12) 及第 3／6 节指该冻结原文；新增式 (14)–(18) 不改其 SOURCE_MANIFEST、原审阅或原资格。当前实现与实际结果见 [README_ZH.md](README_ZH.md)。

### 8.1 当前原目标的条件评价

式 (10) 不只适用于根状态。继续执行同一有限 $\delta$ 和同一绝对终点时，当前尚未支付的原业务目标为

$$
J_\delta(t,S)=V_\delta(t,S)-\delta q(t,S).
\tag{14}
$$

证明是对根路径密度条件化：已支付的 $F(n_t)-F(n_0)$ 在分子与条件归一化分母中约去，剩余律仍正比于 $e^{-[\Delta F+\delta1_A]/\lambda}$。$V_\delta$ 评价未来业务费用、控制能量和终端对偶罚项；减去 $\delta E_{Q_\delta}[1_A\mid\mathcal F_t]$ 恰好去掉罚项，不重复收取历史费用。$J_\delta$ 是固定策略的条件评价，不是当前重新拟合原 $\varepsilon$ 后的最优值。

反馈仍须由式 (7) 的 $V_\delta$ 求导。从 $J_\delta$ 求导会多出 $-\delta\nabla q$，一般改变原冻结策略。记 $L^{u^\delta}=L_P+\sum_i u_i^\delta\partial_{x_i}$，利用式 (12) 可得

$$
(\partial_t+L^{u^\delta})J_\delta
=-\sum_{i\in\mathcal A}\frac{\lambda(u_i^\delta)^2}{4D_i}.
\tag{15}
$$

命中时 $J_\delta^-=c_i+J_\delta^+$，释放时两侧相等，终点 $J_\delta=g$。已经越界时 $q=1$，所以 $J_\delta=V_0$，尽管 $V_\delta=V_0+\delta$。数值实现应直接使用这一恒等式保留小业务费用，避免先加再减极大的 $\delta$。相应输出分别命名为 `penalized_value` 和 `original_policy_value`。

### 8.2 零违约概率的控制类

设原无预算最优律的违约概率为 $q_0$。当 $0<\varepsilon<q_0<1$，有限正倾斜给出 $\delta=\lambda[\operatorname{logit}(q_0)-\operatorname{logit}(\varepsilon)]$。$q_0\le\varepsilon$ 时可取 $\delta=0$；$\varepsilon=1$ 数学上为无约束。当前初始拟合器采用 $0<\varepsilon<1$ 的明确输入合同。

当 $\varepsilon=0$ 且 $0<q_0<1$，极限路径律是 $Q_0(\cdot\mid A^c)$，对偶参数趋于无穷。这一律不与 $Q_0$ 等价，但它绝对连续，而且

$$
\operatorname{KL}\bigl(Q_0(\cdot\mid A^c)\Vert Q_0\bigr)
=-\log(1-q_0)<\infty.
\tag{16}
$$

因此不能把当前有限正密度接口的端点拒绝扩大成“所有随机控制都不可行”。更广的弱控制类可能通过奇异反馈实现条件化；这需要另外证明可达性与实现范围。若 $q_0=1$、$\varepsilon<1$，则任何 $Q\ll Q_0$ 都不可行；若 $q_0=0$，不需倾斜。结构零与正概率的浮点下溢继续分开。

### 8.3 有限能量不提供统一动作幅度

取本模型的单事件特例：$\beta=0$、$D>0$、当前活动距离 $x>0$、剩余窗口 $s\le h$，非零事件费用为 $\kappa$。令 $w=e^{-\kappa/\lambda}$，则

$$
F(x,s)=\operatorname{erfc}\!\left(\frac{x}{\sqrt{4Ds}}\right),\qquad
H=1+(w-1)F,
$$

$$
u^*(x,s)=
-\frac{2\sqrt D(w-1)e^{-x^2/(4Ds)}}
 {\sqrt{\pi s}\,[1+(w-1)\operatorname{erfc}(x/\sqrt{4Ds})]}.
\tag{17}
$$

沿 $x=c\sqrt{s}$、固定 $c>0$ 令 $s\downarrow0$，除 $s^{-1/2}$ 外的系数是固定非零数。故无约束精确反馈在整个活动内域没有统一有限幅度上界。固定初态的最优命中概率为 $q=wp/(1-p+wp)$、$p=F(x,T)\in(0,1)$，但其期望控制能量仍是有限的 $\lambda\operatorname{KL}_{\rm Ber}(q\Vert p)$。两条结论不矛盾。

固定对偶反馈同样可产生这种终端边界层。将反馈直接截断会改变策略；按有限动作集重新求最优解也通常重新引入非线性控制项，不能保留原配分函数作为精确受限最优值。

更具体地，设 $u^\delta$ 是原精确固定对偶反馈，$\widehat u$ 是实际反馈；两者在同一初态、原费用、边界规则下满足已有验证条件和真鞅可积性。完成平方并扣除终端罚项给出

$$
J_{\rm orig}(\widehat u)-J_{\rm orig}(u^\delta)
=E^{\widehat u}\int_0^{T_*}\sum_{i\in\mathcal A_t}
 \frac{\lambda}{4D_i}(\widehat u_i-u_i^\delta)^2dt
-\delta\,[Q^{\widehat u}(A)-Q^{u^\delta}(A)].
\tag{18}
$$

所以原业务费用下降可能来自更高的违约风险。若根约束取等且 $\widehat u$ 仍满足同一初始机会约束，式 (18) 的风险差项非负，实际策略不会优于该约束最优律。存在额外数值场、终端或边界误差时，仍须加入已有统一残差界中的相应项。

### 8.4 当前小图接口及证据身份

新增 [固定对偶接口](../fixed_budget_feedback.py) 从原历史和有界 `added_count` 形成总历史，资源由原已用量及加权增量计算。原时间锚点、窗口长度和 elapsed 分开保留；剩余时间若不能在底层标量合同中精确表示则拒绝。它做最小相位与历史一致性检查，不认证状态来自哪一条实际执行轨迹。

该候选最多接收四个 cell、完整联合网格最多 4,096 行，直接枚举完整计数并形成式 (13) 的腔系数，允许费用图有环。当前固定面板最大联合表为 81 行，没有穷举全部准入配置。它不依赖尚未取得连续反馈资格的资源树实现，也不把小图资格转授给大森林。树消元仍是第 6 节的扩展路线。

[独立资格驱动](qualify_feedback.py) 已冻结六份源并完成本地 V2 运行：25 个正案、3 个正的初始拟合、13 类共 18 个预期拒绝，断言计数为 2,129。该数混合数值、精确合同和源身份检查，不是独立任务数。反馈实际进入 335 次，其中 320 成功、15 预期候选异常；拟合入口共 6 次（3 成功、3 预期拒绝），其内部反馈调用已含在前述总数。独立 75 位参考调用 28 次。四个已发现的浮点问题均包含定点回归，历史 65/66 已覆盖。

另对 $T=0.75,h=1,\beta=0.2,D=0.5,x=0.6,\kappa=0.1,\lambda=0.8,\delta=1.2,B=0$ 的单事件模型，在时刻 0.25 使用独立被杀 Gaussian／首达年龄密度做确定性 tower 检查。48 阶质量与风险误差约为 $2.992\times10^{-13}$、$3.023\times10^{-13}$；96 阶约为 $3.903\times10^{-15}$、$4.269\times10^{-16}$。活动积分截断的解析 Gaussian 尾包络数值约为 $4.983\times10^{-19}$。此处 288 次候选求值也已计入 335 次总数。

75 位参照和 Gauss 求积是独立高精度数值证据，没有实施方向舍入的区间证明。有限点误差、48/96 一致以及尾包络的浮点评估，不构成全可达域严格浮点误差界或机会约束的精确可行性证明。该 tower 只覆盖单事件条件核组合，不是多事件、多 cell 物理轨迹采样器资格。

本轮路径采样、HIA/native、设备执行和 owner 写入均为零。第 3 节的有限能量弱控制结论仍限于已知参数、完全观察、匹配费用、独立被动噪声、固定 reset 和无幅度限制的控制类；没有因此证明任意 fully coupled FBSDE 的强解、路径唯一性或真实任务能力提升。


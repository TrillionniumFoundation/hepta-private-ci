# KL 最优组合隐式导数：独立静态数学审阅

## 结论与范围

已全文审阅 `root_kl_policy_differentiation_theory_v1/THEOREMS_ZH.md`，逐式复核 (5)–(13)。在固定有限动作支持、所有 Q 有限、eta>0、tau>0、严格正且以 logits 表示的先验，以及文中严格正 gamma 条件下，未发现需阻止后续实现的符号或常数问题。没有执行优化器、exp/log、FD、候选代码或新科学实验；没有重新验证第 7 节所引用的实际结果。该段实际结果仍依原独立读回记录。

## 逐式核对

| 式 | 独立核对结果 | 必要边界 |
|---|---|---|
| (5)、(6) | 对约束系统逐分量乘 p 后，乘子增量为 E_p b + u/(eta S)，其中 u=a^T dp；消去乘子得到 u=Cov_p(a,b)/(tau zeta)。因此 T=C_p/tau+vv^T/(eta tau^2 zeta)，以及给定 O(n) 向量形式正确。 | p 为严格内部解，zeta>0；这是切空间逆，不是整个 A 的无约束逆。常向量在零空间，T 对称半正定。 |
| (7) | 对固定 p 的 F_p 作条件参数偏导，Q 项为 diag(w)-w r^T；eta 项为 w_i[eta^-2+(Q_i-mu_r)/eta]；tau 和 prior-logit 两项与原式相同。 | eta 偏导同时包含 a=exp(-eta Q) 的依赖。当前没有 h、动作支持或离散 codec 导数。 |
| (8) | 微分 F_p=lambda*1 后，用 A=-F_pp 得 A dp+1*d lambda=B dtheta，符号正确。 | 必须先满足所审内点最优解条件；不能对任意有理近似组合宣称同一精确最优策略导数。 |
| (9) | T 对称，因此先算 h=T*bar_p；B_Q^T h=w*h-r*(w^T h)。tau 的常数项与 prior 归一化项都因 sum(h)=0 消失，给出 bar_tau=-h^T log(p/p0) 与 bar_ell=tau*h。 | 同一可训练变量同时影响 Q、eta、tau、ell 时四条链全部保留。若变量还改变状态转移、费用或终端，外层另接真实链。 |
| (10) | 条件最优值包络 Q 梯度为 r；tau 梯度为 -KL(p||p0)；eta 梯度为 -KL(r||p)/eta^2；prior-logit 梯度为 tau*(p-p0)。 | 正确区分组合映射导数与最优值导数。固定 prior/eta/tau 的现金平移及常量 logit 规约都满足。 |
| (11) | 固定 p 的 Q Hessian 是 -eta[diag(r)-rr^T]；再加策略适应项 B_Q^T T B_Q。 | 一负半定项加一正半定项，不能推出整体凸/凹或神经网络训练全局性质。 |
| (12) | 与已审强凹性/目标差界相符：KL(hat_p||p*)<=delta/gamma；Pinsker 给 L1<=sqrt(2 delta/gamma)，再使用风险倾斜映射的 2 M_a/m Lipschitz 界与总变差最大 2。 | delta 必须是同一真实目标的可靠上界。gamma、m、M_a 若从区间取得，应采用保守下界/上界；没有由近似 Jacobian 获得额外保证。 |
| (13) | 相对熵强凹性的梯度反单调式包含两向 KL 之和；两个 Pinsker 相加得到 gamma*d^2<=epsilon*d，从而 d<=epsilon/gamma。对一阶强凹上界 epsilon*d-gamma*d^2/2 取最大，得到 gap<=epsilon^2/(2 gamma)。 | epsilon 使用内部可行 hat_p 的真实梯度振幅半宽。保存分量区间可用(max upper-min lower)/2 保守覆盖，不可将普通浮点 residual 当严格实数上界。 |

## 全局与局部条件

1. 文中的 gamma 条件是全单纯形的充分强凹条件，确保唯一内部最优解；它不是每个输入都必须满足的全局求解器准入门。gamma 不正时，既有全局区间求解仍可有效，但本次唯一性及隐式导数保证不能随之宣称。
2. 正先验与 tau>0 的内点证明正确：有限 Q 使 CE 的小质量变化为一阶量，负 KL 的新坐标熵增益具有更强的 `-epsilon log epsilon` 项。固定支持是必要约定；删增动作、使 prior 质量归零或取 eta/tau=0 需独立接口与极限分析。
3. zeta>=gamma/tau>0 足以确保切空间逆分母。O(n) 指固定解上一次向量乘的工作量，不是全局最优化或严格区间求解的总复杂度。
4. 最优值包络式只对条件问题的真实最优解成立。近似有理组合的 Q 梯度误差可由 (12) 控制；将它代入 (8)/(9) 尚不能给程序导数、精确最优策略 Jacobian 或其误差界。原文已正确保留最小概率、曲率及算子连续性条件。
5. eta、tau 或 utility 系数参与学习会改变偏好目标。数学导数本身不能证明这种学习保留外部任务偏好或完整费用的意义。硬解码/目标评分仍需独立处理。

## 审阅行为

本收据仅包含全文阅读与手推代数核对。没有 candidate import、模型、native、exp/log 数值计算、FD、H、Git/CI 或远端调用。文中每一行“通过”表示该证明条件下的数学核对，不是新的实验用例或实际调用数。

# Encoder 初值与最优 output portfolio 的双层导数

日期：2026-12-17（America/New_York）。
范围：有限、固定标签、完整状态模型内的数学推导与实现接口。本文件没有新训练实验。
前置材料：[初值与信息状态](ENCODER_INFORMATION_STATE_NDU_ZH.md)、[模型与策略同时改变](JOINT_MODEL_POLICY_IMPROVEMENT_ZH.md)、[统一 NDU 桥接](ndu_canonical_source_review/NDU_CANONICAL_BRIDGE_ZH.md)。

## 1. 双层目标

令 \(\theta\) 包含 encoder、受控 forward generator 和 decoder 参数，\(\pi\) 是生成过程中依状态、预算和模态完成情况选择控制的策略。
比较两个系统时固定任务分布 \(\rho\)、外部终端质量、费用定义与风险参数 \(\eta>0\)。
总收益为 \(R_\theta=\sum_{t=0}^{H-1}r_{\theta,t}+G_\theta\)。
\(G_\theta\) 可以通过 decoder 输出依赖参数，但不能通过给可训练评分器增加常数来提高目标。

对 entropic NDU 子类，
\[
 Z(\theta,\pi)=\mathbb E_{\rho,\theta,\pi}e^{-\eta R_\theta},
 \qquad J(\theta,\pi)=-\eta^{-1}\log Z(\theta,\pi).
\]
用户提出的双层优化可写成
\[
 Z^*(\theta)=\inf_{\pi\in\Pi}Z(\theta,\pi),\qquad
 J^*(\theta)=-\eta^{-1}\log Z^*(\theta),\qquad
 \sup_{\theta\in\Theta}J^*(\theta).
\]
以下求内层精确最优时的外层导数；不证明外层神经网络具有可求得的全局极大点。
这里先对任务和随机性取指数期望，再取对数。
若目标是 \(\mathbb E_\rho[-\eta^{-1}\log Z_x]\)，须逐任务归一化后平均；二者一般不同。

## 2. 有限模型的 envelope 命题

任务、时域、状态和各节点非空动作集合均有限，标签与可行域在 \(\theta_0\) 的开邻域内固定。
完整状态包括后续决策需要的 context、budget、模态完成标志和历史统计。
策略可依任务和完整状态选择动作，不受跨状态共享参数限制。

Encoder 给出 \(q_\theta(s\mid x)\)。
给定 \((t,x,s,a)\)，联合 outcome \(i\) 具有概率 \(p_{\theta,t}(i\mid x,s,a)\)、收益 \(r_{\theta,t}(x,s,a,i)\) 和固定标签的下一状态 \(s'_t(x,s,a,i)\)。
终端收益为 \(G_\theta(x,s)\)。
假定 \(q,p,r,G\) 连续可微，概率非负且归一化；收益与下一状态来自同一 outcome。

定义正的 backward partition
\[
 U_H^\theta(x,s)=e^{-\eta G_\theta(x,s)},
\]
\[
 Q_t^\theta(x,s,a)=\sum_i p_{\theta,t}(i\mid x,s,a)
 e^{-\eta r_{\theta,t}(x,s,a,i)}U_{t+1}^\theta(x,s'_i),
 \qquad U_t^\theta(x,s)=\min_{a\in\mathcal A_t(x,s)}Q_t^\theta(x,s,a).
\]
有 \(Z^*=\sum_x\rho(x)\sum_s q_\theta(s\mid x)U_0^\theta(x,s)\)。
指数效用的乘法结构和完整状态给出确定性 Markov 最优策略；本结论不包含神经网络共享参数的可实现性限制。

**命题。** 若 \(\theta_0\) 处每个节点的最优动作唯一，\(J^*\) 在其某邻域内可微。
固定当前最优动作 \(a_t^*(x,s)\)，其微分为
\[
 dU_H=-\eta U_HdG,
\]
\[
 dU_t=\sum_i e^{-\eta r_i}
 [(dp_i)U_{t+1}(s'_i)+p_i dU_{t+1}(s'_i)
 -\eta p_iU_{t+1}(s'_i)dr_i],
\]
\[
 dZ^*=\sum_x\rho(x)\sum_s[(dq_\theta(s\mid x))U_0(x,s)+q_\theta(s\mid x)dU_0(x,s)],
 \qquad dJ^*=-dZ^*/(\eta Z^*).
\]

**证明。** 终端可微，有限和、积与有限最小值保持连续，故各层 \(Q,U\) 连续。
每个唯一最优动作与其他动作有严格正间隔。
节点有限，可取共同邻域使所有最优动作标签不变。
在此邻域各 min 等于固定动作的可微 \(Q\)。
对有限和应用乘积法则并反向归纳，得到 \(dU\)。
因 \(Z^*>0\)，对数链式法则给出结论。证毕。

不出现 \(da^*/d\theta\) 的理由是严格动作间隔下的分支不变。
这不授权任意停止策略梯度；\(dq,dp,dr,dG\) 全部必须保留。

## 3. 风险倾斜的轨迹表达

若相关轨迹上的 \(q,p\) 严格为正且支持固定，
\[
 d\log P_\theta(\tau)=d\log q_\theta(s_0\mid x)
 +\sum_t d\log p_{\theta,t}(i_t\mid x,s_t,a_t^*).
\]
以固定 \(\rho\) 定义
\[
 d\widetilde P_\theta(\tau)
 =e^{-\eta R_\theta(\tau)}dP_{\rho,\theta,\pi^*}(\tau)/Z^*(\theta).
\]
逐轨迹微分同一有限和得到
\[
 dJ^*=\mathbb E_{\widetilde P_\theta}
 [dR_\theta-\eta^{-1}d\log P_\theta(\tau)].
\]
这是第二节同一导数的另一表达。负指数倾斜增加较差收益轨迹的权重；采样估计另需控制方差和偏差。
零概率情况下第二节乘积导数仍明确，不能计算 \(\log0\)。

连续 deterministic encoder 的初值 \(\delta_{E_\theta(x)}\) 不属于此有限概率 score 公式。
它需要初始状态 Jacobian、连续动力学切线或 adjoint 与 decoder 链式导数；不能将 \(dq\) 置零。
本有限证明不蕴含连续 FBSDE、跳跃边界或神经网络优化收敛。

## 4. 并列动作、共享参数与约束

动作并列时普通梯度可能不存在。
有限模型可逐层求方向导数：对 active actions 的 \(DQ_t[h]\) 取最小值，子节点同样使用方向导数。
概率与指数权重非负，递推保持方向导数的次序。
例：两个确定性动作收益为 \(\theta\) 和 \(1\)，则 \(J^*=\max(\theta,1)\)。
在 \(\theta=1\) 处方向导数为 \(\max(h,0)\)，不是单一线性梯度。
任取并列动作梯度不能代表全部方向。

若只允许 \(\pi_\phi\)，例如当前 85 参数共享策略，Bellman 最优反馈未必可表示。
平滑 \(J(\theta,\phi)\) 只有在内层满足适当的精确最优或驻点条件且分支足够规则时，才可用 envelope 消去通过 \(\phi^*(\theta)\) 的项。
驻点分支的 envelope 只给出该分支的导数，不能把它的值直接标为全局内层最优 \(J^*\)。
若仅执行若干 SGD 步且 \(\nabla_\phi J\ne0\)，
\[
 \frac{d}{d\theta}J(\theta,\phi(\theta))
 =\partial_\theta J+\partial_\phi J\,\frac{d\phi}{d\theta}.
\]
停止第二项是需声明并验证的近似。
实现可选交替更新、显式展开或隐式 hypergradient，但须记录具体算法。

固定可行域也不能省略：当 \(\theta>0\)，\(\max_{0\le w\le\theta}w=\theta\)。
值导数为 \(1\)，固定 \(w\) 后目标偏导却为 \(0\)。
上界 KKT 乘子为 \(1\)，Lagrangian \(w-\lambda(w-\theta)\) 给出正确边界项。
参数改变动作 mask、预算上限或模态可用性时，需共同固定可行域或约束敏感度；不能直接套用第二节。

## 5. 一般递归 NDU

正 partition 的期望形式依赖 entropic 结构。
对固定步长 \(\Delta\) 的离散隐式递归
\[
 y=\sum_i p_i y_i+\Delta g(\theta,y,z),
\]
假定 \(g\) 与 \(z\) 的给定映射局部连续可微，且 \(z\) 由参数、概率、子值和已知状态决定，不依赖当前待解的 \(y\)。
在一个已满足方程的节点上，若 \(1-\Delta g_y\ne0\)，隐函数定理给出局部可微分支，其微分为
\[
 (1-\Delta g_y)dy=\sum_i(dp_i)y_i+\sum_i p_i dy_i
 +\Delta(g_\theta d\theta+g_z dz).
\]
\(g_\theta\) 指固定 \(y,z\) 时其余显式参数依赖；\(z\) 对概率、状态或子值的依赖均进入 \(dz\)。
若 \(z\) 也依赖当前 \(y\)，必须把相应项纳入分母；若联合求解 \((y,z)\)，则需完整方程组的非奇异 Jacobian。
例如 \(\Delta=1,g=z,z=y\)、子值均值为 \(\theta\) 时，虽 \(g_y=0\)，方程却是 \(y=\theta+y\)，在 \(\theta\ne0\) 无解；单看 \(1-\Delta g_y\) 不够。
若将步长也纳入训练参数，右侧还需加上 \(g\,d\Delta\)，其他受步长影响的项仍按链式法则处理。
有控制时还需最优动作或约束的敏感度；一般 \(g\) 不自动具有正 partition 变换、稳定性或单调性。
现有 implicit_two_point_z 实际有限实验只检验一个特定 \(g_z\) 项和单调区间。
它不验证一般连续 BSDE 求解器；本 envelope 也不自动覆盖 shared policy、自然模态或 HIA 张量执行。

## 6. Hepta 实现接口

训练批次固定 task law、外部质量和费用；保存 encoder 初值或分布、joint outcome、forward 参数、内层策略、terminal decoder 的版本。
内层输出 control、active set、可行性、递归值及求解误差。
外层区分 \(dq,dp,dr,dG\)，一般递归另保留 \(g_y,g_z\)；不能用旧 generator 的 \(Q\) 冒充新模型收益。

严格动作间隔与局部光滑满足时，精确 inner solution 可用 envelope 梯度。
若该分支区域内梯度为 \(L\)-Lipschitz，且步长 \(0<\alpha<2/L\) 的整段保持可行并留在该区域，
\[
 J^*(\theta+\alpha\nabla J^*)-J^*(\theta)
 \ge\alpha(1-L\alpha/2)\|\nabla J^*\|^2.
\]
这是局部 smoothness 不等式；未知 \(L\)、近似 inner solve、有限样本梯度或跨越动作切换边界时不能直接套用。
候选仍按 JOINT_MODEL_POLICY_IMPROVEMENT 的新联合 law、terminal 和 initial distribution 重新比较。

推理时 encoder 建立初值与 context，控制器随完整状态配置生成过程。
STOP/FINISH 可以先调用已声明的 completion/decoder kernel，并从保留预算中支付其费用；所需模态完成后才进入终端 \(G\)。
这与现有 FINISH 先完成声明的末步并逆标准化的接口一致，不要求选择 STOP 前所有输出已产出。
HIA 可承载状态、mask、资源账本、局部控制核和执行 ABI。
本证明不提供尚未实现的矩阵算子、GPU/NPU 后端或自动微分。

本文件没有新增采样、训练或性能测量，没有改变既有负结果，也没有将所有研究 blocker 标为闭合。
它解决的是“内层 portfolio 最优时，外层 encoder/forward 应对什么求导”的一个明确有限模型版本。

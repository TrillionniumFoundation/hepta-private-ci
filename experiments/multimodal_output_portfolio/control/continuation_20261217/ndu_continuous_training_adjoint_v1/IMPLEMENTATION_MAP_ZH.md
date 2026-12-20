# 连续时间 NDU 伴随到现有实现的映射

本文件只映射已证明的数学接口。它没有新增科学 PROCESS、实验预算、模型运行或源码执行；不改原 finite-DAG、full-theta、signed、HIA 或 Merton 冻结文件。

## 1. 保留的既有源码身份

| 既有对象 | Immutable Git blob | 本附录使用的事实 |
|---|---|---|
| recursive_ndu_adjoint.py | 12d44ff17840810bf24348e1d89343cb5563cf9f | 固定图、原 profile、child/raw-weight/terminal adjoint |
| neural_ndu_bridge.py | 9ec11c09d1b2016801296f6d8518a77df92aaa7b | 同一 theta 的输出 Jacobian 收缩；不等于动态 topology 求导 |
| running_reward_bridge.py | 49ec2125edba831eaa923f46b477a40ae8b0c887 | conditionally deterministic node rate 与三 Jacobian 通道 |
| shared_ndu_step.py | bcdbd667b56a6ae5ea01c13283308801ca33bbc1 | 冻结公开图的 soft recursive objective；同模型参数的实际 Torch VJP 接口 |
| actual_ndu_assessment.py | 496220f29ebef58f818ae9a0331ce38c8f664295 | 真正重生成对象、public regroup、实际 law/quality/domain 验收 |
| run_full_theta_pair.py | c15b0e2cb483a6f1932d2d1f3ed611daeec93a3f | train-only 冻结选择和 heldout/冷加载分界 |

这些源码提供离散计算图和验收机制。它们没有定义并验证一个实际 b、sigma、nu 的连续模型，不能因为本文出现同名梯度就将其状态改为“连续时间训练完成”。

## 2. 核心对应表

| 数学对象 | 有限图/潜在实现接口 | 保留的区别 |
|---|---|---|
| 初值 x0=E_theta(z) | 同一参数的 initial/adapter 输出；未来真实 encoder 可提供自己的 VJP | 当前预编码输入不证明基础四模态 encoder 已训练或状态充分 |
| delta g | terminal quality/reward 输出的 Jacobian | codec、序列化、RNE 或分组跳变不由平滑 terminal VJP 自动给出 |
| delta r | 节点确定 rate 的 Jacobian | 同一 fee 若已计入terminal不可再扣；随机edge reward不是确定rate |
| delta b、delta A | 真实受控连续 kernel 对同一theta的 Jacobian；delta A=delta sigma*sigma^T+sigma*delta sigma^T | 原离散 advance 不自动等于已识别 diffusion；不能随意估得分covariance后替代A |
| delta nu、delta R | 固定 mark intensity 与 reset map 的分离 Jacobian | 运动原子放进R；不写未定义的delta nu/nu，不重复计算同一变化 |
| W=delta V | 原 finite-DAG 的全局一次反向传播/三Jacobian收缩的连续对应 | 只在可微经典解族前提下识别为参数导数；不是优化器收敛结论 |
| Q、rho | 连续伴随的分析占用或其等价权重表示 | 不是新的actor采样law，不替代原quality/heldout分布 |
| 任意反馈sup | 在真实共享类嵌入成立后的控制类放宽 | 不保证逐点控制能装入同一115/90或full-theta参数，更不保证当前generator class被固定kernel覆盖 |

## 3. 从单步三通道到连续 source

一个离散节点的式子为
F_h(U)=h*r+mu-alpha*variance。固定 profile 下：

\[
\partial_{x_i}U
=\frac{p_i[1-2\alpha(x_i-\mu)]}{F_h'(U)},\quad
\partial_rU=\frac h{F_h'(U)},
\]
\[
\partial_{w_i}U
=\frac{(x_i-\mu)-\alpha[(x_i-\mu)^2-\operatorname{Var}]}
{Z F_h'(U)}.
\]

所有 raw-weight、terminal、rate cotangent 都应收缩到同一个 theta 排列。多个父节点引用同一可观察 continuation 时累加；不可达节点为零；同一 theta 不能被各节点独立最优替代。

在连续极限，child通道是
risk-adjusted transition × discount；
rate通道的 h/F_h' 给出积分中的 delta r；
weight/kernel通道给出 delta b、delta A、delta nu、delta R；
terminal 与 encoder 分别给终端条件和初始链式项。这些是同一一阶导数的不同入口，不应同时再加一个完整的路径敏感度作为额外收益。

项目 floor-mixture q=(1+11 softmax)/16 仍必须经过真实 q 的 weight chain。即使连续伴随 kernel 是概率 kernel，也不因此将 q 的 raw-weight derivative 改成 bare-softmax logit 导数。

## 4. 一个合规的潜在连续 VJP 需要什么

只描述接口，不启动实现：

1. 固定实际公开状态语义与 mode；同一 theta 提供 E、b、sigma、r、g 及可选 R、nu。数据/模型必须先说明它们对应哪个真实 kernel。
2. 固定参考 theta 的 V、grad V、Hess V 或已认证近似来源，明确其误差。本文不提供一个未经验证的神经 V 求解器。
3. 在参考点构造 M=Hess V-2alpha grad V grad V^T、风险 drift、discount 与 jump w。只用于解析伴随；w负或域未决应报告失败，不改 profile 来掩盖。
4. 将 source 所需 Jacobian 收缩到同一theta；可分别由 drift、diffusion、rate、jump map、mark intensity 和 terminal adapter 提供 VJP。
5. 若使用风险占用做数值积分，它是近似导数估计；必须另给采样/离散/价值函数误差，不能因为表示式严格便声称某次有限数值计算精确。
6. 最终参数更新按原实际 F32、allocator、codec、公共分组和质量门验收。新的连续代理实验只能在单独冻结的公平协议下运行，不能回改旧候选选择。

本附录没有执行以上任一步。现有 full-theta run 的实际结果及其选择/失败状态以 ROOT 原件为准。

## 5. 哪些量在一阶反向中固定

固定的是参考 theta 下的 V、grad V、M、c、Q/rho，作为当前 linearized adjoint 的系数。变化的是同一 theta 方向的 delta b、delta sigma、delta r、delta g、delta R、delta nu 和 delta E。

若把 (5) 的表达式当作一个标量程序，再无区分地对 Q、c、V 和 source 同时求导，得到的不是这里的首次参数变分，可能重复计算或引入高阶项。高阶训练、learnable alpha/beta/eta、变化的时间步和可学习拓扑均不在本附录中。

实际参数以 F32 存储时，平滑参数导数指连续实数模型在该点的导数；它不等于“序列化字节到字节”映射的导数。保存 checkpoints 后的真实生成与验收仍不可省略。

## 6. Quality、预算和公开分组

原 quality promise 的阈值、support和分布保持其原定义。它们可以有自己的 sensitivity/adjoint，但不能直接换用 NDU 风险测度 Q 后仍称为原质量期望。若要在连续动态规划里保持跨期 promise，必须先给充分增广状态及合法承诺分配；共享theta跨context耦合也保留。

预算状态若满足 dB=-cost dt，其敏感度进入 b 的相应坐标。若 objective 的 r 同时含 utility cost，则这两个作用可以同时存在；不能因预算动力学存在就删掉utility cost。真正要禁止的是同一utility fee在r和terminal净payoff中重复扣除。

公开分组和可观察 continuation alias 是接口的语义部分。模型改变后实际 codec bytes 可能改变 partition；旧固定图代理导数不提供跨分组切换的精确导数。signed domain 能处理负失败值，但不会使一个错误 alias 或不满足质量的更新变得合法。

## 7. STOP/reset 的实现分流

| 事件 | 数学接口 | 所需独立边界 |
|---|---|---|
| 有限强度 reset | R(t,x,z)、nu；Delta=V(R)-V(x) | 保留非局部 continuation，不能改成STOP |
| 有限强度外生STOP | G(t,x,z)、nu_STOP；Delta=G-V(x) | killing与terminal variation；不能回传W(R) |
| 固定首达吸收 | stopping time tau 与 boundary payoff | stopped Feynman–Kac，真实边界值及导数 |
| 边界reset | 实际非局部boundary relation | 非爆炸/无Zeno，boundary relation的线性化 |
| 可选最优STOP或移动边界 | obstacle/free boundary/shape参数 | active-set或shape分析；内点source不够 |

原 finite-activity Girsanov 使用的是可预测 intensity ×dt，不能把边界必然触发或固定日程触发的原子事件套成同一公式。

## 8. 最小代数自检条件（未运行）

- alpha=0 时 zeta=0、w=1，风险测度回到物理law；若再 beta=eta=0，discount也为1，恢复原mean profile的相应形式。
- 固定theta、仅terminal变化时，只有delta g通道；仅encoder变化且未来kernel不变时，只有grad V(x0)·delta E。
- 固定R、仅强度变化时保留K(Delta)delta nu，不能丢为w Delta delta nu。
- 固定强度、仅R变化时保留w grad V(R)·delta R，不能只保留W(R)-W(x)。
- 临界w=0时该基准jump的continuation导数为零，但强度source K(Delta)delta nu一般不为零；两个通道不可混同。
- 旧纯diffusion风险只含连续A；加入jump后另加完整Delta²，不把jump二阶矩放入A后再加一次。
- 质量或public partition变化时，原实际gates仍负责验收；本附录没有“自动通过”的控制分支。

这些只是证明的代数退化与接口义务，没有作为新的案例菜单执行，也没有附带隐式授权去增加模型或求解器调用。

## 9. 交付状态

已完成：THEORY_ZH.md、ASSUMPTIONS_ZH.md、本映射与固定静态scope，正常不可变Git字节冻结。

未完成也未声称完成：真实连续kernel标定、随机神经PDE存在/收敛、风险占用数值求解、连续全模态训练、基础encoder训练、HIA后端实现或任意全局最优。没有替换任何旧score或旧实验结果。

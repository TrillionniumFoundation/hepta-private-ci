# 非退化、真正耦合 FBSDE 的端点不可辨识性

## 结论与问题范围

只知道初始输入与最终输出，不能一般地唯一反推出整条 parameter field。这一障碍并非仅由零扩散或前后向解耦产生：下面给出扩散严格非零、前向漂移真正依赖后向过程的显式 FBSDE。每个给定系数都有唯一平方可积解，而无限多个不同系数产生完全相同的端点随机变量、相同的端点分布，甚至相同的整个后向过程。

这是原有有限 token 不可辨识性稿的加强。它不否定指定参数族、参考权重、编辑范围、目标度量和额外观测后的可解构造；它区分“给定系数解系统”与“从观测识别系数”。

## 1. 固定模型

令 T>0，sigma>0，a∈R，0<alpha<1/T。在支持标准 Brownian motion W 的通常增广自然滤过上工作。令 theta∈C([0,T]) 为待识别的确定性参数场，考虑

dX_t = [theta(t)+alpha Y_t]dt + sigma dW_t， X_0=a；
dY_t = Z_t dW_t， Y_T=X_T。

取 X,Y 属于平方可积连续适应过程类，Z 平方可积。扩散 sigma 严格为正，前向漂移通过 alpha Y_t 真正耦合后向过程。终端函数固定为 g(x)=x，不随 theta 变化。时间跨度、扩散、耦合系数、初始值、终端函数与滤过均已知。

定义

D(t)=1-alpha(T-t)， I_theta(t)=integral_t^T theta(s)ds， M_theta=I_theta(0)。

D(t)≥1-alpha T>0。下面所有随机积分因此平方可积。

## 2. 显式解与逐项验证

定义

Y_t = (a+M_theta)/D(0) + sigma integral_0^t D(s)^(-1)dW_s；
Z_t = sigma/D(t)；
X_t = D(t)Y_t-I_theta(t)。

初始条件：
X_0=D(0)(a+M_theta)/D(0)-M_theta=a。

由于 D'(t)=alpha，I_theta'(t)=-theta(t)，确定性乘积的 Ito 公式给出

dX_t = alpha Y_t dt + D(t)dY_t + theta(t)dt
     = [theta(t)+alpha Y_t]dt + sigma dW_t。

Y 的定义直接满足 dY_t=Z_t dW_t。又 D(T)=1、I_theta(T)=0，所以 X_T=Y_T，终端条件成立。各确定性系数在紧区间有界，D 有严格正下界，故 X,Y 的平方可积上确界和 Z 的平方可积积分均有限。

## 3. 给定 theta 的唯一性

设 (X,Y,Z) 为任一上述解。构造

K_t = X_t + I_theta(t) - D(t)Y_t。

同样逐项计算得

dK_t = [sigma-D(t)Z_t]dW_t， K_T=0。

被积过程平方可积，K 是平方可积 martingale。因此
K_t=E[K_T | F_t]=0。
Ito 等距给出 sigma-D(t)Z_t=0 对 dt×P 几乎处处成立，即 Z_t=sigma/D(t)。

由 K_0=0 与 X_0=a 得到唯一 Y_0=(a+M_theta)/D(0)。由后向方程恢复唯一 Y，再由 K=0 恢复唯一 X。故上述显式解是唯一解。

这里没有把一般 FBSDE 的适定性当作额外假设：这一特定耦合系统的存在与唯一性已经完整证明。

## 4. 无限多个参数场、相同全部端点

取任意非零 h∈C([0,T]) 满足 integral_0^T h(t)dt=0，例如 h(t)=sin(2 pi t/T)。对任意 c∈R 令

theta_c(t)=theta_0(t)+c h(t)。

所有 theta_c 有相同 M。使用同一 Brownian motion 作耦合，显式解给出

Y^c_t=Y^0_t， Z^c_t=Z^0_t，对所有 t；
X^c_t-X^0_t=c integral_0^t h(s)ds；
X^c_0=X^0_0=a， X^c_T=X^0_T。

因 h 连续且非零，其不定积分不恒为零；不同 c 对应不同参数场与不同中间前向轨迹。但它们的最终输出随机变量在同一概率空间上逐路径相同。

因此即使观察全部样本的端点联合分布，也不能识别 theta 的时间形状；若额外观察整条 Y 和 Z，本反例仍保持。这个结论比“一个随机输出在许多参数下都有正概率”更强：这里是相同的端点随机变量及其分布。

这里没有把概率为零的某个精确 Brownian 端点事件当作正概率事件。非唯一性已经在无条件随机变量的逐路径恒等式上成立。

## 5. 端点分布只携带一个积分

从显式解，

X_T = (a+M_theta)/D(0) + sigma integral_0^T D(s)^(-1)dW_s。

该变量是正态，均值为 (a+M_theta)/D(0)。由于

integral_0^T D(s)^(-2)ds
= [1/D(0)-1]/alpha
= T/D(0)，

方差为 sigma^2 T/D(0)>0。

故已知全部端点分布时，最多可在此族内识别 M_theta。观测一个实际 X_T 还混有随机积分，通常连 M_theta 都不能从单次实现精确恢复。已知 Y_0 则直接给出 M_theta=D(0)Y_0-a，但依然不能恢复 theta 的时间形状。

## 6. 有限个中间观测仍不足以识别任意连续场

若另外在有限网格 0=t_0<t_1<...<t_k=T 观察 X，则只需选择每个区间积分均为零的连续非零 h。可以在任一非空开区间内取两个光滑紧支撑 bump，再调系数使积分为零；得到的 h 在所有网格点的累计积分都为零。

于是所有 X^c_{t_j}、全部 Y^c、全部 Z^c 与原解相同，仍有无限多个不同 theta_c。有限个观察时点没有消除这个函数空间中的核。

这不讨论完整前向路径律、已知 Brownian 路径或可主动干预等更强观测合同；那些问题需要另外固定可见信息和待识别参数族。

## 7. 正则化能选择代表，但不会补出历史真值

若额外指定参考场 theta_ref∈L2([0,T])，并已知 M，则考虑

min_theta (1/2) integral_0^T |theta(t)-theta_ref(t)|^2 dt
subject to integral_0^T theta(t)dt=M。

令 c0=[M-integral theta_ref]/T。任一可行 theta 写作
theta=theta_ref+c0+v，且 integral v=0。
正交展开给出

integral |theta-theta_ref|^2 = T c0^2 + integral |v|^2。

因此唯一 L2 最小改动代表是 theta_star=theta_ref+c0（几乎处处相等意义下）。它和所有其他可行场有相同端点分布，但“最小改动”由新加入的 reference 与 metric 决定，不能推出未知历史参数就是 theta_star。

在当前固定 head 的编辑实验中，共同 Gramian、Schur 增量与 margin QP 正在完成类似的“指定数据与目标后的代表选择”。它们提供了明确的可执行设计问题，并未把有限输出增加为历史全权重的唯一观测。

## 8. 对研究路线的直接含义

1. 若目标是从 prompt/solution 恢复未知历史全参数，一般命题已经被反例否定。延长实验时长不能使这个无条件命题成立。
2. 若目标是构造满足行为约束的有效权重场，应明确固定父模型、hidden/body、编辑支持、目标前缀、保护集、执行语义和选择准则。已有 native88 是这一目标的有限实例。
3. 若使用 Cell 门控，W(h) 可在不同状态选择不同已知编辑。它增加了可表达结构与路由状态，不会自动恢复过去参数；有限锚点路由、真实下一次使用、跨任务保持与代价必须分别验证。
4. HIA 可以承载有界整数门、内存所有权、版本核对和原生执行。语言不会消除上面存在于观测映射本身的非单射性。
5. 应把“不可辨识的原命题已确定”与“可解的新设计实例已完成”分开记录，避免把数学上不能推出的结论长期挂成等待算力的 blocker。

## 9. 来源与执行状态

本稿是自包含推导，没有新模型调用、分词、数值求解或云派发。相关已公开工作：

- 有限 greedy、随机输出及退化 FBSDE 的原始区分：[TOKEN_OBSERVATION_IDENTIFIABILITY_V1_ZH.md](../token_observation_identifiability_v1/TOKEN_OBSERVATION_IDENTIFIABILITY_V1_ZH.md)。
- 已完成的真实固定编辑：[ACTUAL_RESULTS_V1_ZH.md](../joint76_native_actual_v1/ACTUAL_RESULTS_V1_ZH.md)。
- 目标与保护的凸问题：[TARGET_RETENTION_POLYHEDRON_V1_ZH.md](../target_retention_polyhedron_v1/TARGET_RETENTION_POLYHEDRON_V1_ZH.md)。
- 新输出揭盲前冻结的门控规则：[RULES_V1.json](../cell_gated_parameter_field_v1/RULES_V1.json)。

独立审阅将在单独文件中给出；本文不预写其结论。

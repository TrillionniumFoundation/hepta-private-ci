# 同一次已保存 forward 的 z / alpha 偏导

状态：SOURCE_ONLY；本包作者没有导入候选、调用求解器、执行资格或训练。

## 1. 固定目标与变量

使用原 `766a6488a0e6fec82a02c8eaf64cdf1cd6981284` 的 Profile 与完整 20 维控制 q=(x,y_1,...,y_4)。四个长度 L、事件 law、价格 d、时钟和风险系数、两组目标 tau 全部固定。绝对初态 z 不消耗剩余预算。可行集仍为 x,y_j>=0 且 sum(x)+sum(y_j)<=1。

一阶偏导中的 q 固定，s_Di=z_i+x_i，s_Lji=z_i+x_i+y_ji。生成曲线为 h(s,alpha,L)=(1-exp(-alpha*s))/(1-exp(-alpha*L))。D_j=-sum_i(h_Di-tau_Dji)^2，T_j=-sum_i(h_Lji-tau_Lji)^2-d.y_j，L_j=H^{-1}(T_j)。八原子 Y=(D_1,...,D_4,L_1,...,L_4)。V=H^{-1}(F_p(Y)-d.x)。这里 H(v)=a*v+b*logcosh(v)，a=1+dt*rho，b=dt*eta，a>b>=0。

原 forward 已保存 Y、p、F_e、H'(V)、H'(L_j)、h、h_s、所有状态、q、值和完整梯度。本接口只读取该记录；不重做 full/reduced/implicit_root/solve。

## 2. 必需的归一化分母导数

记 A=1-exp(-alpha*L)。固定 s 和 L 时：

    h_alpha = [s*exp(-alpha*s)*A
               - L*exp(-alpha*L)*(1-exp(-alpha*s))] / A^2
            = s*h_s/alpha - h*L/expm1(alpha*L).

实现读取原 h、h_s，并只新计算四个 L/expm1(alpha*L)。这四次系数计算及 20 个曲线偏导有实际计算成本，不能称零物理工作。s=0 或 s=L 时使用解析恒等式 h_alpha=0，同时核保存 h 的端点一致性。对极小 alpha，两大项相减可能有严重舍入抵消；报告 cancellation_scale，发生非有限值就拒绝。本包没有宣称覆盖整个机器 Profile 的统一相对误差。本次资格 alpha*L 远离 0，未来训练的声明区间也为 (0.2,0.6)。

故意漏分母的诊断只取 s*h_s/alpha。它只用于明确命名的错误梯度消融，不是允许的 joint gradient。端点 s=L 的正确 alpha 偏导为 0，漏分母诊断一般不为 0，构成预先指定的可区分检查。

## 3. 完整链式传播

定义 w_e=F_e/H'(V)，l_j=w_(4+j)/H'(L_j)，原记录中分别为 weights、late_factors。则

    dV/dalpha_i = sum_j [w_Dj*2*(tau_Dji-h_Di)*h_alpha_Di
                        + l_j*2*(tau_Lji-h_Lji)*h_alpha_Lji],
    dV/dz_i = sum_j [w_Dj*2*(tau_Dji-h_Di)*h_s_Di
                    + l_j*2*(tau_Lji-h_Lji)*h_s_Lji]
             = full_gradient_x_i + d_i/H'(V).

这里没有 carry multiplier 的减项。减去 weighted_lambda 的 reduced_gradient 是控制消元的导数，不是绝对初态导数。实现重新累加保存的链式项做一致性检查，随后保留原 initial_gradient 四个浮点字作为返回值。

若同一个 encoder 参数 theta 同时决定 z 和 alpha，则按同一次 encoder 图累加

    dV/dtheta = J_z(theta)^T * initial_gradient
               + J_alpha(theta)^T * alpha_gradient.

共享参数的两路贡献必须相加。batch 均值、上游损失符号等由 caller 显式提供 cotangent，接口不暗中再除 batch 或乘 law。接口同时返回单位偏导与 seeded 数组。

## 4. 同目标 envelope 的边界

固定 L/law/fee/clock/targets 且 q 的可行集不随 (z,alpha) 变化时，严格风险单调和已证明的强凹性给唯一精确最优 q*。在声明的参数内点，Danskin/envelope 允许把上述固定 q* 偏导作为最优值偏导，不需要 dq*/dtheta。

原 AFW 的 ObservedGapAccepted 不是精确 argmax，也不是舍入包围证书。augment_solve 返回的是在同一已保存近似 q 上的 observed envelope proxy。要把它变成真实最优值梯度误差界，仍需精确或保守包围的 full20D Gamma、正强凹常数、同域 mixed-Hessian 上界及数值计算误差；本资格的有限差分通过不能替代这些条件。

若参数还改变 law、fee、clock、目标、L 或可行集，必须另加相应直接项/移动约束项。本接口不支持这些路径。特别不能把 p(z,q) 的训练静默并入这里，或把返回的 proxy 叫作任意物理 law 下的全局策略梯度。

## 5. 来源和失败范围

五个保存的 root residual 必须先通过原默认 4e-14*(1+abs(v))、最多 64 updates 的门，之后才允许 H 斜率除法及 VJP。原子顺序、完整 law、q/z 状态、权重/斜率/risk partial、原 z 梯度和完整 gx 的接合另作有限检查。

forward_id 是有界 caller 标签，内容 SHA 是保存记录的身份，不是 upstream 真实性证明。普通 Python 字典可被调用者伪造；这里要求 caller 使用已冻结原 solver 的实际返回值及其同一个不可变 Profile。不能仅靠 digest 声称同一 Torch 图。训练 owner 负责真实图/参数/输入绑定和调用次数。本模块是无状态纯 augmentation，重复调用本身不会被当成新模型 forward，也不提供原生私有账户或不可伪造消费权限。

失败保留已通过的 root、已计算的曲线偏导前缀、原错误及其 cause。没有自动求解、重前向、换 tolerance 或训练回滚。返回的数据均为独立副本；报告的普通修改不会修改原 solve 记录。

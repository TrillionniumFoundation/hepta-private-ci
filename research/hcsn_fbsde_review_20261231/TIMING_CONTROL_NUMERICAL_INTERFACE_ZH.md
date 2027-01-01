# 单事件时间费用核：独立数值资格的预执行接口

日期：2027-01-01。状态：接口与推导；首次科学执行尚未开始。原单事件时间费用证明见 TIMING_COST_CONTROL_ZH.md。本接口保留同一被动过程和费用，仅规定可直接核验的数值输出。

## 输入和费用

原单 cell 物理字段 id,beta,diffusion,reset,refractory,kind,coordinate,time,temperature,hit_cost,terminal_cost 之外，增加 time_cost=eta>=0 与 elapsed>=0。time 为当前剩余物理窗口；elapsed 为距原费用原点的已经经过时间。要求 time<=refractory，保证至多一个未来事件；过去费用另行记账。

活动态 d=0,x=coordinate；年龄态 d=refractory-coordinate,x=reset。有效活动窗口 s=time-d 按存储 binary64 输入的精确 Fraction 关系先分类，再一次转为 binary64。正时间不可伪装为零或 reset 原子。s<=0 时无未来事件，价值为 terminal_cost，控制及噪声响应为零。

事件绝对时刻为 elapsed+d+U，费用 hit_cost+eta*(elapsed+d+U)。有事件支持时，完整费用范围由 0、hit_cost+eta*(elapsed+d)、hit_cost+eta*(elapsed+time) 三者的最小/最大给出；精确 Fraction 跨度除以 temperature 不超过 512。不能只检查高概率子集。

## 值与解析物理导数

记 lambda=temperature、r=eta/lambda、gamma=sqrt(beta^2+4Dr)、c=(beta-gamma)/(2D)。令 S=S_beta(x,s)、F=F_gamma(x,s)、L=exp(c*x)F。beta>=0 时优先用等价 c=-2r/(beta+gamma) 避免消减；gamma=beta=r=0 时 c=0，无需求 gamma 关于 r 的导数。

按精确费用准备 b=-(hit_cost+eta*(elapsed+d))/lambda。令 A=S、B=exp(b)L、Psi=A+B、q0=A/Psi、q1=B/Psi；使用 log 域求分区函数和质量，不裁剪质量或重归一化被动概率。请求的正量不可表示时明确拒绝。

利用原解析 CDF 的物理导数：
\[
s_x=-F_{\beta,x}/S,\ s_{xx}=-F_{\beta,xx}/S,\ s_T=-f_\beta/S,\qquad
l_x=c+F_{\gamma,x}/F,\ 
l_{xx}=c^2+2cF_{\gamma,x}/F+F_{\gamma,xx}/F,\ 
l_T=f_\gamma/F.
\]
令 \(R_x=q_0s_x+q_1l_x,\ R_{xx}=q_0s_{xx}+q_1l_{xx},\
R_T=q_0s_T+q_1l_T\)。当前时间前进且原终点固定时，elapsed 增加、time 减少，故
\[
H_t/H=-R_T-rq_1,\qquad V_t=\lambda(R_T+rq_1).
\]
活动态
\[
V_x=-\lambda R_x,\quad V_{xx}=-\lambda(R_{xx}-R_x^2),\quad
u^*=2DR_x,\quad Z=\sqrt{2D}\,V_x.
\]
核对绝对时间方程
\[
H_t/H-\beta R_x+D R_{xx}=0,\qquad
V_t-\beta V_x+D V_{xx}-(D/\lambda)V_x^2=0.
\]
V_t 是固定原终点的绝对时间导数，不与旧 remaining-time 驱动的 V_T 混用。时间费用在事件发生时支付，不重复添加运行 eta 费用。

年龄态 H_z/H=R_T+rq1，因而 H_t+H_z=0、V_t+V_z=0，当前 u=Z=0；释放后使用相同活动核。

## 条件首达时序

对 d<tau<=time，
\[
P_Q(U+d\le\tau\mid I=1)
=\frac{L(r;x,\tau-d)}{L(r;x,time-d)}.
\]
整体 elapsed、固定偏置和 e^(-rd) 在条件比值中抵消；eta 保留并改变时序。比较两个 eta 时固定物理输入和窗口，不把事件概率改变算成条件时序改善。

独立参考应从原首达密度作高精度正积分，并独立求空间导数，不导入候选。预固定 gamma=0、负 beta/eta=0、正负 beta、年龄释放边界、非零 elapsed、稀有 survival 和小非零 eta 案例。条件均值和 KL 能量可由独立积分附加报告；候选尚未实现的 r 导数或能量输出不计完成。

## 资格边界

首次执行前固定候选、参考、案例、容差和预算。实现复用共享 first-passage/survival/derivative 原语，只新增时序费用组合核，不复制被动物理实现。

本接口覆盖单 cell 的价值、发放概率、物理反馈和条件时序查询。树图接入必须保留未归一化局部因子及新导数，另做完整图资格。多事件正卷积与逐计数费用属于后续独立接口。保存原输入、进入/返回/失败记录、真实资源身份及实际成本。

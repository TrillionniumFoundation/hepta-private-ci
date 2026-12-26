# 固定 Emit 动力学类的可达读出与外部 CE 上界

状态：完整推导及所用源合同已通过独立审阅；尚未代入任何模型数组或运行数值程序。

## 1. 要回答的更精确问题

旧32次更新只证明该次搜索未达到Emit3。这里研究不同问题：在encoder、初态、head、actor、目标law固定、仅78个动力学参数可改时，能否给整个声明类的外部CE必要可行条件？

本片从实际源的边界松弛式、固定线性head和完整token/图像指数矩导出一个**实数模型的乐观包络**。它允许比真实动力学更多的读出状态，因此只能排除不可行性，不能构造成功动态策略。若将来代入F64原件，必须另给状态/算术外包围和严格区间比较；普通浮点算一次不能自动证明当前机器实现全盒不可行。

固定输入i，初始8维readout为r_i^0，目标law有正权重α_{ir}、token标签y_{ir}和图像I_{ir}。这些量对78个自由参数恒定。创新符号没有被建模为目标的新观测，当前law不随符号重新更新。允许的有效参数仍必须通过原完整状态、CFL、有限值与输出准入；无效候选不是反例。

## 2. 16/32 tick 可达读出盒

实际边界源为

\[
b_{t+1}=b_t+DT\,RELAXATION\,(b_t^{target}-b_t),
\quad b_t^{target}=LOW+SPAN\,\operatorname{sigmoid}(drive_t).
\]

在实数合同DT=1/80、RELAXATION=3/2、LOW=−.45、HIGH=−.05中，κ=DT·RELAXATION=3/160。将边界变为r=2(b−LOW)/SPAN−1，有

\[
r_{t+1}=(1-\kappa)r_t+\kappa v_t,
\qquad v_t=2\operatorname{sigmoid}(drive_t)-1\in[-1,1]. \tag{1}
\]

这与drive如何依赖active、age、escape、action、sign和78个参数无关。由递归展开，经过16d个tick，d∈{0,1,2}，

\[
\rho_d=(157/160)^{16d},\qquad
r^{(d)}\in\mathcal B_{i,d}
=\prod_{j=1}^8[\rho_dr_{ij}^0-(1-\rho_d),\ 
                 \rho_dr_{ij}^0+(1-\rho_d)]. \tag{2}
\]

式(2)保留当前物理松弛速率，比一开始就允许任意[-1,1]^8状态更紧。它仍忽略不同cell和路径的可达耦合，所以是包含真实可达集的外盒。FIFO/reset改变概率状态和drive，源码没有把boundary同时重置到任意位置；若更改物理模型加入这样的boundary重置，必须重做此界。

一般地，若用其他方法得到包含所有真实readout的盒 [c−R,c+R]，以下推导照样成立。当前式(2)给c=ρ_dr_i^0、各坐标R_j=1−ρ_d。

## 3. 固定head的概率与图像区间

42维logit是z=Wᵀr+h。前10维为token，后32维经sigmoid补全缺失像素，其他32个可见像素复制输入。

任何线性形式wᵀr+b在盒内满足

\[
b+w^\top c-\sum_j|w_j|R_j
\le b+w^\top r
\le b+w^\top c+\sum_j|w_j|R_j. \tag{3}
\]

对token y直接给每个对比z_k−z_y求上下界ℓ_{ky},u_{ky}，得到

\[
\underline p_y=\left(1+\sum_{k\ne y}e^{u_{ky}}\right)^{-1},
\qquad
\overline p_y=\left(1+\sum_{k\ne y}e^{\ell_{ky}}\right)^{-1}. \tag{4}
\]

它比先给每个logit独立区间再相减更好地保留共享head权重的抵消。所有真实token分布都属于

\[
\mathcal P_{i,d}=\{p:\ \sum_yp_y=1,\ 
                \underline p_y\le p_y\le\overline p_y\}. \tag{5}
\]

真实盒非空且softmax存在，故该概率多面体非空。式(4)的逐坐标极值不必同时可达；式(5)仍是乐观放宽，不应据此构造部署token策略。

每个缺失像素j由其logit区间[z_j^−,z_j^+]得到

\[
I_j\in [\sigma(z_j^-),\sigma(z_j^+)].
\]

对目标原子r，定义m_{ir,d}为目标像素到这些区间的平方距离之和除以64。可见像素使用其固定复制值与目标值的实际距离；当前masked_completion合同使这些项全为0。于是对盒内任何读出，MSE_{ir}≥m_{ir,d}≥0。这一步没有把输出分别调到每个目标原子；它只放宽成逐原子的下界。

## 4. 保留概率总和的终端指数矩下界

当前奖励为token正确指示的一半加图像质量(1−MSE)的一半，η=4。对任意读出，其完整条件矩为

\[
M_{i,d}(r)=\sum_s\alpha_{is}
 e^{-\eta(1-MSE_{is}(r))/2}
 [1-\chi p_{y_{is}}(r)],\quad
\chi=1-e^{-\eta/2}\in(0,1). \tag{6}
\]

令

\[
q_{is,d}=\alpha_{is}e^{-\eta(1-m_{is,d})/2},\quad
B_{i,d}=\sum_s q_{is,d},\quad
A_{iy,d}=\sum_{s:y_{is}=y}q_{is,d}.
\]

由于所有token因子都正，MSE下界给出

\[
M_{i,d}(r)\ge B_{i,d}-\chi\sum_y A_{iy,d}p_y(r)
\ge L_{i,d}:=B_{i,d}-\chi\max_{p\in\mathcal P_{i,d}} A_{i,d}^\top p. \tag{7}
\]

L_{i,d}>0，因为ΣA=B且0≤p_y≤1，故L≥(1−χ)B>0。

式(7)保留一个共同、归一化的token分布。直接将每个目标标签的p都替换为其单独上界会允许这些概率的总和超过1，得到更松的界；不能把这种乐观上界误写成实际可同时输出的概率。

线性子问题可显式求解：先取全部下界，剩余概率质量按A_y从大到小依次放入各坐标，直至相应上界或剩余质量耗尽。交换论证直接成立：若A_j>A_k而j未满、k仍高于下界，把一小份质量从k移到j增加目标；故贪心终态最优。相同A的tie不影响最优值，若实现需要可重复见证，应固定低token索引优先。这里的law-aware优化仅用于离线乐观包络，不向实际controller暴露真实目标Y。

## 5. 利用固定actor及完整路径费用

每个输入的root停止概率q_i^0对78参数固定。root terminal矩M_i^0也固定，独立Emit3的完整净矩为e^{η·3P}M_i^0，其中P=.0005。

depth1的actor输入由8维readout、固定encoded5维和固定时钟/余额2维组成。对其三个logit的对比，重复式(3)–(4)可得softmax Emit概率区间。原actor为F+S·softmax，F=1/16、S=13/16，因此真正停止概率属于

\[
q_i^1\in[\underline q_i^1,\overline q_i^1]
\subseteq[F,1-2F]. \tag{8}
\]

depth2强制停止。定义含完整费用的乐观矩

\[
T_{i,1}=e^{\eta\,22P}L_{i,1},\quad
T_{i,2}=e^{\eta\,40P}L_{i,2},\quad
T_{i,0}=e^{\eta\,4P}M_i^0.
\]

在任何depth1历史上，后续条件外部矩至少为

\[
H_i=\min_{q\in[\underline q_i^1,\overline q_i^1]}
       [qT_{i,1}+(1-q)T_{i,2}]. \tag{9}
\]

这是线性函数，按T1−T2的符号选区间端点。没有假设T2一定更差；更多tick可能扩大质量空间，不能只因费用增加就固定取最大停止概率。相同读出同时决定停止概率和质量，这个最小化又放宽了二者的耦合，方向仍然乐观。

两次refine各自的action与sign质量在原模型中归一，费用与该次完整路径绑定。因此对固定输入i的任何合法78参数候选，

\[
Z_i(\theta)\ge q_i^0T_{i,0}+(1-q_i^0)H_i.
\]

对n输入共同pooled CE定义

\[
\underline Z=\frac1n\sum_i[q_i^0T_{i,0}+(1-q_i^0)H_i],\qquad
Z_E=\frac1n\sum_i e^{\eta\,3P}M_i^0,
\]

可得整个受限类

\[
CE_{ext}(\theta)\le-\eta^{-1}\log\underline Z. \tag{10}
\]

这是pooled指数矩界，不是各context CE上界的平均，也没有在CE之外减平均work。

## 6. 可以与不能从界推出什么

若用有效的精确或保守区间算术证明

\[
\underline Z>e^{-\eta\delta}Z_E, \tag{11}
\]

则在本片全部声明的模型/输入/费用/参数冻结合同下，没有78参数候选能满足CE_ext≥CE_Emit3+δ。这才是覆盖整类的必要条件排除，与32步训练失败不同。

若式(11)不成立，结果只是界未排除；不能说明有可行参数、可学成功、策略可部署或NDU最优。松盒、逐目标像素下界、概率多面体及actor-质量解耦都可能使界很松。若排除成立，也只针对冻结head/encoder/actor、16/32tick、当前目标law和cohort，不能据此否定一般Hepta全模态架构。放宽参数或物理时长是一项新的研究合同，不能追改旧结果来制造收益。

## 7. 机器执行与将来的资格要求

式(1)–(11)是对应源方程的实数推导。当前F64源码使用非精确十进制常量、逐次舍入、libm sigmoid/exp、有限状态容差和softmax求和，因此不能未经论证就将实数盒或概率恒等式宣布为机器逐字包络。

实际状态validate允许boundary在LOW/HIGH外各2e−14；最粗的机器状态盒必须至少包含此准入范围并包含readout运算舍入。要使用更紧的16/32tick盒，应从真实初态字和常量字出发，逐操作传播边界误差，且明确sigmoid/exp的范围/误差合同。head点积、对比、softmax、终端矩与外部费用的方向误差也须纳入。

所有排除比较必须使用 \(\underline Z\) 的保守下界和 \(e^{-\eta\delta}Z_E\) 的保守上界；两区间相交便不能宣称排除。相同参数的原输出验证、精确参数身份及旧schema/失败记录仍保留。若先做普通精度诊断，应明确标为非严格诊断，不能在看到差值后补一个任意容差将它改为证明。

本稿没有读取anchor或cohort数组、没有计算新的界数值、没有修改源，也没有新增模型执行。下一片可先冻结独立的符号/有理子问题资格和实际算术外包围方案，随后一次读取既有fit原件；无需读取旧eval来挑选有利阈值。

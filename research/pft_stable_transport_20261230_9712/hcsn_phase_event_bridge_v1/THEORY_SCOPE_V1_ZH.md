# Phase4 单神经事件：原向量场、单调坐标定位与参数梯度 V1

## 1. 目的与来源

本包把已有给定 event jet 的精确代数核，接到原 Phase4 非线性连续 ODE。新工作是一次确定性神经 guard 定位、明确 reset、余段积分以及完整参数梯度；不是 Brownian 首达路径，也不是金融 default。

原实现固定于 hepta-private-ci@76066dd654595b9daaf4cea419ba67f3859df248。逐字复用六份本地依赖：phase_network/model.py、feature_chart.py、parameter_gauge/gauge.py、feature_gauge/gauge.py、parameter_flow/model.py、原 R11 numerics/kernel.py。另复用 event tree d95f0bd125b0fa7c0341d8a763244003a9c90745 的 event_pullback.py 与 phase_event_geometry.py。全部公式文件逐字不改，只增加独立 wrapper 和新协议。完整 SHA/字节记录在 freeze。

原状态 q=(z0,a0,z1,a1)，原 _flow 给出 F、Fq、旧4×16的Fp和Fu。新参数为两层各七个 feature-canonical 坐标，再加 h/r。从旧Fp恰好一次选列
(0,1,2,3,4,5,7,8,9,10,11,12,13,15)，再追加 h/r 两个直接零列。新4×16与旧4×16同形但不是同一坐标。每层七坐标依次为 r*m、delta*m、sigma*sqrt(m)、alpha_canonical、tax_canonical、liquidity*m、principal_canonical；固定 m=1、coupon=6.39。h/r的连续直接偏导为零，不代表事件或状态链的偏导为零。

**原源码的实际安全门是 log(V/b)>.01 的整张资产图下界，并且 primitive 要求 V>b；不是把 V>b+.01 当作同一单位的门。** 金融参数 box、sufficient stopping-admission 和原参考资产也全部保留。不能把新神经 guard z0=h 称为原金融触边。

## 2. 一组固定样例，不进行参数搜索

固定两层 eta=(.08,.02,.23,.6,.27,.01,61.68)，对应原 BASE；外部输入 u=0；原 width=.08、coupling=.05、gains=(5.9,5.2)、epsilon=.1、adaptation=1 均不改。新初态 q(0)=(0,-16,0,0)，时间 T=1/8，guard h=1/8，reset R(q)=(r,a0,z1,a1)，r=-4。

这组有限初态在原四维有符号状态合同内，不是修改向量场。BASE下参考资产比给理想 log-distance 下界 .22 和 .16。新实际执行仍须通过原 chart 准入和实际计算的整域下界；本准备稿没有运行这些门，不能预写数值通过。

以下样例的解析可达性使用原金融继续域条件 E≥0、0≤G≤1。故 Q=G−E/(E+b)∈[-1,1]，参考扣除信号的绝对值≤2，第一层 forcing B0 满足 |B0|≤2*5.9<12。这是原模型条件下的论证，不是对任意浮点金融值的全域误差证明。运行时额外拒绝观测到 |Q|>1.01 的数值值；该采样门不替代全域假设。

为覆盖事先规定的小方向差分，考虑 h∈[1/16,3/16]、r∈[-257/64,-255/64]。第一层满足

z'=-z-a+B0，a'=(z-a)/10。

首次到达h前，在 0≤z≤h、-16≤a≤-63/4 内：

- a'>0；且 a'≤259/160，在总时长1/8内增量<1/4。
- 57/16≤z'≤28，因此 z 严格增加。
- 相应首次到达时间满足 1/448≤tau≤1/19，严格落在 (1/512,1/16)，远离0与T。

可用首次退出反证：在z=0边界速度为正，a不可能先跌破-16；在T前a不可能涨到-63/4。若一直未到h，正速度下界使其在1/19之前已越过h，矛盾。因此这不是凭一次数值扫描猜到的事件。

reset 后考虑 r_min≤z≤1/32、-16≤a≤-31/2。低z边界速度向内；a仍增加且总增量<1/4。若先退出高z边界，则在此前

z(t)≤-255/64+(257/64+28)/8=9/512<1/32，

矛盾。因此余段内 z<1/32<h，既无第二次命中，终点也不贴 guard。第二层只影响自己的 forcing；第一层不依赖第二层。两层资产图继续域由原全局 tanh/信号界控制，与a0=-16这一初态大小无冲突。

这些是条件于原金融光滑继续域的确定性模型证明。将执行的数值门不能授予 Brownian、任意参数/时长或统一机器误差结论。

## 3. Guard 定位：使用单调 z0 坐标，不做隐藏投影

由于事件前 F0>0，可用 z=z0 作独立变量：

dt/dz=1/F0，d(a0,z1,a1)/dz=(F1,F2,F3)/F0。

从 z=0 积分至 z=h，tau=t(h)，qminus=(h,a0(h),z1(h),a1(h))。这是原 ODE 在该横截图中的重新参数化，原 _flow 函数照常调用；没有复制或替换金融/神经公式。z坐标本身就是积分自变量，因此传给精确事件核的 guard_value 在 supplied binary64 numbers 中恰为0，无需把一个近似时间根的状态强行投影至h。

DOP853仍是数值积分；tau与其他状态有误差。“给定数上的g=0”不证明真实解析事件时间无误差。本包明确记录 locator 种类、state_projection_performed=false，以及 numerical_root_error_certified=false。F0≤3、非有限值、时间不在固定内窗、原金融门失效或积分失败均拒绝；不改阈值、不改容差、不换样例或重试。

## 4. Forward sensitivity 与事件参数链

令 S(t)=∂q(t)/∂theta 在固定物理时间取导，theta为上述新16坐标。初态不依赖theta，S(0)=0。平滑段有

Sdot=Fq S+Ftheta。

事件前在名义轨迹上定义 S_tilde(z)=S(t(z))，故 dS_tilde/dz=(Fq S_tilde+Ftheta)/F0。这里积分的是固定物理时间敏感度的重参数化，**不是**对hodograph状态直接作固定z的参数导数。二者由事件时间项连接。

记 n=e0、gtheta=-e_h、gamma=n^T Fminus=Fminus0，A=diag(0,1,1,1)，Rtheta=e0 e_r^T，v=Fplus−A Fminus。给定jet核返回

tau_theta=−(n^T Sminus+gtheta^T)/gamma，
Salt=A+v n^T/gamma，
Btheta=Rtheta+v gtheta^T/gamma，
Splus=Salt Sminus+Btheta。

然后在固定物理时间上积分余段 Sdot。若只用 A，会漏掉 h 对事件时钟及后续流的影响；本例事件后 Fplus0>0，Btheta 的h列不是零。脚本保留这个漏项的数值差异，但不通过另跑一个错误模型来扩充实验。

数学可微性需要：原金融/神经流在相关参数邻域C1、保持同一正向事件拓扑、横截gamma非零、reset光滑、没有同刻输入/观察事件。这里是一个固定输入段，数值执行的供给jet来自同一版本的事件左右状态。冻结阈值之外的多事件/多模式问题未纳入。

## 5. 显式代价、reverse 与 lambda=-p

为了在本次最小接线中让所有事件代价项都有可见作用，声明一个新的测试目标，而不借用旧训练收益：

Lminus=3/8，Lplus=1/8，
ell(tau,qminus,theta)=a0_minus²/128+tau/16+h/8+r/32，
Psi(qT)=||qT||²/2。

所以 ell_q=(0,a0_minus/64,0,0)，ell_t=1/16，ell_theta 的h/r项为1/8、1/32。总目标为

J=Psi(qT)+(3/8)tau+(1/8)(T−tau)+ell。

所有量及单位在同一测试目标内固定。令

b_ell=Lminus−Lplus+ell_t+ell_q^T Fminus。

forward计算为

grad J = qT^T S_T + ell_q^T Sminus + ell_theta^T + b_ell tau_theta。

已有 PhaseAdjoint 使用正梯度lambda；若引用最大化Hamiltonian约定，则p=-lambda。本包用lambda，终端lambda(T)=qT，平滑段 lambdadot=-Fq^T lambda，连续参数积分为∫Ftheta^T lambda dt。事件代数核给

lambda_minus=Salt^T lambda_plus+ell_q−(b_ell/gamma)n，

G_event=ell_theta+Rtheta^T lambda_plus
       +[(lambda_plus^T v−b_ell)/gamma]gtheta。

reverse后段按物理时间从T积分至tau；前段按z从h积分至0，把lambda方程和负参数密度除以F0。右向左积分使保存的两个参数积分符号为正。总梯度是两个积分加G_event；初态参数Jacobian和终端直接theta项均为0。

分部积分或直接代入Splus公式证明两条梯度相同：把qT^T S_T沿后段移至lambda_plus^T Splus，再代入Salt/Btheta；与ell_q Sminus+b_ell tau_theta合并得到lambda_minus^T Sminus和G_event，前段再移回S(0)=0。这既核对符号，也显示running cost差、junction时间和直接h/r项均不能遗漏。

事件核对于所供有限数/分数的代数是exact；把saltation等有理值转回binary64供ODE使用还有舍入。该精确代数不升级为精确ODE解、机器级横截证书或Torch/其他native自动微分结论。

## 6. 固定有限验证方案，当前未执行

只有一组baseline真实非线性Phase4样例。baseline做两段forward与两段reverse，保留全部16参数梯度；随后做三条预先固定方向的正负中央差分，共6条value-only混合轨迹。三方向为一个覆盖14物理坐标的指定向量、h方向、r方向。步长固定2^-14，不根据结果选择参数、步长、精度或方向；每条都重新经过原金融参数准入。

如正常完成：7条混合轨迹；16次DOP853（baseline为68、68、20、20维，六差分各4、4维）；最多6000次原_flow调用；每次solve最多256个accepted steps；共5次复用exact API（geometry1、column mapping1、event pullback2、total gradient1）。这不是旧18组/20调用的重跑，没有旧solver/模型资格复放。

门包括：所有16 forward/reverse分量固定误差阈值，三条固定方向的中央差分阈值，h时钟漏项非零，source前后身份相同，7/16/5完成数一致。它们是此次有限数值检查；未执行前只称planned，不能提前称通过。若首次失败，保留失败与所有已取得记录，不重试、不新增方向。

回执记录每条源身份、参数版本、整图log-distance下界、实际采样最小值、事件左右状态、tau、Sminus/Splus/S_T、两侧lambda、连续积分、所有exact核结果/work、差分方向/值/误差、完整attempted/returned/validated及失败partial计数。原始financial admission内部调用另作为setup成本，不把primitive代理统计冒称整个依赖内部的所有金融调用。原_flow计数、各stage primitive计数、setup计数与实际整体资源分列。

## 7. 资源、剩余边界与准备状态

准备单进程Linux执行；CPU90秒soft/95秒hard，AS512MiB，单核affinity，内部wall alarm120秒；禁止派生进程和网络，无install/fetch；不写结果文件。stdout≤1MiB，终态由root外部执行器确认；若native代码或进程信号中断无法输出完整回执，不伪造完成。内部CPU/wall截至序列化前，whole_process_cost固定null，root另记录完整外部终态/费用。source I/O返回字节在read后、close前计数；bytes ledger只覆盖显式source读取，不冒称所有stdlib/动态库I/O。输入只有固定源码与CLI的freeze SHA；没有NPZ/checkpoint或旧数据。

外部运行环境的Python/NumPy/SciPy实际版本必须在派发前由root绑定并在回执记录；本准备稿不声称当前有可执行环境。source-only新目录必须没有字节码缓存，命令使用-I -B；原公式文件均保持原字节。

尚未闭合：本实际样例的数值验收与完整成本；关于ODE/金融kernel/浮点误差的严格区间包围；其他参数/时长、全任务收益、Brownian first-passage与reset后的随机Markov状态。这些不阻碍此确定性有限源码方案接受静态审阅，也不能被此次一次通过自动授予。

本包准备阶段：0模块import、0AST/编译、0solver、0数组、0模型、0资格、0云、0HIA、0commit/ref。Git获取/文本编写/身份hash有实际工作，不称零计算。

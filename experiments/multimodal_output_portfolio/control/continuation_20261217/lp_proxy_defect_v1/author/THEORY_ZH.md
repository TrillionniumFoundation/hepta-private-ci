# 保存 LP 与真实 codec 的偏差：精确分解和下一次局部恢复

## 状态

这是独立静态方法附录。既有 LP、三端点生成器、原 96 个质量门、受保护文本参数、原 theta0 总半径、筛选规则和全部原件保持冻结。本稿没有运行模型、VJP、LP、codec、接收器或数学验证程序。

正常独立数据接收已经把保存模型的最优值夹在 [0, 1.4671776530694643e-22]，不是精确零；清理系数在 t=0 时通过 92/96 条保存线性行。[S1] 新三端点生成器正常完成，其报告仍为 PARTIAL_RESTORATION、thetaF=null，并保留此前 norm2d 轮的 lambda_1。这里是 producer 保存事实；新完整独立接收器已经冻结，尚不把它的源码当实际接收结果。[S2,S6]

本稿解释线性模型近似了什么、完整叶数据能精确识别什么，以及下一次局部恢复如何改进代理而不改原问题。

## 1. 当前质量尺度已经对齐

当前 48 条原生 F32 VJP 来自 restoration_proxy.py，不能与旧 neural_media_model.py 的 soft_partition 指数目标混为一谈。[S3,S5] 对 raw head x：

- audio：s=32767x，L=65535；
- image/video：s=127.5(x+1)，L=255；
- 连续质量是 Qsoft=1-mean((s-y)^2)/L^2；
- 实际 codec 先取整数样本 z，再计算精确有理 Q=1-sum((z-y)^2)/(nL^2)。

因此不能把当前失败归因为“本轮还在优化旧指数 terminal surrogate”。旧函数确实存在，但不是这 48 行 VJP 的入口。

当前代理明确包含以下限制。[S3]

1. 8 个 first-refine 分支后的 state 使用锚点的真实 decoded feedback 常量；报告显式保存 frozen_actual_feedback=true、feedback_derivative_included=false。
2. continuous_q 保留 attached F32 policy，转 F64 后以 p/p.sum 归一化；73 叶概率参与共享参数代理微分。
3. legacy_cell 固定锚点 73 叶整数计数/1024，不对实际 Hamilton 分配的变化求导。
4. fine64 复用 continuous 模态梯度，并非对实际 fine64 整数分配求导。
5. text 代理值为 1，实际目标字节等式由真实门验证。
6. 48 行按 context → modality 1,2,3 → continuous,legacy 排列，所有行共享完整 827123 参数。结构上 unused 的块显式物化原生 F32 零块。

这些都是已声明的代理约定，不是本稿对旧程序的隐式修改。

## 2. 原问题和保存模型

令 i=(law,context,modality)。原实际质量为

Q_i(theta)=sum_{k=1}^{73} p_{law,context,k}(theta) q_{context,k,modality}(theta)。

k 是 canonical 物理 action/innovation 路径，不是随公开输出变化的分组编号。原约束为 Q_i(theta)>=kappa_i；不存在额外 Q_i(theta)>=Q_i(theta0) 门。

保存模型的变量是 48 个 represented F64 系数 c 与 elasticity t：

A_i c+t>=d_i，t>=0，||c||_1<=1，
d_i=kappa_i-Q_i(theta0)。

原单位有理接收验证的是 represented A、d、c 的 primal/weak-dual 关系；没有重新证明原生 VJP、完整 G^T B、范数 kernel 或方向来源。[S1,S6] t 很小只表示这个保存线性模型近乎零 elasticity 可行，不推出真实 codec 可行、共同 thetaF 存在或全局最优。半步和四分之一步须分别使用 lambda A_i c，不能继承 lambda=1 的最优残差。

## 3. 精确两项分解与预测偏差

固定一个可用 context/law、一个 baseline 与实际端点，简写 p0,p1,q0,q1。两概率均非负、和为 1，并共享上述 73 个物理路径。定义

M=sum_k p1_k(q1_k-q0_k)，
P=sum_k(p1_k-p0_k)q0_k。

则严格有 Delta Q=Q1-Q0=M+P。证明是在 sum p1q1-sum p0q0 中加减 sum p1q0；无需可微性或 Hamilton cell 不变。M 是新概率加权的媒体质量变化，P 是旧媒体质量加权的概率转移。本任务固定此约定，不根据结果换成另一种也成立的分解。

令 TV=(1/2)sum|p1-p0|，R0=max q0-min q0。由 sum(p1-p0)=0，把 q0 减去其取值中点得

|P|<=R0 TV。

再令 D_i(lambda)=lambda(A_i c)，总预测偏差 R_i=Delta Q_i-D_i，则

Delta Q_i=M_i+P_i，
R_i=M_i+P_i-D_i，
kappa_i-Q1_i=d_i-D_i-R_i。

这些都是有理恒等。若某行模型预测通过而实际失败，则该行 R_i 必为负，且超过预测余量。它不要求新模型、codec 或矩阵求解。

### 可以识别的范围

legacy_cell 的代理固定 p，所以实际 P_legacy 没有被该行线性概率导数覆盖。若 Hamilton 节点计数改变，P 可能抵消媒体改善；但必须等独立数据，不能预先称它是 video 失败主因。所有对应条件分配不变且机会核相同则 p1=p0、P=0；反过来 P=0 不推出概率相同。

continuous 的概率已经 attached，P_continuous 不为零通常是预期行为。其 R 仍混合非线性、量化、实际反馈和数值来源差异。fine64 与 continuous 必须按各自真实 p 表计算，不能按名称猜整数分母或默认两 law 等同。

无条件模态 Q 只依赖物理叶 p、q，公共分区不产生额外第三个 Delta Q 项。分区变化仍影响原递归 NDU 的条件组、信息约束和有效域，须独立保留 CELL_EXIT/PARTITION 记录；跨 theta 的公共键不能用作叶对齐主键。

已有 head SHA 不是完整 raw-head tensor。若 endpoint 没保存全部 unrounded tensor，就无法唯一把 M 再拆成“量化、feedback、曲率”三个观测量，不能从 SHA 恢复或把未知项填零。此外没有独立消除 VJP/Gram/方向来源误差时，R 是相对于保存模型的总偏差，不能全部归因于某一个机制。

## 4. Codec 量化的严格纸面界

设 s 是实际传给 nearest round 的样本值，z=round(s)，e=z-s，且逐样本 |e|<=1/2。固定有效 target y、样本数 n 和 span L。现有 audio 与 image/video 在声明有效域内满足量化范围；若未来 codec 添加 clipping、重采样或有损压缩，必须重证此条件。[S4]

Q(z)-Qsoft(s)
=-(2<s-y,e>+||e||^2)/(nL^2)
=(-2<z-y,e>+||e||^2)/(nL^2)。

从而

|Q(z)-Qsoft(s)|
<=sum_j|z_j-y_j|/(nL^2)+1/(4L^2)
<=sqrt(1-Q(z))/L+1/(4L^2)。

最后一步是 Cauchy–Schwarz。baseline/candidate 的量化误差差最多为两端 bound 之和。若将来从保存 Q 计算严格 sqrt 上界，必须另冻结有理包围菜单；本稿没有计算它。

这里的 Qsoft 是用同一 s 定义的数学量。Torch/F64 与 CPython/F64 的构造和归约次序若不同，还须单列 arithmetic discrepancy，不能由公式相同推出逐字相等。该 bound 也不取代真实质量门或添加新的最低改善门。

hard codec cell 内 z 不变，actual feedback 也不变；边界处普通导数不能直接适用。所以 frozen-feedback 不是“漏掉 hard codec 的普通导数”这一实现 bug。它是一个特定连续代理的选择。

## 5. 小 LP gap 为什么不能闭合实际门

纸面反例：令 a,d,K>0，在足够小邻域内取
Q(delta)=kappa-d+a delta-K delta^2。
线性模型在 delta=d/a 时精确到达 kappa，而真实缺口仍为 K(d/a)^2。取足够小 d 可保持邻域中的 Q 在 [0,1]。这不是本项目的新科学案例，仅说明逻辑蕴含不成立。

实际 codec 还有台阶：未跨样本 rounding boundary 时媒体质量可能完全不变，而连续代理有正导数；跨界后出现离散变化。Hamilton 另有概率台阶。因此不能靠继续提高同一保存 A 的 LP 精度保证真实改善，也不能由此断言某个现有失败位置的具体主因。

## 6. 一条后继路径：保留点上的一致连续代理

建议准备一次新的局部恢复，先用完整独立接收确定真实保留 checkpoint，不从 producer 的通过数另选基点。令 thetabar 为按原 H/S 规则保留的实际点；原 theta0 继续作为总参数半径参照。

新模型的值拦截用真实 Q_i(thetabar)，signed RHS 仍为 kappa_i-Q_i(thetabar)，不改成 max(kappa_i,Q_i(thetabar))-Q_i(thetabar)。以下方法尚未编制可执行科学合同，更未运行；它不是证明新候选已可行。

### 6.1 与实际 codec 尺度一致的连续反馈

对 first-stage raw x，定义 valid 非文本未量化反馈：

- audio：15 个 bin 的 mean((32767/32768)x)，末位 1；
- image/video：15 个 bin 的 mean(x)，末位 1；
- text：保持实际冻结文本反馈。

audio 的 32767/32768 来自 emit 的 32767 和 feedback 的 32768。旧 model.soft_feedback 对所有非文本直接用 x，不能原样搬来声称与实际 audio 同尺度。[S4,S5]

为锚定真实后继状态，可定义

obar(theta)=oactual(thetabar)+osoft(theta)-osoft(thetabar)，
h1(theta)=T_theta(h0(theta),action,obar(theta))。

实数定义下 obar(thetabar)=oactual(thetabar)。实际 F32 实现必须核 8 contexts×8 branches 的基点 state/head/policy 原字；signed zero、加减顺序和 dtype 转换不能用代数等式代替检查。

这属于新的 anchored smooth surrogate，不是 hard codec 精确导数，不保证比冻结反馈更有效。

### 6.2 共享参数的完整链式项

设 J 为一个模态的代理 expected quality。固定 branch，

d h1=(partial_theta T)dtheta+T_h d h0+T_o d obar。

相对于冻结反馈代理，新增项为

(partial_h1 J) T_o d osoft。

partial_h1 J 必须包含后继 policy 概率和后继全部媒体 head；同一 DAG 节点的入边伴随须累加。若某个后继对象直接读取 feedback 而不经过 h1，必须再加它的直接项；当前所读 NeuralMedia.advance 之后的 policy/head 接口通过 h1 消费该反馈。[S3,S5]

对 u=tanh(W1x+b1)、h1=tanh(W2u+b2)，

T_o=diag(1-h1^2)W2 diag(1-u^2)W1_obs。

若当前 W1_obs=0，则新增一阶项为零。初始化代码曾把该块清零，但不能把初始化事实当当前 checkpoint 的事实。[S5] 因而“加 feedback 链”不是无需验证的性能或质量改进保证。

### 6.3 值锚定与条件下界

令 Jsoft_i 是选定的连续代理，
Janchor_i(theta)=Q_i(thetabar)+Jsoft_i(theta)-Jsoft_i(thetabar)。
它在基点与真实质量相等，导数仍为 Jsoft_i 的导数。

若能在某邻域另证 Hessian norm <=L_i，且

|[Q_i(theta)-Jsoft_i(theta)]-[Q_i(thetabar)-Jsoft_i(thetabar)]|
<=epsilon_i(theta)，

则 Taylor 定理给

Q_i(thetabar+d)>=Q_i(thetabar)+grad Jsoft_i(thetabar)·d
-(L_i/2)||d||^2-epsilon_i(thetabar+d)。

这是条件命题。当前没有已核实的全邻域 L_i/epsilon_i，也没有证明 F32 autograd 输出等于这里的实数梯度。不能拿此式替代实际三端点或宣称全局收敛。

legacy 可继续使用固定计数代理，保留“未对 Hamilton 求精确导数”的事实；fine64 仍单独验实际 law。改连续反馈并不会消除所有离散分配风险。

## 7. 换局部基点不得扩大原总半径

新基底先投影保护 adapter_w、adapter_b、head0_w、head0_b，再计算当前 headroom 和 L2 dyadic scale；不能事后清零却沿用旧 G^T B。

取严格上界 s>=||thetabar-theta0||_2。只在存在正 rho_new 且
s+rho_new<=127/1024
时构造每列满足

||B_j||_2<=rho_new，
|B_ij|<=min(1,4-|thetabar_i|)。

由 ||c||_1<=1，名义方向满足 box4，且

||thetabar+Bc-theta0||_2<=s+rho_new<=127/1024。

若剩余半径不足，报告该构造没有方向；不放宽原 1/8 帽。受保护块是原字复制，不是加零更新。

F64 顺序组合、box 投影和 F32 RNE 的误差适用域须新核。仅在已验证逐坐标形成误差 <=eta 时，才可用

||theta_actual-theta0||_2
<=127/1024+sqrt(827123)(eta+2^-23)

作保守 bound。实际仍逐词重建并精确核平方范数 <=1/64。新 rho 过小、dyadic exponent 超原实现域或形成误差无证时均不可直接沿用旧数值引理。

## 8. 有限后继工作结构

下一科学合同应独立冻结，不能视本稿为启动授权。

A. 一次保留点代理与基底构造。固定 8 contexts、8 graphs、608 heads、48 原生 F32 VJP。完整保护投影、norm/scale、全 2304 G^T B、结构性零块及锚定状态检查。新增反馈 tensor 运算和反传成本必须计入；相同 forward 个数不等于相同耗时。原梯度文件不得改写。

B. 一次标准有界 LP。原 96 signed 行、48 基、L1、原单位 exact primal/weak-dual；数值最优不替代实际可行。现有 LP 接收逻辑可复用，但矩阵和系数必须新绑定。

C. 固定 lambda=1,1/2,1/4 的三个实际 F32 checkpoint，全部冻结后完整评估原 96 kappa、三 law、text/domain/actions、原 theta0 norm、H/S filter 与历史保留。无 thetaF 就不启动 mean/NDU 目标臂；不读取 heldout。

这是一轮有限恢复建议，没有共同可行点或收敛保证。通过数增多而最坏缺口更差时，仍按原排序保留旧点。后继也不能在局部基点变化后悄悄把原 reference/floor 替换成新的非退门。

## 9. 当前闭合和未闭合

静态已明确：当前质量尺度对齐；冻结反馈／分配代理有源身份；Delta Q=M+P、TV 界和预测残差恒等严格成立；量化界及新反馈链式项有明确条件；新基点可保守继承原总半径但不能免除实际门。

尚未闭合：新三端点完整独立接收与具体 M/P/R；每个失败位置的唯一因果归属；原 VJP/norm/Gram/方向来源完整独立重证；新代理实际有效性；三 law 共同 thetaF、后续公平目标臂、全局最优和基础 encoder 训练。

## 10. 原始来源

以下均为已正常完整读回的一方仓库原件。S6 是静态已交付接收器，不当作运行证据。

[S1] ROOT independent LP rational result：Git 701aa653574a4df0a765ae02cf5abfd095ca4841；receipt a4264ec45e10e81dd9b061858d7e606fed8bd023。
https://api.github.com/repos/TrillionniumFoundation/hepta-private-ci/git/blobs/701aa653574a4df0a765ae02cf5abfd095ca4841

[S2] actual endpoint RESULT：13998 B，SHA256 a13d06ed2f42c2836dfd3906d313ef2de19f7f25471c273ca039240bcd10ed73，Git 0ae2aea39f75bc56ca088e2317e69f01ca8d4890。正常原 terminal 734 B，Git 79d992a6a5f6581eb928dda372312637930f66f5；这里仍只引用 producer 保存事实。
https://api.github.com/repos/TrillionniumFoundation/hepta-private-ci/git/blobs/0ae2aea39f75bc56ca088e2317e69f01ca8d4890

[S3] restoration_proxy.py：10725 B，SHA256 717566bf458899c805c870b4544dcbc794eae70713e7d3bf3fbb15aa97ee5eaf，Git e2fe98c1f1bd987f744150571c7db139699da156。aligned_quality 25–37、quality_graph 40–142、native VJP 145–207。
https://api.github.com/repos/TrillionniumFoundation/hepta-private-ci/git/blobs/e2fe98c1f1bd987f744150571c7db139699da156

[S4] neural_media_codecs.py：11489 B，SHA256 628752ca394611eaa66ceaaf615e0a2ba61605734c5545368aead03af2353b36，Git 1e6ede5207f0a41ab642e5d551460e025e1b5f97。emit 155–184、feedback 239–250、quality 263–274。
https://api.github.com/repos/TrillionniumFoundation/hepta-private-ci/git/blobs/1e6ede5207f0a41ab642e5d551460e025e1b5f97

[S5] neural_media_model.py：42699 B，SHA256 4a171e8563d4b87ebf1557560a1a6c6b737e8ee1908a8d7685bb9f99c63d61f8，Git 281650ab9c84f747bf87d44b771c5837e12ae51b。initial/policy/head/advance 79–104；soft_feedback/soft_quality/旧 soft_partition 159–213。
https://api.github.com/repos/TrillionniumFoundation/hepta-private-ci/git/blobs/281650ab9c84f747bf87d44b771c5837e12ae51b

[S6] endpoint receiver 作者具体 DEL 7ed23142f29f78ac1a70ee4e547978b1f0611871；lp_model_data.py Git 512cf3b97f01a5d4bc225c9e30672b4d08213083；receive_lp_endpoints.py Git ae6e0d0bd263db04d7d4e247ad46b49ee7fe2026。独立静态 peer DEL 4e75d5693c1aa3ae896c9875aae6db63f2c2ad37，未当作实际接收。
https://api.github.com/repos/TrillionniumFoundation/hepta-private-ci/git/blobs/7ed23142f29f78ac1a70ee4e547978b1f0611871

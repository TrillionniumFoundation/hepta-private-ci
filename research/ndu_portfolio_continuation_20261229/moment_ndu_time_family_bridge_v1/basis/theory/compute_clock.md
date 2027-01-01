# NDU 输出组合中的计算时钟、风险敞口与实际控制量 V1

状态：SOURCE_ONLY_THEORY；本稿没有执行模型、候选、数值面板或改变现有目标。
源码观察固定于 06bd3a6b356f5027329b050ea0a1c2a24da4f2c6；本稿补充既有 Live Control V2 与 Dynamic Control Extension V1 的建模条件，不撤销其条件定理。

## 1. 必须分别命名的三种组合

用户提出的 encoder → forward output process 初值 → NDU 动态最优输出组合，可以形成明确的控制问题。
但计算资源份额、同时持有的输出风险敞口、终端输出混合权重，不是同一控制量：

| 符号 | 含义 | 典型可行集及实际影响 |
|---|---|---|
| \(\alpha_t\) | 模态/Cell 的计算服务份额或事件推进率 | 影响计算时钟、等待、可完成次数及实际消耗 |
| \(a_t\) | 当前离散操作或同批操作集合 | initialize/readout/advance/observe/stop 等真实 owner 入口 |
| \(w_T\) | 终端可交付候选的混合或选择 | 影响当时可见候选的终值与渲染费用 |
| \(\theta\) | 模型、Encoder、Decoder 或 critic 参数 | 当前运行固定；被批准的后继版本另行采用 |

Merton 的连续时间组织方式适合借鉴，但其扩散风险来自同时持有的资产敞口。
把“使用一半计算时间”直接替换为“一半扩散振幅”，会改变随机过程。
本稿分别推导两种合法模型；哪种适用由真实推进机制决定，不能由优化器偏好决定。

完整状态至少含 \(S=(z,H,P,B,C,D,O)\)：编码/生成状态、Cell 记忆、偏好状态、剩余资源、实际时钟、已交付结果和 owner 前沿。
初始 \(z_0=E_\theta(x,\mathrm{mask},\mathrm{timestamp})\) 不替代其余状态。
canonical DEVELOPMENT §7 和 NDU_FBSDE_SPEC 将 NDU subject 限于 System/Domain/Agent/Episode。
一个 Cell、一个 decoder 或一个分配向量不是新 NDU subject；本控制问题可作为固定 Episode 目标内的实现。[S1,S2]

## 2. 计算服务份额：生成元通常对份额线性

假设同一物理时间中，各受控计算通道有互相正交的噪声；允许非预见的有界服务份额 \(\alpha_m\ge0\)。
令服务时钟 \(A_m(t)=\int_0^t\alpha_m(s)\,ds\)。
对每单位服务时钟的漂移 \(b_m\)、扩散 \(\sigma_m\)，其物理时间表示是
\[
dS_t=b_0(S_t)\,dt+\sum_m\alpha_m(t)b_m(S_t)\,dt
+\sigma_0(S_t)\,dW_t^0+\sum_m\sqrt{\alpha_m(t)}\sigma_m(S_t)\,dW_t^m .
\]
这里 \(W^0,W^1,\ldots\) 互相独立；系数与控制满足所采用 SDE 的存在性条件。
这是一项明确模型假设。任意相关随机时钟、共享随机数或同步噪声不自动满足它。

对 \(v\in C^2\)，Itô 公式和正交二次变差给出
\[
\mathcal L^\alpha v=\mathcal L^0v+\sum_m\alpha_m\mathcal L^mv,\qquad
\mathcal L^mv=b_m\cdot\nabla v+\tfrac12\operatorname{tr}(\sigma_m\sigma_m^\top D^2v).
\]
证明要点是
\(d\langle\sqrt{\alpha_m}\sigma_m W^m\rangle
=\alpha_m\sigma_m\sigma_m^\top dt\)，不是 \(\alpha_m^2\sigma_m\sigma_m^\top dt\)。
正交通道的交叉二次变差为零。若实际系统具有公共驱动，应显式加入其协方差，不能继续使用这一消去。

对事件驱动 HCSN，同样可采用服务时钟下强度为 \(\nu_{mj}\) 的跳跃：
\[
\mathcal L^\alpha v=\mathcal L^0v+
\sum_m\alpha_m\!\left[
b_m\cdot\nabla v+
\tfrac12\operatorname{tr}(\sigma_m\sigma_m^\top D^2v)
+\sum_j\nu_{mj}\{v(R_{mj}(s))-v(s)\}\right].
\]
相应计数过程的物理强度为 \(\alpha_m\nu_{mj}\)。
对于有限状态、按当前控制固定的阶段生成元，这给出 \(Q(\alpha)=Q_0+\sum_m\alpha_mQ_m\)；
各 \(Q_m\) 是合法的相应跳跃生成元时，非负组合保持生成元条件。
首次穿越确定边界须另保留边界/reset 规则，不能凭此公式替换为任意 Poisson 事件。

更直接的有限步调度表示为：以概率 \(\alpha_m\) 选中一个服务模式，随后按该模式的后继核推进。
其一阶生成元仍是各模式生成元的凸组合；这不意味着任意有限步非线性递归效用也对 \(\alpha\) 线性。

## 3. 对 NDU 局部优化的影响

在动态规划、光滑性与相应 BSDE 条件成立时，考虑已声明的连续时间 driver
\[
f=r_0+\sum_m\alpha_m r_m-c_0-\sum_m\alpha_m c_m
-\rho V-\lambda\log\cosh V-\tfrac\gamma2\|Z\|^2 .
\]
对上一节的独立扩散实现，\(Z\) 在各通道上的坐标为
\(\sigma_0^\top\nabla V,\sqrt{\alpha_m}\sigma_m^\top\nabla V\)。
因此
\[
H(\alpha)=H_0+\sum_m\alpha_m A_m,\quad
A_m=\mathcal L^mV+r_m-c_m-\tfrac\gamma2\|\sigma_m^\top\nabla V\|^2 .
\]
公式中的 \(\mathcal L^m\) 可包含前节 jump 项；此处 driver 不额外依赖跳跃鞅敏感度。
若所选 jump utility driver 另依赖该敏感度，必须把其贡献一并推导。
二次 \(Z\) driver 的存在性/比较仍按其自身条件，不能由此局部代数推出。

若可行域只有闭 simplex \(\alpha\ge0,\sum_m\alpha_m=1\)，局部线性目标至少有一个纯模式最优点。
最大 \(A_m\) 唯一时该最优点唯一；分数相等时相应混合也最优。
再加线性预算约束时仍是多面体上的线性优化，最优极点可能含多个非零模式；
不能将这句话写成“任意预算下必然只选择一个模态”。

这也不意味着一个完整任务只生成一个模态。
价值梯度、未完成目标、当前状态和余量随过程改变，最优模式可在时间上切换。
终端效用可以要求图像和声音共同完成；动作空间、缺项损失及停止边界须实际包含这一需求。

可产生内点资源分配的机制包括非线性服务速率、吞吐拥塞、切换费用、并发约束或已经注册的严格凹即时收益。
例如事先属于目标的 \(-\tfrac12\alpha^\top K\alpha\)、\(K\succeq0\)，得到凹二次局部问题。
这里的 \(K\) 来自明确费用/收益曲率，不自动等于输出 covariance。
事先注册的熵项 \(-\tau\sum_m\alpha_m\log\alpha_m\)、\(\tau>0\)，在无其他约束的 simplex 上给出
\[
\alpha_m=\frac{\exp(A_m/\tau)}{\sum_j\exp(A_j/\tau)}.
\]
由拉格朗日一阶条件得到该式，严格凹性给唯一解。
为了得到平滑权重而临时加入这些项，会改变目标；当前 objective 不因此获得修改授权。

固定逻辑槽的 moment-NDU
\(h^{-1}(\mathbb EV-\beta(\sqrt{1+\operatorname{Var}V}-1)-c)\)
并非上述连续时间 driver 的自动等价离散化。
随机混合动作的后继方差还含动作之间的均值差；动作随机种子是否已观测也改变条件律。
当前有限求解器必须使用已注册完整算子，不能直接把本节线性 Hamiltonian 作为其实现。

## 4. 同时风险敞口：Merton 型二次项的准确来源

另一种模型是真的同时施加向量敞口 \(w\)：
\[
dS_t=(b_0+\sum_mw_mb_m)dt+
(\sigma_0+\sum_mw_m\sigma_m)dW_t .
\]
此处所有 \(\sigma_m\) 使用同一已约定 Brownian 坐标；协方差/相关性已经吸收进这些系数。
则 \(D(w)=\sigma_0+\sum_mw_m\sigma_m\) 的二次变差为 \(D(w)D(w)^\top dt\)。
令 \(p=\nabla V,H=D^2V\)，driver 的风险项为 \(-\gamma\|D(w)^\top p\|^2/2\)。
漂移、收益及费用对 \(w\) 线性时，组合部分为
\[
a^\top w-\tfrac12w^\top Rw,\qquad
R_{mn}=\gamma\langle\sigma_m^\top p,\sigma_n^\top p\rangle
-\operatorname{tr}(\sigma_m\sigma_n^\top H).
\]
\(\sigma_0\) 的交叉项进入 \(a\)，常数进入 \(H_0\)。
对称 Hessian 保证 \(R\) 对称。若 \(\gamma\ge0,H\preceq0\)，
对任意向量 \(u\)，令 \(D_u=\sum_mu_m\sigma_m\)，则
\[
u^\top Ru=\gamma\|D_u^\top p\|^2-\operatorname{tr}(D_uD_u^\top H)\ge0 .
\]
故这些是 \(R\succeq0\) 的充分条件；不是任意 HCSN 价值函数都满足的结论。
更一般情形应直接验证所用 \(R\) 的性质。已有 Live Control V2 的 KKT/内点式在其完整假设下继续适用。[T1]

终端把实际候选波形或像素线性组合可属于这个“权重”概念的静态版本；
它不等于在生成过程中给予对应模型同样比例的 GPU 时间。
文字、视频、音频的任意 raw 坐标也没有统一可相加的任务语义；具体 renderer 和评价合同不能省略。

## 5. HCSN 的物理时间不能被计算份额偷偷加速

新 four-phase stem 使用真实 F32 rate 和物理 elapsed：
\[
p^- = p\,T_r(\Delta t),\qquad
p_i^+=L_i(y)p_i^-/\sum_jL_j(y)p_j^- .
\]
源码采用 row-stochastic \(T\)，架构说明采用等价列向量生成元；接线须保持方向一致。[S3,S4]
该 phase rate 描述假定环境动力，不是电脑每秒能算几次。
暂停某模态计算并不会暂停外部隐状态；增加 GPU 也不会自动把环境 rate 乘以 \(\alpha_m\)。

若控制的是观察频率，应建立“环境仍按 \(Q\) 传播、观察到达由策略决定”的联合后继核。
若控制的是内部生成深度，才可根据实际 kernel 合同定义内部服务时钟。
leased stem 的 elapsed=0 仍可推进 renewal，clock-memory 的 ingest 则要求整数连续 tick；
这三种时钟语义必须保留，不得仅因均叫 HCSN 就使用一个 dt。[S4,S5]

精确离散 facts/program、后验、物理年龄及计算状态可以共同属于增广状态；
它们不必同速衰减，也不必具有同一个 Markov 近似。
当前公开 clock-memory ABI 是有限格点移位状态，153 次 owned 原结果不证明其是连续环境的充分统计量。[S5,S6]

## 6. 对当前实现的直接要求

1. owner 的实际动作目录仍为最高可执行边界；先按原 quote/phase/resource/deadline 排除不可行项。
2. Active owner V1 的单模型 next-generation 与全局 STOP 是受限动作族；原 owner 还允许的同批及子集停止不自动纳入。
3. 两笔 planning wait 的操作数、已提交 tariff、同一 Work、真实墙钟和失败后果分别记账；
   计算价格不是扩散率，已记录费用不是已经进入 NDU 递归的证明。
4. 立即 STOP 保留，比较它与付费规划必须从共同规划前状态开始；
   规划后 family gap 不覆盖此前决定是否规划的最优性。
5. provider 必须声明控制量属于何种动力学：离散动作、计算份额、真实风险敞口或终端混合；
   并冻结模型、联合后继律、时钟、费用、终值和可见信息。未知项保持未知。
6. HIA 可实现已定的整数/浮点核、完整缓冲及版本化算子；它不从语法或 native 成功中产生未知环境律、语义 Decoder 或收益。

这些要求可以落实于既有 objective、JointOwner、JointForward、Work 和 Cell 接口。
本稿不新建全局开发计划，不替换 owner，不增加第五类 NDU subject，也不把已验证有限组件升级为全模态完成。

## 7. 当前能提出的训练问题

先固定目标 \(J\)、输出质量观测、成本和 policy class。
模型/encoder/decoder 训练给出状态与转移/终值估计；critic 拟合对应同一控制量的递归价值。
actor 在真实合法目录中选动作；候选权重编辑或梯度更新均由后继评价/采用接口消费。
用“算力份额”数据拟合后，再按“振幅敞口”生成元求 actor，会形成模型错配，即使两个优化子问题各自精确求解也不能保证改进。

应分别验证动力学/时钟、数值误差、条件值包围、实际执行和独立未来净收益。
既有有限误差定理可在同一真实/近似算子满足其条件时使用；
改变生成元的差异必须进入模型误差，不能以 solver 残差接近零来抵消。[T1,T2]
这给原设想一条明确实施路线：编码保留决策信息 → 按真实服务机制建联合动力 →
在固定 NDU 目标下求继续/停止与资源控制 → 用实际独立结果校正模型与后继参数。

## 来源与固定身份

- [S1] docs/DEVELOPMENT.md，blob 3df6622d9c3bde55b1b1a30f861f78e6b66b3fad；canonical §7。
- [S2] docs/learning/NDU_FBSDE_SPEC.md，blob be04f02fbc5e509ef0076bce890f1584e7bd6d5d；§3、joint action/parameter control 与 §5。
- [S3] tools/hcsn/phase_type_stem_20270101/model.py，blob 1359527c40dabc4d2aab06b4dd2d1ff5e726154f；本稿作者完整只读335行。
- [S4] research/hcsn/20270101_phase_type_stem/ARCHITECTURE_ZH.md，blob 314d6b64e9e886af8d786c2705d132cae08c5471；完整只读303行。
- [S5] research/hcsn_clock_memory_native_20261231/ABI.md，blob 69607b6e8259bb19a010a394f3466db0af9f1fc2；完整只读119行。
- [S6] research/clock_memory_native_qualification_20261231/RESULT.json，blob 4ad23d4412e2ddf16a5516421bc68cbcce983737；ACCOUNTING.json，blob e986becc0e18939a980244699b2a9ac075a36599。此处仅复核公开原报告，不认领其运行或全ZIP验证。
- [T1] NDU Live Control / Training V2，blob 91e70d94333e8ba9f79320fca1adb7b163b7daba；独审 b93bdfb3cbd5fa4009ca5153c8bf46b0400280f5。
- [T2] NDU Dynamic Control Extension V1，blob 8ba724db1ad8637e1701da3142780fa46bd96d09；独审 f3253c2b77036535949163e504878a32faba1e4c。
- Merton, R. C. (1969), Lifetime Portfolio Selection under Uncertainty: The Continuous-Time Case, The Review of Economics and Statistics 51(3), 247–257, https://doi.org/10.2307/1926560。这里只借用控制结构，不宣称输出是可交易财富。

本文新增执行：model/provider/oracle/fixture/test/native/GPU/ref 均为0；元数据文本与Git blob保管不计为科学结果。

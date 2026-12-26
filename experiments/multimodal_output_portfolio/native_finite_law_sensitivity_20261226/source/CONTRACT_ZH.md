# 原生有限条件律 JVP/VJP V1：实现与接线合同

状态：新候选，仅源码准备；本稿不记录任何新 Rust 测试已通过。406 已发布 primal 与原 25 项结果保留。407 的完整 Fraction 理论/独立多项式验证是本片解析期望的来源。不存在生产采纳或新 RunStart/consumer。

## 1. 四个生产源码改动

新增 finite_law_sensitivity.rs 与其 tests；lib.rs 只登记模块及导出。covariance.rs 将原 solve_backward_regression 的同一实现内部返回已验 Cholesky 因子，原公开函数仍只返回同一 ZEstimate。原原子准入、weighted population 算式、协方差构造、条件数/特征值/残差门和 primal evidence digest 算式不改。原 weighted_conditional_moments.rs、conditional_moments.rs、profile、Q24 conversion 与全部消费者原字保留。

缓存因子是 crate-private，包含同一已验 factor、stored covariance、scale/time 和残差门。它通过真实 weighted primal 构造一次，随后 JVP/VJP 直接对该因子解线性系统；不把方向矩阵包装成虚假的 ConditionalMoments。为缓存增加至多 d² 的 stored-covariance clone；公开 primal 包装调用也会构造后丢弃此缓存。该内存开销需要如实计入，不能声称机器指令完全不变。原 primal 算术路径和 digest 不变。

## 2. 数值对象和真实映射

p_i=w_i/W, W=Σw_i>0；a_i=x_i−μ，b_i=y_i−ν；
C=Σp_i a_i a_iᵀ，B=Σp_i b_i a_iᵀ，Z=B C⁻¹。
p_i 是真实条件事件 law 的概率，不是四模态资源配置，也不是 actor 路由概率。source/conditioning digest 绑定原输入；公开 receipt/digest 不构成不可伪造认证。

复用原 profile 的 n≤512、d≤32、u≤8、有限有界样本、共同 conditioning/duration 和 scaled-mass 准入。C 必须经过原 Cholesky、条件数和 increment 特征值门；正质量支撑 n+ 至少 d+1 是必要条件，两个原子不能提供 d>1 满秩。此 API 不提供伪逆、ridge、支撑改变或 rank-changing 导数。

原最大权重缩放 m 只是防总质量溢出的数值表示。JVP 实现
dp_i=((dw_i/m)−p_i Σ_j dw_j/m)/(W/m)。
这里把当前 m 固定作为计算单位正是原始归一化映射的导数：若同时微分 m，分子/分母的 dm 项代数抵消，不能另加 max 选中分支项，也不能在并列最大值处声称法则不光滑。对 w_i=0，仅接受 dw_i=0 的固定支撑方向；dx_i/dy_i 仍须有限有界，零质量对它们的导数为零。VJP 返回的是该允许方向空间上的一个代表，不授权改变零质量支撑。

所有计算为普通 F64 的解析导数数值近似，不是 IEEE 指令/RN 的 AD，不是严格 outward 误差证书。原 normalized_weights 的舍入/normalization_residual 只作诊断，不能把它说成理想 raw law 的严格误差上界。正 raw mass 的缩放/归一化下溢由 primal 拒绝；非零 dw 在缩放时变零、非零 raw-weight cotangent 的复原变零也拒绝。其它乘加/抵消的舍入仍属于普通数值误差，未声称全部下溢都被检出。

## 3. JVP：同一 law，一次完整链

dμ=Σdp_i a_i+Σp_i dx_i，dν=Σdp_i b_i+Σp_i dy_i。
dC=Σdp_i a_i a_iᵀ+Σp_i(dx_i a_iᵀ+a_i dx_iᵀ)。
dB=Σdp_i b_i a_iᵀ+Σp_i(dy_i a_iᵀ+b_i dx_iᵀ)。
dZ=(dB−Z dC)C⁻¹。

均值项消失的理由为 Σp_i a_i=Σp_i b_i=0；不是把均值视作常量。矩阵 RHS 在原始 increment 单位下交给同一 Cholesky 因子。JVP 输出 dμ/dν/存储 dC 或 d(C/h)/raw dB/dZ；每个方向和返回均受有限数值/尺寸/幅度准入。

## 4. RatePerSecond、raw B 与共同 VJP

原 API 存储 Σ=C/h，但 cross_moment 始终保存 raw increment B。原 solver 在内部同时使用 covariance C/h 与 RHS B/h。这里的 cross_moment 种子也始终是 raw B 的种子，绝不能把 RHS B/h 的种子直接塞入同名字段。

令 t=1（Increment）或 h（Rate），种子为 (m̄,n̄,S̄,B̄,G)。K=G C⁻¹，
A=sym(S̄/t−ZᵀK)，D=B̄+K。
一次 law pullback 返回
p̄_i=a_iᵀA a_i+b_iᵀD a_i+m̄·a_i+n̄·b_i；
x̄_i=p_i(2A a_i+Dᵀb_i+m̄)；
ȳ_i=p_i(Da_i+n̄)；
w̄_i=(p̄_i−Σp_j p̄_j)/W。
raw-weight bar 按 /(W/m)/m 计算，避免构造可能溢出的 W。

Rate 下 dΣ=dC/h−C dh/h²，显式 h̄=−⟨S̄,C⟩/h²。Z 的显式 h 两项抵消，Z-only 种子得到 h̄=0；x(h)（例如 √h）、y(h)、w(h) 的来源链仍由调用方加一次。若调用方的种子实际针对 RHS R=B/h，必须在调用本 API 前转换 B̄=R̄/h，并在外部另加 h̄=−⟨R̄,B⟩/h²。本版本没有自动猜测该语义。

duration_seconds_direction 是针对连续实数时长的形式方向，不是对整数 duration_micros 转换函数求导，也不授权事后改变已冻结 clock。

## 5. 与 C0、费用和全局反向链

既有 C0 局部链提供 mean utility 与 Z 等 cotangents；在此 API 中把所有对应种子一次合并，而不是先对 Z 回传再把同一均值路径重复加入。Z/covariance/mean 的其它 consumer 可同样相加。上层 actor probability、kernel probability、状态/encoder、terminal/费用来源方向仍由真实调用图提供，不能从静态表自动推断。

例：隐式 (1+ρ)u+κu³=ν−A tanh²z，输出 Q=u−current_fee。current_fee 在反解外，其 bar 直接接回；child 自己的 fee 若包含在 y 中则走 dy。ρ/κ/A 的状态依赖及其它 path cotangents 按原全局图相加一次。局部 VJP 种子固定；这不是对 G 本身再求导的 Hessian API。Q24/RN/argmax/codec/整数调度不在本光滑合同里。

所有返回 posture 保持 DENY_ALL；不新增 RunStart、调度、artifact selection 或生产批准。没有共享神经 policy 全局最优声明。

## 6. 有界与失败合同

两个可设幅度界均有限正且≤10^12，分别限制输入方向/种子与输出/中间线性解；原 primal 的 profile 门保持。所有矩阵循环由原最大 n/d/u 有限控制。拒绝涵盖形状、NaN/Inf、超界、rank/条件数、固定支撑越界、关键 scaling underflow、非有限算术与原残差门。结果只能在全部门通过后返回；失败是这次数值方向未获准，不是原控制问题不可行。

封存的 10 新测试只验证此导数层；已有 25 项不重跑。测试完整 Result Debug 先写标准错误，再断言；独立 exact 期望来自已实际通过的 Fraction/多项式验证。全 workspace CI、完整 BLAS/环境误差证明和新模型数据均不在范围内。

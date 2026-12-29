# 原生显式加权条件律：增量实现合同

## 1. 解决的缺口与兼容范围

固定比较基线为研究提交 8f2b580047987cd78ae07906e10191863797acf0 与 main 55a5ac90006959b4e75610a5cd8814305b2b4076。现有 conditional_moments、covariance、covariance_profile、z_conversion、coefficient_profile 及 stochastic admission 全文一致；研究 lib.rs 另有 modality_portfolio 导出，补丁保留它们。

原 estimate_conditional_moments 是等权人口矩。枚举某事件的两条后继，不会自动把真实概率 p 输入这个 API。新增 estimate_finite_conditional_law_moments_v1 接受显式非负质量与现有 ConditionalMomentSampleV1，返回原 ConditionalMomentsV1 和独立数值来源收据。随后直接复用 solve_backward_regression 与 project_z_estimate_to_coefficient_q24。原等权 API、回归器、转换器、生产准入、RunStart 类型和实际消费者不改；没有新调度器、运行激活或证书授权。

新增私有模块与四个显式导出；未增加生产 Cargo 依赖或修改生产 Cargo.lock。验证用 Cargo projection 的 manifest/lock 仅是测试材料。

## 2. 精确数学语义与单位

输入原 F64 位值解释为实数 w_i、m_i、u_i。w_i>=0，W=sum w_i>0，q_i=w_i/W。质量允许未归一化；分母是总质量，绝不使用 n-1。

定义 mbar=sum q_i m_i，ubar=sum q_i u_i，
Sigma_inc=sum q_i(m_i-mbar)(m_i-mbar)^T，
B=sum q_i(u_i-ubar)(m_i-mbar)^T。
Increment profile 保存 Sigma_inc；RatePerSecond 保存 Sigma_inc/dt；B 总是增量单位。原回归器按约定恢复增量协方差后求 Z Sigma_inc=B。没有把两个支持点当成两个等权 iid 观测。

例如 w=(1,2,1)、m=(-1,0,2)、u=(1,0,4)，真实加权均值为1/4、5/4，Sigma=19/16、B=23/16，Z=23/19。等权原 API 得 Z=8/7。两点标量仿射关系是重要例外：即使改错两支权重，其割线斜率可能恰好不变；不能据此声称原均值、Sigma 和 B 正确。

对 p in (0,1)，xi-= -sqrt(p/(1-p))，xi+=sqrt((1-p)/p)，真实权重(1-p,p)给 E xi=0、E xi²=1。增量 sqrt(dt)xi 下 Sigma_inc=dt，B=sqrt(dt)*sqrt(p(1-p))*(u+-u-)，Z=B/dt。只有 dt=1 的专属规范才有 Sigma=1、Z=z；不推广到一般矩阵驱动或训练出的 ConditionalZHead。

## 3. 有界输入、失败与原权重

支持大小2..512；每原子完全沿用已准入 profile 的维度、样本幅度与时长限制。即使权重为0，也检查其有限值、维度、同一非零 conditioning digest 与同一时长。至少一个正质量；只有一个正质量或全相同驱动可生成退化矩，但会由原 full-rank regression 门拒绝，不伪造可逆性。

权重本身必须有限且非负，正负零均按零质量计算；原始有符号零位仍保存在law digest中。不接受 NaN、无穷、负权、全零。先除最大正质量，避免直接累加大权重溢出。原正权在缩放后变为0，或正缩放权在归一诊断后变为0，均拒绝 PositiveMassUnderflow，不截断或退款成零质量支持。

这两个显式拒绝不意味着所有F64运算都无下溢或无舍入。权重比值及后续乘加仍是普通F64计算；结果是上述原字实数法则的数值近似，不是其严格区间。normalization_residual也只是F64诊断，不能充当完整误差包络。

## 4. 算法与资源界

以首个正质量原子作均值锚，先补偿求和质量与相对锚的加权偏差，再进行中心化第二遍求和。协方差仅计算下三角并镜像，明确不依赖因消减导致的近似对称。

固定最大d=32、u=8、n=512时，均值、下三角协方差与交叉矩至多处理512*(32+8+528+256)=421888个带权项；此外只有有界的准入、归一与来源编码遍历。原字law编码至多约168KB，数值数组和诊断权重均有上述维度上限。无任意精度求解、迭代收敛或非有界搜索。

中心化/补偿求和有助减少消减，但不保证浮点协方差严格PSD或良态。沿用原Cholesky、特征值/条件估计、系数幅度和残差门；不新增逆矩阵、正则化、裁剪或静默降秩。

## 5. 误差与身份合同

所有输入质量、驱动、utility原字连同调用方source digest、profile、conditioning、duration和支持顺序进入新law digest；原moments.source_digest设置为这个组合身份。独立收据保留调用方source digest、正支持数、最大质量、缩放总质量、归一诊断、矩摘要和收据摘要。数值收据与已有回归/Q24收据均为DENY_ALL。

摘要绑定不等于来源认证。调用方仍必须验证概率来自真实target-free条件律、conditioning在事件前可见、数据/目标读取权限和当前artifact/profile身份。公开结构体本身不是不可伪造的owner。support_count及旧sample_count字段在这条路径只表示所供原子数，不能拿它作为iid样本量、有效样本量、置信区间或统计收敛证书。

设真实Sigma正定，近似矩与真实矩分别相差epsilon_Sigma、epsilon_B，且回归残差R=Zhat Sigmahat-Bhat。若独立已证明lambda_min(Sigma)>=mu>0，则
||Zhat-Z|| <= (||R||+epsilon_B+||Zhat|| epsilon_Sigma)/mu。
本实现不会凭普通F64残差自动制造epsilon或mu的实数认证。Q24已有转换只给从返回Zhat到固定点的规定舍入；它不覆盖未知的矩/校准误差。部署风险门继续使用既有独立校准与准入合同。

## 6. 固定功能核对与实际构建边界

八项新增核对覆盖非线性不等权闭式分数、非对称标准两点/时长单位、相关2D/双utility到原Q24、零质量验证和退化、总质量溢出保护及两种正质量表示丢失、非法域、来源与顺序绑定、512原子及大共同平移。闭式参考直接由数学常数给定，未调用同一估计器生成预期答案。非精确二进制情况使用预先声明普通F64容差；不称严格实数误差证明。

原数值链17个测试原字继承。实际最小构建包括固定提交的完整非测试 hepta-types 依赖闭包、五原模块与三原测试文件；并非完整 hepta-ndu/crate/Bazel/workspace CI。原生生产 consumer 保持未接入。所有开发构建失败、闭包修补、输出及最终源身份分别保留，不追认失败为通过。

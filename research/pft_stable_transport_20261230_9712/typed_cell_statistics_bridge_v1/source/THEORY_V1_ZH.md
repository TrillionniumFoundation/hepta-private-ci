# Cell 统计与解的两种类型契约：数学范围 V1

状态：源码准备与静态语法检查；新资格、实际数据、模型、云、生产 Cell 调用均未执行。本文是标准有限维线性代数的工程合同，不主张新数学发现。不修改既有 HIA、Cell、Pythia 求解或任何旧资格。

## 1. 共同身份和两种坐标轴

SharedBindings 包含 parent、graph、features、protection、objective、basis、variable_layout、variable_metric、residual_layout、residual_metric、batch_measure、units、storage、cost_contract、implementation 的非零 SHA-256 形式标识及正整数 version。它们是已准入语义的绑定，不是对实际模型、保护关系或安全授权的自动证明。

DataContext 绑定 shared-primal-coordinate、数据分片各自的有序 sample_ids、原始 A/r/Omega 内容摘要和一次共同先验。ParameterContext 绑定 shared-residual-coordinate、有序全参数轴、完整且互不重叠的参数块、各自原始 C/M 内容摘要和共同 b。两者的 context schema、Python 精确类型和 wire schema 不同；即便矩阵恰为相同形状，也不能互换。

数据节点可以有不同样本，但必须使用相同 primal 坐标、父、特征/保护规则、单位及目标定义；各块 Omega 是所声明全目标的分块权重。若实际全局 Omega 含未处理的跨数据块耦合，直接求和局部 normal statistics 不表达那个目标。参数节点可以有不同局部 C_i、M_i，但每个 C_i 的行都必须解释为同一个完整残差轴。

参数块在声明坐标中构成不重叠分区。若不同局部基底实际写同一物理权重，或者要使用物理 Frobenius metric 而基底存在交叉内积，则不能假设全局 M 是块对角；须另行处理交叉项或变更版本。本接口中的名称去重不证明物理布局无别名，admitted host 仍须核布局原文与真实映射。

## 2. 数据分片：共同 primal 的软目标

固定
\[
f(z)=\frac12\sum_i(A_i z-r_i)^\top\Omega_i(A_i z-r_i)
+\frac{\tau}{2}(z-z_0)^\top M(z-z_0),
\quad \Omega_i\succeq0,\ M\succeq0,\ \tau\ge0 .
\]

每个 DataNormalStat 的内容是
\[
H_i=A_i^\top\Omega_iA_i,\quad
h_i=A_i^\top\Omega_i r_i,\quad c_i=r_i^\top\Omega_i r_i.
\]
共同聚合是
\[
H=\sum_iH_i+\tau M,\quad h=\sum_i h_i+\tau Mz_0,\quad
c=\sum_i c_i+\tau z_0^\top Mz_0.
\]
实现没有“每片 regularizer”字段，合并时只加一次先验。解满足 Hz=h，目标值是
\[
f(z)=\tfrac12(z^\top Hz-2h^\top z+c).
\]

真实平方残差构造给出 H_i PSD 且 h_i 在 H_i 的像内。验证器等价检查 H_i PSD、H_i x=h_i 相容以及 c_i>=h_i^T x；这正是扩展 Gram [H_i,h_i;h_i^T,c_i] PSD 的条件。任取相容 x，其 h_i^T x 与选择无关。把这些项与 PSD 先验相加后，h 在 H 的像内，故存在 minimizer。

H 正定时 primal 唯一；奇异时本版本明确选 RREF 中所有非主元坐标为零。这个选择是规范坐标选择，不声称它是 Euclidean 或 M 最小范数解。verify_data_solution 重新计算所声明统计的参考解，核同一选择及原始 Hz=h。

“正规方程成立”不能改称“每个原始 A_i z=r_i”。资格的手算样例使用权重 1/3、目标 0/2、tau=2、M=1、z0=1；全局 z=4/3、目标值 5/3。每片重复加完整先验会得到不同问题。

## 3. 参数块：共同 dual 的硬端点

固定块对角 metric，各 M_i SPD，求
\[
\min_{v_1,\ldots,v_s}\frac12\sum_i v_i^\top M_i v_i,
\quad \sum_i C_i v_i=b .
\]
ParameterGramianStat 是
\[
G_i=C_i M_i^{-1} C_i^\top,\quad G=\sum_i G_i.
\]
G 的像等于合并观察算子 C=[C_1,...,C_s] 的像，因此可行条件是 b 属于 range(G)。取任一 G lambda=b 的解，
\[
v_i=M_i^{-1}C_i^\top\lambda .
\]
这些 v_i 给出唯一 primal 最小 metric 范数解。若 lambda 相差 Null(G) 中的向量，则所有 C_i^T lambda 的差均为零，故 primal 不变。实现依旧用 RREF free-zero 选一个共同 dual，不声称它是 Moore-Penrose dual。

局部能量与全局能量满足
\[
v_i^\top M_i v_i=\lambda^\top G_i\lambda,\qquad
\sum_i v_i^\top M_i v_i=b^\top\lambda .
\]
字段 energy 保存未乘 1/2 的平方 metric 范数。数据分片中的 objective_value 则保存完整软目标值，两个字段语义不能互换。

recover_parameter 先验证完整 roster 的共同解，再用原始局部 C/M 重算对应 G_i 并核其身份和数值。assemble_parameter 需要完整局部原算子与恢复记录，逐块重新验证后按不重叠参数轴拼接；只有端点贡献相加，不把参数块向量当成共享 primal 直接相加。它同时核全局原始端点 b 和 energy。这种中央参考验证不是低通信或高性能分布式实现。

最小反例：两块 C_1=C_2=M_1=M_2=1、b=1，共同 dual=1/2，合法恢复为(1/2,1/2)，总能量1/2。两个节点各自解完整目标得到(1,1)，端点变2。源码不提供“把局部 full-target 解相加”的 API；伪造成恢复记录也会在共同解/原算子复核处拒绝。

b=0、G=0 时零 dual/零更新合法；b 不在 range(G) 时失败。M_i 奇异不属于这个版本，直接拒绝，不暗中改用伪逆 metric。

## 4. 软问题与端点空间之间的明确转换

若完整 A、Omega、M 已知，Omega、M SPD、tau>0，令 S=A M^-1 A^T、e=r-Az0。则标准消元给出
\[
z_*=z_0+M^{-1}A^\top(\tau\Omega^{-1}+S)^{-1}e.
\]
因为
\[
(\tau M+A^\top\Omega A)M^{-1}A^\top
=A^\top\Omega(\tau\Omega^{-1}+S),
\]
该式满足 primal normal equation；其 SPD Hessian 保证唯一性。原始写入残差为
\[
r-Az_*=\tau\Omega^{-1}(\tau\Omega^{-1}+S)^{-1}e.
\]
因此正则化的软解不是硬端点 G-dagger b。tau 趋于零时，若要称硬写入极限，必须给出可达性和选择准则；在 e 属于 range(A)、M SPD 的固定有限维设定下，得到相对 z0 的最小 M 范数硬解。若不可达，不能把极限称为满足原端点。数值条件数、求逆与精度成本另外存在。

只有 data H/h（即使再给 c）不能恢复 endpoint-space S。A=(1,0)^T 或 A=(0,1)^T，r=(1,1)^T、Omega=I、M=1，都有 A^T A=1、A^T r=1、r^T r=2，但 A A^T 分别为 diag(1,0)、diag(0,1)。信息已经丢失。因此本版本无自动“数据统计转参数 Gramian”函数；转换需要额外完整算子/metric 身份和实际计算，不允许根据同形矩阵 cast。

## 5. 内容校验、来源与安全边界

两类原始 builder 使用精确 Fraction，计算并绑定有序原始数组摘要。verify_data_stat_source 和 verify_parameter_stat_source 允许 admitted host 独立回算真实统计。数值 PSD/相容性检查只能证明消息表达一个合法数学对象，不能证明 worker 真正从指定文件计算过它；摘要也不能证明这个因果事实。使用者须先核原始来源和这些数值等式，再保存统计摘要作为接收准入身份。

decode_stat 要求 expected_stat_digest，decode_context 要求 expected_context_digest。wire 是规范 ASCII JSON；拒绝重复 object key、float/nonfinite、未知字段、额外空白、截断、非约分有理数、负零等非规范整数拼写、异 family、错误 context/axis、错版本和超预算。整数计数拒绝 bool。完整重复 contribution 在批合并中拒绝，不自动幂等去重；消息的重发/撤销持久账本不在该契约内。

Python frozen dataclass 和 exact type 检查服务于正常同进程 API 使用，不是防任意内存篡改的安全沙箱。没有网络认证、签名、Cell owner 采用、生产写权或 HIA 执行。没有推断全模型可识别、无导数特征成本或任务收益。

## 6. 有限工作量与实际记账

固定上限：每个矩阵维度32、分片16、全参数轴512；每个 canonical Fraction 分子/分母4096 bits；单消息2 MiB。每个公共 operation 的 primitive arithmetic attempts<=1000000、validation checks<=2000000、hash input bytes<=32 MiB。每次 Fraction 算术先计 attempted，再执行并核结果位数，再计 completed；失败的 caller-owned trace 保留已发生工作和 CPU/wall。

这些是并存的拒绝上限，不保证所有满足尺寸上限的消息都能在算术/bit预算内完成。参考算法采用有界 Schur PSD 检查和精确 RREF，不是稀疏或最佳复杂度实现。源哈希、canonical 编码、decode、验证与重算都计入实际执行；verify / recovery 可能重复全局参考求解，不能将其当免费验证。系统级完整 child CPU/wall/RSS 由唯一资格 wrapper 单列。

本版本没有实际模型输入和候选。12组新资格仅在主线程完整审读、冻结和授权后执行一次；源码准备、AST 和字节保全不计为资格通过。

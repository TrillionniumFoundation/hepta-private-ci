# HIA Q32 真实闭环：误差、状态不变性与证据边界

## 本轮补足什么

先前在冻结输入上完成了 2,325 个位置的 HIA 原生资格核验。该证据不能说明当前原生输出已经反馈给下一轮实际 owner。此候选只补这个数据流缺口：两个持久 owner 在当前原生 Q32 状态计算梯度，逐 owner 量化后进入已发射的 HIA ELF，下一轮只使用真正返回的原生状态。独立 F64 对照也从零开始，逐轮在自己的当前状态计算梯度。

输入仍是原 [owner_run_v1](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/a92ce16dc689c258ac133fd0fa3972d415af0625/research/pft_boundary_solver_20261214/continuation_20261222/persistent_owner_0bf8_v1/colab_v1/owner_run_v1) 的原始字节；所有 SHA、Git blob 与路径在 REFERENCES.json。既有 [Q32 证明](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c365e1a1146d4351b277a94fdd358737f5c9aa10/research/pft_boundary_solver_20261214/continuation_20261222/persistent_owner_0bf8_v1/hia_merge_v1/fixedpoint_q32_v1/PROOF_ZH.md) 和 [原生归档](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/78bceadb35d9eb122f1a55439b78060c38c18c77/research/pft_boundary_solver_20261214/continuation_20261222/persistent_owner_0bf8_v1/hia_merge_v1/fixedpoint_q32_v1/native_correction_v2/run_v1) 是此前成果，本轮不重新宣称其算术资格为新增结果。

## 1. 保留原目标，明确有限概率表示

固定 μ=1、保护权重总量 γ=1/4、训练权重总量1、V=8、d=12、24轮、零初始化、设计 L=13/8、理想步长 α=8/13。原实现的每个 owner 返回数据项梯度；全局权重已在 shard 中，不重新归一化。HIA 只合并两个整数梯度并加一次 μB。

设保护目标向量为保存的二进制数 q_j，精确质量 m_j=Σ_c q_jc。原 owner 使用 p_j−q_j，而保存 KL 表达式 Σ_c q_jc(log q_jc−log p_jc) 的精确实数导数是 m_j p_j−q_j。因此当 m_j 不严格等于1时，两者存在一个很小但不能凭空删除的表示差异。本轮不改 q、权重、梯度或评价式。

原 p−q 梯度场与字面保存 KL 的梯度差为

\[
r_{\rm mass}(B)=\sum_j a_j(m_j-1)p_j(B)\phi_j^\top,
\qquad
\|r_{\rm mass}(B)\|_F\le
\sum_j a_j|m_j-1|\|\phi_j\|_2 ,
\]

因为概率向量的二范数至多1。验证器以 Fraction 精确计算质量与权重，再以整数平方根给出特征范数的有理上界。这个已知项可以单独认证；它不覆盖普通矩阵乘法、exp 或梯度求和误差。

softmax 协方差 C(p)=diag(p)−ppᵀ 满足 0≼C(p)≼I/2。对单位向量 v，分类变量 v_C 的方差不超过其范围平方的1/4，而 (max v−min v)²≤2||v||²，故该界成立。字面保存 KL 的 Hessian 因而满足

\[
I\preceq H(B)\preceq L_{\rm KL} I,\quad
L_{\rm KL}=1+\frac12\sum_i w_i\|\phi_i\|^2+
\frac12\sum_j a_jm_j\|\phi_j\|^2.
\]

原 p−q 场具有同样的界，只需将 m_j 换为1。两种上界都用保存数据的精确二进制有理数核验。设计 L 仍为13/8，不根据结果重调步长。为避免把浮点归一化后的特征范数误称精确≤1，实际合同直接检查 αL≤1+5/13；即 L≤9/4。此条件与 αμ=1−5/13 足以给两个实数梯度映射的二范数收缩因子5/13。它有充足余量容纳原特征表示的极小差异，但不是放宽或改变实验步长。

## 2. HIA 整数更新、安全性和实际迭代界

记 Q=2^32，S=2643056798，13S−8Q=6。每个 owner 的实际 F64 梯度独立按最近整数、平局取偶数映射成 G0,G1。转换后不裁剪、不平均。入口为

\[
B^+=B-\operatorname{trunc}_0(S(B+G_0+G_1)/Q).
\]

守卫是 |B|≤2Q、|Gi|≤Q、|G0+G1|≤5Q/4+2。主机在进入 i64 ABI 前检查，原生函数保留其已有内部守卫。无效哨兵是 −2^63，科学轨迹不允许出现哨兵。

令 A=B+G0+G1，则 |A|<4Q。HIA 按 |A|=uQ+r、0≤u≤3、0≤r<Q 分解。uS<3Q、rS<Q²=2^64，因此第二个乘积使用 u64，之后的商、恢复符号和最终减法均远离 i64 溢出。独立 Python oracle 故意使用完整任意精度乘积 S*abs(A)，不复用这个拆分。

实际状态界不假定所有迭代已靠近最优点。令 s=S/Q。向零截断误差绝对值小于1个整数单位，故

\[
|B^+|\le(1-s)|B|+s|G_0+G_1|+1.
\]

若 |B|≤2Q 且梯度守卫通过，则右侧≤2Q−s(3Q/4−2)+1<2Q。从零状态归纳，每个实际更新都留在原合同内。守卫失败即失败，不更改阈值。

每个坐标都会记录调用前的三个真实整数参数、调用后的真实返回、墙钟和CPU计时；实际返回先通过独立 bigint 核验，再写入下一状态。oracle 结果不驱动状态。所有96个坐标通过后才提交该轮；下轮 owner 请求摘要必须对应该原生状态除以 Q 的精确 F64 表示。

## 3. 同输入量化局部缺陷

将本轮实际 F64 梯度值视为精确二进制有理数 g0,g1，b=B/Q，Tq=b−α(b+g0+g1)，α=8/13。分别最近偶数量化误差至多1/(2Q)，|S/Q−α|=6/(13Q)，向零截断实数误差小于1/Q。由入口守卫，

\[
|b^+-Tq|\le s/Q+\frac{6}{13Q}(|b|+|g_0|+|g_1|)+1/Q<5/Q.
\]

验证器用 Fraction 核对每一个保存输入和真实返回的该缺陷。原生返回还必须逐坐标等于独立完整乘积 bigint oracle；量化值必须与独立 exact-ratio 最近偶数实现完全一致。

## 4. 两种不同的误差递推

**条件性数学结论。** 若真实目标梯度满足前述曲率界，且数值梯度的真实误差范数分别≤εq,t、εf,t，则

\[
D_{t+1}\le(5/13)D_t+\|\delta^q_t\|+\|\delta^f_t\|
+\alpha(\epsilon_{q,t}+\epsilon_{f,t}).
\]

概率质量表示误差是 ε 中可单独认证的部分；矩阵运算、exp 和求和的剩余误差没有通用认证界，故 ε 保留未知。NumPy 与 scalar 实现可能共享偏差，它们的差不能替代 ε。

**有限观察轨迹的严格代数包围。** 令 xt 为当前 Q32 实数状态、ft 为独立 F64 状态，并用保存的实际 F64 梯度定义

\[
T^q_t=x_t-\alpha(x_t+g_{0,t}+g_{1,t}),\qquad
T^f_t=f_t-\alpha(f_t+g_{f,t}),
\]
\[
\delta^q_t=x_{t+1}-T^q_t,\qquad \delta^f_t=f_{t+1}-T^f_t.
\]

实际 F64 步长与理想8/13的表示差异已包含在 δf。所有保存 F64 数值先转为精确二进制有理数。范数上下界 lo、hi 使用有理平方与96位二进制分母的整数平方根，随后再检查 lo²≤||z||²≤hi²。认证范围是有限数值的代数范数，不是 exp/BLAS 的精度。

取 q=5/13，令

\[
\rho_t=\max(0,\operatorname{hi}(T^q_t-T^f_t)
-q\,\operatorname{lo}(x_t-f_t)),
\]
\[
D_0=0,\qquad D_{t+1}=qD_t+\rho_t+
\operatorname{hi}(\delta^q_t)+\operatorname{hi}(\delta^f_t).
\]

由 ||Tq−Tf||≤q||x−f||+ρ 与三角不等式，逐轮得到 ||xt−ft||≤Dt。验证器还直接检查实际配对误差的有理平方≤Dt²。

ρ 只称“观察映射收缩超额上界”。它不是数学梯度误差，不证明理想映射全局收缩，不预测未来轨迹，也不替代 ε。每轮另报告实际观察映射是否满足 q 收缩的精确平方测试；失败时保留真实ρ，不能隐藏或删掉它。

## 5. 计数、验收与成本

冻结验收包括24次实际提交、2个真实 owner 启动、48次未缓存梯度、2,304次实际 HIA 调用与 bigint 对照、4,608次独立量化核验、零哨兵、所有守卫、逐轮有理缺陷和包围、相对独立 F64 最大坐标误差≤1e−7，以及两个真实终态的新算普通 F64 梯度范数≤1e−6。残差不会从旧轨迹复制，也不冒称严格实数梯度区间。NumPy/scalar差异阈值1e−12仅用于发现实现不一致。

主执行的 owner 共处理9,216行；独立 F64 对照24次全量梯度处理9,216行；两次终态梯度处理768行。随后保存结果验证另外计算48次 owner分片、24次F64全量、两次终态，共19,200行。验证计算也计费，它不调用HIA。模型forward、backward与Torch module调用均为0；目标是已归档小型凸fixture。

保存完整原生闭环墙钟、控制器CPU、回收owner CPU、启动/退出、owner compute、应用层传输字节、量化、逐FFI墙钟/CPU和bigint检查，以及独立F64、终态、存档、独立验证和外层进程成本。逐FFI包含ctypes与CPU计时器开销；观察日志写入计入完整闭环。

owner compute嵌套在回收child CPU中；FFI、量化等也嵌套在闭环成本内；外层wrapper包含子进程解释器和已回收owner。不能重复相加。旧emit/资格成本保留原归档，新输入/结果传输和控制面回执单列，未知总成本不写成零。独立scalar比较器与NumPy owner实现不同，不据此报告速度提升。

## 6. 证据边界

通过仅表明：固定小型目标、24步、精确输入身份下，已发射HIA整数合并真实参与当前状态反馈，并通过保存的算术与数值合同。它不单独证明F64原生能力、整个编译器精化、完整HIA原生训练、大模型效果、多主机去中心化共识或净速度提升。

冻结候选尚未执行科学计算；只有root提供冻结Git commit和明确GO后才运行。有限观察递推及概率质量梯度差公式已由另一理论代理只读审阅；审阅不是数值实验或运行结果。

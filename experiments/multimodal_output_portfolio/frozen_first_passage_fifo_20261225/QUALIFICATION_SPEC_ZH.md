# 固定系数首达/FIFO bridge：未执行的资格规格 v1

状态：source/protocol 设计，0 新科学运行。数学基准为同交接的 HCSN_FROZEN_FIRST_PASSAGE_FIFO_PROOF_ZH.md。原 hcsn_qvi.rs 身份固定 ff2a3a1c5882a8f931863ec4c6b67c8b066b6f0b / blob bf8a50aa595d30513303ee744c6fcbcf6ecc2890 / SHA256 540d06d0bb38d1e5bf8ffcbdc10fadfcfbf7c782286b5c060a03290372f15d00。

本规格可由独立只用标准库的 Python 参考实现落地。它不修改原 Rust API、HCSNQ001 shape、原 350/1024/Tree/Floor 资格或任何数据集。具体执行源、Python 二进制/标准库身份、完整参数清单、资源预算和 Git publication 必须在首次运行之前再冻结；当前不把本规格当已执行或已通过。

## 1. 科学对象与固定矩阵

单 cell 冻结参数：D=1/32，L=2，RESET=1/5，τ=1/10；ν 与 b 独立冻结。初始 active 与每次复位都使用同一个 B3 distribution，age 和 escape 初始为0。所有字面常数先用字符串构造 Fraction；不通过二进制 float 转入高精度。

固定 r∈{1,2,4,8}：
J=40r，δ=1/(20r)，h=1/(80r²)，正确N=8r²；另保留固定N=8的明确错误等待分支。状态维数表400/912/2320/6672与数学稿一致，不能复用旧binary envelope解释其变化。

固定参数：
- b∈{−9/20, −1/4, −19/80, −17/80, −1/20}；
- ν∈{−11/10, −1/2, 0, 1/10}；
- s∈{1/10, 1/2, 2}。

笛卡尔积为240个科学case。b=−19/80与−17/80故意覆盖不同B3 cell phase，并在部分细化层落到knot；不用看结果之后改变这些点。ν=0单独覆盖无漂移对称情况。

相同(r,ν)的P可以缓存，共16个；同(r,ν,s)的左、右backward解各一次，共48对/96个三对角RHS。case复用这些精确绑定的解不等于重算或跳过b相关导数。实际构造、求解、closed-form、deposition、finite-difference次数必须由程序计数，不把这些计划数直接写成实际计数。

## 2. 预先声明的数值层

精确层：Fraction 构造P、ℓ、B3多项式与导数、概率非负/守恒、整数FIFO索引。

超越函数层：Python标准库 Decimal，局部 context 固定 precision=90、ROUND_HALF_EVEN；q=exp(−sh)、s_h=(exp(sh)−1)/h，连续根/双曲函数与独立离散根都使用同一明示精度。没有安装第三方包或把NumPy/BLAS宿主悄悄替换进来。

两种独立求解路径：
A. 根据原源码的质量更新构造P，再组装 I−qP^T，用独立Thomas三对角消元求u0/uL；
B. 用二次特征方程、稳定两根及正文gamma端点恒等式求节点值。z_+=(B+sqrt(B²−4AC))/(2A)，z_-=2C/(B+sqrt(B²−4AC))，其中A=a+、B=a++a-+s_h、C=a-；λ=ln(z)/δ。不得由A路径的u拟合B路径系数。

对所有非零或小量使用
abs(a−b)/(1+abs(b))
记录 scaled error。数学定理不把Decimal的输出当exact实数或区间证明。残差须同时报告原值及除以(1−q)后的误差放大量；若未来要称严格计算机误差certificate，应另加有向舍入区间实现及独立资格。

本规格的参考资格不声称原Rust F64逐字等价，也不声称F64自动微分已验证。那需要独立的precision/调用合同，不能在本次报告里顺带推定。

## 3. 必须持久保存的主case结果

240行每行至少保存：
- id及全部有理参数原分子/分母；
- q、s_h、a±、κ∂、两个λ根和gamma；
- continuous H0、HL、∂bH0、∂bHL；
- 两独立路径的H0_h、HL_h和b导数；
- qN、实际Nh；
- 正确S_h,N、∂bS_h,N及连续Sτ、∂bSτ；
- 错误N8的S_bad和S0；
- 全部值误差/导数误差、r²scaled error及相邻层ratio（分母为0时为null并说明）；
- tridiagonal残差、row-sum放大量、minimum coefficient、probability checks；
- 原节点u0/uL及deposition权重/导数的可恢复文件SHA。

写出本case的原数值后再做检查。失败时先落FAILURE_CURRENT，含该行、实际数组、expected/actual、source及environment身份，再异常退出；不得只有泛化“assert failed”而丢失第一异常值。

## 4. 有意义的硬门

G1：16个精确P，所有元素非负；每列P加左右loss恰为1。对应严格a±>0、stay≥0。任何非法参数在求解/推进前拒绝。

G2：所有48对backward解的两条独立路径在全部J节点相符；threshold为scaled error≤1e−50。实际全部原节点/残差保留。二次根与内部方程、左右归一端点方程各保存原残差。此门只称90位参考数值一致，不把1e−50当连续离散化误差。

G3：240行沉积后的H0/HL及b导数，两路径scaled error≤1e−50；H0>0、HL>0、H0+HL<1。正确的数学对照是未条件化H0/HL，禁止再除splitting probability。

G4：B3 exact Fraction 独立矩检查。对每个r和t∈{0,1/8,1/4,1/2,3/4,7/8}，选j0=floor(J/4)、x=(j0+t+1/2)δ，共24个case。逐项检查0/1/2/3阶矩与其导数矩恰为正文(23)/(24)，并验证knot相邻分段的值/一阶导相合。支持不得截断/重归一成另一个形状。

G5：b导数不以有限差分定义。主值用d_b的精确多项式导数；在3个严格内部b（−1/4、−19/80、−17/80）×4ν×3s×4r的144个case，额外用Decimal90的固定ε=1e−16中心差分作独立诊断，scaled threshold1e−24。对H和S各比较一次，保留两侧全部值；端点b不做越出原状态合同的中心差分。knot处B3为C²，本规格不因落knot而跳过case。若此门失败，保留首次结果并定位；不能事后放宽ε/阈值或丢case。

G6：FIFO独立单位脉冲。对N=8,32,128,512，直接在固定事件时刻m=3的age[N−1]注入1，未来逐步仅用队列规则追踪，首次/唯一release必须在m+N，下一active step才可能产生新事件。保留每一步queue稀疏位置/总质量。不得把输出事件和release的时间坐标混为同一列。

G7：独立完整one-cell block resolvent交叉核对。固定r=1、b=−1/4、ν=−1/2，s取三个固定值；从原更新规则构造49个概率状态（40active+8age+1escape）的T。另用普通高精度消元解(I−qT)体系，实际spike输出为q·ell_full^T(I−qT)^−1 initial。与H_h/(1−q^8H_h)比较，threshold1e−50。这一独立block求解只限3个固定case，不为大r隐式增加密集矩阵资源。

G8：拒绝/错误控制。保留明确命名的以下负例，不改正例源：
- 缺少前置q会把first-hit时间提前一步；
- q^(N−1)或q^(N+1)与G6的原索引不符；
- ν或h使transition负、b使B3支持碰/越边界、s≤0进入未准入profile，均应先拒绝；
- 只把κ∂从2D/δ²改为D/δ²会引入端点O(δ)项，不能冒称原核；
- 节点误差e_j=δ²(−1)^j在j0偶数、t=1/4产生−3δ/4的deposition导数误差，证明仅nodal sup二阶不够。

确切拒绝case和其期望字段应在实现源码中逐项列出再冻结；当前不得预报一个已执行拒绝计数。

## 5. 收敛和AGE错误的报告规则

理论阶数由完整证明给出，不依靠从四个r拟合回归。四网格必须全部报告，允许leading coefficient为0或误差非单调，不以“每行恰好4倍”作为人为通过门。

可额外按正文(32)计算显式leading coefficientG，报告
(H_h−H)/δ²−G与导数对应残差；不得用观测到的细网格误差反拟合G作为所谓独立oracle。

错误N8分支须同时显示：
- τ_r=τ/r²；
- S_bad→S0；
- S0−Sτ的严格正闭式；
- S_bad−Sτ未消失的真实误差表。
不把“它二阶收敛到S0”写成正确物理等待模型的成功。该负分支与正常N=8r²结果分别标识，所有费用仍计入本次实际工作。

## 6. 保全、运行与发布边界

实现拆成可审小文件：fixed_operator.py（系数/P/FIFO）、b3_exact.py、continuous_reference.py、tridiagonal_reference.py、mode_reference.py、verify_first_passage_bridge.py、PROTOCOL.json、SOURCE_MANIFEST.json。mode与tridiagonal不共享解值，只有固定参数/公共Decimal context可共享。

源码/协议/真实环境/输入清单先完整审读、Git固定、随后一次首次资格。科学脚本不需要网络、不读自然媒体或benchmark、不调HIA、不载模型/权重。当前没有申请CPU、没有实际时间估计或运行承诺；资源预算须在首次执行前按明确正常入口冻结，不能沿用旧full400训练资源身份。

保留外层start/status/read原件、stdout/stderr、环境/CPU/thread、每阶段monotonic耗时与计数、全部case原数据/矩阵/元数据、失败前缀。最终原包manifest逐bytes/SHA/CRC，source与输出身份分离。unknown只观察原job，不重投新key；known failure保存终态后再提明示修订。报告不称训练完成、全模型收敛、HIA浮点已接通或实际性能提升。

当前全部是未执行规格。原400维模型与此前所有已通过资格不变。

# 2241 固定标签的必要条件诊断：单次 Phase-I LP 与精确球分离

## 起点与范围

联合 Q147 的原唯一 SLSQP 在 hard180CPU 处终止，没有返回端点或乘子。这个负结果保持不变。本协议是一个独立的必要条件诊断，使用同一2241状态、相同固定BP4的B49/body、相同20个动作改变和原完整196头相对R的L2≤4预算。它不生成权重、训练模型、调用Actor或修改policy；也不延长或重启原SLSQP。

此前17世界的抽象SQ策略和另外111世界BP4保护、旧161的π*保护已经冻结。一次诊断只判断这些固定标签能否被共同Q147实现；即使证明不可行，也不能推断其它共同safe动作选择、B/body编辑或根价值修复不可行。

## 必要线性外松弛

令p是BP4 Q147，r是R Q147，x=q32−r，固定B距离从原R预算扣除后ρ²=16−||B_BP4−B_R||²。每一比较有A行、原Actor分数差g，m∈{1,2}条可编辑行；h含bias1。

原Actor已资格验证的误差合同给出必要条件：

`A x ≥ c = A(p−r) − g − γ100 (S_old + S_R + sqrt_upper(ρ² m ||h||²))`。

其中S_old和S_R分别为参与比较的|h|加权BP4/R绝对权重和。该式直接针对最终存储F32字，不增加cast reserve；全部正semantic/numerical margin删除，严格first-tie约束放松为非严格。因此它包含原F32可行集，而不是另一个更严的修复内域。固定终端比较仍按原真实字和first-argmax规则核对。

所有平方根通过整数isqrt在2^-80有理网格上向外取界，输入浮点字用Fraction.from_float逐字解码。原H49幅度≤1，最小原始二进制幂−69；F32×H精确网格至少2^-218，49项和小于2^134。因此在原已资格49项head算术合同下，相关非零量不进入FP64 subnormal或溢出。此处没有重新宣称本地LP平台与原Actor数值等价。

## 唯一近似LP

`min e`，约束 `A x + e ≥ c`、`e≥0`、每个x_j∈[−ρ_box,+ρ_box]。ρ_box是向外F64取整的ρ上界，因此box包含原球。c近似矩阵的RHS按Fraction逐行向下F64取整，保持必要松弛方向；A元素就是原binary64 H字。

使用一次SciPy linprog(method='highs-ds')，148变量、5632行、294个displacement box边界，time_limit30s、maxiter100000、threads1、parallelFalse、random_seed0；primal/dual tolerance均固定1e−7、presolveTrue、steepest-devex。库可能给出options转交的warning，原文保全。没有第二求解器、动态换策略、候选参数保存、容差续跑或按结果调预算。

LP在新的显式local Python/NumPy/SciPy/HiGHS二进制profile执行。选择该平台是因原完整输入已逐字恢复本地，避免设备传输；它只产生一个供精确证明检查的乘子向量。不得将LP成功、phase-I目标值或近似残差直接当不可行证明。

## 唯一精确证书检查

只从该次返回的inequality marginals构造λ_i=max(0,−marginal_i)，非有限项归零，schema不符则整个向量归零。用唯一正最大值归一；没有重新优化λ或挑选多组支持。

用全部相同原Fraction系数重建 n=Aᵀλ、B=λᵀc。由于任意原可行x满足n·x≥B而||x||₂≤ρ，若 `B − sqrt_upper(ρ² ||n||²) > 0`，即得严格有理数分离证书。该证书只依赖λ≥0和真实原球支撑上界；不需要LP达到最优，也不依赖其box边界对偶项或成功标志。否则结果为未判定，绝不标成可行。

若缺乘子或预算耗尽则失败封存。证书包含完整正支持、精确权重、n、B、norm²、ρ²、向外球支撑和严格分离量，便于独立逐Fraction复核。它限定当前标签/H/B/原半径，不能推广到所有修复方法。

## 成本与冻结

最多1 LP、0Actor/head/native/DP/backward/新世界/新权重。真实编译5632行、保存1794固定比较；精确证书最多5632正支持，所有成本单列。worker单CPU0、hard60CPU/75wall/512MiB；supervisor90wall、独立CPU10timer，worker输出单文件≤16MiB。执行前可用空间≥32MiB。任何failure原件保留，不自动重跑。源码、协议、numericprofile、全部输入SHA在launch前冻结；执行前后复核输入和profile。

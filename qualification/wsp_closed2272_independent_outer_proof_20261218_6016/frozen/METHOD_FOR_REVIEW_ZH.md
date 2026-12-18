# 新2272独立必要外域诊断：不重启QP，不选择模型

## 新版本的原因

原协议7761ebb9…3e692已经唯一运行，完整模型资格通过，HiGHS QP真实返回kError/kSolveError；没有value-valid或dual-valid终点，checkpoint和旧条件LP均0。原协议禁止技术失败自动转LP，该约束已经遵守。本封套是root在保全原件之后明确提出的独立诊断，不是追认原条件分支，也不是同身份重新执行QP。

当前primary runtime的只读metadata检查没有发现Clarabel、OSQP、CVXPY、CVXOPT或独立highspy。没有安装新包。原HiGHS-ds/SciPy LP接口曾用于旧问题并得到独立复核的精确证书；这不保证新问题成功。此轮只查询新2272目标是否被一个严格必要条件排除，不构造候选。

一次已完成的保存矩阵诊断发现：5714个原比较行具有2984种精确A方向，1365个同A组含2730条冗余行；没有相反A组或二行直接矛盾。数值SVD得到rank147、σmax≈159.753、σmin≈0.06103、condition≈2617.49。这些是结构与浮点诊断，既不确定原QP错误根因，也不证明可行。本轮仍使用全部5714行，不借诊断删目标、改margin、选参数或改输入。

## 数学对象不变

固定原2272个状态、21个动作改变、实际F32 BP4/R参数、H49、mask、Belief/body及固定终端输出。逐字复用上轮全部14份物理/标签/身份输入。完整196维头到R的L2预算仍≤4。

令p为BP4 Q147，r为R Q147，ρ²=16−||B_BP4−B_R||²。对赢家w及合法竞争者u，保存分数差g，稀疏行A，x=q32−r，m为该行包含的可编辑动作数。S_old为原p在这些动作上的Σ|H p|，S_R为r的相应量，γ100=100/(2^53−100)。

每个合法原F32解决方案必须满足

Ax ≥ c = A(p−r) − g − γ100(S_old+S_R+sqrt_upper(ρ²·m·||H||²))。

这里去掉全部2^-15/2^-40/2^-42正margin，也没有cast项，因为变量已经是持久化F32词。严格first-legal比较放松为弱比较。因此它是必要外域，不是另一个更宽的验收门。固定终端1814个比较仍按保存F64字的strict/weak关系直接核对。

最小H原始幂−69及有限F32网格共同排除本head数学域非零F64下溢，49·maxF32<2^134排除溢出；γ100及固定终端消去仍绑定原Actor源/数字资格。本地数值LP不是原Actor平台迁移。

## 唯一数值调用及精确证书

显式调用一次scipy.optimize.linprog(method='highs-ds')，只求Phase-I辅助问题：min e≥0，Ax+e≥c，x每个坐标位于包含原球的[−ρ_upper,ρ_upper]。共有148个数值变量、5714行、294个对称坐标界和e的下界。RHS向下舍入、box向上舍入到F64；A的原F64非零系数不变。

参数与之前已审LP相同：time_limit30秒、maxiter100000、presolve=true、threads1、parallel=false（已安装SciPy wrapper将其转换为off）、random_seed0、primal/dual tolerance1e-7、steepest-devex。没有LP primal作为初始化、替代Q点或第二候选，实际目标L2最小化仍未解决。

返回后只将ineqlin.marginals有限负值取反为非负λ，其余置零，按正最大值归一。用原Fraction和原H重新计算n=Aᵀλ、B=λᵀc。仅当

B − sqrt_upper(ρ²||n||²) > 0

才证明当前固定2272标签/H/B/原R4下的实际F32参数无解。LP成功、正Phase-I objective或浮点残差都不是不可行证书。证书非正、缺乘子或技术失败仅记录未判定；不改目标、不重跑，不把失败当成原根目标整体不可修复。

## 执行与来源门

worker在调用LP前验证上轮QP原RESULT、完整termination、实际exit1回执、模型读回和原协议；确认原QPrun1、旧LP0、checkpoint0、无valid primal/dual。这个新诊断必须另获root/peer审阅，使用新的create-only execution root和协议；原所有失败文件不变。

一个worker硬CPU60秒、wall75秒、AS512MiB、单文件16MiB、CPU affinity[0]；父进程CPU计时器10秒、独立硬CPU70秒、wall90秒。父pins读取后开始计时；child清除继承的计时器并安装自身限制。启动前32MiB空间门保持。

显式新LP最多1次；新QP、Actor、head前向、value/Boolean DP、梯度、native、checkpoint、新世界、新entropy和新策略选择均0。该诊断不会调用旧QP，也不会自动安装外部solver。所有结果与真实CPU/墙钟/RSS、原始marginals和精确证书保全后交root独立复核。

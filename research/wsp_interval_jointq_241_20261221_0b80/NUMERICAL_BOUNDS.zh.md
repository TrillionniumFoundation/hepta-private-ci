# 区间前向和 legacy word 的数值包络

本文定义执行前证书；它不把 source inspection 当作任意 GPU 内核的形式验证。固定实现为 NumPy binary64，round-to-nearest ties-to-even，非负点积，结构零可精确保持，所有非零中间运算正常数，无溢出。运行时要核实际数值环境和下述包络前提，失败即拒绝候选，不放宽界。

## 1. 保守 decoder 参数域

δ=.005、n=32 的零错误单侧界由精确有理数二分向上取 u。`(1-u)^32 <= .005` 已有归档证据。两个实际 decoder 错误率分别落在 [0,u] 时，C 行和为一；每个 sensing likelihood 是 N(r)C 的非负仿射函数，最小/最大都能由 e0/e1 的四个角点包住。r 是原 public 的确切 F64 字，1-r 在 r∈[.5,1] 下为精确减法。区间算法用 Fraction 计算四角，再向外变为 F64，故不依赖四角浮点近似。

## 2. proper transition reference

存储 table 行并非精确和为 1。以每个 F64 字对应的分数 T_ij，定义 P_ij=T_ij/sum_j T_ij。每个 P 的下上界由 Fraction 与 F64 比较，并必要时 nextafter 获得。所有行和在 [.5,2]，条目非负且有限，具体 checkpoint 最小正值、行和边界都记录；证书未把该 proper reference 偷换成原 raw-word law。

未归一化 forward 是每次线性正变换后按已完成观测乘一个非负 likelihood。因所有运算单调，逐项下、上端点分别给出真实 mass 的下、上界，尽管共享参数相关性被放松。该放松影响紧度，不影响包含。终点把符号正/非正的四个质量界代入 L=Nlo/(Nlo+Mhi)、U=Nhi/(Nhi+Mlo)，用 Fraction 精确求比；零分母给保守 0 或 1。

## 3. 反推浮点 dot，不能乘错方向

记 ε=2^-53。对至多 33 项的正点积，不论正项串行或树状加法，沿任一路径的乘法加法舍入次数都不超过 66。合同内有

`(1-ε)^66 * exact <= fl(dot) <= (1+ε)^66 * exact`。

因此正确反推为

`exact >= fl(dot)/(1+ε)^66`，`exact <= fl(dot)/(1-ε)^66`。

实现先把上分母向上变为 binary64、下分母向下变为 binary64，再做除法并 nextafter 向外补足本次除法误差。`dot_bound` 和 `sum_bound` 都按此方向；sum 采用相同 66 界是额外保守。观测逐项乘法直接 nextafter 向外。若返回 raw=0，先前的 normal-or-zero 证明确保这是结构零；此时上下都保留精确零，不造 subnormal 伪质量。只覆盖至多该正归约次数和 binary64 的实现，不覆盖 TF32、FTZ 或任意不同算法。

## 4. normal-or-zero 与上溢前提

任务最多 6 次 transition、3 个已完成观测：初始 read budget=3，READ 每次减一，REPAIR 不恢复 budget，pending 完成仅一次且绝不超出 tick。初始正原子为 1/2。设 τ 为所有使用矩阵端点的最小正值、c 为使用 likelihood 端点的最小正值。未归一化区间运算中每条非零乘积路径至多含 6 个 transition 和 3 个 likelihood，均无消减。对原 nominal raw 运算，r 的混合不能将 likelihood 减到 checkpoint confusion 最小正值之下。

代码检查 `τ^6*c^3/2^128 > 2^-1022`。这里 2^128 是统一向下余量：每次浮点正归约的相对误差因子远大于 1/2；6 次 raw transition 的行质量上界 2，加上观测乘法后，任一 normalization 分母可保守界在 2^8 内；最多 3 次 normalization 只用去 24 个二进制指数。原 nominal 操作和区间实现的 outward nextafter、除法及分母包络都纳入每条正路径最多 4096 个局部舍入/向外步的粗计数。每步采用不小于 1-4ε 的余量（nextafter 在 normal 区域最多约 2ε；组合除法额外分配步数）；由 Bernoulli 不等式，`(1-4ε)^4096 >= 1-16384ε > 1/2`。分母归一化的最多三次 2^8 另计，不能把它们当纯舍入。128 超过这些总损失。每个实际正乘法因子下界、raw row 质量和正常数界必须在正式运行前保存，且证明对固定 checkpoint 的最小正值不超过 1 的实际条件适用。若输入不满足，不适用本证书。

对应上界：raw 非负行质量至多 2，归一化后总质量至多 2，至多 6 步传播使总质量远小于 2^32；观测 likelihood ≤1，端点舍入仍不足使该粗界失效。所有乘法与正部分和均小于 2^32，所以远离 overflow。proper 区间同理。参数域和 finite dtype 检查不替代这些界。

## 5. legacy bank/oracle word 的数值保护

physical 区间定义于 P 的 proper law，而旧 Actor/Oracle 使用原 T 字、只在观察后归一化，最终 positive sum 不再次归一化。为保护旧 finite-word 比较，另跟踪一次 raw pipeline 的 componentwise 舍入相对因子 [l,h]，起始 [1,1]。

- 每个正 transition dot：l乘(1-ε)^66，h乘(1+ε)^66。
- 每个已完成观察：包括 2 项 emission dot 和 mass multiply，l乘(1-ε)^5，h乘(1+ε)^5。
- normalization 的 positive sum 采用 33 次界、除法再一次：新 l=l_old(1-ε)/(h_old(1+ε)^33)，新 h=h_old(1+ε)/(l_old(1-ε)^33)。左右必须用同时更新前的值。
- 最后 positive sum：再乘 (1±ε)^33。

每次 l 向下、h 向上投影到分母 2^128 的有理格点，故封套只扩不缩。若保存 bank 字 b 和另一符合相同合同的 Oracle 字 b' 都包在同一个 exact raw pipeline 上，则 `b*l/h <= b' <= b*h/l`。该关系同时计入两个 producer 的舍入；不是只把一个 epsilon 加到 b 上。结果再按明确 posterior 域 [0,1] 截取，并与 physical 区间取凸包。输入字超域则报错，不能先 clip 掩盖问题。

原 checked reduction 的 Actor 和 Oracle 都是六步 raw T + 在相同 completed history tick 乘 N(r)C/归一化，最终取正质量；当前 state.tick 只决定哪一步转入无未来观测 forecast，不改变这条已完成历史条件链。bank[7] 与 Oracle.posterior 在此意义下共享 exact pipeline。source 与 actual word identity 分别保留。

## 6. 标签切换的充分条件与价格

父策略已提交 0 时，真实标签 1 概率为 p，改提交 1 的收益差为 4p-2；L>1/2 给严格正下界 4L-2。反向是 2-4p，U<1/2 给严格正下界 2-4U。A 不改变任何 continuation 或终止时刻，因此父 root 占用率直接给总改进加权和；证书只在合法两终点下使用。

如每个决策都收额外价格 c，根净增益需扣 c×原决策调用次数，即使该路径最终没有标签修改。若仅真正执行证书时收费，应扣对应 terminal certificate 调用率。world-specific 编译的冷准备价格还要另加。不能用正毛收益代表 NDU 净收益，更不能对零毛收益 root 声称容忍任意正价格。

条件覆盖是同分布 frozen decoder 加存储 dynamics。独立真值 transition 不在校准集合内，所以双 law 的实测可能拒绝 robust_A，这不会被改写为同模型定理失效或被用来后验调阈值。

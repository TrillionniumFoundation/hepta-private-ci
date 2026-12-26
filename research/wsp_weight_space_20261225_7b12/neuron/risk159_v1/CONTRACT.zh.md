# 真实177开发世界的费用增强风险控制合同

本阶段落实 Dec21 `wsp_head196_risk_structure` 已有 A/ρ/U0 与一致 Continuation 推导。它增加状态与输出控制能力，不是原 Q147 纯编辑。只用旧177开发世界；新256确认不得用于拟合、选参或预算修改。

## 概率、费用与单位

γ=1/4，α=19/20，λ=γ/(1−α)=5；每次决策成本 c=1/100，包括 STOP 和提交。η 唯一取原 E6 的177世界等权 learned 混合损失分布左 VaR95，精确值和来源 PMF 摘要在准备回执固定。teacher 只消费 learned 概率与 posterior；independent 仅在两个参数候选封存后评价。

f 从根0起，精确累加原图保存 binary64 edge-fee 字的有理解释。增强状态为(原完整state索引,f)，传播全部合法形式边，包括 learned 零概率边，不以父支撑代替全支持。保存 charges 不能恢复 f 时保留额外费用记忆。

资格域 f∈[0,2]、η∈[−1,3]、p∈[0,1]、0≤tick≤6，界外拒绝，不clip或临时扩界。实际λ固定5；原生算子可单独做0≤λ≤5的数学资格。每个继续动作 tick 加1，tick6只留终点，因此至多6个继续决策加1个终点决策。费用界由原 successor 顺序及每world全部公开价格的保守浮点上界检查，并以实际全支持规范f再次核验；不从deadline单独推导价格界。

令 h−=(f−1−η)+，h0=(f−η)+，h+=(f+1−η)+；A=1+λ(h+−h−)/2，ρ=λ[(h−+h+)/2−h0]，κ=ρ/A，U0_base=−f−λh0。A∈[1,6]，0≤κ≤5/7。正部包含端点0，p=0/1合法。

含本次调用的 STOP 值是 U0_base−c；PUT/CALL 是 U(R)=R−λ(−R−η)+ 的实际二元支付条件期望再减c。减去STOP并除以A后，STOP=0、PUT=−(2p−1)−κ、CALL=+(2p−1)−κ。

一致 continuation Ua=−c+ΣP Vnext，其目标 q_a=(ΣP Vnext−U0_base)/A。本次c在相对STOP时抵消，后继V包含未来调用成本。该输出已经归一化，不得再减c或除A。原六动作mask、严格大于才替换、最小索引tie；STOP优先于零分终点。

## 全局不变量

Fη(π)=E[R−5(−R−η)+−cN]−γη≤J(π)，J=E[R]−γCVaR95(−R)−cE[N]。η为E6 pooled VaR，故 Fη(E6)=J(E6)。费用增强精确 learned teacher 最大化固定η支撑目标，因而 J(teacher)≥Fη(teacher)≥J(E6)。范围仅old177、learned、完整有限策略类；不是全η最优或mean/risk/calls三硬预算保证。

## 实际159参数域与对照

Φ=[H48,1,f,(6−tick)/6,κ,A]，三个Q各53个残差参数。forward为已通过原Actor全字节资格的q0加δ_a·Φ。δ全零走原q0复制分支，保持signed-zero原字；实数等价于扩展权重θ0+δ，浮点执行明确采用残差合同。

原Belief49、编码器与核心不变。用于行动的analytic posterior是独立干预。固定7标签：E6、analytic-belief-only、terminal-only-parent-belief、analytic-plus-terminal-only、exact-consistent-teacher、direct159、Adam159。局部干预保留q0；direct与Adam使用完全相同analytic+terminal decoder。

损失是所有合法continuation行的加权平方误差加2^-16||δ||²；每world总权1/177，world内每个(增强state,合法continuation action)等权。target减实际q0后编译为3个53维Gram/RHS。直接解δ_a(μ)=(G_a+μI)^−1B_a，共同μ约束联合球。Adam同Gram/RHS/ridge/球/零初始化，固定4096步、lr=.01、β=.9/.999、eps=1e−8。半径708199901541993/1125899906842624。数值残差和对偶界如实记账，不冒称机器最优性证明。

teacher/Gram、直接解、Adam各独立记成本。cloud只接小Gram输入；旧H缓存生成成本保留。参数封存后才做双law完整PMF、pooled风险、调用、费用、完成率及三预算；不按评价结果修改本族。失败完整保留。

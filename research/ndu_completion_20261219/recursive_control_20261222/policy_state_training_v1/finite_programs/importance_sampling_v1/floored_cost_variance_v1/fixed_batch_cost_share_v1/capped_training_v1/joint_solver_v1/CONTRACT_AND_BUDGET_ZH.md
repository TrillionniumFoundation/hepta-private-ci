# Joint capped FW：接口、预算与失败前缀合同

## 状态与执行范围

这是待Root审阅的source-only首版。源码没有自动入口；本包准备时solver、独立checker、9路径枚举均未执行。
仅复用已冻结FLOORED_CV_ARITHMETIC.js原字。没有调用旧238/254/488/636或其他fixture。
编译、第一次实际结果、是否收敛必须由后续独立执行记录给出。

计划加载次序：

1. FLOORED_CV_ARITHMETIC.js
2. JOINT_TRAINING_VALUE.js
3. JOINT_CAPPED_FW.js
4. JOINT_CHECK_ARITHMETIC.js
5. JOINT_CAPPED_CHECKS.js

统一作用域加载五源后，仅调用一次
runJointCappedTrainingChecks(solveJointCappedTraining)。
checker固定调用7次solve，无参数搜索、随机抽样、模型调用或H。
不能在失败后修改caps、换初点或重复旧fixture来补通过。

## 输入

solveJointCappedTraining收普通JSON对象：
A,c,l为等长有理数字符串数组；n为整数；
m_lower,m_upper,L,eta_max,tolerance为有理数字符串。
可选initial_q、initial_eta、limits。额外字段拒绝。

N∈[1,4]，n∈[1,64]。各字符串长度≤24，原始分子/分母各≤32bits，
有理数经约分；接受等值非规范输入，输出一律规范分数。
A_i≥0、c_i>0、l_i>0、Σl<1；
0≤m_lower≤m_upper、L>0、eta_max≥0、tolerance≥0。
未指定q时取l+(1−Σl)/N；未指定eta时取0。
指定q必须精确满足总和1及floor，eta必须在[0,eta_max]。

这些是代数输入条件。输入区间是否覆盖真实模型/同一条件law、
L和费用是否真实有效，均未由求解器验证。
返回statistical_coverage_verified=false，不能解释为训练部署已合格。
零A允许，D=(n−1)m_upper由源码推导，不能另传D偷换batch准则。

## 内核与全局界

构造2N个上下顶点；每次完整evaluate均核：
t的正单纯形、z上限、q与eta逆映射、q总质量/floor，
F(t)=C(S+D)及Ψ=Δ/(nC)。

线性上界枚举全部2N顶点，首个精确最大值为tie规则。
每次接受记录必须已经完成value、完整梯度、LMO、历史字节门和停止比较。
accepted lower是零基线与已接受可行值的max；
accepted upper是已接受Ψ+G的min。
仅U−LB≤tolerance返回optimal_within_tolerance。

零η基线在已验证q后立即保存；构造完整cost-share点前即有合法q和值0。
若后续构造耗尽，仍能保留此基线。初始化整体未验证时，
domain_validated=false且不造可行candidate。

线搜索使用有理数精确取值/导数，并执行有界二分。
right endpoint导数非负则取其为线段最优；否则保存有效导数符号包围。
最终比较当前点、两包围端点与标准γ=2/(k+2)实际值。
有限二分不宣称精确解出任意无理驻点。

## 失败与记录

status有四种：
optimal_within_tolerance、budget_exhausted、invalid_input、internal_error。
budget_exhausted不等于infeasible，也不等于已达到目标误差。
internal_error保留异常前缀，不自动重试。

state.history与last_complete只记录完整接受的点/界。
candidate始终对应该已接受下界或真实零步长基线。
pending_evaluation在完整value返回后立即保存，在LMO/历史接纳之前存在；
其中linear、proposed与entry_bytes按真实完成顺序追加，不冒充accepted bounds。

每条线搜索先建pending_step，再做direction算术。
每次trial在完整evaluate+pack后先保存current_trial.stage=value_returned；
完成方向导数后保存完整last_returned_trial，再增加trial_returns。
因此方向导数途中耗尽仍保留完整value；
符号比较途中耗尽仍保留完整trial。
last_returned_trial包含gamma、point、H、Ψ、完整q/eta/gradient与directional_derivative。
bracket.derivative_upper=null只表示尚未接纳该端点符号，不表示从未计算过trial。

work.value_attempts/returns与trial_attempts/returns区分进入/完成调用。
accepted_history_evaluations明确不等于全部value计算。
updates只在完整选择下一点后增加；
下一轮完整评估之前耗尽时，旧accepted bounds与完整pending step均保留。
histories只留每条已接受步最后完整trial，不声称保留全部中间trial逐条日志。
独立checker验证保存记录与原直线/当前迭代一致，不声称逐条重放未保存中间trial。

## 固定硬帽

原共享算术每solve一份私有meter：
reduced rational≤2048bits；
intermediate/shifted≤4097bits；
counted operations≤600000，GCD步骤≤4000000；
原isqrt帽60000调用/4000000步保留，联合内核实际不调用isqrt。
operations指有理构造+比较，不是全部BigInt原语；GCD另计。
耗尽尝试的max_bits可超过门槛，不能因此误报已经接受超宽结果。
meter无reset，公开快照不暴露可变内部计数。

算法硬帽iterations32、line_bisections16、history_bytes1048576。
默认16、12、262144；输入可在这些固定硬帽以内选择较小预算。
iterations和line_bisections可为0，history最小1byte。
全部历史内容均为ASCII规范数字及固定字段，JSON.length+1即本历史计费字节数。
每solve的value_attempts粗上界为1+I(B+3)，硬帽下≤609。
更多算术或字节耗尽可更早停止。

独立checker使用另一套有理实现，相同2048/4097bits、
600000 counted ops/4000000 GCD步骤；断言数帽4000。
不导入solver value、gradient或LMO函数来生成真值。
五源均<500行，不设隐藏二次候选。
固定7solve+1checker总数帽4800000 counted ops、32000000 GCD步骤；
各meter独立，不相互借用剩余额度。isqrt总实际目标为0。

## 固定验收

7个新solve：

- capped_exact_KKT：解析q=(3/4,1/4)、eta=108/659起点；G=0。
- capped_nonoptimal：q=(1/2,1/2)、eta=0；最多8更新/每线12次二分。
  可以返回有界未完成；必须保留有效上下界，不要求为了通过而改帽。
- one_branch_interior：N=1内点eta*=1/4；第一线两次二分应命中，1更新。
- zero_A_positive_D：A=(0,1)、D=1，q=(1/10,9/10)、eta=18/19，G=0。
- zero_step_cap：eta_max=0，重复上下顶点，最优0。
- iteration_zero：仅初点评估，LB0、U2160/8567，明确iterations耗尽。
- invalid_mean_bounds：m_lower>m_upper，拒绝且无可行记录。

独立KKT按解析点/显式梯度/全部2N顶点证明三个参考最优值；
不把solver自己的输出当预期值。
独立9有序路径枚举验证条件随机贡献的真实二阶矩及错误eta的方向反例。
每个actual result在独立核验之前先放入results；首次失败和已返回前缀保留。
checker的verification_passed可为true而某个正常域solve仍budget_exhausted；
all_valid_cases_converged单独报告，不能混淆。

Root单次实际执行后应完整保存result和execution。建议原始JSON保留上限16MiB；
若序列化/持久化失败，不能把仅摘要输出称完整验收。
本包未给任何实际wall、收敛率、训练收益或模型风险结果。

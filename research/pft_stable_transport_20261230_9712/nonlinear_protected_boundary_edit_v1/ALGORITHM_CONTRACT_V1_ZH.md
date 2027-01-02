# 非线性受保护编辑：有界算法与输入契约 V1

状态：SOURCE_ONLY。本文件给下一次单独准入的实现规范；没有实现或调用数值后端，不执行导数、投影、SVD、优化、模型、原生转换或云任务。正文是 NONLINEAR_PROTECTED_BOUNDARY_EDIT_V1_ZH.md。参数或函数名是数学接口，不是现有 Runtime 已部署 API。

## 1. 三种模式与统一发布界限

- TANGENT_ONCE：在原点建立 A、B，做一次切空间反解或完整margin的凸充分问题；以二阶界和真实机器门判断。
- JOINT_REPAIR：固定原 g0 与 y，对 S=(G−g0,F−y) 做最多 K 次联合反解；保护残差不能每轮归零记账。
- NORMAL_RETRACTION：每轮先切向反解，再在最多 J 次法向迭代内达到明确的保护预算。有限 J 只获得已验证的误差界，不声称理想不动点已精确取得。

中间候选均为未发布参数。成功输出也只是可供审批的候选及完整验证结果，不改变代际、不更新生产参数、不重解释旧实验。若要发布，由独立的版本/事务所有者操作。

## 2. 运行前必须固定的输入

| 记录 | 必需内容 |
|---|---|
| 模型与父参数 | 模型图、全部原参数字节身份、允许编辑位置、共享存储/embedding别名、父generation与缓存/随机/精度语义 |
| 参数映射 Θ | p、形状、坐标次序、固定度量；指定层/固定因子/自由因子等实际约束，拒绝求解后换类 |
| 保护映射 G | 全部保护输入或前缀、实际返回坐标与序、精确或原生参考、原始g0；m=0须显式声明 |
| 目标映射 F | 完整y或逐目标完整合法竞争者集合、margin及单位；q≥1 |
| 邻域 | 以原u0为中心的R、每步与存储扰动域、所有Taylor线段与光滑分支的证明范围 |
| 导数/余项 | A、B的实际生成方法；δA、δB、LG、LF、MG、MF及其来源，不允许把未测值填0 |
| 可达性 | 当前残差的线性可解验证；要使用统一收敛定理时另须全域满行秩和σ下界 |
| 法向模式 | 完整保护A满行秩，或已证明局部等价的独立保护映射；a、L及法向球范围 |
| 数值合同 | 求解残差、参数存储格式与e_store、父/候选求值误差、完整native图、溢出和量化拒绝规则 |
| 预算 | K、J、阻尼候选数、所有回调次数、维度/矩阵字节/精度/CPU/wall/输出上限；都是有限明确整数 |
| 验收规则 | εG、εF、真实margin门、是否还要求完整raw字节相同、实际效用比较及版本条件 |
| 来源范围 | 当前所有有限输入是否已暴露；不把用于构造的样本称留出或新鲜轨迹 |

未知的邻域常数保留 UNKNOWN；此时可以设计有限观察验证，但不能输出“全球误差界已建立”。使用近似输入或目标也须把其误差计入右端，不允许默默当作精确值。

## 3. 回调接口：由调用方提供，不自行寻找模型

1. evaluate(u, observation_spec)：返回F/G的实际原始结果、算术语义、误差上界与调用成本。两类观测共用一次body时按真实调用计，不人为重复或省略。
2. differentiate(u, editable_chart, observation_spec)：返回导数或有界JVP/VJP算子，误差及来源。若使用反向自动微分，账本必须记录，不标为无BP。
3. solve_linear(operator, rhs, norm, limits)：返回候选步、实际线性残差、范数、迭代数及失败状态。返回成功不代替残差核验。
4. bounds(region, operation)：返回已固定解析/验证上界及适用域。不得从这次失败结果临时调整半径或上界后沿用旧准入。
5. store_and_validate(candidate)：按冻结管线一次形成实际参数，返回完整新字节、修改范围、存储误差与完整模型验收结果。
6. retain(record)：保存所有实际调用、失败、原始返回和前后身份；输出过大须保持明确的PARTIAL，而不是伪造完整记录。

本合同不指定未知API、账户、远端路径、模型文件或数据来源。也不调用现有产品接口。实现时所有回调都须由单独冻结的拥有者传入；没有隐式动态import或下载。

## 4. 可直接实现的伪码

### 4.1 公共初始化与终验

~~~text
validate_exact_schema_and_frozen_identities()
assert_finite_dimensions_and_all_budgets()
save_parent_bytes_and_original_g0_y()
u := u0
ledger := empty_with_zero_actual_calls
remaining_protection_budget := epsilon_G
status := NOT_ESTABLISHED

run exactly the chosen bounded mode below

if no bounded candidate is produced:
    retain all observations and exact failure reason
    return NOT_ESTABLISHED

verify editable-chart membership and all analytic bound calculations
if a required bound is unknown:
    do not set local_theory_validated = true

form stored candidate once using the declared pipeline
verify parameter write set, aliases, overflow, and storage bound
run only the separately authorized finite native validation
check full protection reference against ORIGINAL parent
check every requested full-vocabulary/score margin and stopping contract
check final source/input/model identities and complete raw evidence

if every required gate passes:
    return VALIDATED_FINITE_CANDIDATE with exact scope and costs
else:
    retain candidate, raw results and failure
    return NOT_ESTABLISHED
never publish, widen caps, change target, or silently retry
~~~

本稿没有授权伪码中的任何执行。若不允许真实native调用，只能产生SOURCE_ONLY候选规范，不能填写VALIDATED_FINITE_CANDIDATE。

### 4.2 TANGENT_ONCE

~~~text
evaluate parent F0,G0 under frozen semantics
differentiate to obtain Ahat,Bhat plus their error bounds
form/represent P for the actual protected linear constraints
solve one declared linear system:
    A v = 0, B v = y - F0
or solve the frozen complete-margin sufficient problem
retain all actual residuals, norm, singular-value evidence and solver cost
choose alpha from the predeclared finite rule and require 0 < alpha <= 1
d := alpha * v
require full step and storage tube remain inside validated smooth region
compute protection/target upper bounds using (4.3), (8.1), (8.2)
require the frozen tolerances or margin reserves
produce u0+d as an unpublished candidate
~~~

若不能建立满行秩，但候选步的实际线性残差和余项界满足门，仍可得到一次有限充分结论；此时不声称第6节的迭代收敛前提已经满足。反之，仅求解器称不可解不证明全非线性不可达。

### 4.3 JOINT_REPAIR

~~~text
for k in 0 .. K-1:
    evaluate ORIGINAL-reference residual S=(G(u)-g0,F(u)-y)
    if all predeclared analytic stopping bounds already pass: break
    differentiate the complete S within the editable chart
    solve DS(u) d = -S(u), subject to frozen precision/work bounds
    retain actual linear residual, ||d|| and region verification
    require the inexact recurrence budget for this step
    u := u+d
    charge the actual nonlinear evaluations and full prior-reference drift
if K exhausted without the required finite bounds:
    return BUDGET_NOT_ESTABLISHED
~~~

不在当前保护值附近重置g0。要声称理想二次收敛，必须有全域σS、LS和正文(6.1)的留域前提；只有有限几步残差变小不证明全域前提。

### 4.4 NORMAL_RETRACTION

~~~text
for k in 0 .. K-1:
    evaluate target residual r=y-F(u)
    differentiate current complete protection G and target F
    establish the declared regular protection map and full target right inverse
    solve tangent v, requiring a*L*||v|| <= 1/4
    n0 := 0
    for j in 0 .. J-1:
        evaluate G(u+v+nj)
        nj+1 := -A_dagger*(G(u+v+nj)-G(u)-A*nj)
        retain the normal residual, ball membership and contraction upper bound
        if the declared finite inner-error budget passes: break
    if inner budget not met:
        return NORMAL_CORRECTION_NOT_ESTABLISHED
    compute target bound plus M*Ej and all numerical errors
    charge protection leakage to the ORIGINAL parent budget
    u := u+v+nj+1
~~~

上述G(u)为当前基点值，用于法向局部方程；所有已发生的近似保护漂移仍累加并与原g0比较。若业务只接受精确实数保护，有限j的误差上界为正时不能通过该零容差门。只有另有精确求解/结构证据才允许exact_preservation=true。

## 5. 工作量与有界终止

预算由下一次实际实现前固定。K、J、线性迭代上限和阻尼表长度缺失时拒绝启动；本稿不自行选择可以执行的新实例。

在直白实现中，一次完整evaluate同时返回F/G计一次函数请求；不能因此把其中的所有样本、token或网络计算当成一次标量操作。

- TANGENT_ONCE：一次父观测、一次导数请求、一次有界求解、至多固定数量的候选验证；其内部所有JVP/VJP、SVD/QR/迭代另记。
- JOINT_REPAIR：至多K次导数/线性求解、K+1次边界观测，再加独立机器终验。允许复用已经绑定的同一点返回，必须有实际字节身份。
- NORMAL_RETRACTION：至多K次外层导数/切向求解及KJ次法向G观测。每轮验证F和完整原父G、存储和机器终验按实际追加，不含在KJ中冒称免费。
- 朴素矩阵显式储存O((m+q)p)；Gram形成/分解或SVD、QR可能成为主成本。矩阵自由方法也须计投影和线性算子的真实调用。
- 整体wall、CPU、RSS、输出日志与子过程包含关系单列；未返回值保持null，不能由wall或机器数量推导CPU。

误差界或残差的数学证明不授予执行权限。当前所有这些计数均为算法上界/合同，实际科学调用数为0。

### 可直接核对的近似迭代留域条件

对正文(6.3)，若 δ_k=0，令 C=L_S C_d²/2，预先选定 η_bar<q_bar<1，并要求

\[
 \eta_{\rm bar}+C E_0\le q_{\rm bar},\qquad
 C_d E_0/(1-q_{\rm bar})<R.
\]

则由归纳 E_k≤q_bar^k E0，且累计步长<R。这补全“足够小”的一个显式充分选择。若 δ_k≤ν_bar E_k，可把η_bar换成η_bar+ν_bar；该和仍须<1。固定绝对δ>0不满足此比例前提，不能沿用趋零结论。有限量化后仍须按实际误差重新判断。

## 6. 失败类型与结论范围

| 状态 | 可以声称什么 | 不可以声称什么 |
|---|---|---|
| LINEARIZED_INCONSISTENT | 在已核A、B和当前rhs下线性约束不相容；须有精确/有界证明 | 原非线性或其它参数类无解 |
| RANK_NOT_ESTABLISHED | 未取得所需完整残差空间右逆或奇异值下界 | 用“最小非零值”替代满行秩 |
| CURVATURE_NOT_ESTABLISHED | 所用半径上的余项/分支条件未建立 | 从几个采样点推广为全球成立 |
| REGION_EXIT | 步、修正球或存储扰动离开已验证域 | 自动延伸原L/σ或增大R |
| BUDGET_NOT_ESTABLISHED | 本次有限调用/精度/存储预算耗尽 | 数学不可行或默默继续 |
| NORMAL_CORRECTION_NOT_ESTABLISHED | J步内未达到指定误差 | 把有限近似当精确法向不动点 |
| STORAGE_OR_NATIVE_REJECTED | 当前实际表示/内核/route门未通过 | 反写理想实数推导为假，或改写历史通过/失败 |
| FINITE_OBSERVATION_ONLY | 已核固定实例的实际结果 | 局部全域收敛、泛化、历史参数恢复 |
| VALIDATED_FINITE_CANDIDATE | 冻结有限任务所有要求的理论/实测门通过 | 自动生产发布、完整大模型训练加速、无限持续编辑 |

## 7. 必须保全的原始结果

保全父与候选实际字节/修改位置、F/G原始返回及完整竞争词、A/B或算子来源、所有线性残差、半径/曲率/右逆依据、每步误差账本、全部内迭代及停止理由、存储/路由/原生证据、前后身份与真实成本。只保存最终最小误差而丢弃未通过候选不满足合同。

验收可输出两个独立字段：local_theory_validated 与 finite_native_validated。前者需要明确的数学假设来源，后者需要实际冻结执行；它们均不能由另一字段或一个成功布尔推导。current_generation_accepted 永远不由本算法自行设置。

## 8. 与下一步研究的精确接口

最小有意义的后续问题是选择一个真正平滑、编辑位置明确的有限模型合同，固定目标与保护输出，再取得A/B、曲率上界及求解/验证成本。先判断一次充分门是否能通过；未通过时按冻结模式作有限修复。它不是从未知历史权重出发，也没有把参数空间、路由容量或保护范围悄然扩大。

这一后续仍须单独准备源、数据、预算与准入。本稿没有发起它。

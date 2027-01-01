# full_matrix_state.py：独立源码与接口接合

状态：SOURCE_ONLY。未运行AST、import、candidate、qualifier、模型、H或provider；原R395/R397/R398模块、原full-A证明/schema及普通Git ref均未修改。

## 1. 新模块与原依赖

新模块只从原joint_moment_state.py导入Work、Evaluation、DifferenceBound以及原维数/原子数/count上限。原依赖保持11423 B / SHA256 1287a5be501790bb2409adc2c90a96637917ff242bdcc7b8eb0910a7c60141db。

原Work的256-bit受检Fraction、8192受检四则操作、精确Fraction类型、首错分类和当前算术操作记录均未改。Python源码没有from __future__导入，也没有文件、网络、进程或模型调用。

完整矩数学证明沿用7d6c974c7d2201acd1a7b0393b093d7161ac83db（17952 B /8382c8a410e9b16ecbdee67fa478bc763070411bd3e32d60404fb21814c5dbb3）；本模块是该声明范围的独立有理实现，不重写旧一维next_state含义。

## 2. 接口差异

| 原模块 | 新模块 | 含义 |
|---|---|---|
| Atom(count,next_state,discount,fee) | FullAtom(count,exposure,fee) | 一个事件保留完整非负暴露tuple |
| Moments.gamma_max | component_gamma与total_gamma | 分量支持与总暴露支持分别检查 |
| Moments.a，长度d | A_upper，长度d(d+1)/2 | 按(i,j),i≤j字典序保存 |
| reduce_atoms(atoms,d,gamma,fee,journal) | reduce_atoms(atoms,component_gamma,total_gamma,fee,journal) | d由component_gamma长度确定 |
| evaluate旧对角式 | evaluate完整二次式 | off-diagonal系数2 |
| difference_bound旧对角L1 | difference_bound完整矩L1 | off-diagonal误差也乘2 |

函数名只在新模块命名空间中复用。原模块和旧调用者不改。新返回的Evaluation/DifferenceBound就是原dataclass，便于另行接合root的risk_interval，但原物理/统计准入不会因此成立。

FullMoments字段顺序精确为：
component_gamma,total_gamma,fee_max,m,A_upper,b,c0,d0。

## 3. 明确的有限支持门

- d=1..8；atoms必须为长度1..64的exact tuple。
- count必须为exact int，排除bool；每项与总count均不超过1,000,000，非负且总count须正。
- exposure必须为长度d的exact tuple；每个输入数是exact Fraction。
- component_gamma各项、total_gamma和fee_max均在[0,4]。
- 每个事件逐分量满足0≤X_i≤component_gamma_i，且sumX≤total_gamma；费用满足0≤C≤fee_max。
- count=0的原子仍完整验证支持，不因质量为零跳过。
- evaluation continuation各项在[-4,4]；difference的公共value_box在[-4,4]、beta在[0,4]。

这些是新实现的有限profile，不宣称覆盖数学定理的任意参数。component界可以比total界松；total_gamma可以大于各component之和，但仍只是一条保守支持界，不自动视为最小值。

## 4. 必要矩约束和条件求值

验证器检查全部矩非负、向量形状、sum m≤total_gamma、m_i≤component_gamma_i、c0≤fee_max，并检查
A_ij≤component_gamma_i*m_j及其对称界、
b_i≤fee_max*m_i、
d0≤fee_max*c0、
Σ_ij A_ij≤total_gamma·Σ_i m_i。

最后一项源自S=sumX时S²≤total_gamma·S。上三角非对角项在Σ_ij中加两遍。

这些是必要支持条件，不是PSD或完整joint-law可实现性检查。reduce_atoms在合法原子与非负归一权重上计算，因而提供所给有限声明law的构造。evaluate/difference_bound直接接收FullMoments时，仅做条件算术，joint_law_witness_checked保持false。单个点variance非负不被当作joint admission；负方差明确拒绝，不夹零。

所有路径physical_law_admitted、statistical_calibration_admitted及原policy_activation标志保持false。声明atom的有限构造也不证明它是实际任务的真实条件law或独立样本。

## 5. 算术正确性

Reducer对每个原子计算p=count/total_count及pX_i，再累加m_i、A_ij、b_i、c0、d0。共用pX_i不改变任何目标或归一权重。

Evaluation使用
mean=m·v−c0，
second=Σ_i A_ii v_i²+2Σ_i<j A_ij v_i v_j−2b·v+d0，
variance=second−mean²。

Difference使用两个合法law共同支持的coarse payoff盒：
lower=min(0,Γ lo)−fee，
upper=max(0,Γ hi)，
其中Γ=max(left.total_gamma,right.total_gamma)，fee取两上界较大者。h为中点，D为宽。

计算
epsilon_mean=B||Δm||1+|Δc0|，
epsilon_second=B²Σ_ij|ΔA_ij|+2B||Δb+hΔm||1+|Δd0+2hΔc0|，
epsilon_var=epsilon_second+D·epsilon_mean，
epsilon_F=epsilon_mean+(beta/2)epsilon_var。

difference不要求beta D≤1，因为上述风险差不等式本身无需保序。它也不声称已接上Bellman单调传播；该传播仍需独立的共同盒、beta D门、总暴露和H根域/m_H。源码明确monotone_bellman_transport_claimed=false。

## 6. caller-owned失败前缀

Work创建成功后即挂接完整支持检查列表。Reducer在每个原子验证前加入当前行，保留input_index、已检查exposure、exposure_sum、费用及拟议total_count；每个通过原子加入accepted_witness。总count零的拒绝也保留已验证的零count行。

算术累加数组m/A_upper/b/fee_moments在首个归一化操作前挂入journal。每个原子、矩阵索引和term在fallible算术之前记录；返回的乘积在下一累加前保存。atoms_completed仅在该原子全部累加完后增长。

evaluate/difference同样预挂验证记录、已接纳continuation、完整差分向量、各累加标量和当前项。prepare_result先存返回对象再调用原Work.finish；这不代替外部caller的entered/returned计数。

初稿a166657c6d7e0e34ab86a468daeac658a8bd674e（20924 B /6ec7f814877cec478d611ac0ab8891132c4f794ac5737c9974f8067940b93c4a）零执行保留。自审发现若新number检查拒绝，current_value可能还显示上一坐标；后继只在新步骤开始将current_value、probability或current_center_product清为None。13处literal差分完整保留；公式、门、运算数和正常返回值不变。None表示该新值尚未通过/返回，已完成前缀保留在独立列表和累加器中。

此结构不承诺任意硬杀、内存耗尽或磁盘故障下持久化全部内存；实际owner仍需完整原始双流与终态保全。

## 7. 原8192操作门内的静态计数

以下只计原Work.op受检四则操作，不计number、比较、Fraction内部gcd、序列化、Python对象分配、IO或wall time。完整正常路径在固定d/N下没有值相关算术跳过。

一次_validate_moments：
sum m共d；A界d²；b界d；d0界1；Σ_ij A共d²；total_gamma·sum m共1。
合计V(d)=2d²+2d+2。

一次reduce：
每原子的支持求和d；归一p一次；pX为d；累加m为d；上三角A为d(d+1)；b为2d；费用矩4。
故总数为N(d²+6d+5)+V(d)。
N64,d8时为7634，低于8192。

一次evaluate：
V(d)+2d²+5d+6=4d²+7d+8。
d8时320。

一次difference：
2V(d)+d²+6d+d(d+1)/2+24
=5d²+10d+d(d+1)/2+28。
d8时464。

这不保证任意通过输入位宽门的分母组合都完成：中间结果可能超过256bits而被原Work算后拒绝。两个已接纳256bit Fraction的原始乘/除整数至多512bits，加/减分子可到513bits；不是零临时分配。所有已完成累加前缀与首错应原样保留，不能提高门或删原子争取PASS。

## 8. 最小后继资格重点

资格器应独立以直接原子payoff的中心化方差核对，而非调用同一矩求值作为参考。至少包括：
原one-hot恢复；同边际不同cross-law；上三角×2的误差界；N32所用X=(1,B)；总暴露而非component上界；64原子/8维全非零矩的完整操作边界；零count原子的非法支持；晚坐标类型/位宽拒绝；第二模型拒绝时第一模型完整前缀。

实际菜单、异常精确消息、总调用数、输出上界、owner和run identity均尚未建立。这份源码不能被写成已有实际资格PASS，也不重跑原fixed8、grid149或其他已完成实验。

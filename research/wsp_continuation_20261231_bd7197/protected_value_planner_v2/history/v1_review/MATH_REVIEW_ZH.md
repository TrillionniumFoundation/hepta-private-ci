# 保护编辑、父锚预算与控制价值：独立复核

## 判定

四个定理的数学结论与证明均通过，仅适用于各自明示的实数线性/仿射、正定预算、共同受控系统和指定平方根方差目标。没有执行伪逆、SVD、求解器、模型、标签或私有参数计算。

§5 实际说明有一处需要改正：原保存字段是 ACT40_ACT_count=0，表示40行中的ACT选择次数为0，不能写成“动作类别0”。原resident源码明确ACT=0、ESCALATE=1。建议改为“ACT选择次数均为0（全部ESCALATE），原代理成本均值0.5”。本审保留原稿，不直接修改。

## 定理1

\(AP=0\iff A\Pi=A\)，故约束化为 \(AE=D\)。\(D=DE^+E\) 是必要充分条件。因 \(\operatorname{col}E\subseteq\operatorname{range}\Pi\)，有 \(E^+\Pi=E^+\) 与 \(E^+P=0\)，所以 \(A_*=DE^+\) 同时满足两原约束。

\(Q=\Pi-EE^+\) 是到保护子空间内、与 \(\operatorname{col}E\) 正交部分的投影。可行差恰为 \(ZQ\)，与 \(A_*\) 逐行正交，故范数平方分解，最小Frobenius矩阵唯一；\(Z\) 本身不必唯一。由 \(A_*X=D\) 与 \(A_*=DE^+\) 双向秩界，rank(A*)=rank(D)。任意可行A的秩至少rank(D)，所以同一任意实矩阵编辑域中的最小秩结论成立。E=0/D=0退化情形也被正确覆盖。

固定左因子B时，再加 \(BB^+D=D\) 确为必要充分条件；\(L=B^+DE^+\) 为可行解。正文没有把它错误称为任意加权因子范数的最优解。B=0要求D=0，B秩亏也不使有效范数与因子范数相同。

实际行/列mask、固定bias与LoRA参数化须先映射到允许的A或BL。AP=0保护全部logits，比保护argmax严格；等式无解不能否定不等式保护的全部编辑。变化hidden、非线性consumer及原nested F32不能由此无条件资格。

## 定理2

令 \(u=M^{1/2}(x-c)\)、\(K=CM^{-1/2}\)。因 \(M\succ0\)，此变换可逆。\(Ku=b\) 可解当且仅当 \(b\in\operatorname{range}(KK^T)\)；最小范数解为 \(K^TG^+b\)，与 \(\ker K\) 正交。得到正文唯一最小点与 \(b^TG^+b\)，无需求C满秩，b=0/C=0的边界也正确。

正定前提不能删除。例如M=diag(1,0)、C=(0,1)、b=1，x=(0,1)真实预算为0；无条件用M+替换M^-1会得到G=0而错误拒绝。正文已明确不这样推广。

父锚接线仍需真实完成平方：若有效权重为w0+Jx，父为wp，预算为||w0+Jx-wp||²。父不在可编辑仿射像中时有不可删的常数残差。例如像(x,0)、父(0,1)，真实预算x²+1不能重锚成x²。其他固定层的global已花费预算也须保留。定理2仅在预算确为所写SPD椭球时成立，不自动消除上述残差或多个约束的交集。

代理margin≥η、实际比较误差≤ε时，真实下界为η−ε；若要求真实margin≥η_req，必须令代理margin≥η_req+ε。不能把“扣误差”解释为放松代理门槛。

## 定理3

固定初始外部状态、共同噪声耦合、同一不依赖编辑参数的状态转移/收益/终值核，且在各自因果运行中完整控制逐步相同，则对状态与收益作归纳即可得到完整路径收益相同。对此随机变量定义良好的共同泛函相同，不要求内部表示相同。

“完整”包括数量、时间、挂撤单、停止/继续、reset和费用字段。计算时延、资源费用、参数正则等若未纳入共同收益核/控制，不受此结论保护。只比较PRICE/ACT argmax或旧缓存单步输出，不满足完整控制前提。控制不同仍可能收益相同，故这是充分条件而非必要条件。

原32/40缓存没有记录完整交易控制轨迹；本审不由此推断真实NDU平坦，也不把ACT保护硬门导致的不变当作整域动作不可达证书。

## 定理4

对固定p，\(T^TT=\operatorname{diag}(p)-pp^T\)，即使某些p_i=0也成立。故 \(v=\|T(a+Zx)\|^2\)，目标为仿射项减非负倍范数，凹性正确。紧非空可行域上连续目标取得最优；当凸域SOC可表示时，所列epigraph变换给出SOCP。

β>0时最优t必须等于范数；β=0时t可不唯一，但对x的可行投影和目标不变。c≥0的确定性成本c^T|Kx+d|可以线性辅助变量处理；零费用系数不强迫相应辅助变量取等但不破坏x最优集合。场景相关费用必须进入每个完整收益及其方差。严格递增H^-1还须在相关目标值域有定义。

无预算、Σ正定、β>0时，令z=Σ^(1/2)x，q=m^TΣ^-1m，将半径问题写成
\[
f(t)=\sqrt q\,t-\beta\delta(\sqrt{1+t^2/\delta}-1),\quad t\ge0.
\]
有
\[
f'(t)=\sqrt q-\frac{\beta t}{\sqrt{1+t^2/\delta}},
\qquad f''(t)=-\frac{\beta}{(1+t^2/\delta)^{3/2}}<0.
\]
q<β²δ时正文半径、x*、最优值均正确。q=0与Σ正定推出m=0，唯一最优x=0且值0。q=β²δ>0时，每个有限t的值严格小于βδ，沿正方向趋于该上确界但不取得。q>β²δ时渐近正斜率给出无界。

严格凹性还可由Cauchy–Schwarz独立核验：
\[
v^T\nabla^2\sqrt{\delta+x^T\Sigma x}\,v
=\frac{(\delta+x^T\Sigma x)v^T\Sigma v-(v^T\Sigma x)^2}
 {(\delta+x^T\Sigma x)^{3/2}}
\ge\frac{\delta v^T\Sigma v}{(\delta+x^T\Sigma x)^{3/2}}>0.
\]
本审未执行任何矩阵计算。

这里全局只在已声明仿射收益域。rank约束、F32离散词、可变场景概率、闭环非线性动作、First-Passage/Reset分支和非凸容量约束不因目标凹性自动成为SOCP。源/论文中其他NDU递归也不能由这个指定函数替代。

## 源义与实际记录

三份源码已按原冻结SHA核定。model.py的scorer.1为4行/rank2，scorer.3为1行/rank1；原forward是base(x).index_add(...,F.linear(F.linear(x,A),B))，而非merged BA。norm_report比较实际full_effective_weight与parent_effective，逐层0.005、global0.0025；F64差/平方/求和和Python **.5的真实执行资格不由实数定理推出。

resident_model.py的act_head.2为2行、前64列、rank1；监督是冻结父答案正确性，ACT=0、ESCALATE=1，非BUY/SELL/Call/Put。act_contract.py明确ACT行target_class仍属PRICE，只有parent_correct提供ACT监督；40ACT/32PRICE角色不能互换。

Trader固定commit154404aa025255ba16276ed7473d0579adcf4a3b的公共RESULT与报告均已只读核。三方实际字段为ACT40_ACT_count=0，mean_original_cost=0.5。§5的“动作0”应改为“ACT选择次数0”，SOURCE_BINDINGS中ACT_actions_all也建议明确成ACT40_ACT_count_all。这是数量/类别语义纠正，不要求重跑任何模型或指标。

## 后续可用结论

可将四个定理接入条件性planner：先验证允许参数域/保护目标，再验证原父锚与全部固定支出，再区分代理改善和完整控制变化，最后仅在固定law、完整费用与仿射收益已资格时求SOCP。任何一步缺少实际证书应返回NOT_COVERED或对应缺失条件，不能据抽象可解性签真实F32可达或收益。

四定理无需修改。当前整稿发布只需纠正上述ACT数量/类别文句；原稿和这份审查均保留。审查未执行模型、SVD/逆、求解器、RNG、私有数组解码、H或native，也没有修改refs。

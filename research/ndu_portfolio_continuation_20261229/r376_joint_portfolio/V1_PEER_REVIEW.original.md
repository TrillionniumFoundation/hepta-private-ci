# 固定联合输出组合六例：独立源码与数学审阅

## 0. 范围与身份

本审阅只读 /workspace/scratch/282018167c22/ndu_r376_portfolio_source 的八件文件；未导入或调用 Portfolio、solve、verify，未运行投影、风险、平方根、模型、训练或 provider，未改普通 Git ref。Root 报告该源码已发布到 56a0badd；本审阅的确定身份以 READ_LEDGER.json 的完整本地字节、SHA256 和 Git blob OID 为准，不补猜短 commit 的剩余字符。

六件本轮全文阅读：METHOD_ZH.md、portfolio_reference.py、portfolio_checks.py、qualify_portfolios.py、FIXED_PORTFOLIOS.json、SOURCE_FREEZE.json。simplex_reference.py 与 independent_checks.py 逐字相等于此前已全文审过的内层原件，分别为 8690 B / 0045a3b3df2e31ba2161b18caf85257308f825071db402f16f82e67ac876838a、7027 B / c17394253c8778b8bb56a192bf9d5271307e0bbf9d2eed858b9d72df282ea7f9。没有重新运行内层二十例。

结论：固定有限模型的数学契约及成功链未发现阻断式错误。两处失败/未决收口需在实际执行前修补，详见第6节；它们不会把未决解伪装成已达到全局 gap，但会破坏完整诊断或严格文件预算。

## 1. 固定问题及完整梯度

固定正联合概率 p、情景输出矩阵 X、同情景随机成本 c、beta>=0、delta>0、kappa>0，令
f(alpha)=barF_p(X alpha-c)-kappa||alpha||²/2，alpha 属于概率 simplex。
这里 alpha 是同一情景的输出暴露权重；名义生成 law p 不随它改变。

内层唯一最优 q 给出 grad_alpha f=X^T q-kappa alpha。随机成本位于 Xalpha-c 内部，影响同一个 q；不能以 E[c] 替代而保留公式。本实现 evaluate 第110、114、117–125行分别形成净收益、解同 law 风险、扣确定二次费用和计算完整暴露梯度，位置相接。

令 A=diag(sqrt(p))(X-1 p^T X)。内层密度的加权 Lipschitz 界与 E_p(w-w')=0 给
||grad barF(Xalpha-c)-grad barF(Xalpha'-c)||_2
<=beta ||A||_op² ||alpha-alpha'||_2。
因此 L_f<=beta ||A||_op²+kappa<=beta tr(A^T A)+kappa。源第101–103行计算后一可计算上界。c 不依 alpha，故其情景变化不会在此二阶上界新增导数项。若 c 或 p 随 alpha/神经参数改变，本接口不适用。

barF 凹、连续可微，二次费用 kappa 强凸，因此 f 在完整 simplex 上 kappa 强凹，有唯一全局最优 alpha*。内层 q 可在活动面切换，前述 C1,1 结论不要求 q 处处二阶可微。这是固定有限模型的全局结论，不包含全神经网络参数或未知多模态 law 的全局最优。

## 2. 梯度区间、全局值差及距离

若 g_j^-<=grad_j f(alpha)<=g_j^+ 且 alpha 可行，凹性给
f(alpha*)-f(alpha)<=grad f(alpha)·(alpha*-alpha)
<=max_j grad_j f(alpha)-alpha·grad f(alpha)
<=max_j g_j^+-alpha·g^- = G。
由于 alpha 非负、和为1，区间方向正确。即使所有梯度为负，max(g^+) 减 alpha·g^- 仍是安全上界；不能把梯度中点当精确梯度来缩小 G。

strong concavity 与最优点变分不等式给
(kappa/2)||alpha-alpha*||²<=f(alpha*)-f(alpha)<=G。
所以保存的距离平方上界 2G/kappa 正确。代码 evaluate 第126–133行与 checker 第55–67行接合此关系。已知最优值检查
f* - lower <= G+(upper-lower)
是合法的保守关系：它等价于 f* - upper<=G，由真实值位于该区间推出。不是把 lower 当真实值。

只有实际保存 G<=2^-20 才宣称该有限目标达到预定全局值差。不能由128步预算本身推断达到，也不能把条件均值组合扩展到同 context 联合多模态总体。

## 3. 精确投影、网格与接受

project_simplex 第45–59行采用降序阈值投影。第k个排序值 v_k 对阈值 (sum_{j<=k}v_j-1)/k 的严格正测试选择最终正支撑；最大满足者给唯一欧氏投影。结果非负、和为1；独立 checker 第79–83行验证正坐标共享乘子、零坐标满足不等式，足以验证凸投影最优性。

quantize_simplex 第62–76行先取 2^40 倍坐标的 floor，再将余下整数单位分配给最大分数余数，索引仅作确定性并列裁决。余数为非负整数且小于维度；每个坐标最终误差不超过2^-40，并严格保持非负和总和1。checker 核可行网格、误差及投影 KKT；它没有另外重新运行最大余数排序，因此其独立数学接受针对“满足所列误差与可行性”的保存点，不单独证明每次并列裁决索引与候选完全同轨。冻结源码明确规定了实际排序。

以梯度区间中点和步长1/L形成建议，并不保证有限精度每次建议都改进。实现重新评价实际写入的网格 alpha，只在新值下界严格大于旧值上界时接受。该判据直接证明真实有限目标严格提升，不借连续松弛代替实际点。不能证明严格改善时应保留未决状态；禁止后验减小网格或扩大步数来把原试次改写为成功。

每例至多初始评价加128次候选，共129；六例最多774次风险求值，beta>0的五例最多645次 isqrt。两项计数是源的事先上限，此审阅实际均为0。

## 4. 三个闭式最优解

P00：p=(1)，X=(-1/2,-5/8,-7/8)，kappa=1，beta=0。alpha*=(1/2,3/8,1/8) 可行且三个梯度 X_j-alpha_j 都为-1，满足内点 simplex KKT。kappa 强凹保证唯一。Xalpha*=-38/64，二次费13/64，故 f*=-51/64。

P01：两情景等权，X=[(-2,0),(0,-2)]。交换输出坐标并交换情景保持目标；唯一最优必定 alpha*=(1/2,1/2)。此时净收益恒-1，barF=-1，kappa=1/4 的二次费为1/16，故 f*=-17/16。

P02：四情景等权，X=-4I_4，kappa=1/8。任意输出置换与对应情景置换保持目标；唯一最优为四个1/4。净收益恒-1，二次费1/64，f*=-65/64。单一输出初值确实会使 beta=3、delta=1 的原 signed 风险权重对若干零收益情景为负，故该例真正覆盖 barF 的活动面，不能把它宣称为全路径都与原 F 相等。

上述证明来自固定模型的对称性/KKT与强凹性，未求新根或运行优化器。

## 5. 随机成本方向与反射

P04/P05 的质量 law 相同，成本分别(0,2)/(2,0)。交换情景并反射 alpha 坐标将两问题互相转换，故真实唯一最优点互为反射。

在 P04 的 alpha=(1/2,1/2)，净收益(-1,-3)，原无约束风险权重仍非负，q_2>q_1。沿(1,-1)方向的风险导数为2(q_2-q_1)>0，二次费用方向导数为0。沿一维 simplex 的严格凹性因此将唯一最优第一坐标放在1/2右侧；P05相反。这个论证是同情景成本相关性的差异，不是改变名义概率。

若两个保存点各有真实 gap 上界 G_A,G_B，三角不等式平方形式给
||alpha_A-R alpha_B||²
<=2||alpha_A-alpha_A*||²+2||R alpha_B-alpha_A*||²
<=4(G_A+G_B)/kappa。
入口第91–100行使用这个界，kappa固定1/8与菜单一致。它不要求浮点或有理点逐字完全反射。

## 6. 执行前应修的两处确定缺口

### R1：合法未决结果不能完整经过 checker

portfolio_reference.py 第155–158行产生 GRID_STALL_UNRESOLVED：move.to_evaluation=None，未调用风险；第163–166行产生 VALUE_IMPROVEMENT_UNRESOLVED：候选已完整评价，但拒绝后 current 不前移。

portfolio_checks.py 第89行无条件要求所有move accepted，第91行无条件访问 reconstructed[target]；网格停滞的 target=None 会触发 TypeError。值改善未决时虽不一定抛异常，检查器仍将 current 前移到拒绝候选，导致第95行的最终身份与合法原结果不一致。入口是在先保存 result 后才调用 checker，因此原 result 通常仍在；但不会得到忠实描述未决链的完整 audit。

最小修复契约：checker 分三支。accepted 支验证下一评价、严格收益并前移 current；未评价 grid stall 验证 proposed==旧alpha、target is None、无新risk；已评价拒绝验同 proposed 的保存候选、gain<=0、current保持。所有支都保留完整谓词。另将“保存链数学有效”与“达到全局gap”分开，未决可前者真但后者假，最终资格不得 PASS。保留原六菜单、候选数、步长、网格与精度，不新增科学试跑。

### R2：24 MiB 不是失败路径的实际写入不变量

qualify_portfolios.py 第37–47行用 sum(retained.bytes) 检查总帽，但只有 write/flush/fsync/close/readback/identity 全部成功后才更新 retained。若某次文件已部分或全部写入而后续操作失败，这些真实残留字节未被计入；异常分支仍尝试写 RESULT/FINAL。于是成功工件计数不足以界定实际写入/保留文件总量。另普通逐例写入未为最终 RESULT/FINAL 预留独立容量，靠近预算门时最终结构化原错误可能无法落盘。stdout保留部分失败信息不等于完整磁盘回执已闭合。

最小修复契约：逐次实际写返回字节或可核的预留额度计费，已创建但未完成读回的文件另记 partial/unknown；完成工件pins与物理支出分开。普通case/result/audit写入须提前预留最终回执额度；最终write错误附在原错误之后，保留有界完整终态流，不覆盖原因。若选择由新owner兜底，必须明确其覆盖所有原文件/部分文件及报告的总帽，不以旧内层12MiB owner代替外层24MiB合同。

这两项是执行诊断/保留合同缺口，不是对前三闭式或 concavity/global-gap 定理的反例。当前代码不会因上述错误返回错误的全局最优PASS；它会失败或失去完整未决audit。原已冻结版本应保留，修复另建后继身份。

## 7. 本次完成及仍待真实资格

完成：八件身份核对、六件本轮全文读、两件原核精确复用、成功链数学/索引/区间方向与三闭式/反射的纸面独审。实际候选、风险、isqrt、优化、模型和 provider 调用全部0。

未完成：后继失败路径修复复核、独立24MiB outer owner、Root正常资源实际执行及全部保存产物独立核验。没有任何语义质量、多模态 law 校准、真实成本、HIA速度或完整NN最优主张。若未来目标外套共同严格递增 H，最优alpha排序保持；值差换算 G/m 仍要求同一 H 和全域斜率下界m，不可用不同成本/不同外层 profile偷换。

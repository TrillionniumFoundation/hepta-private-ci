# 预算势 NDU 变换：独立数学静态审阅

## 绑定与结论

被审全文 budget_potential_v1/DERIVATION_ZH.md：Git blob a7843fc9c46f1e57f8cf16bc6d958321a46d47c2，SHA256 660f6edd715296435796ec8072f66a63f6fe8f4aeacf0103016cbf55985825ae，9456 字节。

law_derivatives 逐节核对全文：没有阻断性数学问题。结论限于文中有限深度、完整联合 law、真实预算及有界终端质量的指数全局 NDU 子类。本次未导入或执行科学模块、未拟合、未读取新 8 target/endpoint/quality，未改变冻结策略。参考文献归属不属于本次独立核查范围。

## 1. 逐路径恒等式

sum C_j<=B_0、r_j<=0、d_j<=1 给 R>=-lambda B_0-L；q<=Q、Q>=0 和非正 running rewards 给 R<=Q。全部势项带同一条路径的前缀折扣展开为 P(B_0)-d_T P(B_T)，与终端增加的 d_T P(B_T) 抵消。因此 R_tilde=R+P(B_0) 逐路径成立，不需要 r、D、C、B' 独立。

q_tilde 中的 B_T 是实际 FINISH 付费后的剩余预算。遗漏终端势就改变目标。D=0 仍不免除物理费用和交付义务。初始 B 固定时各策略加同一常数；比较不同初始预算时须减回各自 P(B)，不能把势差当原目标收益。

## 2. 非负分解与递推

正文
r_tilde=(r+lambda C)+lambda[(B-C)-B']+(1-D)(lambda B'+L)
展开为 r+P(B)-D P(B')，三个项在逐原子约束内非负，含 B'<B-C 的预算销毁。终端 q_tilde>=lambda B_T>=0。

g_eta(x+Dy)=g_eta(x)+D exp(-eta x)g_(eta D)(y) 给出子风险 eta D 与 K=D exp(-eta r_tilde)<=D。eta=0 连续延拓和 D=0 零续值分支正确。扩展域 B∈[0,B_max]、eta∈[0,eta_max] 对后继闭合。

同一准确 joint kernel、动作可行域及终端边界上的 supnorm 非扩张成立。严格 beta<1 需要所有含未知续值的转移 D<=beta；C>=delta>0、D=exp(-kappa C)、kappa>0 是正文的充分条件，不能由有限预算或平均正费用替代。正文没有把非扩张冒充无限时域固定点唯一。

## 3. 有限层误差和 CE

E_h<=delta_h+beta E_(h-1) 正确。若每层近似 Q 相对真实最优 Q 的统一误差<=epsilon_h，当前 greedy 损失最多2 epsilon_h，后续损失最多 beta 倍，因此 U_tilde 损失<=2 sum beta^j epsilon_(H-j)。正文第6节 V_tilde 符号按这个变换后的 U 值理解，而不是 CE。终端采用准确 g_eta(q+P(B))；若另近似终端，须另加其传播误差。有限训练残差不是统一 epsilon，正文已明确。

真实策略回报都在[0,M]、M=P(B_0)+Q，故矩>=exp(-eta M)，真实策略 U 值间 CE 导数<=exp(eta M)。正文 CE 损失界成立。可选的更紧形式为
Delta CE<=log1p(eta exp(eta M) Delta U_tilde)/eta，
eta=0 取 Delta U_tilde；不要求为此改正文或新运行。

Delta U_tilde=exp(-eta P)Delta U，说明表示变化不会免费消除 CE 的矩误差条件数。旧 head 采用同一状态的正斜率仿射变换后动作排序不变；重新拟合新目标属于另一个近似学习问题。

## 4. 总变差条件界

对于正文较宽的候选范围0<=V<=P(B')+Q：
0<=g_eta(r_tilde)+D exp(-eta r_tilde)V
<=r_tilde+D(P(B')+Q)
=r+P(B)+D Q<=P(B)+Q。
所以同一受约束联合原子空间上的两个概率 law，若 sup事件定义 TV<=tau，单步误差<=[P(B)+Q]tau，无额外因子2。无需再将候选上界收紧为指数型上界。

可行域和物理约束必须共同保留。连续 law 与经验原子 law 通常不能取得小 TV，正文已正确保留限制；几个内容批次不会自动提供小 tau。

## 5. 后续数值实现边界

三个非负实数项减少整体势相减的抵消，但不自动给出全 binary64 域误差保证；尤其 r+lambda C 在费用下界附近可能抵消。若费用为 r=-lambda(1-exp(-kappa C))/kappa，未来可单独稳定计算 slack=lambda[C-(1-exp(-kappa C))/kappa]，或注册小参数级数与舍入误差。不能把负舍入值默默夹成0。

当前正文只优先建议等价式并拒绝超域原子，没有声称已有全浮点域保证，因此不是数学阻断。下一源码阶段应绑定真实运算顺序与有限数值域后执行。

本审阅不授权科学执行，不改变旧8或新8已封存决定。

# 固定 C reduced cost 的数学静审

只读数学稿及其限定，未读取305实际图、运行任何数值/模块/Actor/DP/求解器，也未改变冻结策略。输入：`LP_REDUCED_COST_TO_TERMINAL_CONTROL_ZH.md`，6678 B，SHA `20f86d20bf4c14fcc96296b92a8765e56409829a0766047d357cc9267b5f21ce`。

未发现恒等式、四段阈值或固定路径解释的数学阻断。由 q=(1+m)/2，d/mu=(u+v)/2-w-m(v-u)/2，立即得 (a-lambda*d)/mu=[1+lambda(v-u)/2]m-lambda[(u+v)/2-w]。hinge 的凸性与单调性分别给 rho>=0、A>=1；A-rho=1+lambda(w-u)>=1，故有限 lambda 下 rho/A<1。四段和 f=eta 时阈值 (lambda+1)/(lambda+2) 一致。t>=1 的 d=-a 正确，不能把负 d 截掉或预设纯 STOP 可行。

有限支撑下逐 eta 的LP并集、全部终点 I 的基准与仅提交 J 的变量、零 own 质量 STOP、tie表不能只靠 eta/lambda 压缩、原路径postgate不能伪装为六动作重新argmax等边界正确。硬预算影子价格与已注册软风险权重的 lambda=gamma/tau 区分也正确。

请在正式稿补三句定义限定：

1. 明确 0<=alpha<1（tau>0）、mu>=0 且总质量1、有限费用与有限 lambda；分段最优值的凹性限于可行预算域。
2. “正 reduced cost 必须保留、负者必须 STOP”是**已取得最优对偶乘子且原/对偶最优性成立**时的互补松弛结论。任意非负 lambda 只定义一个拉格朗日选择器，不能直接说它给出原硬预算最优策略；建议第二节将“取对偶乘子”改成“取已验证的最优对偶乘子”。
3. 互补 belief 两终点分数无法形成严格 STOP 区间的结论应明确 STOP 与两种终点动作都合法，且继续使用原严格比较/tie语义；不能推广到只剩一个提交方向合法的 mask。

这些是论述前提补齐，不需改已冻结305候选或开展新实验。本文不证明可部署 RNG、概率 producer 一致性或生产 NDU 接纳。

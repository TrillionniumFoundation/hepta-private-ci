# Reset 后的充分状态与全局 NDU

这是独立有限事件模型的解析反例，不是 Pocket4 或 PenDigits 的实际收益实验。它用于判断不能靠末层权重编辑修复的状态缺失。

## 1. 精确反例

第一阶段以相同概率累计回报 w=-1 或 w=+1，然后物理系统 reset 到同一状态 s。最后一步可选安全动作 S（新增回报零）或动作 R（等概率新增 mu-1、mu+1），mu=4/125。外部终值 W 为累计实际回报。固定

\[
J=E[W]-\beta\sqrt{1+\operatorname{Var}(W)},\quad\beta=\operatorname{binary64}(0.1).
\]

只表示 s 的确定性策略只能总选 S 或总选 R。携带 w 则有四个确定性策略。附带程序精确枚举其分布、均值和方差，以有理平方根区间证明：w=-1 时选 R、w=+1 时选 S 严格优于不携带 w 的最优策略。

随机化不能消除差距：对固定终值集合，方差 E[W²]-E[W]² 是概率律的凹函数，平滑标准差仍凹，故 J 对概率律凸。任意随机化策略的终值律是确定性策略终值律的凸组合，最大值有极点达到。状态缺失时只能混合两个极点，充分状态时有四个。因此四顶点比较已覆盖随机化策略。

固定样本权重时 F(y) 对终值向量凹；策略改变概率律时 J 的性质不同。冻结经验律的优化结论不能自动推广到改变访问律的控制。

## 2. 不可由末层修复的缺失

若两段历史被编码为同一个 phi(s)，任何仅依赖 phi 的确定性末层都给出相同动作，无法同时实现两个最优动作。增加梯度步数或解析 refit 不会恢复已丢失的信息。最小修复是保留 w 或能区分所需动作的等价变量。实际项目应先检验“同表征、异 continuation 目标”的碰撞，而不是凭 state/belief/value 的命名判断状态充分。

## 3. 二次终值效用的等价嵌入

固定策略的均值 m、二阶矩 s，beta>0、epsilon>0，有

\[
m-\beta\sqrt{\epsilon+s-m^2}=\sup_{a>0,\eta\in\mathbb R}
\left[(1+\beta\eta/a)m-\frac{\beta}{2a}s-\frac{\beta}{2a}(\epsilon+\eta^2)-\frac{\beta a}{2}\right].
\]

证明使用 m²=sup_eta(2 eta m-eta²) 与 sqrt(x)=inf_{a>0}(x/(2a)+a/2)。最优辅助参数是 eta=m、a=sqrt(epsilon+s-m²)。策略与辅助参数的 supremum 可交换，它们是同一笛卡尔乘积上的 supremum；这不保证任意策略空间取得最优值。

固定 a、eta 后，策略目标等价于二次终值效用 U(W)=alpha W-gamma W²，其中 alpha=1+beta eta/a，gamma=beta/(2a)>0。若回报预先保证在 [L,U]，可限制 eta∈[L,U]、a∈[sqrt(epsilon),sqrt(epsilon+(U-L)²/4)]。外层虽有界，内层仍须真正求解。

## 4. Continuation Q 的条件量

若已累计 w，未来回报 Y 以累计折现 D 进入终值 W=w+DY，则

\[
U(w+DY)=\alpha w-\gamma w^2+D(\alpha-2\gamma w)Y-\gamma D^2Y^2.
\]

continuation 的一阶、二阶矩系数依赖 w 和 D。First-Passage 持有期改变 D，reset 即时代价改变 w，不能在 reset 时把两者一并抹掉。部分观测还需足以确定下一步条件律的 belief，而非只有置信度。

有限视野、已知转移、充分扩展状态下，可对固定辅助参数的二次终值效用递推，再做外层优化。无限视野、连续状态、未知观测模型或受限策略类仍有独立的存在性、计算精度和最优性义务。

## 5. 权重编辑的对象边界

先固定历史、观测、动作时刻、成本、持有期、reset 和终值支付，再判断参数影响路径。读出校准可在充分状态上解析修复；状态碰撞先修状态通路；费用或持有期漏项先修 evaluator/转移契约，最终均用独立真实轨迹验收。

当前 PenDigits 有连续补给和每条笔画初始条件，没有金融财富状态、事件 reset 或 continuation Q；Laya 的 ACT/ESCALATE 也不等于 BUY/SELL。本反例提供设计约束，不能计为实际生产收益修复。

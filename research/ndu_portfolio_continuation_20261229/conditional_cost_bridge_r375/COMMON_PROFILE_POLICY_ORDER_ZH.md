# 条件随机成本到递归 NDU：共同 profile、时钟与动态值域

## 1. 固定对象及接点

本推导接合已审阅的 conditional_cost_bridge_r375 净支付和原 training_implicit_ndu.py 隐式方程。不改冻结两臂训练，不新增模型、求根器或 native 执行。

同一状态、同一决策时刻下，动作 a 的继续值和成本必须由同一个条件联合律给定：
\[
Y_a=\sum_m\alpha_mX_{a,m}-C_a,\quad
\alpha_m\ge0,\quad\sum_m\alpha_m=1,
\]
\[
F_\delta(Y)=\mathbb E[Y]-\beta\delta
\left(\sqrt{1+\operatorname{Var}(Y)/\delta}-1\right),\qquad
\Gamma_a=F_\delta(Y_a)+\delta r_a.
\]
C 与 r 的计量口径需固定，同一费用不能重复扣除。比较动作时，继续值来自同一代际的 critic；改变参数、条件律或成本模型后须另记代际。

采用原代码形状
\[
H(u)=(1+\delta\rho)u+\delta\lambda\log\cosh u,\quad
\delta>0,\quad\rho>\lambda\ge0.
\]
先要求待比较动作共享 H，即共同决策间隔及同一 \(\delta,\rho,\lambda\)。动作支付与 r 可以不同，H 不能暗中改变。

## 2. 共同 profile 的精确策略排序

令 \(m=1+\delta(\rho-\lambda)\)、\(M_H=1+\delta(\rho+\lambda)\)。则
\[
m\le H'(u)=1+\delta\rho+\delta\lambda\tanh u\le M_H.
\]
H 严格递增，值域为实数轴；每个有限 \(\Gamma_a\) 有唯一 \(U_a=H^{-1}(\Gamma_a)\)。因此
\[
U_a>U_b\iff\Gamma_a>\Gamma_b,\qquad
\arg\max_a U_a=\arg\max_a\Gamma_a
\]
（后式要求同一可行集合且极值取得）。证明只用严格递增逆映射，不把方差误写为模态方差之和。

若有向误差区间满足
\(\underline\Gamma_a>\overline\Gamma_b\)，便可决定严格偏好，无需逐动作新增 H 求根。区间重叠只代表本次精度未识别次序。均值定理还给出，若精确差 \(\Delta=\Gamma_a-\Gamma_b>0\)，
\[
\Delta/M_H\le U_a-U_b\le\Delta/m.
\]
若只有正区间间隔 \(g=\underline\Gamma_a-\overline\Gamma_b\)，真实 utility 差至少为 \(g/M_H\)。

调度器可先核状态、条件 law、费用覆盖、可行集合和 profile 身份，再比较净得分区间。需要输出 U、对 U 求导或将 U 放入前一时刻继续值时，仍需相应的逆映射；该排序命题没有取消递归 value 求解。

## 3. 一步净支持的数学扩域

原 Torch fork 限制 bound≤4、原子数≤128；本轮训练 caller 进一步固定128个均匀原子。新成本桥的原子质量与净支持不同，数学等价不允许绕过旧入口。

独立的充分条件如下。若 \(Y\in[-B,0]\)、\(\beta B\le1\) 及
\[
-(\rho-\lambda)B\le r\le0,
\]
则本数学 backup 的根在 \([-B,0]\)。有限律导数
\[
\frac{\partial F_\delta}{\partial y_i}
=p_i\left(1-\frac{\beta(y_i-\mu)}
{\sqrt{1+\operatorname{Var}(Y)/\delta}}\right)\ge0.
\]
由盒域保序与常量支付，\(-B\le F_\delta(Y)\le0\)。又有
\[
H(-B)\le-[1+\delta(\rho-\lambda)]B
\le F_\delta(Y)+\delta r\le0=H(0).
\]
严格单调性给出根的存在、唯一性及括区间。

声明 \(X_m\in[-4,0]\)、单纯形暴露及 \(C\in[0,4]\)，可得一次净支付 \([-8,0]\)。有理示例
\(\beta=1/10,\delta=1,\rho=1/50,\lambda=1/200,r=0\)
满足 \(\beta B=4/5\)、\(m=203/200\)。实际 binary64 常数仍应按精确浮点提升接合；本示例不是已经运行的扩域 Torch/HIA 资格。

## 4. 不同动作时钟使裸得分排序失效

即使每个 H 都递增，不同 H 也不能直接比较裸 \(\Gamma\)。取
\(\lambda=0,\rho=1\)，动作 a 用 \(\delta_a=1/10,\Gamma_a=-1\)，动作 b 用 \(\delta_b=1,\Gamma_b=-3/2\)。精确地，
\[
\Gamma_a>\Gamma_b,\qquad U_a=-10/11<U_b=-3/4.
\]
这是数学反例，未执行模型。

不同模态生成耗时不同，不能把各自耗时塞入 delta 后仍沿用共同 profile 排序。可固定统一物理决策网格，将剩余时间、队列和费用纳入状态；或显式建立半马尔可夫等待时间模型并比较各动作真正的 backup。该选择必须接实际 forward owner 的时钟合同。“一个token”“一帧”“一次工具调用”并不自动是同一个时间间隔。

## 5. 一步盒域不自动闭合递归控制

第3节的 B=8 只保证所声明的一步净支持。将输出 U 再作为下一次 continuation 并再次减 C，可能离开原盒；不能只复制一个 bound 常量而宣称动态闭合。

给出明确的数学反例族：有限时域每步只有一个必执行动作，确定成本4、流率0，终值0；不包含免费停止动作。令 \(\rho=1/50,\lambda=1/200,\delta=1\)，累计负值的绝对值为 \(B_n\)。支付确定，故方差项为0，满足
\[
H(-B_n)=-B_{n-1}-4,\qquad B_0=0.
\]
因为 \(\log\cosh B_n\ge0\)，
\[
B_n\ge(B_{n-1}+4)/(1+\rho),\qquad
B_n\ge200\{1-(50/51)^n\}.
\]
三步已有
\[
B_3\ge1530200/132651>8.
\]
六步的下界为
\[
B_6\ge394257560200/17596287801.
\]
原128均匀原子、\(\beta=1/10,\delta=1\) 的整个宽度B盒域保序判据，在此化为
\[
3429 B^2\le1638400.
\]
上述六步下界已严格违反该不等式，精确整数比较保留在附属JSON。因此，即使确定性必付费路径本身仍可求解，也不能把包含这些值的整个128原子盒继续称为原参数下的保序域。反例不声称真实HCSN能达到坏的极端联合律，也不声称某个实际费用为4。

无限时域的该固定策略满足
\[
\rho B-\lambda\log\cosh B=4,\qquad 200\le B\le800/3.
\]
这再次说明一步支持不等于累计价值支持。若实际任务允许免费停止、有限最大步数或终端正收益，需按其真正合同重推；不能将本必付费例的结论冒用到不同任务。

因此，生产化必须同时冻结时域/停止、成本单位、递归值域及风险强度。可研究可达状态的更小集合、按剩余时域控制风险参数、相容的价值/费用尺度和带边界的控制；任何方案都要重新证明对应保序和不变性，不以调低测得成本或截断负值来通过。

## 6. 动态最优性仍需明确的固定模型条件

对已经固定的条件 transition/cost law，若比较的净支付始终留在同一个保序域，F 的平移等变性和保序性给出
\[
|F(Y)-F(\widetilde Y)|\le\|Y-\widetilde Y\|_\infty.
\]
这个Lipschitz结论可由沿二者间线段积分非负、总和为1的有限律导数直接得到；沿线段的净支付仍须在该盒域内。于是共同 profile 的 action backup 对 V 的 sup范数 Lipschitz 常数至多 \(1/m<1\)。固定可行集合上的最大化保留该常数；固定、逐状态矩形的 ambiguity set 的最坏情形也保留它。

对于定常固定算子，只有当有界值函数Banach空间中的某个闭集合确实被 backup 映回自身，Banach定理才能给唯一 fixed point 和值迭代收敛；动作极值取得还需有限动作或紧性/连续性等条件。第5节说明这一前提不能由一次净支持自动继承。有限时域则按各时刻的已接合值域和终端条件作向后递推。

在线更新encoder、权重、law、候选或费用模型会改变这一固定算子；新的代际仍要接模型误差和控制残差。一步严格排序不等于全网训练全局最优。

## 7. 当前实施范围与来源

本推导为条件成本桥提供了共同 profile 下的推理排序接点，并明确了动作时钟及递归值域两个额外条件。现有两臂训练仍是图像/语音任务混合，不是同一语义上下文的四模态联合输出。HIA固定标量域和特定机器程序已有验证进展，但这里没有新 native 调用。

原模型/标量源全文保留于 [CPU600源原件](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6729ee2a97b9bd36a18eb2d36ab16fef21230e7a/research/ndu_portfolio_continuation_20261229/training_quality_gate_r374/v12_review_originals/CPU600_OWNER_SOURCE_ONLY.original.json)。
条件成本源码位于 [条件成本目录](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/9e66e6b7a94aa3419087d51b3a076a4ee0bb0e62/research/ndu_portfolio_continuation_20261229/conditional_cost_bridge_r375)。
实际上下文与完整控制状态的区分见 [world-state审计](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/add9eb94457afb7c2786e8a78ea6ef33b38d6c51/research/ndu_portfolio_continuation_20261229/repository_audit_world_state_r376/AUDIT_ZH.md)。

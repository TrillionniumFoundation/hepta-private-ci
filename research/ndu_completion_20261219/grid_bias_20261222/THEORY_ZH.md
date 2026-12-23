# 有限 uniform 格点对原目标的误差，而非重新定义目标

这里补足 coupled selected 方案已明确保留的有限格点偏差。全文是本项目的条件推导；检查器只验证有限有理数情形，不运行模型。目标仍采用原 profile。对原仿射 NDU、固定终局 CE 与一般递归 NDU 的结论分别说明。

## 1. 单步 categorical 的精确格点质量

令合法有序 CDF 为 `0=F_0≤F_1≤…≤F_m=1`，uniform 取 Q 个等概率 midpoint `(j+1/2)/Q`，选择唯一 `F_{i-1}≤U<F_i`。定义
\[
 C_Q(t)=\frac{\min\{Q,\max\{0,\lceil Qt-1/2\rceil\}\}}Q,
 \qquad q_i=C_Q(F_i)-C_Q(F_{i-1}). \tag{G1}
\]
这是有限格点上的实际质量，边界相等按右侧类别处理。其与 CDF 区间质量 `p_i=F_i-F_{i-1}` 的误差满足
\[
 |C_Q(t)-t|\le\frac1{2Q},\qquad
 \operatorname{TV}(q,p)=\frac12\sum_i|q_i-p_i|
 \le\min\{1,(m-1)/(2Q)\}. \tag{G2}
\]
证明：内部 CDF 误差 e_i 在半格点以内，端点 e_0=e_m=0；`q_i-p_i=e_i-e_{i-1}`，三角不等式给出 `TV≤Σ_{i=1}^{m-1}|e_i|`。零质量区间可合并后按正区间数取更紧界。

若实际使用舍入后 CDF `\widehat F`，目标 CDF 为 F，则另有
\[
 \operatorname{TV}(q(\widehat F),p(F))
 \le \min\{1,(m-1)/(2Q)+\sum_{i=1}^{m-1}|\widehat F_i-F_i|\}. \tag{G3}
\]
这来自两次三角不等式；不把 CDF 舍入误差合并为零。归一化浮点概率、理想 softmax 与返回的 log-softmax 之间也可能有不同的数值关系。G3 只在目标 CDF 和实际 CDF 已分别定义时适用，不能用它消除这些接缝。

正 p_i 可以对应 q_i=0。G2 是绝对误差控制，不是支持等价，也不允许用 q_i=0 的路径做除法补权。实际 sampler 的无效 CDF/非有限/区间消失拒绝仍须作为失败和费用记账；不能把拒绝记录删去后套正常路径结论。

## 2. 自适应路径与跨 lane 相关性

给定同一初态、菜单、完成和费用语义，取 0≤η_t≤1，使原目标的第 t 步条件核与实际 kernel 的 TV 距离在所有共同可达历史上至多 η_t；若已有非负上界超过1，先截到1。两个过程最多 T 步，提前结束补同一吸收态。逐步最大耦合得到
\[
 \operatorname{TV}(P,Q)\le 1-\prod_{t=1}^T(1-\eta_t)
 \le\sum_{t=1}^T\eta_t. \tag{G4}
\]
在每一步此前历史一致的条件下，匹配概率至少1−η_t；不匹配的总概率给出 TV 上界。这个论证使用整个合法域的条件界，若只检查实际选中的若干状态，不能声称统一 G4。

LHS 每一 lane 的每个固定语义坐标若保持同一独立 uniform 格点边际，而且 lane 的生成决策不读取其它 lane，则每 lane 的完整路径 law 都是 Q。`K^{-1}Σ H(ω_k)` 的期望仍是 `E_Q H`，相关性只改变方差。独立坐标排列、固定 draft/actor0/text/actor1 位置及 target-blind 决策是这一论断的实际条件。跨 lane BatchNorm、候选排名或使用其它 lane 回报的 baseline 会改变条件，不能自动继承。

正式 selected 模型至多四次 categorical，类别数粗界为10、3、10、3，Q=2^52。仅 midpoint 格点部分的总界是 `11/Q`（约2.44×10^-15）；实际 CDF/softmax 数值误差仍须另外加入。没有据此宣布完整训练的总偏差是这个数字，也没有宣布所有稀有路径可采样。

## 3. 原仿射 NDU 的值和完整梯度

对两种 law 下同一个有界已计全部费用的轨迹函数 F，若 ε≥TV(P,Q)，则
\[
 |E_QF-E_PF|\le\epsilon\,\operatorname{osc}(F). \tag{G5}
\]
证明：减去区间中点后 sup 范数为振幅的一半，再用 TV 的对偶式。若 G_θ(ω) 是事先已经证明满足 `∇J(θ)=E_PG_θ` 的完整梯度积分项，且其任一坐标振幅为 D_i，则
\[
 |E_QG_{\theta,i}-\nabla_iJ(\theta)|\le\epsilon D_i;
 \qquad \|E_QG_\theta-\nabla J\|\le2\epsilon\sup_\omega\|G_\theta(\omega)\|. \tag{G6}
\]
这里先固定 θ、参考积分项和原 law；没有对离散格点分界做不存在的平滑导数。G6 控制的是估计器相对原目标完整梯度的偏差，不宣称该估计器是实际有限格点 law 的精确导数。参数相关硬菜单的切换边界、漏掉的 token/连续状态/费用链式项、biased critic 与错误 baseline 均是独立误差，不能用很小的 ε 抹掉。

已冻结 `path_math.score` 检查 image/target∈[0,1]，质量为 token 正确指标乘 `(1−加权MSE)`，所以质量在[0,1]。在既定 fee=5×10^-6、MAC≤18000 合同下，路径净回报 R∈[−0.09,1]。该范围来自源码与预算条件，不是新的模型质量实验；实际 wall、未建模费用或改变 fee 时须重新给界。

## 4. 固定 OCE/终局 CE profile 的单独界

固定γ>0和独立 critic c，令 `w=exp(−γ(R−c))`、`a=(1−w)/γ`。零额外 baseline 的模型积分项为 `G=w D_θR+a D_θ log P`；它保留原目标的 pathwise 与 score 项。若 `R≥r_min,c≤c_max, ||D R||≤D, ||D log P||≤S`，则
\[
 \|G\|\le WD+(1+W)S/\gamma,
 \quad W=e^{\gamma(c_{\max}-r_{\min})}. \tag{G7}
\]
因此 G6 可定量使用，但这些统一导数/critic 上界必须另外成立。训练输出里的有限 max 梯度和三个 seed 不提供所有路径、未来参数或数据上的统一界。

对固定终局 CE `V_P=−γ^{-1}log E_P exp(−γR)`、R∈[r_min,r_max]，直接比较两个正指数矩得
\[
 |V_Q-V_P|\le\gamma^{-1}\log\{1+\epsilon(e^{\gamma(r_{\max}-r_{\min})}-1)\}. \tag{G8}
\]
两个矩均至少为 `exp(−γr_max)`，差至多 `ε(exp(−γr_min)−exp(−γr_max))`，取较大/较小的比值即得。该结论只属于声明的终局 CE；一般递归 NDU 的聚合器和伴随值依赖 kernel，须逐层传播其误差，不能直接平铺后使用 G8。

## 5. 两个不可省略的负例

Q=2^52，首类别 p=2^-54 小于最小 midpoint，q=0而原 p>0；没有支持等价。若仅在该稀有事件给回报 `1/p`，则原均值1、格点均值0，尽管 TV=p 很小。缺少收益/损失/梯度范围时，小 TV 不是小效用误差的证明，尾部风险尤其如此。

错误独立 score 的期望也通常不再为零。对于 softmax 坐标 i，`E_Q[1{A=i}−p_i]=q_i−p_i`，绝对值≤TV(P,Q)；因此“加任意常数 baseline 不改期望”需要原 law 条件或另计这项误差。相关 LOO 造成的更大结构性偏差仍由原耦合反例证明，不能混同于格点舍入。

## 6. 预声明检查

固定 m=2,3,4，正整数权重各取1,2,3并归一化，Q=4,8,16；另用内部 CDF 交替 ±1/64 的严格有序版本。共702个有限案例。检查器逐 midpoint 枚举独立计算 q，核 G1–G3、值振幅界、每个原 score 坐标均值，并保留上述两个稀有事件负结论。后续实际输出另存；不据此声称自然模态模型或训练结果已经通过。

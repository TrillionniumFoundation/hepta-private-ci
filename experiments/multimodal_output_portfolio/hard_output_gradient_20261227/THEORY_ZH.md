# 随机硬输出分布到递归 NDU 的有限支持梯度

## 1. 新目标的准确范围

本次增加显式 terminal-law profile：模型给固定有限硬 payload 支持上的概率分布，所有支持点实际序列化、回读、离散评分，再对分布求导。其后接原两原子 cubic/tanh C0、原费用位置、action CE 和 context CE。

这是随机硬输出目标的分布梯度，不是原确定性 argmax 目标的非零 pathwise 导数。新增 terminal CE 是明确的偏好节点；不声称它等于在旧事件 filtration 上免费增加一个 decoder martingale。接真实 FBSDE 必须登记 decoder randomness、条件信息、风险聚合和计费。

## 2. 硬 terminal 分布的导数

固定可见状态 s、有限支持 B、硬 payload y_b 和真实评分 G_b。令

\[
q_\theta(b|s)=\frac{e^{\ell_b}}{\sum_c e^{\ell_c}},\quad
H_\theta(s)=-\eta^{-1}\log\sum_b q_\theta(b|s)e^{-\eta G_b},\quad
\widetilde q_b=\frac{q_b e^{-\eta G_b}}{\sum_cq_c e^{-\eta G_c}}.
\]

有限正和直接微分给任意上游种子 beta 的

\[
\bar\ell_b=\beta(q_b-\widetilde q_b)/\eta,\qquad
\nabla_\theta H=-\eta^{-1}\sum_b\widetilde q_b\nabla_\theta\log q_b.\tag{1}
\]

不要求 G_b 对参数可微；要求支持和 G_b 在当前 profile 内固定。支持、合法集合或评分规则随参数切换时，不能省略额外影响。标签仅进入离线评分，不进入 runtime encoder 或 router。

本次四个二元模态头共享 encoder，给定状态采用 product law：q(b)=product_m p_m^b_m(1-p_m)^(1-b_m)，p_m=sigmoid(l_m)。对全部16个 bundle 的联合硬分数 G=sum(Q_m)/8+min(Q_m)/2，(1) 化为

\[
\bar l_m=\frac\beta\eta\left[p_m-\sum_b\widetilde q_b b_m\right].\tag{2}
\]

min 形成跨模态耦合；分别求四个模态 CE 后相加一般不是该 joint CE。product proposal law 也不保证 tilted posterior 分解。

## 3. 原二原子 C0 与费用

保持 B2 shared 保存的正 raw weights、increments 和 coefficients。记 q=w_-/S、p=w_+/S、S=w_-+w_+、d=x_+-x_->0。令 v_±=H_±-terminal_fee，m=qv_-+pv_+，Z=(v_+-v_-)/d。原隐式根为

\[
(1+\rho)y+\kappa y^3=m-A\tanh^2Z,\quad D=1+\rho+3\kappa y^2>0.
\]

同律 population regression 给出该差商，不把 covariance 强设为1。rho、kappa非负时左端严格递增且满射到实数，根唯一。令 zbar=-2A*tanh(Z)*(1-tanh(Z)^2)/D，则

\[
\partial y/\partial v_-=q/D-zbar/d,\qquad
\partial y/\partial v_+=p/D+zbar/d.\tag{3}
\]

两项和为1/D，通常不是1；physical reach不能替代NDU child credit。

Stop action为 H_Stop-static_total[15]；continuation为 y-current_fee-dynamic_root_fee。terminal fee在C0前；current fee在反函数后；critic fee在action CE后扣一次。原rational费用逐项提取，没有改价或重复记账。新sampler的硬件费用未校准进旧tariff，本次不是完整部署净收益测量。

## 4. Action、context 与共享 encoder

Action policy pi=softmax(l)，alpha_a正比于pi_a*exp(-eta*Q_a)。任意上游beta给

\[
\bar Q_a=\beta\alpha_a,\qquad\bar l_a=\beta(\pi_a-\alpha_a)/\eta.\tag{4}
\]

context使用固定等权prior和eta=4的CE，其posterior gamma_i给每行种子。一条continuation leaf的完整种子是

\[
\beta_{i,m,\pm}=\gamma_i\alpha_{i,m}\,\partial y_{i,m}/\partial v_{i,m,\pm}.\tag{5}
\]

将(5)送入(2)，再经过共享encoder/head的真实Jacobian。模型是h=tanh(Ex+e)、l_m=W_mh+b_m；action logits为4*sigmoid(C_a*h+d_a)。encoder18参数，hard分布头16参数，controller20参数，共54参数。W的bar为logit_bar*h，hbar为各W*logit_bar之和；再乘1-h²回传E和e。所有共享消费者恰一次求和。

### 命题

在固定有限支持、固定payoff、正finite softmax law、d>0、rho/kappa非负、固定费用及可微encoder/logits下，全局递归NDU可微，(1)–(5)和网络链式法则给完整梯度。

证明：有限正指数和可微，正D使隐函数可微；有限计算图的可微复合和共享贡献求和给结论。硬min、整数和UTF-8评分在固定支持点上是离线常数，无须伪造离散算子导数。此命题不覆盖无限序列、变化候选集合、原foundation encoder或真实多模态dynamics。

## 5. 确定性极限、采样和多原子边界

logits除以温度tau且每模态严格唯一赢家时，tau趋零使law集中到一个hard bundle，CE收敛到硬评分，导数通常也趋零。不能由此得到处处非零的确定性argmax梯度；平局另需tie rule。

本次完整枚举支持。改用Monte Carlo，把式(1)分子分母分别估计后取self-normalized比率，有限样本通常有偏；后接nonlinear C0不会自动消除偏差。本次不宣称解决真实序列的估计偏差、方差或规模问题。

原二原子event law保持不变，terminal distribution是独立节点。不能把decoder原子塞入event kernel后继续沿用Z与weights无关。一般scalar finite law令e_j=x_j-mu、r_j=v_j-m-Z*e_j、C=E[e²]，p=softmax(l)且固定v/x时：

\[
\frac{\partial y}{\partial l_j}=\frac{p_j}{D}
\left[(v_j-m)-\frac{A R'(Z)}C e_jr_j\right],\quad R(Z)=\tanh^2Z.
\]

对m、B、C分别微分再代入Z=B/C即得。二原子每个regression residual为零，才只剩mean的质量导数。本次没有启用多原子C0。

## 6. 固定外部J的训练分组

不能将无约束的max_(theta,psi) U_psi(generator_theta)当作输出改善。正child下有

\[
\partial y/\partial\rho=-y/D,\quad
\partial y/\partial\kappa=-y^3/D,\quad
\partial y/\partial A=-\tanh^2Z/D.
\]

降低damping/cubic/risk系数可提高内部数值而硬输出完全不变；后置费用导数为-1，模型自行降低价格也有同样问题。这些是效用敏感度，不能自动成为生成训练方向。

| 参数组 | 训练目标 | 比较时固定项 |
| --- | --- | --- |
| encoder、generator、policy | 提高同一个已登记外部J的递归NDU | payoff、风险/成本单位、合法动作、预算 |
| value/Z/critic | 解同一J的Bellman/BSDE或条件矩残差 | 外部J和独立outcome；不最大化自身打分 |
| reward/质量估计器 | 独立outcome监督和校准 | scorer版本在候选比较内冻结，训练评估样本分开 |
| preference/utility coefficients | 独立用户偏好识别或事前双层识别 | anchor、单位、识别数据；不凭同输出U上升采纳 |
| hardware/operation cost模型 | 独立工作账和测量标定 | 实验前冻结价格、位置；全部方法同规则 |

若外部J规定preference随可见状态变动，这条固定函数的输入链可求导；仍须报告硬质量和独立external CE，防止把操作隐藏状态造成的惩罚下降称为生成质量提高。本次原C0 coefficients、event laws和fees全部冻结。

## 7. 文献与既有工作

基础参见[Duffie–Epstein, Econometrica 1992](https://www.darrellduffie.com/uploads/1/4/8/0/148007615/duffieepstein1992.pdf)和[Merton, Journal of Economic Theory 1971](https://www.sfu.ca/~kkasa/Merton_71.pdf)。它们提供理论背景，不证明本次实现或模型效果。

本仓natural_memory_decoder_20261225/POOLED_OBJECTIVE_ZH.md已给单层log-moment的score/pathwise分解。本次新增是固定硬payload支持、原非熵cubic/tanh C0、原费用位置、action/context CE与共享neural parameters的可运行组合及全坐标/负对照资格。

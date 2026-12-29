# 隐藏模态目标的末步支配与无目标改进上界

## 1. 固定问题及源码对应

本推导针对已冻结的 InitialStatePortfolio 特征目标：一个公开 observed 模态，三个 hidden 模态，四个独立 readout，最多两次 refinement。原模型固定于 Git `6bb85878eed3cacb0e1f11a18efcae0d610e734e`，`experiments/multimodal_output_portfolio/initial_state_hcsn_20261228/model.py` 的 blob 为 `440f9e61fc361c7fbbea7e62c03d90b62a0df59d`。其 `refine` 只更新选中模态的 state；其 `decode` 对每个模态使用该模态自己的 state 和 readout；下一步 rates 读取 joint state。因此末步局部不影响隐藏输出，并不意味着较早的同类动作没有作用。

自然实验 V3 的完整包为 `fe705ef47e7cc9512872ecf3961af6e5826e88e5`，SOURCE_FREEZE SHA256 为 `bd0a9392f1c098cccaf9fc735f3b83abe30fb2a0af56ef60648f6c82e1d9cbd9`。本推导是独立方法增量，不修改该已冻结实验的目标、数据、更新、动作概率或运行入口。

令公开已观察模态为 \(o\)，隐藏目标拼接为 \(y_{-o}\)，预测拼接为 \(d_{-o}(z)\)，残差为
\[
r=d_{-o}(z)-y_{-o},\qquad s=\frac{\|r\|^2}{3},\qquad
L(r)=\frac{s}{1+s}=\frac{\|r\|^2}{3+\|r\|^2}.
\]
累计费用为 \(F\)，终值为 \(G=-L-F\)。每次 refinement 费用 \(c>0\)。下面要求全部被比较的终值和递归值都落在 \([-4,0]\)；当前两步 profile 的终值属于 \([-33/32,0]\)，满足此条件。生成动作不改变固定的隐藏目标，也不自行披露该目标。

NDU 等待映射为
\[
\Phi_\kappa(v)=\frac{4e^\kappa v}{4+(1-e^\kappa)v},\qquad \kappa\ge0.
\]
控制策略只能依赖同一公开历史。若使用隐藏世界 cohort，先按该历史的共同条件分布形成相应终值/后继值，再实施声明的递归；不能借本结论把逐行非线性经验目标称为真实条件 NDU。

## 2. 有界隐藏误差的精确全局 Lipschitz 常数

**命题 1。** \(L:\mathbb R^{3D}\to[0,1)\) 关于欧氏范数的最小全局 Lipschitz 常数为 \(3/8\)。

**证明。** 写 \(\rho=\|r\|\)，直接求导得
\[
\nabla L(r)=\frac{6r}{(3+\rho^2)^2},\qquad
\|\nabla L(r)\|=\frac{6\rho}{(3+\rho^2)^2}.
\]
后一函数的导数为
\[
\frac{18(1-\rho^2)}{(3+\rho^2)^3}.
\]
其在 \([0,1]\) 上递增，在 \([1,\infty)\) 上递减，最大值在 \(\rho=1\) 取得，等于 \(3/8\)。沿线段积分给出全局上界；在任意单位残差处沿径向取局部差商达到该值，所以常数不能减小。证毕。

因此对同一隐藏目标、任意两个预测，
\[
|L(d'_{-o}-y_{-o})-L(d_{-o}-y_{-o})|
 \le \frac38\|d'_{-o}-d_{-o}\|.
\]
该上界不需要读取隐藏目标。若单次 refinement 仅改变某个隐藏模态 \(a\ne o\)，且 readout 为 \(W_a z_a+b_a\)，则
\[
L_{\rm before}-L_{\rm after}
\le B_a,\qquad
B_a=\frac38\|W_a\|_2\,\|z'_a-z_a\|.
\]
可以用经验证的 Frobenius 范数上界代替谱范数。常数、范数界和状态差的计算工作仍应计入实际开销。

在固定共同隐藏目标分布下，逐世界不等式可直接取条件期望。若某动作改变了目标的条件分布，则不能直接沿用；对 \(L\in[0,1]\)，在总变差定义 \(\|P-Q\|_{\rm TV}=\sup_A|P(A)-Q(A)|\) 下，还需加入 \(\|P-Q\|_{\rm TV}\) 的分布误差项。这不替代对真实反馈时点和受控转移的建模。

## 3. 等待映射及一般末步筛除条件

**命题 2。** 在 \([-4,0]\) 上，
\[
e^{-\kappa}\le \Phi'_\kappa(v)
 =\frac{16e^\kappa}{[4+(1-e^\kappa)v]^2}\le e^\kappa,
\qquad \Phi_\kappa(v)\le v.
\]

**证明。** 分母在 \([4,4e^\kappa]\) 内，给出导数界。并且
\[
\Phi_\kappa(v)-v
=\frac{(e^\kappa-1)v(4+v)}
       {4+(1-e^\kappa)v}\le0.
\]
证毕。

在最后一个决策节点，令立即停止的值为 \(g\)，某 refinement 完成后的终值为 \(g_a\)。如果已证明其质量改进不超过新增费用，即 \(B_a\le c_a\)，则 \(g_a\le g\)，故
\[
Q_a=\Phi_{\kappa_a}(g_a)\le g=Q_{\rm STOP}.
\]
这是充分条件，不是必要条件；不能把未满足上界的动作自动判为有益。它只筛除已无后续控制的末步动作。较早动作还可能影响未来状态、信息或行动机会，必须加入相应 continuation 价值。

## 4. 已观察模态的末步 refinement 被严格支配

**定理 3。** 对上述固定模型和 hidden-three 目标，最后一步 refinement 选择 \(a=o\) 时，在每个隐藏世界中，三个隐藏输出都与立即停止相同。因此
\[
g_o=g-c,\qquad
Q_o=\Phi_\kappa(g-c)<g,\qquad
g-Q_o\ge c>0.
\]
相同结论适用于固定共同公开条件分布下的对应终值。

**证明。** `refine` 仅更新 \(z_o\)，各隐藏 readout 仅读取各自 \(z_m\)，所以 \(d_{-o}\) 和 \(L\) 原字定义上不变。终值仅减少新增费用 \(c\)。由命题 2，
\(\Phi_\kappa(g-c)\le g-c<g\)。该证明在每个隐藏世界成立，也不使用世界身份选择动作。证毕。

可行性只依赖公开模态索引 \(o\)。它不依赖隐藏 loss、split、context ID 或未来预测误差。

下列情形不在此定理的直接适用范围：最后一步同时更新其他模态的 decoder；任务质量也评价 observed 输出；动作获得真实新反馈；存在费用返还、负费用或不同终值范围。前一步 refinement 也不能同样删除，因为后继 rates 明确读取 joint state。

## 5. 可微的公开策略改进与严格根值下界

末步原策略为 \(\pi=(\pi_0,\pi_1,\ldots,\pi_4)\)，其中 0 表示 STOP，动作 \(o+1\) 表示 refinement observed 模态。定义固定公开映射
\[
\widetilde\pi_0=\pi_0+\pi_{o+1},\qquad
\widetilde\pi_{o+1}=0,\qquad
\widetilde\pi_j=\pi_j\quad(j\notin\{0,o+1\}).
\]
这是把被支配动作的概率整块转给 STOP，保留其他概率。它保持概率单纯形，且不读取隐藏目标。

**定理 4。** 对每个末步公开节点，
\[
\widetilde V-V
=\pi_{o+1}(Q_{\rm STOP}-Q_o)\ge c\pi_{o+1}.
\]
保持根策略不变，并在四个 first-refinement 子节点均采用该映射。设根动作概率为 \(\alpha_a\)，对应子节点旧 observed-refinement 概率为 \(\beta_a\)。根到子节点的时钟固定为 \(\kappa_a\)，则
\[
\widetilde V_{\rm root}-V_{\rm root}
\ge c\sum_{a=0}^{3}\alpha_a e^{-\kappa_a}\beta_a.
\]
若四个根动作使用同一 \(\kappa\)，定义旧策略执行末步 observed-refinement 的总概率
\[
p_{\rm dom}=\sum_{a=0}^{3}\Pr(\text{path}=(a,o)),
\]
则
\[
\widetilde V_{\rm root}-V_{\rm root}
\ge ce^{-\kappa}p_{\rm dom}.
\]

**证明。** 第一式由线性概率混合相减直接得到。根式由保持 \(\alpha_a\) 不变，逐项应用命题 2 的导数下界及中值定理，再求和得到。有限 logits 的 softmax 对每个原动作均给正概率，因此在 \(c>0\) 时该固定理想 profile 的改进严格为正。边界策略可以给被支配动作零概率，此时只保证不下降。证毕。

该结论对每个 paired-example 世界成立，也对正确公共条件顺序的固定有限 cohort 递归成立。它不需要先证明两个目标相同。若 cohort 或 transition、clock 本身发生改变，需重新建立共同问题。

固定参数下的策略改进不意味着网络参数训练已获得全局最优。它把原策略映射到概率单纯形边界；有限 softmax 参数族自身不一定精确包含该边界。比较完整可行策略类的最优值时可删除这些末步被支配动作；比较受限参数族时须明确增加了这一公开映射。

## 6. 完整梯度和实现方式

设末步原 logits 为 \(\ell\)，\(\pi=\operatorname{softmax}(\ell)\)。改进后目标可写为
\[
\widetilde V
=\pi_0 Q_0+\pi_{o+1}Q_0+
 \sum_{j\notin\{0,o+1\}}\pi_j Q_j.
\]
因此把有效 action value 中的 \(Q_{o+1}\) 替换为 \(Q_0\)，保留普通 softmax 法则即可：
\[
\frac{\partial\widetilde V}{\partial\ell_j}
 =\pi_j\left(Q^{\rm eff}_j-\widetilde V\right).
\]
对共享模型参数，还必须保留各 \(DQ_j\) 与前级概率、时钟的导数，不能用上式替代全部反向图。当前固定科学 profile 的外部 clock 不依赖参数；若下一版本改为学习 clock，需要恢复完整时钟贡献。

直接对 retained 概率执行加法和公开索引选择即可，不需要把无限 logit 传给现有 finite 数值接口。等价的纯数学 logit 写法是把 \(\ell_0\) 替换为 \(\log(e^{\ell_0}+e^{\ell_{o+1}})\)，并去掉该被支配分支；实际实现应明确数值范围和梯度。

对 sum-fixed 的非负整数概率，合并两项仍在原单纯形内，checked addition 的和不超过原总质量。HIA/Rust 可实现该有限索引与概率质量移动，但该代数事实不等于完整 HIA learned-body、owner ACK 或本机工作量验证已经完成。

每个 observed 模态固定后，原 21 路径中只有四个末步 \((a,o)\) 被删除，保留 17 路径。只在保存结果中修改概率不会节省已经发生的 21 路径枚举工作；只有新的因果执行或真实跳过相应算子后才能报告计算减少。

17 路径是每请求的计数。若当前 B8 中混合不同 observed 模态，即使末步分支按行剔除了被支配请求，每个分支仍可能有其他行，Linear 调用数仍可能是 118，而不是直接变成 98；减少的行数、矩阵 MAC、调度和重排开销须在新实现中分别核算。

## 7. 当前实验之后的保存数据分析

已有冻结实验保持原样。若其运行成功并回收完整参数、每请求 21 路径概率、hidden MSE 和原 NDU 值，可以在独立分析中：

1. 从原完整 path law 汇总 \(p_{\rm dom}\)，报告解析改进下界 \(ce^{-\kappa}p_{\rm dom}\)。
2. 在相同固定终值和 clock 下，计算公开概率折叠后的标量递归及原值重建误差。
3. 分别报告实际原策略值、保存数据反事实值和数值误差；该分析没有新模型 forward、backward 或训练更新。
4. 为真正部署另冻结新的因果 actor 入口、计算计数与训练对照，并执行资格验证。

保存的 float64 概率和十进制往返应逐字绑定，重建条件概率时检查零质量与归一化误差。标量浮点分析不自行成为实数下界的严格数值实现；应报告误差或另给区间传播。当前方法不读取原实验的开发集来改变原实验超参数，也不能把这个新增条件策略混称为原固定全局路径基线。

以上推导给出具体可实现的公开策略改进，而一般隐藏目标条件分布、共享参数全局训练和连续控制收敛仍按各自条件推进。

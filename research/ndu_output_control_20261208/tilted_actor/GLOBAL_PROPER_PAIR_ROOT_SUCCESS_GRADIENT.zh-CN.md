# 全局 proper-pair 目标的 root-success 梯度后端

状态：独立解析推导。此文不改变任何已封存实验、paired D 源码、18-update
训练协议或正即时效用的递归 profile；没有新增 native/provider 调用。
它衔接已证明的全局数据 proper-pair 目标与一般 beta 文稿的零流 `beta=1`
后端。以下是理想概率律下的结论，现有有限资格不自动提供全域可积性证明。

## 1. 一般接受除法恒等式

在固定参数点 theta，每个完整 root 独立同分布地返回 `(X,D,L)`，其中
`0<a<=X<=1`，`q=E X`，`D` 是向量，`E D=grad q`，`E||D||<infinity`，
`L>=0` 是该 root 的完整实际费用且 `E L<infinity`。
给定整份 root 后，另抽独立 `B~Bernoulli(X)`。`X,D,L` 三者可以相关。
重复完整 root 直到首次 `B=1`，只返回成功 root 的

\[
 G=-D/X.\tag{1}
\]

接受后的 root 分布相对于原分布的 Radon--Nikodym 密度为 `X/q`，所以

\[
 E G=-\frac1q E D=-\nabla\log q=\nabla\log(1/q),\qquad
 E\|G\|^2=\frac1qE\frac{\|D\|^2}{X}
 \le\frac{E\|D\|^2}{a q}.\tag{2}
\]

因此这里不需要 D 与 X 独立，也不需要另一个独立 reciprocal normalizer。
`-D/X` 是已经定义好的梯度向量的数值运算；若借助 autograd surrogate
实现，分母必须作为固定系数，不能再对 `1/X` 求导而改变估计器。
不得把有符号或可能超出 `[a,1]` 的 gradient surrogate 当接受概率。

设 tau 为成功 root 的索引。尽管同一 root 的费用和成功相关，

\[
 E\sum_{j=1}^{\tau} L_j
 =\sum_{j\ge1}P(\tau\ge j)E L
 =\frac{E L}{q}.\tag{3}
\]

这里用的是第 j 个 root 与**之前**的接受事件独立，没有假设 `L_j`
与自己的 `B_j` 独立。全部失败 root 都须保存并计费；前后参数、数据律
或评分定义的变化会破坏 iid 前提。

## 2. 固定完整 root 数上限的精确目标

预注册最多完成 N 个 root，若 N 次都失败则返回整个零向量。仅当完整
root 正常完成并发生接受事件时才使用式 (1)，则令 `r=1-q`，有

\[
 E G_N=-\frac{1-r^N}{q}\nabla q
 =\nabla\Phi_N(q),\quad
 \Phi_N(q)=\sum_{n=1}^{N}\frac{(1-q)^n}{n}.\tag{4}
\]

`Phi_N'(q)<0`，所以它与 `1/q`、`-log q` 具有完全相同的总体目标排序和
全局最优点，但数值和梯度尺度不同。`Phi_N` 不是 exact harmonic CE 或
常数保持的递归 aggregator，不能逐层替换 continuation 后保留原 profile。
`G_N` 对 `grad log(1/q)` 的偏差恰为 `-r^N grad log(1/q)`，并且

\[
 E\|G_N\|^2=(1-r^N)E\|G\|^2,\qquad
 E\sum_{j=1}^{\min(\tau,N)}L_j=\frac{1-r^N}{q}E L.\tag{5}
\]

固定 N 是完整 root 数的界，不是 wall time 或内存的界。根据当前 root
耗时、梯度、target 或 score 决定提前终止，不能冒称仍满足式 (4)。
数值、provider、codec 等非 cap 失败必须单独保留为失败，不能事后当作
“接受失败”的 Bernoulli 0，或丢弃该 root 后补抽。若另加 wall-time cap，
必须独立规定其停止估计器并分析由此新增的偏差。

## 3. 全局 proper-pair 目标与 actor 的特例

固定数据律 `(x,T)~D`、固定对称正定 characteristic joint kernel
`k in [0,1]`。每个 root 抽一个新完整数据案例，再在同一公共输入 x 下
独立生成两条完整部署轨迹 `Y1,Y2~Q_phi(.|x)`。定义

\[
 X=\frac{5-k(Y_1,T)-k(Y_2,T)+k(Y_1,Y_2)}6\in[1/2,1],\quad q=E X.
\]

已证明的 kernel identity 给出
`6q=5-C_P+E_x MMD^2(P_x,Q_phi,x)`，其中 `C_P<=1` 与模型参数无关，
故总体 `q>=2/3`。所有数据平均都在同一个倒数内，不能改成固定一个
target 直到成功，再把所得 harmonic 梯度在 target 间平均。

只训练 actor，冻结 encoder、core、emission、critic 和数据/评分参数。
设每条轨迹最多 H 个 **带 score 的策略决策**，包括任何显式 STOP 决策；
定义完整联合 score
`S=sum_t grad_phi log pi(A1,t|history1,t)+sum_t grad_phi log pi(A2,t|history2,t)`。
在共同正支持（或零质量分量导数为零）、正确条件转移和允许微分交换时，
`D=X S`，式 (1) 简化为成功 root 的 **负完整双轨 score 和**。失败 root
的 score 不加入返回梯度，但其全部生成、评分、文件和 planner 工作计费。

如果 `||score_t||<=B` 且原策略 score 是相对于完整生成 filtration 的
martingale difference，两条轨迹在给定 x 后独立，则
`E||S||^2<=2HB^2`。接受根的密度 `X/q<=1/q<=3/2`，所以

\[
 E\|G\|^2=\frac{E[X\|S\|^2]}q\le3HB^2.\tag{6}
\]

若每个完整 pair 最多 2H 个 native transitions，则总 expected transitions
至多 `2H/q<=3H`，N-cap 的硬界为 `2HN`，N-cap 相对梯度尾至多 `3^{-N}`。
评分/文件/backprop 的费用另按式 (3)/(5) 计入；transition 界不代表整项
wall-time 界。若只用单样本下界 `q>=1/2`，较松界分别为 `4HB^2`、`4H`。
全 MLP actor 的 Gaussian features 不自动给出统一 B；上述 uniform 结论
只用于已声明的 last-layer-only 范围，或另行提供适当 score 二阶矩。

T 只能用于离线评分，不进入生成策略、初始状态、动作随机种子或内容流。
root 包含正确联合数据案例，整个 pair 都从原部署律生成，因此本后端不
要求在中间 public history 下重抽 hidden-T posterior。成功后的偏置 pair
律仅是训练辅助律；把只接受的输出当部署律会改变 Q，不能继承 proper 性。
full-text Rao--Blackwell 化可以用于 X，只要它是同一理想条件均值，且 D
包含相应正确 direct/score 导数；actor-only 冻结文本 head 时可用上述 S。

## 4. 原 H 梯度需要另一条独立归一化流

式 (1) 对应 `grad log H`，**不是** `grad H`。二者虽然有相同总体最优点，
学习率、optimizer 历史与 finite-step 训练行为不能因此视为相同。
若要求原 `H=1/q` 梯度，可另用完全独立的全数据 value-root 流，每次返回
正确 X 并用 fresh Bernoulli(X) 接受，直到首次成功；记完整查询次数为 M。
`M~Geometric(q)`，`E M=1/q`，`E M^2=(2-q)/q^2`，故

\[
 G_H=M G,\quad E G_H=-\nabla q/q^2=\nabla H.\tag{7}
\]

这里独立的是两套完整 data/generation/acceptance streams；各自单次费用
仍可与自己的成功相关。M 作为已抽得的数值乘子，不再对其求导。对 proper
pair 的 `a=1/2,q>=2/3`，`E M^2<=3`，由式 (2) 有
`E||G_H||^2<=9 E||D||^2`。两条 stream 的总 expected root 数 `2/q<=3`，
费用分别是 `E L_D/q+E L_value/q`，其中 value-root 可以不保留反传图。

若 D 流至多 N 次且全失败返回零，同时独立 value 流至多 K 次，后者使用
**截断查询次数** `M_K=min(M,K)`（即 K 次都失败也返回计数 K），则

\[
 E[M_KG_N]=-[1-r^N][1-r^K]\frac{\nabla q}{q^2}
 =\nabla\Psi_{N,K}(q),\quad
 \Psi_{N,K}(q)=\sum_{i=0}^{N-1}\sum_{j=0}^{K-1}
       \frac{(1-q)^{i+j+1}}{i+j+1}.\tag{8}
\]

这仍是对 q 严格下降的另一个 finite primitive，保留同一目标排序；相对于
原 H 梯度的系数尾为 `r^N+r^K-r^(N+K)<=3^(-N)+3^(-K)`。两套 stream
总共至多 N+K 个完整 root，全部失败费用计入。若反而在 value 流未成功时
把 M 也设为零，期望系数变成 `1-r^K(1+Kq)`，不得沿用式 (8)。
此为既有 reciprocal 随机化的接口组合，不是新的正流递归定理；当前
18-update 三臂的既定目标和归一化源码不因本推论而改变。

## 5. 与现有 generator D 的准确连接

同一 lemma 也适用于**已正确构造**的固定 schedule 全 generator D，包括
encoder、Hepta transport/global-H、raw-Gaussian CV 和完整 codec/text
导数：要求每份 root 的 X 是 canonical reciprocal cost，D 对同一个全局
q 无偏。D 不必等于 XS。若原 packet 是多个 iid case 的平均，可把它声明
为一个 batch-root，X 取同一批 canonical 值的平均，D 取原 batch 梯度；
此时仍满足 lemma，但单 root 的人口/费用与 pair-root 不同，必须新身份。

这不是“现有 D 的有限运行已经证明全域无偏和有限方差”：式 (2) 的二阶
矩仍取决于原 D 的二阶矩资格。此连接也没有证明 dynamic-policy generator
全图梯度，或正即时效用的 recursive NDU。它给出了一个不依赖独立 A_K
normalizer、能保持同一全局 proper 目标排序的新实现路线；正式执行需要
新的 profile/source/预算身份，当前已封存实验保持原定义。

# 固定特征、独立 logits 预算下的原目标直接解

状态：实数算术的条件命题，未执行新的拟合。它不改变已经在 commit 20d42f8a 冻结的 WSP v1 ridge／GD 比较。本文识别一个可直接消去末层优化的特例，并明确可达性和有限精度要求。

## 1. 问题与条件

保留原固定 H、末层 theta_j=[W_j,b_j]、X=[H,1]、语音有效 mask 和原目标 q_ij。只在有效坐标要求 |x_i theta_j|<=b，其中 0<b<=log(2)/2。没有额外参数范数上界或跨输出列约束；若存在保护约束，则按第3节处理。

令 s=tanh(b)，对每个有效坐标定义

\[
a^*_{ij}=\operatorname{clip}(q_{ij},-s,s),\qquad
z^*_{ij}=\operatorname{atanh}(a^*_{ij}).
\]

这些是原目标 q 的盒内最优输出；不是把评分目标改成裁剪后的值。原 MSE 始终使用未改动的 q。

对输出列 j，令 I_j 为有效训练行，X_j=X[I_j,:]。如果 I_j 为空，该列保留父参数。否则假设

\[
r_j=z_j^*-X_j\theta_{0j}\in\operatorname{range}(X_j).
\tag{1}
\]

X_j 满行秩是充分条件，但不是必要条件。完整 X 满行秩保证任意行子集都满行秩；低秩或重复特征不能自动满足(1)。

## 2. 同时达到每条样本的最小 MSE

取

\[
\Delta\theta_j=X_j^+r_j,\qquad
\theta_j^*=\theta_{0j}+\Delta\theta_j.
\tag{2}
\]

由(1)，X_j X_j^+r_j=r_j，故有效训练 logits 恰为 z_j^*，满足盒约束。tanh 在 [-b,b] 上严格递增，其输出恰覆盖 [-s,s]；对任意 q，平方距离在这个闭区间的唯一最小值取于投影 a^*。于是每个有效坐标的平方误差均不大于任何可行候选。有效长度加权为正，因此同时得到所有样本

\[
\ell_i(\theta^*)=\min_{\theta\ {\rm feasible}}\ell_i(\theta),
\qquad
Y_i^{speech}(\theta^*)\ge Y_i^{speech}(\theta).
\tag{3}
\]

所有 image 原子固定。原 profile 的

\[
F(Y)=\mu-\beta(\sqrt{1+\operatorname{Var}(Y)}-1),\quad
h(U)=1.02U+.005\log\cosh U=F
\]

在 Y∈[-4,0]、beta=.1 的合法域中对每个 Y_i 严格递增：

\[
\partial_iF=p_i\left(1-\frac{\beta(Y_i-\mu)}
{\sqrt{1+\operatorname{Var}(Y)}}\right)
\ge p_i(1-.1\cdot4)>0.
\]

同时 h'(U)>=1.015>0。由(3)，theta^* 因而是该固定训练问题的原 F 和原 U 的**全局最大解**。无需把 tanh MSE 或 NDU 换成 logits 平方误差，也不需要反向传播或梯度下降来选择这个实数解。

这一步最优性来自所有原子的逐坐标共同改善，而非一般非线性 NDU 自动有闭式解。原 profile 的正概率、支持范围、原 mask 与固定 image 部分均不可省略。

(2) 是从父参数出发满足所有 z_j^* 的最小 Euclidean 范数改动。它来自 Moore–Penrose 最小范数性质；全体解还可加 ker(X_j) 中的向量。逐列相加给最小 Frobenius 的整头改动。并非所有这些解都有相同留出行为。

## 3. 加入线性保留约束

若要求 K Delta theta_j=0，取 Z 为 ker(K) 的标准正交基，满足 ZᵀZ=I。将(1)替换为

\[
r_j\in\operatorname{range}(X_j Z).
\tag{4}
\]

此时

\[
\Delta\theta_j=Z(X_jZ)^+r_j
\tag{5}
\]

同时保留 K 指定的响应并达到相同逐坐标最优，因此仍全局最大化上述训练 F/U。Z 的列标准正交保证(5)也是带保护条件的最小范数改动。

如果(4)不成立，则精确原子级共同最优不可达。用伪逆得到的投影只解其线性最小二乘问题，不能继续称为原 tanh/NDU 全局最优。参数范数限制、多个输出共享稀疏参数、量化字长或非线性上游可调都可能另加约束，破坏这个直接解。必须重新求解实际交集。

## 4. 本轮为何仍保留独立 ridge v1

当前 v1 预声明的是正则化 proxy 方向、训练 slab 内有限 ray 和完整目标重评；它未假设 X_j 满行秩或可稳定插值，也不在看到结果后增加这个臂。因此本文没有改写 v1 的胜负、成本、搜索预算或已声明比较。

(1)/(4) 是实数可达性要求。SVD 的数值非零奇异值不等于对存储 binary64 数据的严格秩证明；小奇异值还会放大参数改动和浮点残差。有限数据上的可插值性尤其不等于有用状态表示。全局训练最优甚至可能严重弱于零输出或条件均值的开发集质量。

对于新实验，必须先独立冻结可达性验证、最小奇异值或残差/参数范围控制、实际 dtype、失败规则、含整个准备成本的比较和未暴露评价集合。原 alpha v1、原 trial 日志与结果全部保留。本轮未执行这套新实验，不将理论可达解算作已写入的权重。

该结论同样适用于满足条件的其他固定特征模型，并不是 HCSN 独有优势。HCSN 的潜在特色仍是动态状态、首达/恢复、解析算子和可组合约束；末层可达性只提供其中一个明确的非 BP 拟合入口。

## 5. 来源

原数据、mask、W/b 和 NDU profile 绑定见 [WSP_SPEECH_EDIT_PROTOCOL.zh.md](WSP_SPEECH_EDIT_PROTOCOL.zh.md) 与 [NDU_SPEECH_FEATURE_CACHE.zh.md](NDU_SPEECH_FEATURE_CACHE.zh.md)。本文为本轮增量推导，不将它归为金融原论文、theta 基础理论或已经完成的新实验。


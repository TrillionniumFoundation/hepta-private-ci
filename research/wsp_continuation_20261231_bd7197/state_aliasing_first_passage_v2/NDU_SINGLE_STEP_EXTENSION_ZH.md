# 首达状态别名：当前单步 NDU 的解析下界

## 固定目标与历史

使用仓内已固定的目标
\[
F(X)=EX-\beta\Delta(\sqrt{1+\operatorname{Var}(X)/\Delta}-1),
\quad \beta\ge0,\ \Delta>0.
\]
目标原文：[完整收益 L2 稿](../new_math_supplements/complete_return_l2_transfer_v1/COMPLETE_RETURN_L2_TRANSFER_ZH.md)，Git blob 48480fcc289d2ac6e77eb8ebce48cf611df275f3。本文不将多期递归替换为一次 F。

同目录首达反例在同一个生成律中先观测 \(C\sim\mathrm{Bernoulli}(1/2)\)，令四相位循环的初始相位为 \(X_0=C\)。完整历史保留 C，压缩状态丢弃 C，所以两种正概率历史的已知初始相位分别为0与1，而二状态 belief 相同。仅观察低区间并不能识别初始相位。令 \(u=\lambda T>0\)，首达高区间概率为
\(p_0=1-e^{-u}(1+u)\)、\(p_1=1-e^{-u}\)，差 \(d=ue^{-u}>0\)。这不是末时刻处于高区间的概率。

令 \(a=1/(1+\beta)>0\)，开通的净支付为 \(X_i=aB_i-c\)，其中 \(B_i\sim\mathrm{Bernoulli}(p_i)\) 是首达事件；等待支付0。费用c仅在开通时发生。定义
\[
g_a(p)=ap-\beta\Delta(\sqrt{1+a^2p(1-p)/\Delta}-1).
\]
直接求导得到
\[
g_a'(p)=a-\frac{\beta a^2(1-2p)}{2\sqrt{1+a^2p(1-p)/\Delta}}
\ge a(1-\beta a/2)>0.
\]
当p大于1/2时第二项非正；其余范围用分母至少1和分子至多1。取
\(c=(g_a(p_0)+g_a(p_1))/2\)、
\(\delta=(g_a(p_1)-g_a(p_0))/2\)。
由 \(g_a(0)=0\)、严格单调及 \(g_a(p)\le ap\)，有 \(0<c<a\)，支付有界，而且
\[
F(X_0)=-\delta,\quad F(X_1)=\delta,\quad
\delta\ge a(1-\beta a/2)ue^{-u}/2>0.
\]
此构造适用于任意固定的有限beta和正Delta，无需额外小beta假设。

## 对真实随机支付的证明

相同belief且无额外历史信息的控制器在两个历史上以相同概率q开通。条件于各历史，设内部开通随机变量 \(A\sim\mathrm{Bernoulli}(q)\) 与后续首达随机性独立。实际支付是AX，A=0时费用也不发生。

记 \(EX=\mu,\operatorname{Var}(X)=v\)。则
\(\operatorname{Var}(AX)=qv+q(1-q)\mu^2\ge qv\)。
风险函数 \(P(v)=\beta\Delta(\sqrt{1+v/\Delta}-1)\) 递增、凹且P(0)=0，因而
\[
P(\operatorname{Var}(AX))\ge P(qv)\ge qP(v),\quad F(AX)\le qF(X).
\]
这里没有把NDU错误地线性混合。每历史最优值仍分别为0与delta，连随机动作也不能超过它们。实际regret满足
\[
r_0=-F(AX_0)\ge q\delta,\quad
r_1=\delta-F(AX_1)\ge(1-q)\delta,
\]
从而
\[
(r_0+r_1)/2\ge\delta/2
\ge a(1-\beta a/2)ue^{-u}/4>0.
\]
q=0或1均达到delta/2，所以均匀逐历史平均regret的精确最优值为delta/2。随机minimax只由本证明得到至少delta/2，不能声称等号，因为随机化风险可能额外降低价值。

平均的是两个条件历史的regret，并非混合历史总体上的F。内部随机数若携带相位信息、或控制器读取额外时钟/历史，便不满足输入等价前提。

## H逆映射

固定当前单步形式 \(U(X)=H^{-1}(F(X))\)，
\[
H(v)=(1+\Delta\rho)v+\Delta\kappa\log\cosh v,\quad\rho>\kappa\ge0.
\]
以kappa区别于首达速率lambda；外加标量奖励r=0，费用已包含在X。有
\(0<m=1+\Delta(\rho-\kappa)\le H'(v)\le M=1+\Delta(\rho+\kappa)\)。
H递增、满射且H(0)=0。对x大于等于y，
\(H^{-1}(x)-H^{-1}(y)\ge(x-y)/M\)。
因此两个真实U-regret分别至少为qδ/M与(1-q)δ/M，得到
\[
(r_0^U+r_1^U)/2\ge\delta/(2M)
\ge a(1-\beta a/2)ue^{-u}/(4M)>0.
\]
正regret下界使用H导数上界，与绝对误差上界使用导数下界不同。

## 范围

完整四相位posterior能区分本例历史并选择各自最优动作。这是已知生成律、可识别初相位、明确费用和完整单步支付的反例，证明不充分状态下任意下游权重搜索仍有严格价值缺口。它不诊断真实Pocket已经存在同一缺陷，也不解决一般部分观测多期NDU的全局最优策略。

上游encoder/core编辑若能恢复所丢信息，输入等价前提就不成立，故本结论不排除整网修复。本文没有新模型、RNG、求解器或市场实验；实际checkpoint仍需状态/时钟/首达/reset/目标绑定及原父预算。

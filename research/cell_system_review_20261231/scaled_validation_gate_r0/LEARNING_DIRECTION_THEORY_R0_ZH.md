# 两分量完整 episode 先验学习：回缩与独立方向检验 R0

## 固定对象

Ω 是长度5的全部32条二值历史。原 expanded-path 精确积分给出正概率律 A、B，各自总和为1。记 Δ=B−A、Pθ=A+θΔ、θ∈[1/4,3/4]；初始符号各半，第一条观察前不作hazard转移。每条完整episode只计一次。基准 b=1/2，训练数据选 λa，独立validation不参加拟合。正确指定模型和episode独立同分布是下述概率结论的假设；重叠前缀、模型失配、实际owner关系须另外处理。

## 总体风险

定义 Rθ(λ)=−ΣxPθ(x)logPλ(x)。由ΣΔ=0及Pθ=Pλ+(θ−λ)Δ，

\[
R'_\theta(\lambda)=(\lambda-\theta)I(\lambda),\qquad I(\lambda)=\sum_x\Delta(x)^2/P_\lambda(x)>0.
\]

因此在λ与θ之间向θ移动严格降低完整episode的期望NLL。统一信息下界 Imin=ΣΔ²/max(A,B)>0 对λ∈[0,1]有效。若θ≤c<b，

\[
R_\theta(b)-R_\theta(c)=\int_c^b(\lambda-\theta)I(\lambda)d\lambda\ge\tfrac12(b-c)^2I_{min}.
\]

向上修改θ≥c>b同理。这不是分类成功率或控制NDU的结论。

## 回缩候选

用原精确凸目标在Q24格点拟合λa。将λa与b的中点向b舍入到同一Q24格点得到c；若c=b则NoUpdate，否则c严格在λa与b之间。λa、c、检验方向、validation长度和阈值都在查看validation前固定。

## 独立单向检验

向下修改 λa<c<b 时，复合原假设是 θ≥c。一条独立validation episode满足严格等式

\[
\mathbb E_\theta[P_{\lambda_a}(X)/P_c(X)]=1+(\theta-c)(\lambda_a-c)I(c)\le1.
\]

将Pθ、Pλa分别相对Pc展开，再用ΣΔ=0即得此式。独立episode的非负比值乘积E_N在原假设下均值≤1。只在E_N≥1/α时通过，Markov不等式给错误排除该复合原假设的概率≤α。向上修改把原假设换成θ≤c，证明对称。

结论在给定训练数据的条件下成立，所以λa可由训练自适应选出。通过且未发生概率≤α的错误事件时，c在θ与b之间，取得上述正期望NLL改善下界。没有把一次validation均值当成总体真值。

对预先固定K次候选取α=δ/K，union bound给同时错误采用概率≤δ。候选之间不必独立，但每次自己的validation必须满足条件。当前方案固定validation长度，不反复查看或重跑挑选结果。

## 整数形式与资格边界

长度5的原证据可写为u/D5、v/D5，D5=7372800。格点j/Q的分子N_j=(Q−j)u+jv；共同分母QD5在比值中消去。若α=1/M，验收条件为精确整数比较 ΠN_a^n ≥ M·ΠN_c^n，无log/F64/epsilon。

D5 HIA选择器的现有输入总重数上限为256。更大的validation计数不能当作它已支持的输入；宿主整数参考、后继扩大位宽的HIA检验器、原owner采用应分别资格化。本文是尚待独立审阅的推导；新的学习实验、native调用、权重采用与任务收益结果均为0。

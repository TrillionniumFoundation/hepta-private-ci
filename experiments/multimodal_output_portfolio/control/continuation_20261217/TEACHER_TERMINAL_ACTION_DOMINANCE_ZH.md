# 冻结 teacher 的终端动作价值、支配关系与训练含义

本页从已固定的四维 feature teacher 推导终端动作价值的结构，服务于同状态 action-value producer。它没有运行新训练、改变 teacher、删改合法动作或重新解释原负结果。以下精确公式属于理想实数、gamma=1 的冻结任务；实际 F64 sampler 和量化仍需各自的误差桥。

## 1. 实际质量函数与状态

来源固定为 actor `39a098712a83959c9484a92588299a60b7d1aa37`、collector/scorer `ab1ab98344b197e59ffae591afb2c5a2ec3bfba3`、前瞻训练方案 `d8ea2c973d72c2362a78d46c56ec4dc8f3cc894c`。对应仓内路径为 `global_ndu_20261216/budgeted_action_reference/budgeted_four_neuron.py`、`global_ndu_20261216/policy_only_training/held_clock_features.py` 与 `ONE_ROUND_PLAN_ZH.md`。本页读取这三个固定源的相关完整定义；不采用 actor 原来的内部自评分。

外部标签 j 仅由输入的两个符号决定。decoder 第 i 个 feature 为

\[
o(n_i)=\operatorname{sigmoid}(4\tanh n_i-2),\qquad n_i\in\mathbb N_0.
\]

令 a=o(0)=1/(1+e^2)。固定外部 squared-feature alignment 为

\[
Q_j(n)=1-\tfrac14\sum_i(o(n_i)-1_{i=j})^2
=\tfrac34+\tfrac12o(n_j)-\tfrac14\sum_i o(n_i)^2.
\]

因此 target 坐标的质量导数为 (1-o)/2>0，任一非 target 坐标的导数为 -o/2<0。n_i 是该通道**最近一次 reset 的 count**；新 count 替换旧 count，不是累加，也不把“一次命中”设成永久吸收态。该源语义是下文支配命题的必要条件。

无 reset 时四个 count 均为0，确定性质量为 Q_static=3/4+a/2-a^2。静态算法只付 initialization 与 decoder，共0.04；它不调用 policy。动态算法选择 STOP 已调用当前 policy，因此其成本不同。不能从 Q_static 相同推论两个 STOP 算法净收益相同。

## 2. TT 后的最后一个决策与预算

按 B=14、initialization=2、policy=1、refinement=(2,3,3,4)、decoder=2 的原 profile，连续两次 T refinement 后，未花费的总 budget（包含 decoder reserve）为 b=6。原 actor 中另存的可自由使用 remaining 为4；第三次 policy 消耗1后，合法动作恰为 T、A、I、STOP，V 不合法。

当前 count 为 (n,0,0,0)。第三次 T 后可自由 remaining=1；A/I 后为0。原循环仅在还能支付下一 policy 加至少一个 refinement 时继续，故三种 refinement 都随后 forced-terminal，没有第四次 policy 费用。STOP 亦立即 decoder。这个结论来自原循环条件，不能只从 horizon=4 推断还会调用一次 policy。

令 eta=0.7、rho=0.01、h=eta*rho。费用势函数归一化后的同状态动作 partition 为

\[
q_S(s)=e^{-\eta Q_j(n,0,0,0)-3h},
\]

\[
q_T(s)=\mathbb E[e^{-\eta Q_j(N_T,0,0,0)-h}\mid s,T],
\quad
q_A(s)=\mathbb E[e^{-\eta Q_j(n,N_A,0,0)}\mid s,A],
\quad
q_I(s)=\mathbb E[e^{-\eta Q_j(n,0,N_I,0)}\mid s,I].
\]

T 的 count law 使用当前 T gap；未访问的 A/I 使用其初始化 gap。count 与 gap 的原联合 law 仍由固定 kernel 给定；这里的下一状态已终止，只有 count 影响冻结 decoder。积分所有 N>=0；仅保留0..7时必须显式包住剩余概率，不能把尾部默认为0。

同状态比较使用共同的正归一化因子；“不同动作最终未花费预算不同”正体现在3h、h、0中。把这些因子全部删去会改变费用和动作排序。

## 3. 可证明的严格支配及其边界

**命题。** 在上述最后决策状态，若一个合法 refinement 通道 i 非 target 且其当前 count 为0，则

\[
q_i(s)\ge e^{h c_i}q_S(s)>q_S(s),
\]

其中 c_i 为该 refinement 的真实逻辑费用。等价地，其终端净收益逐样本不超过 STOP 净收益减 rho*c_i。

**证明。** 对所有新 count N>=0，o(N)>=a。其他坐标保持，所以

\[
Q_j(n^{i\leftarrow N})-Q_j(n)
=-\tfrac14(o(N)^2-a^2)\le0.
\]

两条路径共同支付当前 policy 和 decoder；refinement 多支付 rho*c_i。指数函数单调性及上一节准确预算因子给出逐样本 partition 比值至少 exp(h*c_i)，取期望保持不等式。h>0、c_i>0使最终严格。证毕。

例如，target 为 T 时 A/I 满足此命题；target 为 A 时 I 满足；target 为 V 且 n=0 时所有三个可 refinement 动作均满足。命题不是“任何非 target refinement 都不值得做”。

**反例：擦除已有错误 activation。** 设 target 不是 T，当前 n_T=1。若 T reset 返回 N_T=0，质量增加

\[
\Delta Q=\tfrac14(o(1)^2-a^2)>\tfrac14(4/9-1/64)=247/2304>0.02.
\]

这里 e^2>7 给 tanh(1)>3/4、a<1/8，而 e>2 给 o(1)>2/3。减去 T 的额外费用0.02后，这条路径仍优于 STOP。原有非退化 Brownian count law 对 count0有正概率。该事件足以否定“正 count 的非 target 通道也逐路径被 STOP 支配”；它没有证明这项 refinement 的期望 NDU 一定优于 STOP。

这个反例也说明，将 latest-count 状态错误改为 accumulated-count 或 absorbing-hit，会改变动作价值，可能抹掉合法的修复行为。

## 4. 有界赔率下不可删除被支配动作

确定性控制类可以将严格被支配动作概率置0。当前 logits 绝对值<=1.5 的随机策略却满足所有合法动作概率为正，最大赔率 R=e^3。删去一个合法动作会改变概率单纯形与允许策略类；支配命题不能用来改 legal mask。

在理想局部赔率集合 P_R 上，给定排序后的 q_(1)<=...<=q_(K)，前 k 个动作取高权重 R、其余取1时的 partition 为

\[
F_k=\frac{\sum_iq_i+(R-1)\sum_{i\le k}q_{(i)}}{K+(R-1)k}.
\]

对 R>1，直接交叉相乘得

\[
F_{k+1}<F_k\quad\Longleftrightarrow\quad q_{(k+1)}<F_k.
\]

所以即使 STOP 是唯一最小 q，最优高权重集合仍可能包含另一个 q 较小但被 STOP 支配的动作，以降低对更差动作的强制概率。说明性四动作例子 q=(1/3,17/50,1,1)、R=20 给 F_1=1351/3450、F_2=116/315，且 F_2<F_1。这里只是精确比例算例，不声称它是 teacher 的已观察状态。

HIA 返回的 high-set mask 因而是分布描述，不等于“执行这些动作”或单个 action ID。分布的实现还需要合法的随机选择，不能把 mask 当作四个模态同时输出。与原 shared85 参数的可实现性仍需单独处理。

## 5. 用解析 continuation 改进训练的具体位置

对固定状态 s，令当前 p 是实际合法 softmax，Z_s=Σ_a p_a q_a，J_s=-(1/eta)log Z_s。若环境、decoder与当前状态固定，仅更新该决策的 policy logits，则

\[
\frac{\partial J_s}{\partial\ell_i}
=-\frac{p_i(q_i-Z_s)}{\eta Z_s}.
\]

若 ell_i=1.5*tanh(u_i)，再乘1.5*sech^2(u_i)，按原16维 feature 对 shared85 的对应参数链式求导。使用真实同状态 q 可以直接形成局部精确改进目标，避免用一次终端采样的好坏代替每个动作的期望影响。

更具体地，冻结状态下 partition 的 score 梯度样本为 W*S_A，其中 E[W|s,A]=q_A。以 q_A*S_A 代替它是条件期望，任意固定标量投影的方差不增；这是 Rao–Blackwell 恒等式，不是已有训练耗时或质量改善的实测结论。使用区间 q 或估计归一化量时，需继续核验误差与有限样本偏差。

此式只描述最后决策的固定状态条件目标。完整 root NDU 训练还包括前序状态分布、所有决策的 score、以及必要的环境/decoder参数导数；不能只优化几个 sampled states 就声称全局 policy improvement。局部 P_R optimizer 与共享参数类之间也可能存在投影损失，应由已发布的逐步tau与全局后悔界承担。

## 6. 下一步验收对象

同状态 producer 应从固定初始行和 T gap 行产生四个 q 区间，保存完整 count-tail 处理、预算因子、外部 scorer 与状态身份。上述支配命题提供无需新 RNG 的语义交叉检查，正 count 擦除反例提供不能错误剪枝的检查。随后才接 outward量化、有理数赔率选择器及真实策略消费路径。

该 finite teacher 可以验证成本记账、reset语义和局部NDU选择链。真实文本、声音、图片和视频的联合质量仍需真实编码器/解码器与数据；本页不改变其验收对象。

# Encoder 初值何时足以支持全局 NDU 控制

把文字、声音、图片和视频编码成生成过程的初态，在数学上可以成立。但“已经有
一个 encoder”与“这个初态保留了最优控制需要的信息”是两项不同的条件。本附录
把后一个条件具体化，并给出可审查的有限时域证明和精确有理数参考检查。
它没有证明本仓实际神经 encoder 已满足这些条件。

状态压缩保持最优政策的基础思路已有 stochastic bisimulation / MDP abstraction
文献；参见 Givan–Dean–Greig (2003)，以及 Ferns–Panangaden–Precup (UAI 2004)
对近似状态差异与价值界的研究。下述 harmonic 递归界在这里直接证明，不把这些
论文关于普通折扣回报的结论直接当作 NDU 定理。

## 1. 应压缩公开历史，而不是删掉控制状态

令 h_t 为当前允许系统访问的完整公开历史：输入及缺失 mask、已观察的新输入、
已执行动作、实际输出、反馈、已收费成本和时间、剩余交付义务、外部偏好信息。
以可测映射 s_t=e_t(h_t) 作为 controller 的状态。

在当前参数和明确的 profile 下，原系统的条件动作核为

\[
K_t(dh'\mid h,a).
\]

正值 harmonic 递归定义为

\[
Q_t(h,a)=i_t(h,a)+\beta_t(h,a)
\left[\int V_{t+1}(h')^{-1}K_t(dh'\mid h,a)\right]^{-1},
\]

\[
V_t(h)=\max\left\{G_t(h),\max_{a\in A_t(h)}Q_t(h,a)\right\},
\qquad V_T(h)=G_T(h)>0.
\]

本附录先取有限 horizon、有限非空动作集合、已知核、i>=0、beta>=0，并假设全部
继续/停止值有严格正下界。随机费用、随机交付质量若影响 utility，必须已经纳入
联合核与固定递归约定。这里的最大化是在可行动作之间进行，不允许删除预算或
交付约束后再称“最优”。
若 STOP 不合法，在最大式中去掉相应停止项。一般历史空间下，各对象须可测；
动作使用固定有限标签与确定的 tie-break，合法动作图可测，从而可取可测 argmax。

足够的编码通常应保留两个部分：可训练的多模态内容表示，以及明确的控制状态。
后者包括完整 Hepta recurrent state、动态偏好 P、剩余真实预算、时限、已验证
revision、输出义务及停止状态。网络内部时间不是机器耗时，前者不能替代后者。
若控制器依赖未包含的历史，需要增广状态或使用条件 belief state。

流式输入也不能被未来未知内容的“初值”替代。初始 encoder 可生成初态与持久
context；新音频/帧/用户指令到达时，按已观察 filtration 更新 context。

## 2. 精确充分条件及证明

对每个时间 t，任取编码相同的两个历史 e_t(h)=e_t(g)=s。要求：

1. A_t(h)=A_t(g)，停止是否合法也相同。
2. G_t、i_t、beta_t 在这些历史上相同，或分别只依赖 s 和 a。
3. 对每个可行动作 a，下一编码状态的整个条件分布相同：

\[
(e_{t+1})_\#K_t(\cdot\mid h,a)
=(e_{t+1})_\#K_t(\cdot\mid g,a)
=\bar K_t(\cdot\mid s,a).
\]

终端 G_T 也必须在编码类内恒定。第三项是受控转移分布的条件，不只是输出均值、
重建误差或某个固定动作下的一项 scalar score 相同。

**命题。** 在上述条件下，在编码状态上使用相同递归定义得到的
bar V_t 满足 V_t(h)=bar V_t(e_t(h))；编码模型的最优确定性 Markov
政策提升到原系统后仍然最优。

**证明。** 终端结论由 G_T 的条件成立。若 t+1 的结论成立，则
1/V_{t+1}(h') 是下一编码状态的函数。把它对原核积分，按第三项等于对
bar K_t 积分。由相同 i、beta，所有动作 Q 相同；由相同可行集合与停止值，
最大值也相同。有限集合保证存在最大动作。逐步选择编码模型的最大动作，
相同归纳也证明其原系统价值等于 V_t。有限时域逆向归纳结束。

这说明“优化编码状态上的 NDU”何时确实解决原信息问题。它没有断言任意固定宽度
向量都能满足该条件，也没有把寻找这种 encoder 的学习问题变成已解问题。
对本仓，身份、预算、freshness、STOP 等确定字段可以直接按架构保留；语义内容
能否充分压缩需要进一步研究和独立任务评价。

## 3. 近似 kernel 的 harmonic 误差传播

现在让 i、beta、G、可行集合仍然精确保留，而推前核与已登记的编码模型满足
uniform total variation bound

\[
\operatorname{TV}\big((e_{t+1})_\#K_t(\cdot\mid h,a),
\bar K_t(\cdot\mid e_t(h),a)\big)\le d_t.
\]

TV 约定为 sup_A |P(A)-Q(A)|。假设相关下一层值全部属于
[m_{t+1},M_{t+1}]，m>0；该范围同时包含原最优值、编码最优值及其提升后
固定政策的值，或更强地统一覆盖全部可行政策。既有本目录 harmonic 稳定性证明给出

\[
|H_P(V)-H_Q(V)|
\le B_t:=
\frac{M_{t+1}(M_{t+1}-m_{t+1})d_t}
{m_{t+1}+(M_{t+1}-m_{t+1})d_t}.
\]

因此，相同 continuation 函数下的一步 log-Q 误差至多

\[
\epsilon_t=
\sup_{h,a}\log\left(
1+\frac{\beta_t(h,a)B_t}
{i_t(h,a)+\beta_t(h,a)m_{t+1}}\right).
\]

分母必须正；beta=0 且 i>0 的动作该项为0。完全相同的停止值也贡献0。
这不是从有限训练样本自动得到的 uniform 证书，而是明确的分析前提。

同一核下，harmonic 对 log-continuation 非扩张；加入非负 instant 后，
log-Q 的 Lipschitz 系数可以取

\[
\kappa_t=
\sup_{h,a}
\frac{\beta_t(h,a)M_{t+1}}
{i_t(h,a)+\beta_t(h,a)M_{t+1}}
\le1.
\]

证明可沿 log-value 的线段微分：harmonic 的正导数权重和为1，而最外层
log(i+beta H) 对 log H 的导数为 beta H/(i+beta H)。正即时效用可给
严格小于1的统一界；仅有 beta<1、i=0 时，这个 log 系数仍为1。

令 E_T=0、E_t=epsilon_t+kappa_t E_{t+1}。先比较原核作用于真实下一值与
提升后的编码下一值，再比较两核作用于同一编码函数，即得

\[
\sup_h|\log V_t^*(h)-\log\bar V_t^*(e_t(h))|\le E_t.
\]

对编码最优政策的固定提升政策 pi_bar，同样有
|log V_t^{pi_bar}-log bar V_t^*|<=E_t。因此

\[
0\le\log V_0^*-\log V_0^{\bar\pi}\le2E_0.
\]

该证明适用于原策略能使用完整历史、提升策略仅使用编码历史的比较；无需假设
近似条件下原最优值已经在编码类内恒定。若效用、预算可行集合或偏好信息也被
压缩改变，则以上只有 kernel 的界不够，不能继续套用。

## 4. 一个两输入反例

两个等概率输入 X=0、X=1 需要不同的输出动作。正确匹配的效用为2，不匹配为1。
完整输入可见时选择 a=X，始终得到2，故 harmonic value 为2。

若 encoder 将两个输入编码为同一状态，而且后续生成器/控制器都不能再访问 X，
任何固定动作的命中率为1/2；独立随机化也不能改变这个命中率。因此最优值仅为

\[
\left(\tfrac12/1+\tfrac12/2\right)^{-1}=\tfrac43,
\]

绝对损失2/3，log 损失log(3/2)。即使编码状态上的最优化完全精确，也不能恢复
已经丢掉的任务信息。若系统另外保留原始 context，本反例的“不能访问 X”前提
就不成立；这也是不必强行把全部条件信息压进单个初始向量的理由。

## 5. 已执行的有限参考及其边界

encoder_state_reference.py 使用 Fraction 完整求解有限 harmonic Bellman：

- 128个精确可压缩模型，horizon 1至8，保留类间概率但改变类内分布；
  对所有时间/原状态逐项检查真最优值、压缩值和提升政策值完全相等。
- 六种有意损坏：kernel、可行动作、停止效用、终值、instant、beta；
  精确准入全部拒绝。
- 12个近似模型，已知 TV 为1/20、1/10、1/5，检查最优值误差、固定提升政策误差、
  policy regret 均满足上式。DP 值为精确有理数；最后的 log 数值比较使用
  binary64 与明确1e-14容差，不能把它说成机器舍入证书。
- 两输入反例中101个独立随机化权重均精确得到4/3。

这些执行不实例化模型、不抽样、不调用 optimizer，也不读取 TRAIN/DEV/TEST。
它们验证声明的有限代数和参考实现，不能代替真实多模态表示的充分性或训练质量。

## 6. 连接实际训练时应保留的约束

实际 encoder 可以用联合数据建模、输入重建和任务条件目标训练；如果要支持
输出组合控制，还应检查动作条件下的未来分布或足够丰富的 continuation probes。
只拟合一个 critic 的当前标量预测，不会证明对所有后续控制都充分。

对于 harmonic，单步固定 continuation 所需的是 E[1/V_next|s,a]，但 V_next
会随任务、政策、预算及生成器版本改变。一个当前目标上的 conditional moment
一致，不等于整个受控核一致。上面的 state/value 证书也不能替代生成器训练的
C1/adjoint 误差条件；后者见 HARMONIC_CRITIC_VALUE_AND_GRADIENT.md。

定理和核身份以固定参数版本为前提。更新 encoder 或 core 后，需要同步处理
历史状态、critic target、缓存和模型身份；不能把旧编码版本的状态混入新条件核。
公开原始 context、动态偏好、成本账本和过去观察应有明确可见性边界；离线评分
target 和未实现的未来随机数不会因为方便而成为 controller 的公开输入。

## 原始文献

- Givan, Dean, Greig (2003), Equivalence notions and model minimization in
  Markov decision processes, Artificial Intelligence 147, 163–223.
  https://doi.org/10.1016/S0004-3702(02)00376-4
- Ferns, Panangaden, Precup (UAI 2004), Metrics for Finite Markov Decision
  Processes, 162–169. Authors' paper: https://arxiv.org/abs/1207.4114

文献提供状态等价与近似压缩的已有研究背景；本附录正值 harmonic 的有限时域
证明及本仓参考检查分别写明，未声称这些条件已经由大规模训练建立。

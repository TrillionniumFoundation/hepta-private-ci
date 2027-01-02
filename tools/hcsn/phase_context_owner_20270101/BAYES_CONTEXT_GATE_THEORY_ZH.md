# 两个不可变 C4 cells 的无标签上下文门

## 1. 本轮改变的结构

原单一 25-F32 候选在冻结旧任务保持门上失败，结论仍是 `NoUpdate`。本方案保存两个不可变的真实四相 cell，各自维护自己的过滤状态，再用普通观察历史的似然决定混合权重，不把旧 cell 的 posterior 交给新 cell 继续计算。

新消费者有两个 cell、50 个既存物理 F32 元素、八个联合隐状态，以及固定 episode 先验。它是显式复合模型，不是仍然只有 25 个参数的权重编辑。外围 context owner 负责流和状态归属；latent cell posterior 只由观察 evidence 更新，不接收 `law`、A/B 节点名或终端标签。

有限模型 Bayes mixture 和 HMM forward recursion 是经典方法。原始文献已给出 mixture dominance、posterior 权重递推和累计相对熵界。[1][2] 本稿的新工作是与已核验真实 C4 API、存储身份、物理时间和 checkpoint 契约连接，并严格区分终端条件损失与全序列损失。

## 2. 实际 evidence 语义

固定消费者为 `hepta-private-ci@565e0daa7b861b4f1d2f731a4bc57c58f8fe5570` 的 `phase_type_stem_20270101/model.py`，源 SHA256 为 `ae7d31f0a71ad8734af39e203930b322a46202cba63d5969a0d4e8aba5e0facd`。[3]

`Model.observe` 委托 `observe_many`。源程序先按 elapsed 构造行随机转移矩阵，再将预测状态逐元素乘以发射似然，返回归一化之前的总质量：

\[
e_{k,i}=\sum_{j=0}^3[p_{k,i-1}T_k(\Delta_i)]_j L_{k,i}(j),\qquad
p_{k,i}(j)=\frac{[p_{k,i-1}T_k(\Delta_i)]_jL_{k,i}(j)}{e_{k,i}}.
\]

在声明模型下，evidence 正是给定过去可见历史及本次设计的条件观察概率。它不是终端标签评分，不是隐藏真 phase，也不是任意代价。

同刻多个 sensor 的 `observe_many` 使用条件独立发射的乘积，时间只推进一次，cursor 只加一。若分成多个 `observe`，后续同刻调用的 elapsed 必须为零，而且事件 cursor 语义不同，不能在多个 sensor 上重复推进同一个 elapsed。

均匀初态和对称发射使第一次零时刻单 sensor 观察在两个 cell 下的 evidence 都为 `1/2`。这一事件不会辨认 cell；后续时间相关观察或同刻联合观察才可能提供可辨信息。门没有凭空获得 context 标签。

这些公式解释理想生成模型。真实源包含 binary64 计算，有限数值核对不能替代所有历史的舍入误差证明。

## 3. 生成、缺失与时间前提

设 `K∈{0,1}` 在 episode reset 时按已声明 `pi_k>0` 选定，整个 episode 内不变。给定 `K=k`，phase 从该 cell 的均匀初态出发，按固定生成元演化，观察按对应条件发射产生。

时距、sensor 选择、缺失和未来查询延迟必须可条件化而不额外泄露 K。足够条件是它们外生、在两假设下同律，且独立于隐藏过程与观察噪声。也可允许只依赖共同已观察历史的相同可预测策略，只要策略的条件概率在两假设下相同。若元数据或缺失本身依赖隐藏 K/phase，其似然也必须进入更新，仅乘现有 evidence 的本接口不再正确。

相同可预测策略的实现时程不能被误当作独立外生时程。此时完整 joint history 密度包含共同政策因子 `c(H)`，即 `P_k(H)=c(H) product_i e_(k,i)`。该因子在 cell posterior 及下文概率比中抵消；计算期望时仍用这个正规化的 joint 分布。gate 累计 log evidence 只记录观察部分，不记录政策输出概率。

原 `qualify.simulate` 的缺失概率为独立的 0.25；丢失期间累积 pending，下一次可见观察才统一推进；最后按 `pending+delay` forecast。[4] 在两个 cell 使用同一预定时程设计时，这些元数据可条件化。

调用者必须选择一种时间方式：累积 pending 后在下一次 observe 一次推进；或显式 advance 缺失时段，再只传尚未推进的 elapsed。不能重复计时。episode 内 K 切换、未知 reset 初态或选择性缺失需要另一个模型。

## 4. 定理：evidence 门与八状态 Bayes 过滤等价

令 `H_i` 为前 i 个可见事件及其共同设计。初始化 `w_{k,0}=pi_k`，更新

\[
e_i=\sum_k w_{k,i-1}e_{k,i},\qquad
w_{k,i}=\frac{w_{k,i-1}e_{k,i}}{e_i}.
\]

联合 belief 为 `b_i(k,j)=w_{k,i}p_{k,i}(j)`，八状态转移为

\[
Q=\operatorname{diag}(Q_0,Q_1),\qquad
T(\Delta)=\operatorname{diag}(T_0(\Delta),T_1(\Delta)).
\]

**证明。** 转移不改变 K，所以第 k 块预测为 `w_k p_k T_k`。乘发射似然后的块总质量为 `w_k e_k`，全八状态总质量为 `e_i`。共同归一化后，块质量就是更新后的 w，块内分布就是原 cell 返回的 p。由初态和归纳，两种递推完全相同。

无观察时间推进只改变各块内部 phase belief，因为 `T_k` 行随机，块质量 w 保持不变。未来正标签概率为

\[
q_\pi(H_i,t)=\sum_k w_{k,i}\,p_{k,i}T_k(t)(1,1,0,0)^\top.
\]

因此只需要原 `observe` evidence 和原 `forecast` 概率，不需要真 phase 或 oracle context。当前实现仍在本地调用两个真实 cell，尚未提供分布式加速或网络费用证据。

## 5. 全序列的 log regret

先固定一个外生共同设计，省略该条件。令 `P_k(H)` 为 cell k 的整段观察概率，`P_pi(H)=sum_k pi_k P_k(H)`。递推满足

\[
P_k(H_n)=\prod_i e_{k,i},\quad
P_\pi(H_n)=\prod_i e_i,\quad
w_k(H)=\frac{\pi_kP_k(H)}{P_\pi(H)}.
\]

对每个可能完整序列 z，包括在历史后附加终端标签的 `z=(H,Y)`，

\[
P_\pi(z)\ge\pi_kP_k(z),\qquad
-\log P_\pi(z)+\log P_k(z)\le-\log\pi_k.
\]

这是逐序列的累计损失界，先验各半时为 `log 2` nats。每个 episode 重新抽 K 并重置先验时，总界按 episode 相加，不能称整个任务只付一次 `log 2`。

## 6. 终端条件损失的正确界

### 6.1 逐历史界使用 posterior，而不是 prior

对于固定 H 和可能终端 y，

\[
\Delta_k(H,y)=\log\frac{P_k(y|H)}{P_\pi(y|H)}
\le-\log w_k(H).
\]

同时有精确恒等式

\[
\Delta_k(H,y)=\log\frac{P_k(H,y)}{P_\pi(H,y)}
-\log\frac{P_k(H)}{P_\pi(H)}.
\]

第二项不能删去。全序列的 `-log pi_k` 不是每条历史的终端上界。

精确反例：先验各半，某 H 满足 `P_0(H)=1/100`、`P_1(H)=99/100`，而 `P_0(y|H)=99/100`、`P_1(y|H)=1/100`。posterior `w_0=1/100`，混合终端概率为 `198/10000`，相对 cell 0 的终端额外损失为 `log 50>log 2`；两者完整 `(H,y)` 概率却相同，累计额外损失为零。这是一般概率论反例，不是新增 C4 任务样本。

### 6.2 固定真实 cell 下的期望界

若真实完整分布为 `P_k`，KL 链式法则给出

\[
\begin{aligned}
\mathbb E_{H\sim P_k}D(P_k(Y|H)\|P_\pi(Y|H))
&=D(P_k(H,Y)\|P_\pi(H,Y))-D(P_k(H)\|P_\pi(H))\\
&\le-\log\pi_k-D(P_k(H)\|P_\pi(H))\\
&\le-\log\pi_k.
\end{aligned}
\]

期望包括真实 cell 下的历史和结果；它不是固定历史的 prior 界，也不是尾部、CVaR 或有限样本保持保证。

若真实任务本身就是已声明 prior 的混合，混合 forecast 是其 Bayes 概率。相对知道 K 的 oracle，平均终端额外 NLL 为 `I(K;Y|H)`，不超过 `H(K|H)`，进而不超过 `H(K)`。不能据此声称优于知道真实 K 的 oracle。

对于已知 H，每个 cell 假设下的条件期望额外损失可写成 `D_Ber(q_k(H)||q_pi(H))`，不需要未来标签；但其解释依赖真实条件模型确实为对应 cell，不能当成未知模型的质量证书。

## 7. 不会自动闭合旧保持门

严格正发射和正先验意味着任何有限历史后的两项 posterior 均正。旧、新 cell 预测不同时，

\[
q_\pi(H)-q_{old}(H)=w_{new}(H)[q_{new}(H)-q_{old}(H)]\ne0.
\]

因此这个门不可能严格保持所有旧输出，除非两个 cell 在对应历史上预测一致，或将新 cell 权重设为零而放弃该正先验混合。统计退化能否落入预定小预算，仍需后续独立任务协议验证。`log 2` 的期望保证远大于原 `0.001` 均值和 `0.005` 尾部门，不足以闭合保持 blocker。

这是让旧、新 cell 共存并通过历史推断 context 的结构路线，不是权重训练，也不改变未知大模型的参数可识别性。

## 8. 数值条件及扰动界

接口用 log-sum-exp 更新 log posterior，不直接连乘历史 evidence。两个原 Model State 分别保存，每次调用前后校验共同 cursor、物理时刻以及固定 model/runtime/composite 身份。evidence 必须正且有限。若权重 materialize 为 binary64 时下溢为零，明确拒绝并要求更高精度，而不是默默删除 cell。

若外部已证 `|log e_tilde(k,i)-log e(k,i)|<=eps(k,i)`，加上先验 log odds 和门算术误差，则累计 log odds 误差至多

\[
\delta=\epsilon_{prior}+\sum_i[\epsilon_{0,i}+\epsilon_{1,i}]+\epsilon_{gate}.
\]

由 logistic 的全局模连续性，`|w_tilde_0-w_0|<=tanh(delta/4)<=delta/4`。若各 cell forecast 绝对误差至多 eta，混合算术误差至多 rho，

\[
|\widetilde q_\pi-q_\pi|
\le\eta+|q_0-q_1|\tanh(\delta/4)+\rho.
\]

若已知 evidence 绝对误差 beta 及已证下界 `e>=m>beta`，可使用 `|log e_tilde-log e|<=beta/(m-beta)`。单 sensor 的理想 evidence 下界至少为最小发射质量；同刻多 sensor 必须使用发射质量乘积下界，不能沿用单 sensor 下界。

本次控制只证实有限输入的数值一致性，没有给所有历史的 beta、eta、rho 证书。因此理论不等式未无条件扩展到整个浮点实现。极长历史还可能因累计 log likelihood 的有限精度触发固定一致性容差拒绝；接口不声称所有有效无限流都能在 binary64 内继续。

## 9. 实际接口与身份边界

`phase_context_gate.py` 提供 `PhaseContextGate(model_module,cells,prior)` 及 `initial / validate / observe / observe_many / advance / forecast / checkpoint / restore`。预测对象有 `probability_plus`、两项 component probabilities 和两项 context probabilities。

`composite_artifact()` 返回规范 JSON，绑定有序两工件 SHA、model identities、归一化 prior 的精确有理表达、原消费者 source/runtime 和 gate 源 SHA。`gate_id` 是复合身份，不能称为某个 25-F32 权重 identity。cell、次序、先验或源版本变化都会使旧 gate 状态失配。checkpoint 嵌入两份原 Model 规范状态，各自保留 model/runtime 检查。

外围 owner 的 context、artifact、epoch、stream、revision 用于状态归属及拒绝过期结果，不进入 latent posterior 更新。远端两个 cell 若返回 evidence，至少必须绑定相同 gate、观察摘要、历史前缀、revision 和物理时间，再原子提交；本模块尚未实现跨节点消息协议或证明其效率。

### checkpoint 缺陷、真实反例与修复

独立审阅发现首版仅检查 log posterior 归一化及有限值：在零历史 checkpoint 中把 1:1 权重改为 9:1，仍能被 restore 接受。新增固定控制真实复现三种缺陷：只改权重；同步伪造自洽的累计 evidence；偏置零历史 phase belief。首版三者均接受，保存于 `CHECKPOINT_INITIAL_FAILURE.json`。原源、runner 和协议保存在 `initial_review/`，原 36 项结果保留在 `control_run_001/`，没有改写成修后结果。

修后增加必要关系

\[
\log w_k\simeq\log\pi_k+\log L_k-\log L_\pi,\qquad
\log L_\pi\simeq\operatorname{logsumexp}_k(\log\pi_k+\log L_k),
\]

以固定绝对 log 容差 `1e-10` 检查。零观察 cursor 另要求原先验、零累计 log evidence 和均匀 phase；物理时间允许为正，因为 `advance(initial,dt)` 是合法的非信息时间推进。修后三个反例全拒绝，记录在 `CHECKPOINT_FIXED_RESULT.json`。

这些是代数和身份一致性的必要条件，**不是任意可改写 checkpoint 的历史真实性证明**。非零历史仍可人为构造自洽内容；来源保证应来自可信 owner 保存的 checkpoint 摘要及 revision 链，或从可信原输入重放。本模块不以内部代数检查替代该来源契约。

## 10. 冻结验证与实际计数

首版协议 SHA256 为 `389759018bb5aa462886b8b1896c1816ba5a1a4da85351419e2df4f558ad3392`。首轮用两个既存真实工件和五个固定控制事件，36 项通过，但没有覆盖后发现的 checkpoint 缺口。

修后 `DETERMINISTIC_PROTOCOL_V2.json` 的 SHA256 为 `8ce2cebaf7b161ef56e9166452bac71d70f4e82bf500ccff3338e3ee29108602`。五个主事件、prior、两个工件和数值参考均不变，增加 checkpoint 反例、合法零观察正时间状态和非零历史 log evidence 错配控制。`control_run_002/GATE_CONTROL_RESULTS.json` 共 **41 项通过**。

独立参考采用八乘八 block-diagonal 生成元的 SciPy matrix exponential，直接维护未归一化联合质量，未用消费者 transition 实现作为参考。最大 joint posterior 和 evidence 差均为 `1.1102230246251565e-16`，forecast 差为零，累计 log likelihood 差为 `4.440892098500626e-16`。修前修后主控制结果一致。

修后单次控制的推断调用为两次 cell initial、六次直接 observe、两次直接 observe_many、四次 advance、两次直接 forecast，以及 advance 内部另四次 forecast；加载两个既存工件。checkpoint、restore 和身份序列化单独处理，不计成推断。两次三反例执行分别只加载两个工件、初始化两个 cell，没有 observe 或 forecast。修后重放不是新增独立科学样本。

修后源 SHA256 为 `bac9dc207b78f826de43e12bfe8b7d768095908bb3def25b8ac28d2a8034743f`；本两工件及各半 prior 的 composite gate ID 为 `5837a9369c42b9e0a243423a511df8942189a73a1596a5f223c9f05ba2ca10c1`。本节 gate 控制均无随机抽样、无旧 12k 面板读取、无 teacher 工件、无任务终端标签、无权重编辑或生产采用；随后 owner 的既有历史机械重放单独记录。

## 11. 与 caller-context owner 的真实机械接入

另一个 agent 将修后 gate 接入了显式 Python owner，并在 12 条既有、已去除 law/group/origin/终端标签字段的历史上进行机械重放，每条都送入两个 caller context。它不是按来源标签挑 cell，而是在两个 context 内运行同一门。原 owner 源保持冻结，仅增加显式 composite bridge。

本 agent 只读独审该 bridge、原 owner、runner、协议和结果，40 项通过，记录在 `COMPOSITE_OWNER_INDEPENDENT_REVIEW.json` 与 `COMPOSITE_OWNER_REVIEW_ZH.md`。原执行中的 16 项机械比较通过，不被冒充为40次新增模型实验；本独审没有再次推断或采样。

原 owner 路径有 568 次 gate 更新、1,136 次 component 更新和24次 gate forecast。由于 runner 每次同时运行直接 gate 作独立机械参考，实际两分支总计 1,136 次 gate 更新、2,272 次 component 更新、48次 gate forecast及96次 component forecast；component initial 共96次。另有一次完全相同的重试，只返回既有回执，不新增模型调用。

这是单进程状态归属与数值一致性接入。固定历史重放没有产生新的质量门结论；原 `NoUpdate` 字节未变。全历史舍入证书、持久所有权、跨节点采用和新结构的旧任务保持仍分别未闭合。

## 原始资料

[1] Marcus Hutter, *Optimality of Universal Bayesian Sequence Prediction for General Loss and Alphabet*, JMLR 4, 971–1000 (2003)，第 2.2–2.4 节。https://www.jmlr.org/papers/volume4/hutter03a/hutter03a.pdf

[2] Lawrence R. Rabiner, *A Tutorial on Hidden Markov Models and Selected Applications in Speech Recognition*, Proceedings of the IEEE 77(2), 257–286 (1989)，forward recursion。https://www.ee.columbia.edu/~dpwe/e6820/papers/Rabiner89-hmm.pdf

[3] 原消费者：https://github.com/TrillionniumFoundation/hepta-private-ci/blob/565e0daa7b861b4f1d2f731a4bc57c58f8fe5570/tools/hcsn/phase_type_stem_20270101/model.py

[4] 同版本时程与缺失机制：https://github.com/TrillionniumFoundation/hepta-private-ci/blob/565e0daa7b861b4f1d2f731a4bc57c58f8fe5570/tools/hcsn/phase_type_stem_20270101/qualify.py

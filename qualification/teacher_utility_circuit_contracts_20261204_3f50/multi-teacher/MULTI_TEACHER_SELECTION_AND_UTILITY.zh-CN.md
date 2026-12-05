# 多教师怎样提供可验证的增益：标签冲突、反馈条件与实际 Cell 接线

## 结论与范围

**新增教师可以提供新的正确标签或互补的决策规则，但“教师更多”“意见更一致”和“任务效用提高”是三个不同命题。当前最小可行方向，是在冻结动作语义与候选的条件下，以独立任务反馈筛选真实观测标签，再沿既有 Replay、ModelUpdate、数值保持和独立评估入口形成候选。**

本报告给出三个可以逐式检查的正面条件：平方损失下固定权重融合的风险分解；真正全反馈下的专家加权界；预声明有限上下文分区下的分区比较器界。同时给出无真实反馈时不能择优的两世界反例，以及不能把这些数学结论直接套进当前 ActionOnly/Q24 API 的具体原因。这里没有新 benchmark、数值脚本、模型调用、Rust、Cargo、HIA 或生产修改；所有例子均手推。此前已执行的 native 结果只用于说明源的身份与范围，不作为本报告新的实验。

计划在新阅读前固定为 PLAN.json，5,789 B，SHA-256 d652098a9a04d10847f939bbc97cfea6ff3daa2fb10afeb19172b2ff70959d84。新阅读覆盖 11 个完整实际源，100,222 B，逐 SHA-256、Git blob 与各自冻结清单核对；SOURCE_READ_SCOPE.json 保存全部身份、完整本地副本和版本分界。本文的 S01–S11 对应该索引。三篇新论文仅在 §9 作短范围综述，主篇为本次独立推导与源码约束。

尤其不能把这里的不同层拼称一个已经编译的工作区：

| 层 | 本次读取的源 | 可以支持什么 |
|---|---|---|
| 已发表 Worker 最终源 | S01 teacher capture、S02 Cell input、S03 Cell sample | 已有实际观测与样本形成合同。S02 最终 bytes 与其测试前身不同，不能声称本次重测了最终 bytes |
| 固定 113391e5 的原 Neuron | S04 target domain、S05 action context、S06 ridge | 原 ActionOnlyOneHot、SUM ridge、量化与预算语义 |
| 已发表 D 的单个最终模块 | S11 dual update | dual 也要求同一个严格 one-hot target 域；不是新的软标签入口 |
| 冻结的 Q3A/D3 V2 Worker 候选源 | S07–S10 material、异步 owner、授权与 dual 选择 | 实际候选 caller 及权限切面，状态仍是 SOURCE_ONLY，不能继承 Worker 或 Neuron 整包资格 |

## 1. 先分清四种身份和三种收益

设教师数为 \(K\)，有限动作数为 \(C\)。两者没有关系：现 teacher profile 的 2–16 是动作数限制，不是已实现的教师池大小。记一个预决策任务状态为 \(x\)，学生可消费的特征为 \(z=\phi(x)\)，真实任务标签或效用的来源另行规定。

有四种经常被混淆的身份：

1. **动作坐标身份。** 有序 action IDs、schema、数值列和下游工具语义必须一致。相同文本名称不足以证明相同工具、参数或效果；不同 action 顺序也不能不经转换就平均列。
2. **物理教师调用身份。** 请求、实际连接/turn/item、最终可见输出和完成关联，说明这次观察从何而来。它不自动证明被服务的权重与宣称模型完全相同。
3. **逻辑任务身份。** 同一输入状态/任务的多次教师回答是多次物理工作，仍可能只覆盖一个逻辑任务。改变 request ID、nonce、用户别名不能增加任务覆盖。
4. **收益反馈身份。** 谁依据哪个冻结规则检查正确性、动作结果或用户效用，是否观察完整终态、是否独立于正在选择的教师。这一层不能由教师对自己的置信度代替。

相应地，要区分“更接近教师标签”“更低独立标签预测损失”和“执行策略获得更高任务效用”。前者可以是训练目标；后两者分别需要标签反馈和真实状态/执行评价。动作标签答对仍不等于工具执行成功，工具退出 0 也不等于整个任务完成。

S01 的 NativeTeacherProfileV1 只构造有序有限 action schema 并计算其摘要；摘要中没有教师胜任力参数。S05 的 CellActionHeadTrainingSpecV1 更明确：上下文摘要绑定的是声明，不认证 teacher truth、consent、fresh tasks 或 adoption。Q3A 将 action_semantics_digest 设为这个 teacher profile digest，而没有新增“教师可靠性证明”。这属于当前明确的合同边界，本文没有把它称作被利用的权限漏洞。[S01：profile 构造；S05：7–58；S07：201–215]

## 2. 当前源码实际能接收哪些教师材料

### 2.1 已有入口是一条可见 final action，不是任意训练向量

S01 仅从绑定的真实 AppServer 观察链中接收符合原连接/版本/home/thread/turn 条件的完成事件。目标必须是最终 AgentMessage、具有规定 phase、可解析为严格 action_id 对象，并属于冻结有序动作表；重复完成或相关异常会拒绝这份可选标签。PendingTeacherAnswer 的落定还在原 durable settle 之后。得到的私有材料为 DENY_ALL。

这些限制能证明“哪次实际可见回答被解释成哪一个动作”，不证明回答正确、隐藏 CoT 完整、后续工具已执行或当前拥有采用权。本文没有读取三篇论文的教师实现，也没有用它们的 reliability proxy 改写此入口。[S01 全文]

S02 的已发表 profile 使用固定 ByteClass64 特征，不是后来 C1 的 Ordered UTF-8 profile。它在真实发送前由 SharedEncoderOwnerV1 产生 batch，绑定 request、parent generation、encoder、输入/特征摘要和 consumer；不能用磁盘 JSON 冷铸同等 capability。后续 Q3A 候选采用其冻结组合的 projection，本文保留版本区分。[S02 全文；S07：209–229]

### 2.2 当前 Replay 读回才形成 one-hot 样本

S03 的 read_action_sample 同时核实际 current Replay、consumer/purpose、输入 profile、可见 teacher answer、request 以及原 pre-target 材料。其数值目标严格为：被观测 action 所在坐标是 \(Q=2^{24}\)，其余为 0。row ID 绑定物理 observation owner/generation、request、terminal、item、profile 和 action，特意不以 policy 续期当作新工作。样本依然 DENY_ALL。

因此：

- 对同一已观测回答换一份 Replay 许可，不会得到新的物理样本身份。
- 三个教师分别真实作答可以有三个物理 row ID，但这不证明三个独立任务，更不证明三份知识增量。
- 相同 action schema 的另一个 owner 所持 batch，不能直接替换此 owner 的私有输入。
- Replay 是当前这次源用途的检查；不是 ModelUpdate、工具执行、Chain adoption 或奖励许可。[S03 全文]

### 2.3 现有训练器有更窄的组合范围

固定 113391 原 S04 的 TargetChannels::ActionOnlyOneHot::accepts 要求长度恰等于动作数，恰有一个 Q24 的 1，其余全 0。S11 的 new_for_action_only_dual 也调用这个 validation。**教师均值 \((1/2,1/2)\) 不是这两个入口可接受的目标。** 不能改一个 profile 字符串、伪造另一条 observed answer、或把均值四舍五入后声称完成了同一融合目标。[S04：19–32、87–103；S11：117–156]

Q3A 的 prepare_finite_material 要求 training、retention 都非空，合计不超过 32 行；所有选中 request 来自同一个 capture owner 的实际 rows，并与同一个 profile 匹配，选中 ID 也不可重复。因此最多 31 个 training rows。这是一次有限候选材料，不是无界累积的多教师学习器。[S07：156–189；S10：44–59]

若不同教师只能通过不同 owner/profile 取得材料，当前 selector 不会因 schema 摘要相等就自动接纳它们。可实施方案应先选择一个已有真实标签，或另行设计能逐 owner 读当前源用途的明确新 profile；不能在旁路拼一个看似合法的 numeric dataset。

## 3. one-hot 平方损失究竟学到什么

### 命题 1：不受函数类限制的最优解是所给标签的条件均值

令 \(Y\in\{e_1,\ldots,e_C\}\)，\(m(z)=\mathbb E[Y\mid Z=z]\)。对任意预测向量 \(f(z)\)，展开并利用 \(\mathbb E[Y-m(z)\mid z]=0\)：

\[
\mathbb E[\|f(z)-Y\|^2\mid z]
=\|f(z)-m(z)\|^2+
  \mathbb E[\|Y-m(z)\|^2\mid z].
\tag{1}
\]

因此，在所有可测预测函数中，条件平方风险由 \(f=m\) 最小化。这是标签来源的均值：若 \(Y\) 是教师意见，得到的是该教师采样/选择规则的条件意见分布；若 \(Y\) 来自独立任务真值，则才是该真值条件分布。

若先以 \(\alpha_j(z)\) 选择教师，再采其标签，所得均值为
\[
m_{\rm teacher}(z)=\sum_{j=1}^{K}\alpha_j(z)
  \Pr(Y_j=\cdot\mid Z=z).
\tag{2}
\]
它不因教师数增加就等于真实任务的 \(\mu_*(z)\)。如果训练数据按不同教师的状态访问频率收集，\(\alpha_j(z)\) 还包含访问与样本选择偏差。

这不是声称当前 Cell 拟合器直接返回式 (1) 的解。S06 实际求的是有限样本 SUM 误差加相对 parent 的 ridge，bias 也罚；预测被限制在冻结特征的 affine head，求解后还量化 Q24、检查参数范围/增量和 generation。S04 冻结 value、uncertainty 和 abstain 参数，Q3/D 还做 retention、证书和权限检查。有限批次、模型容量、正则和量化都会改变实际候选。[S04：87–103；S06：213–337；S11 全文]

### 命题 2：重复同一任务改变训练权重，不增加任务覆盖

对同一特征 \(z\) 的若干教师 one-hot 标签，令 \(a_j\geq0\)、\(A=\sum_j a_j>0\)、\(\bar y=A^{-1}\sum_j a_j e_{y_j}\)。有精确恒等式
\[
\sum_j a_j\|f-e_{y_j}\|^2
=A\|f-\bar y\|^2+
\sum_j a_j\|e_{y_j}\|^2-A\|\bar y\|^2 .
\tag{3}
\]

右侧最后两项与 \(f\) 无关。这说明重复标签在纯二次目标中可以解释为一个带总权重 \(A\) 的均值目标；不说明当前 one-hot API 支持此压缩，也不允许丢失逐行授权、来源或预算。

原 S06 的普通 ActionOnly 样本权重为 1，目标是 SUM。把一个逻辑任务的真实教师调用从 1 次增到 \(K\) 次，会提高它在目标中的权重；复制整个数据集 \(r\) 次，若仍用同一 \(\lambda\)，等价于相对数据项把 ridge 降为 \(\lambda/r\)。这不是免费增加独立信息。

应分开保留 physical invocation、logical task/cluster、statistical draw 和 contribution identities。当前 row ID 做了物理来源去重；没有据此获得跨教师任务独立性。若要做到“每逻辑任务总权重为 1”，需要明确的新样本权重/选择合同，或只保留一条经独立判断接受的真实 one-hot 来源；不能以克隆请求实现任意权重，再声称沿用原目标与样本量。

## 4. 新增教师什么时候帮助、什么时候伤害

以下只讨论固定任务分布、固定动作坐标和独立真值 \(Y_*\) 的平方风险。记 \(\mu_*=\mathbb E[Y_*\mid z]\)，旧预测为 \(m\)，新增教师预测为 \(q\)，加入比例 \(0\leq\varepsilon\leq1\)，\(m'=m+\varepsilon(q-m)\)。由式 (1)：

\[
\begin{aligned}
R_z(m')-R_z(m)
&=2\varepsilon\langle m-\mu_*,q-m\rangle
  +\varepsilon^2\|q-m\|^2 .
\end{aligned}
\tag{4}
\]

这是精确式，不需要教师误差独立。若 \(q\ne m\)、\(\varepsilon>0\)，改善的充要条件为
\[
\langle m-\mu_*,q-m\rangle
<-\frac{\varepsilon}{2}\|q-m\|^2 .
\tag{5}
\]
自报置信度、displacement 大小、与旧教师意见一致，均没有出现在这个真值条件中。

手推两个边界：

- 旧教师已正确：\(m=\mu_*=e_1\)、\(q=e_2\)。新增后的风险增量为 \(2\varepsilon^2>0\)。即使 \(\varepsilon<1/2\) 时 argmax 暂未改变，概率/score 的平方损失已经恶化。
- 原预测 \(m=(1/2,1/2)\)，真值 \(e_1\)，新增 \(q=e_2\)，取 \(\varepsilon=1/2\)。旧损失 \(1/2\)，新预测 \((1/4,3/4)\)、损失 \(9/8\)，增量 \(5/8\)。没有采用数值脚本。

也有正面充分条件。对预先固定的常数权重 \(w_j\geq0,\sum_jw_j=1\)，令 \(\bar q=\sum_jw_jq_j\)，逐样本有
\[
\sum_j w_j\|q_j-Y_*\|^2-\|\bar q-Y_*\|^2
=\sum_jw_j\|q_j-\bar q\|^2\geq0.
\tag{6}
\]

所以在相同真实评价分布上，固定凸融合的风险不超过加权平均风险；若所有教师相对 incumbent 的独立真实风险都有严格改善，固定融合也改善。它不保证比最优教师更好。若权重依赖状态，不能仅凭每个教师的全局平均风险好，就推出路由后的风险好；需要条件风险信息或直接评价冻结后的路由器。

还有一层实际投影误差：即使理想融合 \(\bar q\) 好，最终受约束学生 \(f=\bar q+e\) 满足
\[
R(f)-R(\bar q)
=2\mathbb E\langle \bar q-Y_*,e\rangle+
 \mathbb E\|e\|^2 .
\tag{7}
\]
不能把教师侧的正面条件直接转移给量化 head。应评估最终真实候选 bytes、真实 encoder 和动作执行规则。数值目标差证书可以约束指定经验目标的求解误差，不能凭空给出未知 \(Y_*\)。

## 5. 没有额外任务反馈，来源再清楚也不能总是选对

构造两个世界。输入与状态、所有可见请求和签收、teacher profile、两个真实教师的输出均完全相同：教师 A 报 action 0，教师 B 报 action 1。世界 \(W_0\) 的真实任务标签为 0，世界 \(W_1\) 为 1；在选择之前，这个差别没有任何可见反馈。

令任意选择规则在这些相同观察上以概率 \(p\) 选择 A。其正确率在两世界分别为 \(p\) 与 \(1-p\)，故
\[
\min\{\operatorname{Acc}(W_0),\operatorname{Acc}(W_1)\}\leq1/2.
\tag{8}
\]
等先验平均也恰为 \(1/2\)。允许同种随机源、更多未提供新真值信息的重复问答、可验证的完整调用 provenance，都不改变这个不可区分性。

这是有限信息条件下的命题，不是否认全系统能进步。以下任一项都可能破坏前提：真实工具结果揭示任务差异、可信参考标签、获授权的新状态观察、有真值验证的教师纠错、或可以检验的数学/程序性质。新反馈也有自己的适用范围：一个 checker 只证明其检查的性质；用户满意度需处理缺失/延迟；一个动作的结果一般不揭示另一动作的反事实结果。

因此 teacher selection 的真正缺口是一个能改变上述观察分布的、当前获授权的反馈入口。单独新增 reliability JSON、签名字段、模型名称或更多自评，并不能填上它。

## 6. 真正全反馈时，可以给出的在线保证

### 6.1 协议与逐轮界

固定 \(K\geq2\) 个教师/专家身份以及评价规则。每轮先冻结其预测和当前权重 \(p_t\)，然后收到同一状态上的完整损失向量 \(\ell_t\in[0,1]^K\)。数学上损失序列可以非平稳，甚至依赖已公布的混合权重；这里不要求 IID。它必须确实是一套可比较的完整损失，而不是把未执行或未验证的教师填成 0。

以
\[
w_{1,j}=1,\qquad
p_{t,j}=w_{t,j}/W_t,\qquad
w_{t+1,j}=w_{t,j}e^{-\eta\ell_{t,j}},\quad \eta>0
\tag{9}
\]
更新，\(W_t=\sum_j w_{t,j}\)。这与原 Hedge 的全 loss-vector 协议相接 [P4]；下面的常数由本报告独立推导，不照抄论文的另一参数化界。

令 \(X\) 以概率 \(p_{t,j}\) 取 \(\ell_{t,j}\)。定义 \(h(s)=\log\mathbb E e^{s(X-\mathbb EX)}\)。倾斜分布仍支撑于 \([0,1]\)；其均值为 \(\mu\) 时，\(X^2\leq X\) 给出方差至多 \(\mu(1-\mu)\leq1/4\)。所以 \(h''(s)=\operatorname{Var}_s(X)\leq1/4\)，且 \(h(0)=h'(0)=0\)。积分得到 \(h(-\eta)\leq\eta^2/8\)，于是
\[
\log\frac{W_{t+1}}{W_t}
\leq-\eta\,p_t\cdot\ell_t+\frac{\eta^2}{8}.
\tag{10}
\]
另一方面 \(W_{T+1}\geq e^{-\eta L_j}\)，其中 \(L_j=\sum_t\ell_{t,j}\)。对式 (10) 求和并用 \(W_1=K\)：
\[
\sum_{t=1}^T p_t\cdot\ell_t-\min_jL_j
\leq\frac{\log K}{\eta}+\frac{\eta T}{8}.
\tag{11}
\]
若预先固定期限 \(T\)，取 \(\eta=\sqrt{8\log K/T}\)，上界是 \(\sqrt{T\log K/2}\)。未知期限需另用预声明的分段/学习率协议及其相应界；不能根据最终好看的区间事后挑期限或重置权重。

式 (11) 界定的是混合损失 \(p_t\cdot\ell_t\)。若实际只随机选择一个教师，不能逐次把它等同于已实现损失；至少还需损失向量在该次抽样之前确定、抽样随机性与之条件独立，才能转为条件期望，概率型路径保证则另需集中界。若环境看见所抽动作后才改变反事实损失，这个转换不成立。

即使式 (11) 的 regret 很小，最佳教师仍可能在所有任务上都错；相对比较界不是绝对有用性的证书。标签预测可以使用归一化 Brier loss：
\[
\ell_{t,j}=\tfrac12\|q_{t,j}-e_{y_t}\|^2\in[0,1],
\quad q_{t,j}\in\Delta^{C-1}.
\tag{12}
\]
若真值 \(y_t\) 已独立获得、全部 \(K\) 个预测确实保存，就能在一次标签反馈后计算完整损失。凸性也使理想概率混合的损失不超过 \(p_t\cdot\ell_t\)。式 (4) 使用未归一化平方损失，不能漏掉这里的 \(1/2\)。

但当前 Cell action logits 是有界整数分数，不承诺位于概率单纯形；当前目标也是 one-hot 而非允许任意 soft target。因此应用式 (12) 还需要明确、冻结的概率化/评分读出 profile；不能直接把原 logits 当 probabilities。若用实际离散 action 的 0/1 错误，也必须在可验证标签下定义，不等同于未执行工具的收益。

### 6.2 best-fixed 不是每个状态都选对

令两个上下文交替，损失向量依次为 \((0,1)\)、\((1,0)\)。每一对结束时两个教师累计损失相同。等初始权重的式 (9) 在第一轮损失 \(1/2\)，第二轮已偏向上一轮赢家，损失为 \(1/(1+e^{-\eta})\)。一对合计
\[
\frac12+\frac1{1+e^{-\eta}}>1.
\tag{13}
\]
固定教师一对损失都是 1；看上下文总选对的 oracle 是 0。例如手取 \(\eta=\log3\)，一对为 \(5/4\)。若采用随总期限变化的有效 \(\eta\)，式 (11) 仍可成立，但相对 context oracle 的差距仍可线性增长。这个例子不是对 Hedge 的反例，而是说明其比较器是什么。

一个可构造的扩展是预声明 \(M\) 个上下文分区，每区各自维护 \(K\) 个权重，要求分区只读决策前可用信息。令总期限 \(T\) 事先固定，第 \(m\) 区实际访问 \(T_m\) 次。对所有分区使用同一预先固定的 \(\eta\)，分别使用式 (11) 后求和，再取 \(\eta=\sqrt{8M\log K/T}\)，得到相对“每区一个最佳固定教师”的界：
\[
\frac{M\log K}{\eta}+\frac{\eta\sum_m T_m}{8}
=\sqrt{MT\log K/2}.
\tag{14}
\]
空分区只让这个上界更保守，不需要提前知道各 \(T_m\)。代价是 \(O(MK)\) 权重状态、仍需完整反馈，并且比较器只在这个固定分区中。未知状态、后续重分区、教师替换或删除、teacher version 改动都要另定比较器与状态迁移；不能免费继承旧 regret。这个路由器尚未在本报告中实现。

### 6.3 agent 执行链还有一层区别

上述界比较的是同一实际状态序列上的 loss vectors。假如选择某教师的动作会改变下一工具状态，那么“整段都使用教师 A”会访问另一条轨迹；式 (11) 不是对那条反事实轨迹的 policy regret 保证。

若每轮只执行一个动作 \(a_t\)，观测 \(R(s_t,a_t)\)，它不提供全部 \(R(s_t,a)\)。要改用 bandit/off-policy 方案，必须有真实、决策前记录的选择概率、被允许动作上的正支持、适用的无混杂/状态假设、延迟和删失处理，以及新的方差/成本分析。本文不把常量 propensity、模拟工具结果或教师自评当作这些条件。权限拒绝的动作不能为了满足探索概率而执行；缺失反馈也不能按成功或失败随意填补。

## 7. 最窄可实施闭环：先筛真实标签，再形成候选

当前可复用的是严格 observation/sample/preparation/authorization/attempt 链；缺的是教师池选择与独立任务反馈的真实 owner 和 caller。建议第一片只做**单条真实标签的筛选**，保留现有 one-hot 域，而非先实现软均值和新求解器。

| 阶段 | 可复用的真实入口 | 必须补足或冻结的条件 |
|---|---|---|
| 固定任务和动作语义 | NativeTeacherProfileV1、NativeFiniteCellProfileV1 | 另外绑定逻辑任务/状态版本、action→实际工具语义、候选/parent、教师池版本。schema 不是 competence |
| 取得教师答案 | 原 pre-send owner batch 与 final-answer capture | 每个教师必须通过真实、显式获授权的调用；若只记录服务名而无权重证据，应准确标为 declared model |
| 当前源使用 | read_action_sample | 每份实际 Replay 的 current read；同 owner/profile 的现限制保持。不同 owner 不能以公共 DTO 拼接 |
| 独立验证和选择 | 当前没有等价“teacher competence owner” | 真实 task checker / reference / authorized outcome；冻结选择规则，冲突或没有反馈时保留 Inconclusive/Abstain，不自动制造新标签 |
| 构造有限候选 | prepare_finite_training_material 或 prepare_finite_dual_training_material | 选回实际私有 row IDs，training/retention 两组、总 32、原完整 plan/budget；不是只传摘要 |
| 模型写权限及执行 | NativeFiniteTrainingExecutorV1 的 prepare/start + 原 journal | 原外部 ModelUpdate owner、精确目的与 use 绑定、真实 clock/frontier、两个当前切面、单 attempt 和 unknown 对账 |
| 独立收益判断 | 既有 paired evaluator/统计接受设计 | 冻结真实最终候选后才取独立 challenge，旧 task/token/训练保持隔离门不放宽；尚无新自动 callback |
| 采用和结算 | 原各自实际 owner/claim-family | 候选、低经验误差、历史 export、统计证据都不自行授 adoption 或奖励权 |

S07 的 SourceCut 是有序逐 policy 的 current read，不是全 Memory 的同时原子快照；后续使用会再次读取，并严格比较原 samples 与 cut。S08 的 blocking worker 与独立异步 Memory reader 共用同一容量 slot，最多服务两次 source read；取消等待不代表原操作未执行，也不能据此新开一次训练。[S07：264–351；S08：138–231]

S09 的 ModelUpdate 验证绑定真实 owner、operation_class、destination、profile/parent/scope 和完整 preview use_digest；实际 verifier 检查当前 lease、clock/revocation/frontier。该 mutex 不跨越 Memory await、磁盘提交或数值拟合，不能把两个检查点宣传成跨 owner 的原子事务。旧与 dual 的 purpose 分域也不能混用。[S09 全文；S10：31–42]

选择器可以是将已验证结果映射为现有 request IDs 的纯逻辑，但它的落盘记录只能解释“为何选中这条来源”，不能变成新 authority。没有现成覆盖所有教师的 current owner 时，先拒绝跨 owner 聚合；不要为推进计划增加能自行签许可的 issuer。

### 7.1 应保存的最小解释材料

以下是未来真实 caller 应留下的材料要求，不是本轮实现的 receipt schema 或签发器：

- 冻结的 task/state 版本、逻辑 task/cluster ID、动作 schema 与执行语义、teacher pool/version、预算及选择规则；
- 每次物理 teacher request 与实际可见完成的原引用；claimed model 与经实际证据核验的 model identity 分列；
- 对应 pre-target/batch/profile/parent、原 row ID 和当前 Replay 读回引用；
- 反馈的真实来源、固定 verifier 版本、反馈时间与完整/未知/删失状态；不将 teacher confidence 填作 outcome；
- 此次选择用到的全部可用意见、冲突、选择/拒绝理由；若使用 Hedge，则有真实顺序的上一权重状态与本轮完整 loss vector；
- 原训练 attempt、完整 source/current/model-use 绑定、最终候选与保持结果；无法把失败 retention 改称 Candidate；
- 独立未来评估与当前采用引用，物理查询费用、统计抽样次数和工作贡献去重分别计数。

当前 capture 只保留符合协议的 action label，未提供任意教师 soft logits；因此 Trust/Delta 的 token 分布算法也不能通过“复用 answer digest”直接接入。

### 7.2 初始接受门应可审且不能自奖

建议首版只接受可独立验证动作标签的有限任务族。教师筛选反馈与候选最终评价分离；相同未来任务不得被选教师、调权、训练和收益审核反复偷看。真实反馈缺失或 source/ModelUpdate 当前性失败时，不接受候选，但保留发生过的工作与原 attempt。

已发表的统计接受设计仍有自己的 sampler、持久 \(\alpha\) 预算和真实 evaluator 接线缺口。原 paired_performance 对 future/retention 合并集合拒绝重复 task_id 与 input-token digest；真实 IID 有放回 draw 也可能触发拒绝，不能通过改 nonce 或只重抽重复项维持“同一采样协议”的说法。这里复用该既有边界，不运行旧 8-case 检查，也不授新功劳。[E1]

## 8. 完整成本：专家权重通常不是最贵的部分

对 \(T\) 个逻辑任务，若每轮询问全部 \(K\) 个教师，单是教师生成次数就是 \(KT\)。再考虑每任务 \(G\) 个 student rollout、其中 \(I_t\) 个需要反馈、每个向 \(K_t^{\rm eligible}\) 个教师追问，则额外 feedback 请求数为
\[
\sum_{t=1}^{T} I_t K_t^{\rm eligible}.
\tag{15}
\]
这是请求计数，不是 token、FLOPs 或墙钟；每个回复长度、服务容量和失败重试都必须另外计。全反馈 label scoring 约需 \(O(KC)\) 标量工作，Hedge 权重更新 \(O(K)\)、常驻权重 \(O(K)\)；若要保存可审轨迹，历史材料不会因此也降为 \(O(K)\)。

至少应分列：
\[
\begin{aligned}
C_{\rm total}
={}& C_{\rm setup/calibration}
  +\sum_{\rm teacher\ calls} C_{\rm prompt+generation}\\
 &+\sum_{\rm feedback\ calls} C_{\rm feedback}
  +C_{\rm independent\ verification}\\
 &+C_{\rm source/current\ reads}
  +C_{\rm encode+fit+quantize+retention+journal}\\
 &+C_{\rm heldout/challenge}
  +C_{\rm review+adoption}.
\end{aligned}
\tag{16}
\]

已有模型预训练/教师专门训练可以作为摊销投入单列，不能在宣称“总训练便宜”时消失。若成本只定义新增 Cell 更新，须明确 excludes 什么，不拿增量成本当从零 foundation 成本。

并发只能减少部分等待，不能减少 \(KT\) 次实际生成或验证的总工作；受 \(c\) 个等效服务槽限制时，纯计算墙钟至少受总服务工作/\(c\) 与最长单调用约束，还要加依赖和排队。本文没有据此估计实际 GPU 秒数。

现 Q3A 的 32 行限制使教师查询很快占满一次材料。若每个训练任务保留 \(K\) 条真实教师样本，另外有 \(r>0\) 个保持 rows，最多满足 \(K n+r\leq32\)，前提还是实际 owner 能合法形成这些来源。直接多塞回答既增加行数，也按 SUM 目标改变任务权重，不能称覆盖了 \(Kn\) 个独立任务。

S06 的 solver_multiply_adds 明确只是指定数值预算项，payload 不含输入、Q24 artifact、hash、allocator/RSS；fit_elapsed 不含编码/eval。S11 的 completion verification products 同样不是 CPU 时间或收费值。Hedge scalar update 很便宜，不能据此推断教师生成、工具反馈、真实保持检查和持久化便宜。[S06：49–88；S11：45–93]

对于“只执行所选动作”的真实 agent，可合法降低反馈成本的方向是缩小预先允许的 teacher/task pool、采用经验证的有限 checker、或设计有真实支持的 bandit 协议；不能将未询问教师的意见或未执行动作的效用补成免费观测。

## 9. 三个最新 primary 给出的可复用边界

以下每项是有限阅读的短摘要，不声称读取作者代码或复现模型；PRIMARY_READ_SCOPE.json 记录实际网页范围与一次 PDF 访问失败。数学主体不依赖它们的性能数字。

**P1 — TrustMOPD v4。** 教师相对 reference 的分布位移经固定 calibration 归一化，作为局部可靠性的代理；utility 解释要求教师在相关状态上满足理想 Bellman/KL 最优假设。Appendix D 的八 H20 口径汇总五 seeds 并含 evaluation：Trust 192、Uniform 179 GPUh，另有 1.3 GPUh calibration。多出的 reference scoring 与校准不能被“部署只需 student”抵销；这些数字不是本项目计时。[原文 §3.1–3.4、A.1/A.5、D](https://arxiv.org/html/2609.23697v4)

**P2 — Δ-MOPD v2。** 用 frozen anchor 加各教师相对其 exact precursor 的 logit shift，区分继承 base 与后训练变化；shift 并不保证只含能力。Appendix E 计入 rollout、优化及所有 scoring、排除 held-out evaluation：一例每更新 252 对 198 秒更慢，但到所比 evaluated capability 为 28.0 对 42.9 allocated H100h。它支持“额外成本可能被较少更新补偿”的条件结论，不是无 BP 或普适加速。[原文 §2–3、E](https://arxiv.org/html/2610.10460v2)

**P3 — MT-SDPO v1。** 先用固定任务答案检查离线 private completion，决定谁可提供后续 rollout critique；论文明确 eligibility 和词法 sanitizer 都不认证后来的 critique。EMA 分支 stop-gradient，student 仍通过散度优化。要计离线 answers、每个合格教师的反馈、student rollout 与 privileged scoring；本轮没有测其总成本。[原文 §4.3–4.4、B](https://arxiv.org/html/2609.02548v1)

这些方法为“怎样分配/构造监督”提供可研究的结构，但当前 Hepta final-action 材料不是完整 token-logit oracle。应采用它们对资格、校准和成本分离的做法，再用本项目实际可取得且获授权的任务反馈验证；不能因论文报告增益就放开当前来源或采用门。

## 10. 面向原目标的可执行验收条件

下列是后续真实实现需要通过的有意义验收，不是本轮跑过的测试：

| 检查 | 应看到的实际结果 |
|---|---|
| 两个教师 schema 一样但独立 verifier 只支持一个 | 记录相同坐标身份与不同反馈结论；不能把另一个自动记为 reliable |
| 同一逻辑任务被多教师、别名或续期重复提交 | 物理成本照实计，任务/贡献不膨胀；原 row/current/use 门保持 |
| 教师冲突且没有独立反馈 | Inconclusive/Abstain 或预声明有限风险策略；不记录“融合已提高效用” |
| 将 \((Q/2,Q/2)\) 送入旧/dual ActionOnly | 保持拒绝；不能转标签、补 value 或改域名规避 |
| 相同 schema、不同 owner/profile 或 parent | 旧 selection/batch/capability 边界拒绝；无公共 DTO 冷恢复写权 |
| 只有 chosen action 的工具 outcome | 不生成其他动作的 full loss vector；unknown/删失单列 |
| 验证老师的答案后又取得新的 critique | 原答案资格只限原 completion；critique 仍独立审或测下游 |
| 当前 source/ModelUpdate 在准备后变化 | 保留原拒绝/attempt；不自动新问 teacher 或再 fit |
| 候选拟合较好但 retention/量化后读出失败 | 不接受为成功候选；保留原历史与发生过的成本 |
| teacher router 在选择后偷看 future challenge | 拒绝统计接受；不能靠重取任务恢复预算 |
| 教师池版本替换、分区改变或权重冷重置 | 新的 comparator/state 语义明确，不继承旧 Hedge 界 |
| 工具策略最终提高一个独立有限任务族的指标 | 报告这个任务族、样本/成本/未知执行与权限边界，不外推通用 foundation |

真正值得先做的一小片是：在既有显式 teacher final-action 与训练 owner 之间，接一个**有实际验证反馈的来源选择 caller**，输出现有真实 request IDs，完整保留冲突和未知状态。只有该小闭环形成可审候选并在独立评价上改善，才讨论扩大教师池、状态分区、软标签新 profile 或自动 Cell 增生。本文给出了其依据与边界，没有宣称这个自动系统已经存在。

## 来源与复用证据

- S01–S11：SOURCE_READ_SCOPE.json；完整源副本在本目录 source/。所有行号均指各自冻结版本，不能混作一个 current checkout。
- P1–P4：PRIMARY_READ_SCOPE.json。P4 为 [Freund–Schapire 作者公开全文](https://www.schapire.net/papers/FreundSc95.pdf)，从[作者 publication list](https://www.schapire.net/publist.html)进入；本次实际读全反馈算法与固定比较器段，式 (10)–(14) 的手推常数和本项目映射由本报告独立给出。
- E1：此前 STATISTICAL_UTILITY_ACCEPTANCE_V3.zh-CN.md，SHA d3e3e52fb395455d7ccaa880ef06b0b098bd8504615cdee8fe06a6bfd05681cd，以及 SAMPLING_AND_EXISTING_DEDUP_ADDENDUM.zh-CN.md；其目录为 /tmp/hepta-native-followup-3f50/statistical-utility-admission-v1。本轮重读 addendum，不重读全部 43 个 Chain caller、不运行其原 8-case 检查，也不把 source-only sampler 设计称为既有 production service。
- bind_sources.py 及交付打包操作只读取、复制、哈希和比对文件身份；没有执行以上推导、第三方算法或项目代码。

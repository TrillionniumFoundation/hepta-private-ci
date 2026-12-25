# 原 Native DP 的真正 continuation 接口：固定有限模型子类

## 1. 本次结论和实际源码边界

当前已冻结的数值 producer 与 FinalUse 日志包（索引 db41dfbc5db3375c15d9802cc23b32b036724ff8）将真实 Q24 数值、原 Cell 读回、NDU 可行集合与原 token 绑定；它没有把神经 head 的分数安装到动态规划。这个区别保持不变。

本稿和附带小核给出一个可直接调用原求解器与原 session 的闭合子类：在一次 session 的第一项动作之前，提供完整的终止效用 g 和阶段效用扣费 c；保持原状态、合法 Emit 槽、动作索引、转移概率、成本、horizon、固定效用类型不变；原 solver 重新计算全部 continuation 并选动作。附带函数返回的就是原 GenerationExecutionSessionV1，不增加 owner、调度循环或完成回执替身。

它是有限模型的数值入口，尚不是当前 Native CLI 已接通的生产功能。真实数值 producer 目前只给当前输入下的候选贡献；完整未来状态的 g/c、同一目标和单位的解释、状态充分性及真实条件转移仍需要明确来源。没有把这些未知项目补成常数。

## 2. 原调用顺序中确实存在的接点

固定源码基线是 7e2a6b898b55eaf77a1cf73427f97c5a07122700。相关全文身份见 READ_IDENTITIES.json。

| 源码位置 | 现有行为 | 对新接口的约束 |
|---|---|---|
| native_generation.rs 的生成 loop | 先 control.plan，再按已选 action 生成 prompt/query，然后 control.begin | 当前 query 不是“选择前观察”；其中已有 action、value 和实际被选 prompt |
| generation_execution.rs 的 begin | 再调用自己的 plan(snapshot)，随后一次扣 modeled cost | 不能只替换调用者手中的 decision；私有旧表会重新选旧动作 |
| generation_execution.rs 的 solution | session 私有、只在 new 求解 | 不能在 caller 中借一个独立 solver 的 advisory 冒充原 session 的选择 |
| generation_execution_evidence.rs | 创建 session 时固定完整 model projection digest；后续只追加原事件 | 中途静默替换 model 会使旧观察链的模型身份不实 |
| native_generation_profile.rs | 每个 JSON 字段 mask 恰一个状态；project_output 只检查字段及字节结构 | 内容不同而 mask 相同仍进入同一个 DP 状态；observation_digest 不参与私有 DP 的数值索引 |
| generation_completion.rs | 对每个 (剩余步数、剩余 units、状态) 计算全部合法 action value | 真 continuation 必须符合这一完整状态／动作域及其效用递推 |

原 Native 最后仍需要真实 owner 成功、原输出校验与 observe_refinement / observe_emission 才前进。数值求解、Cell receipt、planned selection、预算预留均不替代它们。

## 3. 固定有限控制问题

令 s 为完整可观察信息态，n 为最多还能进行的 refinement 数，b 为路径剩余 modeled units。每个 refinement a 有确定正成本 k(s,a)、确定非负效用扣费 c(s,a) 和完整物理条件概率 p(s'|s,a)。每次 refinement 必须严格令 n 减一；所有正概率后继都必须在剩余预算和步数中存在合法终止方案。Emit 有单独的合法标记、正成本和终止效用 g(s)。

本子类的合法策略每一步只用当前及已观察历史，且所有实现路径都遵守上述预算和终止条件。历史若有超出 s 的信息，其未来条件 law、可行动作或支付不能改变；否则不能把 s 当充分状态。随机策略也包括在策略类中，但随机数本身不能暴露未来。

效用单位、根目标、风险参数 η 和模型版本在整个 session 内固定。η>0 时目标为条件于实际初始信息的确定性等价：

\[
J^\pi(s_0,n_0,b_0)
=-\eta^{-1}\log E^\pi\!\left[
 \exp\{-\eta(g(S_\tau)-\sum_{t<\tau}c(S_t,A_t))\}
 \mid \mathcal F_0
\right].
\]

这里只使用原模型所能表示的确定阶段 c。随机阶段奖励必须进入同一个 reward/next-state 联合 law，或通过有证明的状态扩展表达；不能简单把其均值填入 c。F0 不平凡时不能删掉条件期望。

设可行 continuation 值为 V，Emit 值为 g。Refine 值是

\[
Q_a(n,b,s)=-c(s,a)
-\eta^{-1}\log\sum_{s'}p(s'|s,a)
 \exp\{-\eta V(n-1,b-k(s,a),s')\}.
\]

原 solver 对 g 与所有可行 Q_a 取最大值。ExpectedValue profile 则将该风险聚合替换为普通条件期望。原源码按实际概率总和归一化，并接受总和与 1 相差不超过 10^{-12}；因此“相对原实现的模型”使用这一归一化概率。该容差不是统计误差界。

### 3.1 完整证明

以 n 归纳。n=0 时只能在预算内合法 Emit；没有合法 Emit 则不可行，不能用零值代替。对 n>0，一旦选定 refinement，预算减 k、步数减一，所有正概率后继均落到已归纳的子问题。有限状态和有限动作使各后继最优策略可逐状态拼接；非预见选择因此实现递推值。任何别的合法 continuation 在各后继的值均不超过已归纳最优值，风险聚合对每个分量单调，故其当前 action value 不会更大。再对当前动作取最大即给出此有限模型的全策略最优值。

令 M=exp(-ηV)>0，则同一递推等价于

\[
M_{\rm Emit}=e^{-\eta g},\qquad
M_a=e^{\eta c(s,a)}\sum_{s'}p(s'|s,a)M_{\rm next},\qquad
M=\min_{\text{合法 }a}M_a.
\]

若在一个已观察状态随机选 action，当前 moment 是这些 action moment 的概率加权平均，不能低于最小者。因此本路径预算子类存在确定最优动作，不需通过 advisory 混合制造额外增益。此论证不适用于另加“跨路径平均成本”约束的完整策略混合问题；后者的根混合 LP 有独立作用。

严格递减 n 是归纳终止的条件。“每个状态存在某个可终止动作”单独不够，因为策略仍可能自己选择循环。原正成本也不能替代精确写明的步数条件。原实现中 n≤32、b≤4096、状态≤256、每状态 refinement≤8、每动作正后继≤16，并保持原 500000 cells / 8000000 edge-work 拒绝门。

### 3.2 数值范围

上述证明是理想实数有限模型定理。原源码是 binary64 的稳定 exp_m1/log1p 或移位 log-sum-exp，并以严格 > 比较候选；它没有外包误差、近似 argmax 或真实神经模型统计误差证明。本次不把其结果升级为数值认证最优。完全同值时沿原 Emit 优先、再输入动作顺序。

## 4. 可复核的精确有限例

### 4.1 完整数值确实改变原 DP 的选择

两状态 s0、s1，n=1、b=3。两个状态均允许 Emit，成本都是 1。s0 的 g=1/4；唯一 Refine 成本为 2、效用扣费为 1/8，确定到 s1。旧 g(s1)=0 时 Refine 值为 -1/8，选择 Emit。新完整表给 g(s1)=7/8 时 Refine 值为 3/4，严格优于 Emit 的 1/4。

这对 ExpectedValue 和固定 η>0 都成立，因为该动作的后继确定。原 begin 必须返回同一 Refine(0)、只扣 2 units、n 变 0；未 observe_refinement 前不能计划下一步；观察到合法 s1 后还必须真实执行/验证 Emit。附带第 1、2 个测试逐项检查此链，未执行。

### 4.2 同单位分数也不能用均值代替根 entropic 聚合

当前 Emit 效用 1/8。另一动作无效用扣费，以各 1/2 概率到终止效用 -1/2 和 1；refine 与后续 Emit 各成本 1，b=2。ExpectedValue 为 1/4，故选择 Refine。η=5 时

\[
Q=-\tfrac15\log\{(e^{5/2}+e^{-5})/2\}<0<1/8.
\]

因为 e^{5/2}>2，括号严格大于 1，结论不依赖十进制近似。原 entropic profile 应选择 Emit。把两个后继确定性等价做算术平均会选错。附带第 7 个测试分别建立两个独立、固定的 utility profile；没有在一个 session 内换 η。

### 4.3 字段 mask 不足的反例

两个真实内容具有相同 JSON 字段 mask，但终止效用分别为 3/4 与 1/4。一个合法 refinement 的效用扣费 1/8，确定得到终止效用 3/4，路径预算足够。第一个内容应 Emit，第二个应 Refine。若状态只保留相同 mask，则任何固定 mask→action 映射都不能同时最优。

这不是给生产模型添加一个“good/bad”标签。它证明：如果目标确实区分内容，当前 project_output 的结构投影不能凭 digest 相异就被视为数值充分状态。需要可验证的 encoder-state→state-index 投影、其条件 law 和 complete-catalog 解释；未来观测不能在当前使用。

## 5. 本次实际提供的最小源码入口

新 generation_continuation_input.rs 只有数据合同、检查和一次原 Session::new 委托。函数签名：

~~~rust
pub fn start_generation_continuation_v1(
    config: GenerationExecutionConfigV1,
    structural_model: GenerationCompletionModelV1,
    expected_scope: GenerationContinuationScopeV1,
    payoffs: GenerationContinuationPayoffsV1,
) -> Result<
    (GenerationExecutionSessionV1, GenerationContinuationReceiptV1),
    GenerationContinuationInputError,
>;
~~~

Scope 显式绑定 objective / utility-unit / physical-profile / value-model / task / initial-observation 六个非零 digest 及原 utility 类型。调用者仍必须核这些身份的真实来源；“非零并相等”不是训练质量、模型真实性或物理认证。所传 structural_model 是调用者已固定的完整结构来源，函数不会从一个 digest 推导出它。

Payoffs 是按原完整状态顺序排列的 Vec<Option<f64>> 终止效用，以及每个状态原完整 refinement 顺序排列的效用扣费。只允许原有合法 Emit 对应 Some；None 不得改成 Some。终止效用保持原 [-1,1]、扣费保持 [0,1]，拒绝非有限值和缺/多槽。成本、概率、后继状态、动作顺序、预算、horizon 和 utility 类型都不写。原 Session::new 再进行全部原有限模型检查并求解一次。

返回 receipt 是原 session 的实际 finite_model_projection_digest、初始 snapshot 和输入范围。它不是 dispatch grant，也不含 completion。函数不提供修改已有 session 的方法，因而不能悄悄替换已经开始执行的目标或观察链模型。

完整新增源码 189 行、测试 250 行、lib.rs 两个 attachment hunk +6/−0；原 solver、原 session、owner/token/FinalUse、Cargo 和锁文件全不改。测试是 8 个新有限数值/API 用例，不并入旧 40/10，也未执行。

## 6. 对 Native 真正 caller 的精确接入合同

最低限度的调用位置在两个真实生成入口创建 GenerationExecutionSessionV1 之前，已解析固定 task/profile、核原 prompt 容量且尚未 begin 任何动作的地方。把原

~~~rust
GenerationExecutionSessionV1::new(config, profile.model())
~~~

替换成新入口需要 caller 真正取得完整 payoffs 和 expected_scope。**本包没有伪造这个生产 producer，也没有改掉原调用。** 当前候选构造器因此是可测试的有限库接点，真实 CLI 仍保留未接状态。

生产 port 需要以下明确接口；这里是所需合同签名，不是假称已有实现：

~~~rust
fn prepare_initial_continuation(
    &mut self,
    query: &NativePlanningQueryV1,
) -> Result<GenerationContinuationPayoffsV1>;

fn candidate_prompt(
    &self,
    task: &str,
    before: GenerationExecutionSnapshotV1,
    action: GenerationActionV1,
    previous: &str,
) -> Result<String>;

fn project_observed_information_state(
    &self,
    previous_state: usize,
    actual_output: &ValidatedNativeOutputV1,
    current_cell: &CurrentCellReadbackV1,
) -> Result<ObservedSupportedStateV1>;
~~~

前两个 query/prompt 必须是选择前版本：包含当前实际 task、previous output、Cell/资源/currentness 来源、完整 action catalog 和每个候选实际将发送的输入；不能使用旧 query 中已经选出的 value/action 充当独立输入，不能构造假的已选 decision 来绕过现有核对。所有模型预测必须在动作前完成，只预测未来 law/效用，不能读取未来真实输出。

当前数字 producer 给当前输入的候选 contribution，并非所有未来状态的 terminal g / stage c。需要模型提供的最少数值合同是：g(state)、c(state,action)、固定 p(next-state|state,action) 的真实注册来源以及状态投影。若 p 本身也要由新网络预测，本包不替换它；必须先完成独立的完整 law、支持与信息结构绑定，再进入同一原 solver。

还必须分开两个实际 Emit 语义。V1 生成 loop 在 Emit 时也派发一次新的模型输出；当前 candidate 的 head 分数不能直接作为这个新抽样的终止支付。除非 g(s) 已是同一 η、同一目标下完整 Emit 条件 law 的确定性等价（ExpectedValue 时为相应条件均值），否则需要显式建模该终止抽样。V2 exact-candidate 的 Emit 只封存最近成功的 refinement，仍需将已观察候选的完整内容／数值状态与 g 绑定；仅字段 mask 相同不够。附带有限例采用确定终止 g，并未证明这两条生产路径的统计对应。

真实失败、无效输出和停止若有正概率，也必须纳入同一个全局支付／约束模型；不能将仅在成功条件下拟合的转移归一化后宣称它代表无条件物理 law。原 caller 的失败终态仍失败，本库入口不会把它记为完成。

Profile 的 prompt/caller/action-index 仍以原物理程序为准；新 realized_model_digest 与固定 objective/units 必须进入根模型证据及每步查询、FinalUse 完整数值记录。新 receipt 本身不替代上一包的持久化，也不自动把新模型回填旧 profile_digest。此字段接线是生产 caller 的必要剩余工作。

## 7. 真正每步更新与“固定根目标”的边界

最小已闭合路径是在 session 创建前固定完整模型；以后每一步根据原 observed successor、剩余 horizon 和 units 查询同一已求解表，是真正依状态选择。它不能依据每一步重新拟合的一组任意分数重启目标。

如果后续要用新观测更新 belief，应首先证明该 belief / encoder 状态构成同一个全局模型的充分信息态。有限隐藏累计效用时可能需要已审的 (π,σ,ξ) 而不只是 π；正确过滤来自同一 joint law。重新条件化同一 law 与临时更换概率模型不是同一个数学操作。

若要中途更换或近似补全 continuation table，至少要另加：同一 session snapshot 的原子安装、完整已选模型版本进入 owner 观察链、begin 消费同一版表、旧 pending 期间拒绝、全动作同目标值的 residual / error 合同，以及真实输出后状态更新的一致性。当前 EventLog 只有初始模型 digest；无这些改变时不能直接给 session.solution 赋新值。这里不制造新的 owner 来绕过该事实。

## 8. 硬门、资源和一般 NDU 不混同

原 DP 的硬预算是每条路径的 modeled integer units。它不是 measured MAC、GPU内存、wall-time 或平均预算。真实 host 支出继续由原 owner/计量来源负责；数值计算本身的费用也要登记，不能隐去因 full-model 预测增加的 encoder/head 工作。

当前 FinalUse 额外 NDU 可行门可能拒绝原 DP 所选动作。除非完整未来状态的可行集合也已进入求解，不能把“先选旧 DP 动作，再拒绝”称为对所有 NDU 可行动作的最优选择。最小数值小核只证明 supplied finite model 的选择；它没有实现跨未来状态的新增 NDU action mask，也不删除原真实门。

同一 fixed CE 的效用扣费 c 在 moment 中为 e^{ηc} 的乘因子。它不等于物理期望成本 Lagrange 项 λ·E[C]。后一问题要保留已审的未归一 W 与物理成本口径，不能把所有物理费用塞到 c 并称目标未变。

一般 learned recursive NDU、FBSDE 或多目标 Pareto receipt 不自动等于本固定 η / ExpectedValue 模型。原 evaluator 的 advisory 只是该次多轴选择建议；只有先登记同一全局标量目标、单位、聚合与完整 transition 后，才有这里的 Bellman 解释。

## 9. 必需验证与当前结论

8 个新增用例检查：数值改变原 DP 动作、原 begin 一致性和真实观察/完成门、六身份与陈旧初始观察、完整槽/非法 Emit、非有限及越界、原转移和路径预算门、fixed η 与平均值选择反例、有限 horizon 下不可终止拒绝。一次资格将调用新入口 26 次（5 返回、21 拒绝），另建 1 个旧基线 session；原 solver 被调用 8 次，其中 1 次在转移检查拒绝、另 1 次虽解完但无初始可行路径，不能算返回 session。

本次只有源码、逐字差分、证明和手算预期；没有运行这些例子或模型。原 pipeline 编译/物理生成、真实 encoder 语义、生产 CLI、全策略 hard-gate 最优和一般 NDU 全解均未由本包关闭。

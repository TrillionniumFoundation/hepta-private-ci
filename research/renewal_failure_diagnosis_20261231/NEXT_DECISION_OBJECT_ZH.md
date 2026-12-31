# 下一数学对象：带目标、预算和结果绑定的 NDU 决策器官

这是固定B/R失败后的架构说明，不是已通过质量确认的新模型。B/R保持停用，原门槛与已冻结输入不变。下一步把目标函数、动作后果、费用及独立结果绑定为明确接口，使直接填写的权重具有可检查的语义。

## 1. 先界定它能解决什么

本轮二元任务的终端目标本来就等价于最大化当前隐藏符号的0–1正确率。canonical readout在模型内部已经表达了这个目标。单纯另加一个同义action-value头，会重复同一错误belief的决策，不能声称修复本轮失败。

实际电脑/手机任务包含继续观察、操作、停止、重试、超时及资源消耗，且完成判据取决于用户目标。所需的新对象是这些动作与真实episode的价值接口。模型参数是否适合环境，仍须独立结果检验；数学正确的value头不自动解决模型失配。

## 2. 直接构造的对象

定义有限、类型化的任务契约

\[
\mathcal D=(Z,A,O,T_a,E_a,U_g,C,\gamma,H,\mathcal V).
\]

Z是可解释的状态词典，A是允许动作，O是观测；T/E是明确的动作/观测模型；U_g是任务目标效用；C是带单位的费用；γ与H是折扣和有限预算；V是独立结果验证规则。原始数组、状态词典、目标程序、单位换算、预算规则和验证器版本全部进入契约身份。

直接权重构造可来自确定的任务规则、设备/API文档或明确的有限环境模型。例如终止目标谓词可编译为0/1效用，已知操作费用可编译为有理系数，动作状态机可编译为转移矩阵。未知环境转移概率或未知真实费用不能因“自行填写”就变成已知事实，应保持未验证或区间形式。

固定policy tree σ的value vector可由后向递推构造。以在执行a时收即时效用减成本、之后折扣未来价值的约定为例，

\[
\alpha_\sigma(z)=u_g(z,a)-c(z,a)
+\gamma\sum_{z',o}T_a(z'|z)E_a(o|z')\alpha_{\sigma(o)}(z').
\]

首次观测不转移、后续观测转移、未消费的尾部不收费等时钟规则必须进入schema，不能由调用方猜测。不同费用发生时刻对应不同递推式，须选定一种并在独立环境枚举中按相同合同检查。

belief为b时，固定计划的期望值是α·b。直接填写权重的具体过程是：把已经给定语义的T/E/U/C编译成完整系数表及policy child索引；保留精确有理构造来源，再一次性转成所声明的F32/Q格式并记录误差。没有梯度优化，也不从已失败panel选参数。

## 3. 独立检查应枚举环境，而不是复用编译器

编译器执行后向pullback；独立oracle应从完整F32 T/E出发，前向枚举隐藏状态和观测分支。对每个叶子保存路径概率、实际停止时刻、已消费观察成本、动作成本及终端效用，然后按精确Fraction求和。oracle不能调用编译器pullback、query或native评分函数。

这能发现首步多转移、错child、提前停止后仍计费、折扣次序及terminal utility绑定错误。至少需要多步fixture、γ≠1的fixture和h=0的立即终止fixture。这里的费用若指定为1/64或1/8，应明确标为约定模型费用；它没有测量真实token、延迟、能耗或资金。

candidate agent正在实现的有限episode模块可以承担上述机械接口资格。本文件不提前声称该模块已通过、已接生产caller或改善任务质量。

## 4. 可计算的数值保证

假设b与实现belief b̂均归一，||b−b̂||1≤ε，精确value系数α与存储系数α̂满足||α−α̂||∞≤δ。则

\[
|\alpha^Tb-\hat\alpha^T\hat b|
\le\delta+\tfrac12\operatorname{osc}(\hat\alpha)\,\varepsilon.
\]

证明：先把系数误差项按b的质量和界为δ；belief误差分量和为0，故可从α̂减去最大最小值的中点，再以L1误差相乘。若评分内核另有已证误差η，应加上η。

给每个动作构造区间[V̂_a−e_a,V̂_a+e_a]。一个动作的下界严格大于所有竞争动作的上界时，算术误差不会改变该模型下的argmax。没有间隔时应保留不确定性，不能把浮点最大项当成保证。

该保证只比较同一目标/世界模型的精确计算与实现。Q61的R128界只能代入被其证明覆盖的R分支；完整152态B/R不能继承统一ε。预测模型失配、目标定义错误、真实费用偏差和未认证结果不包含在此误差项内。

## 5. 与当前生产审计接口的接点

以下结构来自production-link代理对 `hepta-private-ci` pin `f25c2162f232cf465fdef2f5d3611442e92595ec` 的已完成只读审计回报。它们是接点清单，不是本候选已经执行了生产任务的证据。

| 已有对象 | 已有绑定 | 仍须补足的语义 |
|---|---|---|
| `ProductionDecisionV2` | episode、run snapshot、objective/policy digest、candidate ids、selected id/propensity、support | 可执行goal predicate、完整模型/运行时/Cell composition身份、cost profile、实际固定policy与状态前沿 |
| `AuthenticatedOutcomeV1` | 独立Observer身份、可选FixedQ32 value、unit profile、support、Pending/Censored/Terminal watermark | goal验证器及其证据、实际效用值与单位，不能把缺失/删失结果当0 |
| `NativeTerminalObservationV1` | agent/run/operation/context/payload/output绑定，physical status与boundary，optional output_tokens | 每动作耗时/能耗/资金等费用向量；Completed/Succeeded本身不等于目标效用判真 |
| `CreditAllocationBatchV1` | episode/outcome/allocator、target credits、守恒残差、support | 可用且独立的CreditAllocator endpoint，及与同一效用/费用单位的对应 |

代码接点为 `codex-rs/hepta-learning-ledger/src/{production.rs,causal_v2.rs}`、`codex-rs/hepta-agentd/src/{native_terminal_capture_protocol.rs,native_terminal_capture.rs}`。model/provider字符串不能代替权重内容身份；objective/context digest也不能单独提供目标语义。

本代理还只读核对了由 `3708e368736e5c1686b0db38cde99f2fa4c8529e` 取得的worker源快照：普通 `hepta-infer-worker.rs` 仍调用 `driver.run_intelligence`；`native_terminal_durable_learning.rs` 提供单独的durable wrapper。普通caller是否走过独立Observer/ledger链，必须以具体运行与回执证明；不能把wrapper存在等同于调用已经接通。

## 6. 下一次资格应产生什么

先固定契约、完整权重/系数、policy和成本单位，再通过独立环境枚举与冷恢复检查。接着绑定一个明确、可独立判定结果的真实任务族；记录执行前的Decision、实际动作/预算消耗、独立Observer结果及信用分配。模型提出的修改只生成新身份，不能继承旧模型任务结果。

新的任务确认必须使用未读结果的输入、预先规定的效用/成本主指标和停止规则。原B/R失败panel不再用于选择其参数。归档完整外部结果链之前，有限模型episode的正确枚举仍只是机械资格。

这条路线能让“直接写权重”落到有含义、可复算的决策对象；通用感知、语言、多模态、设备执行和长期RSI提升依旧需要各自的接口、数据和任务证据。

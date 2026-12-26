# Agentd Neuron 安装：独立限定源码审阅

## 结论

最终索引7d0238b04505feddf3b26cdbfefa3e393c360077的本次限定审阅未见确定新增源码阻断，不要求修改冻结候选。未编译、运行测试/模型/H，未写宿主/ref。不是全部daemon语义或部署配置已验证。

26个不同对象373135 B完整首末读同。三patch独立核11 hunks、+843/−0：生产253（四父文件49、新task204），fixture390，tests200。四旧文件正反逐字重构，三新文件逐字等于patch正文；八个完整测试名与计划精确相同。READ_IDENTITIES逐件记录pin和实际语义范围，全文字节可得不等于全文件语义审阅。

## 安装和原生命周期

AgentdIdentity原类型实现Eq/PartialEq，覆盖agent/layout/spawn generation/Fleet/workspace/resources/paths。bootstrap要求显式原owner和容量1..64；config、spawn、run核同一完整identity，默认None，重复安装拒绝。body/model generation不从spawn generation伪造。

run在拆config前take一次bootstrap，在原startup事务插入同一RuntimeTasks::spawn_required；失败沿原shutdown。没有第二个任务监督器、模型、journal、witness或grant发行者。原owner的tick/rollover/recover逐字不变。

handle先原semantic_digest再try_send；满即Busy，关闭Unavailable。task串行持有原可变owner；clone handle不能直接访问模型/writer。容量只界定队列，不是整个同步后端资源上界。active随task Drop关闭；失去所有handle时任务等原cancellation而非提前成功退出。

enqueue后丢失响应保留CompletionUnknown，不能推断未执行，不自动重放。同步tick不可由async封装抢占，RuntimeTasks grace/abort不是物理强制停止证明；该限制已明示。

## 准入与完成事实

每tick前后调用原automation_admission_ready和cancellation。原state刷新真实Fleet，核注册路径、workspace/resources、合法generation/lifecycle，以及Running、AppServer/critical stores/required ports、admission_open和fence。不是复用旧ready摘要。

前置失败不进入owner；后置失败若owner已成功，则AdmissionChanged保留完整原completed输出，只是历史事实而非当前grant。WitnessAfterCommit仍作为原Tick错误保留anchor，不改写成未运行。

原InferenceControlModelPort核feature receipt、runtime/status；原NeuronRuntime保持模型、subject/objective/body/frontier、journal/witness门。pending分支在prepare/model之前，仅精确原input可恢复；新task没有另一套reconcile。

## 八例与范围

源码核了默认关闭/身份、容量0与65及重复安装、一次真实tick和重复拒绝、readiness/feature/Fleet拒绝、原FinalUse坏签名拒绝、日志后witness一次故障与原输入恢复、执行中drain后保留completed、容量1 Busy与原shutdown join。

成功链真实使用Config/RuntimeTasks、FinalUse、DurableInferenceControl、feature worker/WAL、Neuron journal、FileAnchorWitnessStore，并关闭后冷读原recover。测试不制造成功receipt绕过owner。计划四次矩阵、五次port；5×2 Q24输入[Q,−Q/2]给[3Q/4,−3Q/4,0,0,0]，原sparse width>=5/top_k1。此为源码与手核费用，非实际list/run。

AppServer readiness用原state hook，不是CLI handshake；固定矩阵/签名输入/校准不是部署模型。OS资源观测None，已知fixture payload不冒RSS。队列/调度开销不因原receipt而被记零；真实port和部署来源仍由显式宿主提供。

## 仍须实际完成

真实joined codex-hepta-agentd lib须编译，Unix下列全八个精确名再受限运行，保留原输出/失败。空filter、旧测试或只编译均非通过。本补丁不自动完成CLI模型发现、encoder/权重认证、NDU动作选择或多模态输出。PEN三数值测试也不能替代这里的八例。

报告仅给限定源码无新增确定阻断；未修改候选、Cargo/features或授予宿主执行。

# Hepta Cell 系统：仓库审计、干细胞选择、架构与本轮实现

日期：2026-12-30，America/New_York。初始审计基线为 `f6e3c9529bd8f1e450b5b7be42dfb9327211b1cc`；随后逐次核对远端main `150d8673` 与 `6d341283fb8c4eda5b147f77b4c8fb09c7e305ef`，发布保留新增研究。

## 三个问题的直接回答

**Hepta 可以沿现有基础建设以 cell 为基本单位的持续学习系统；真正 RSI 和全面超越现有 agent 的有效性仍待研究验证。** 当前实质基础包括持久状态、typed checkpoint、角色身份、受控更新、精确子代初态和父代隔离。关键缺口是普通请求中的真实 learner、独立结果、采用和后继消费，以及改进器本身的跨代净收益。

**干细胞首先应定义为共同生命周期与状态合同。** 保留共同接口，比较不同内核；先采用表征/读出和事件动力学两个可学习模板，另配精确事实记忆。输入条件化 HCSN 是重要候选，现有 Sparse/Temporal V2 和同预算的小型序列模型是必要对照。不同 HCSN 变体须分别固定方程、参数和状态。

**功能族保持七类、角色保持十一个。** family、role、kernel、实例数量、模型参数量分别管理；新增实例或亚型应改善未来净收益、减少可测干扰或降低全流程成本。规划、抑制、定向教学、回放和资源调节可在现有七族表达。

**Framework 需要重构动态计算和学习接线，并复用已有状态和执行所有权。** 让可版本化异构 cell 图、持久状态、教学反馈和候选采用成为实际产品链路；继续使用 Agentd、RuntimeTasks、supervisor、artifact、ledger 和最终执行 owner。不能仅改名或新增一个中央执行器来代替真实迁移与消费。

## 审计覆盖与验证含义

固定基线清点了34,446个tracked文件、728,519,595 bytes：codex-rs 10,502文件，research 19,891文件，tools 1,675文件。全树清点、40个规范模块map和重点源调用链已核查；语义精读集中于Cell/HCSN、Agentd/runtime、学习采用、迁移和最新研究，未声称逐行审阅全部文件。

[MODULE_SCOPE.csv](MODULE_SCOPE.csv)保存40个implementation map的哈希、操作数量与文档声明；[AUDIT_SCOPE.json](AUDIT_SCOPE.json)保存清点范围。map的production flags是文档事实，不是重新执行的运行时资格或完成百分比。

发布前还核对了基线至 main `150d8673` 的15个提交、32个新增文件，集中于NDU组合延续的joint-mass sensitivity与exact-semigroup rare-moments研究目录，与本轮生产修改无路径重叠。前者限定有限联合kernel、固定二次critic与合法方向，后者限定已知速率界的时间齐次CTMC、固定控制、条件独立样本等；新归档均为源码/数学审查，相关模型、oracle与科学实验执行计数为0。不能将其预计操作次数或条件定理计入Cell训练、实际NDU收益或RSI闭合。

之后main `150d8673→6d341283` 又新增41个提交、231个文件：205个属于exact finite-belief28实际资格，26个属于leased stem。全部是新增路径，没有修改本轮Rust文件或streaming目录。以下分别列出新证据；全树清点数字仍指初始固定基线，不能冒充最终文件总数。

`hepta-docs.py verify --profile development`本轮通过，列出40 modules、24 organs、205 contracts、67 data domains、58 protocols、91 work packages。Strict registry仍为52/53，遗漏的是上轮已经记录的GOV-01：compiled-use尚无正式产品边界和owner。独立复核未找到唯一规范归属，保留失败；不以填一行Cargo binding代替架构决定。

## 当前体系与各族进展

Hepta已有真实有状态Cell、typed/mixed checkpoint、持久journal、role身份、
学习提案、精确状态分裂和源parent冻结基础。HCSN已有模型工件、数值核、参数学习
与真实自然输入实验。这足以支持继续构建cell系统，但普通请求中的完整
learner→独立评价→采用/保持→后继消费，以及改进器自身未来净收益仍开放。

保留7族：PERC、MEM、PRED、CTRL、VERIFY、ACT、LEARN；10个专属role，加一个
每族允许的Communication，共11roles、17允许绑定。它们不是17套算法。
不需要凭生物命名再扩族。统一生命周期而不强制相同方程；两个可学习模板
（表征/读出、事件状态动力学）加独立精确记忆原语即可开始。实例数由消融后的
任务净收益、负迁移、延迟、状态字节和恢复成本决定。

| 族 | 当前实现/研究基础 | 关键剩余 |
| --- | --- | --- |
| PERC | 有界投影、mask、共享encoder；自然视频训练 | 原始模态模型与版本、跨任务表征和真实消费 |
| MEM | Sparse/Temporal、exact memory/参数化读者、theta bank；新leased事实槽与持久动态状态 | 可寻址长期事实、撤回、延迟消费信用与收益 |
| PRED | prediction通道、Temporal V2、HCSN/视频研究 | 概率校准、未来质量及对决策净收益的作用 |
| CTRL | Value/Decision/Planner/Router身份、候选预算、有限NDU研究 | 目标/成本/合法动作进入普通任务，不靠role名称 |
| VERIFY | role evidence/metric、数值与状态检查 | 独立outcome、未来任务测量、适应性选模控制 |
| ACT | 有界advisory提案、原推理与提交链 | 实际外部效果、幂等和恢复接线 |
| LEARN | 泛型更新提案、mask/预算/下一代candidate；leased研究owner的采纳与后继锁版 | 产品普通请求的真实learner、独立评价与后继消费；改进器自身收益 |

## 需要纠正的旧状态判断

当前源码`codex-rs/hepta-neuron/src/cell_update.rs:70`已是
`propose_cell_update<K: CellKernelV1>`；77行learner前、121行learner后均检查
`owner.require_writable`；93行拒绝InferenceOnly。这些已闭合，不能再次称作新发现。

`cell_mixed.rs:24–34`仍只有Sparse、Temporal V1、Temporal V2。
`cell_kernel.rs:37,71`将checkpoint与sealed transition绑定；角色包装不新增动力学。
`temporal_trace_v2.rs:73–86`权威状态为Q61 `Vec<i128>`，Q24只是只读投影；
271行完整向零舍入积分避免合法极端dt乘法溢出。

bare Temporal V2精确child genesis和source parent durable fence已有真实阶段。
最新parent-fence归档391/391 neuron通过、0skip，含两个OS进程恢复；前一genesis
阶段380/380。数字来自各自固定源码，不能与348/361/363/366/368相加，也不是本轮
f6e3全仓重跑。剩余target readiness、routing CAS、role-bound/mixed迁移、
lineage budget、HCSN adapter仍明确开放。

来源：`research/cell_system_review_20261229/continuation_7ecbb/parent_fence_validation/README.md:3–21,49–51`
及同父目录`genesis_validation/v2/README.md`。根README/BLOCKERS落后于这些阶段，
应使用明确版本的最新证据，不能只读根说明得出旧结论。

## 干细胞及已有实证

### 两状态HCSN

`tools/hcsn/direct_stem_20261227/upstream/model.py`是输入条件化frozen-rate
renewal stem，同层rate不依赖上一boundary才具有三角仿射map/scan。
它仍有drive/time/gate/out四个稠密矩阵，portable parallel scan为O(T log T)。
参数规模100,824,092 / 503,687,196 / 996,692,508，各18/18数值检查；七个四维head
是坐标探针，不等于七族能力或语言知识。三状态MovingImplicit与这个事件骨干是
不同模型，不能混计。HCSN尚未进入当前sealed Cell kernel集合。

### 自然视频V2

21train/7validation/6test capture，每capture17重叠窗口，HCSN/MLP×2seed，
每臂400真实AdamW更新。两模型在六个test capture都优于copy，真实学习成立。
capture内平均HCSN MSE=0.009777538561，MLP=0.009536693522，copy=0.010498451035；
MLP在5/6capture更好。HCSN单样本dense MAC=2,193,408，MLP=762,880；更新时间约
为MLP的8.8–10.1倍，不能以近似参数量称同预算胜出。

模型恢复是同OS进程新对象恢复。当时另有SQLite研究owner的17例真实进程崩溃/恢复，
但该组神经模型调用0、训练0；两者不能拼成该版本的真实HCSN跨进程续算。下节新的leased stem已另外补上动态模型与持久状态的联合执行。
来源：`continuation_7ecbb/LATEST_INCREMENT.md:31–50,69–100,111–130`与`DURABLE_INCREMENT.md`。

### HX→renewal→theta→概率读出

真实Colab修正监督概率坐标错误；固定32维特征+常数、256×33头的直接解优于同目标
200步BP。Alice direct NLL=2.994752/2.997454，旧CE全参BP=2.713810/2.703525，
同训练池bigram=2.377333；外部Oz也落后强基线。两个seed共享语料，不是独立数据集。
SVD约0.06–0.07秒，而16候选验证约9.85–11.79秒，不能只报公式速度。
来源：`tools/hcsn/integrated_operator_20261229_r2/probability_revision/REPORT_ZH.md:9–13,23–50,62–85,102–116`。

### 最新leased stem：真实动态消费者、持久状态与作用边界

main `6d341283` 的 `tools/hcsn/leased_stem_20261230` 已交付2层×64、32维显式数值输入、28维输出的研究模型：37,380个F32参数、30个F64记忆参数，316个连续状态及完整事件前沿。其15模式theta采用单位DC增益；本轮IntegratedHX的111模式采用raw gain，两者不能互换。

新SQLite owner真实实现事件/状态原子提交、去重、episode模型锁版、新请求选版、epoch/parent采纳、完整状态分裂、head-only续接、core变更的祖先前缀重放、回退和撤销。归档记录24步完整消费者的9,024次HIA仿射原生调用；未提交事务后SIGKILL返回−9，4会话恢复续接64事件与连续执行一致；最终NPZ在另一个进程经数据库读取后消费24事件。独立原生算术另有41,248次正常调用、16项非有限拒绝。这里核对固定源与归档，没有重跑这些计数。[S7]

新任务的最后非零回执修复在180个新实例中达到180/180，状态机对照也为180/180。最终ACT仅读事实槽、缺失标志和常数；连续HCSN虽然完整执行，却不影响最终动作。修订由人工指定阈值与事实规则，不是部署系统自主产生改进器。收益成立于该显式回执任务，不能归因于神经动力学或广泛泛化。

该进展关闭了“小型动态模型与研究owner联合消费”的一部分缺口，但episode锁版不是生产路由/工具权限的单写者租约。它仍未接入生产CellKernel、Agentd实际CellSplit ports或设备执行器。内部renewal时间与外部elapsed也分别管理：elapsed=0仍推进renewal。

### 最新有限belief/NDU资格

同一main增量还发布了28次真实update、8个功能案例、20个预期拒绝和5,463项检查，包含工具exit 0与独立读回。它验证精确有限合成联合信念，不能与前一目录的joint-mass sensitivity 8+18源码计划混计。神经模型、native、数值求根与权重更新调用均为0；真实encoder/critic、自然误差、校准和完整物理费用仍开放。[S8]

### 异步反馈

bare Rust Temporal V2的32主场景+1负对照、107,996真实kernel calls已由独立大整数
与完整checkpoint codec核查。七个width-1状态不是七族训练。共同权重、bounded
delay、公平窗口仍是图稳定性前提。来源：`continuation_7ecbb/temporal_tau1_native/README.md`。

## HIA的实际边界

两状态Q24 affine renewal已有13,800-byte ELF、268服务案例、6,144步；整数参考逐步
一致，对F64最大状态差约1.34e-6。系数/指数、RMS、矩阵、gate、完整head与普通owner
接线仍独立验收。三状态插值/phase也有真实ELF调用，但不能转给另一模型。

完整Temporal V2 limb Core已有admission/direct emit/encoding check和30112-byte
shared ELF；borrowed-buffer native refinement unsupported，正常evaluate按required
claim拒绝，512准备vectors中实际native workload=0。上述107,996 Rust调用不是HIA。
来源：`research/hcsn_foundation_20261227/ARCHITECTURE.md:84–86`，
`research/cell_system_review_20261229/temporal_v2/hia/EXECUTION.md`。


## 干细胞选择与数量的可执行原则

### 共同接口

stem 应首先指一套可分化、可恢复、可观测的生命周期合同。建议保持目前 `CellDefinitionV1<K>` 与关联 checkpoint 的方向，分别绑定：

1. 身份：cell、family、role、lineage、generation。
2. 实现：kernel、参数、状态 schema、数值格式、执行 artifact。
3. 通信：输入/输出端口、时间戳、来源、外部目标和允许的效果。
4. 学习：可编辑位置、eligibility 状态、教学信号 schema、更新预算和后继版本。
5. 恢复：冷启动、checkpoint、重放、失效/重置、分化迁移。
6. 成本：计算、内存、通信、等待、候选搜索、验证及部署。

当前 `CellKernelTickV1` 仍是 `SparseTick` 的别名，包含固定 drive/prediction 形状。[S2] 若 HCSN 需要两状态数组、输入条件化系数和另外的教学输入，应先明确哪些可以通过既有 encoder 产生，哪些必须采用版本化 input schema；不能因字段名称存在就把不相容语义压进旧字段。

### 候选与验收顺序

|对象|为什么保留|进入生产的必要依据|
|---|---|---|
|Sparse / Temporal V2|现有 owner、typed checkpoint、重放和数值语义的工程对照|实际调用、恢复、成本与已有受限任务结果。|
|输入条件化两状态 HCSN|低维持久状态、显式时间参数、可组合的冻结输入流和可编辑端口|完整骨干而非单个 renewal 算子对照；真实权重消费；跨时长、事件密度、任务与扰动的表现。|
|成熟小型 GRU/SSM 类序列核|区分新动力学收益与一般递归状态/容量收益|同参数、同输入、同训练/编辑机会、同端到端预算。|
|精确 MEM register / evidence store|事实和原始事件需要精确保留及明确写入语义|HOLD/WRITE/RESET、错误纠正和消费者一致性；不要求这类状态全局严格收缩。|

在开发集做选择，在未参与选择的任务族上做最终评价。硬门包括状态/时钟语义、数值有限性、恢复、范围校验及预算；科学比较包括质量、适应速度、旧知识保持、分布变化、延迟和耗能/资源成本。不先给 HCSN 指定“唯一最优 stem”，也不以大参数文件的存在代替知识或泛化能力。

对模型大小、细胞实例数、kernel 种类和 role specialization 分开消融。七族作为稳定的功能接口先保持不变；可在同一七族组织中改变每族实例数、共享与独立参数比例、慢/快状态比例、局部更新规则。新亚型只有在减少可测干扰或改善净效用时才增加。


## Framework 重构与生产接线

[IMPLEMENTATION_PLAN_ZH.md](../../docs/modules/neuron.runtime/TECHNICAL.md#18-cell-kernels-and-hia-integration)逐族列出研究问题、最小HIA实现、生产源文件落点和独立关闭条件。最新leased stem的完整动态/版本路径优先用于生产接线；本轮IntegratedHX/raw-memory路径作为不同语义的候选，最终stem选择由同预算任务比较决定。

当前应保留 typed checkpoint/journal、独占状态 owner、generation fencing、RuntimeTasks 的 cancellation/drain/quarantine、既有 supervisor 和 artifact/ledger。新计算图需要成为这些 owner 的真实消费者。[FRAMEWORK_ZH.md](FRAMEWORK_ZH.md)保存逐调用链、实际副作用、迁移时序及两次主线增量的完整审查。

| 层 | 具体下一项交付 |
| --- | --- |
| 输入与状态 ABI | 为选定 HCSN profile 固定 input schema、checkpoint、参数、clock 和数值格式。 |
| 异构持久执行 | 扩展 sealed kernel/mixed dispatch，接 Agentd startup、真实普通请求及 cold recovery。 |
| 教学与学习 | 区分 forward 与 teaching，绑定 eligibility、来源、时间和更新位置，实际调用 learner。 |
| 分化迁移 | 复用已有 exact genesis/parent fence，绑定完整 child table、进程 readiness 与实际 ingress route。 |
| 采用后消费 | 后继普通请求读取已采用版本；拒绝、回退、终端结果和重启分别有真实记录。 |

源码搜索发现 AgentdNeuronOwner 尚未进入 canonical startup 的持久 cell population；CellSplitExecutionPortsV1 的实现仍只有测试 MockOwners。另一方面，原生 Temporal V2 prepare/open/reopen split genesis 与 durable parent fence 已经存在，不能再描述成底层完全缺失。

Agentd 的单一 child identity 与 native genesis 的2–64个逻辑 children需要迁移manifest显式绑定；一个child process可以承载多个cell，但二者不能混计。目标端ready需要关联真实process/runtime generation、已恢复genesis/checkpoint、clock domain及独立witness。

同进程CNS route替换和supervisor状态机还没有形成完整的durable cell ingress CAS观察协议。必须验证“route已提交、ACK丢失、FinalUse已消费、daemon重启”的再入：先按operation identity观察真实结果，然后决定重放。当前journal不能把自己的摘要当成外部独立witness。

TaskFlow生产入口仍调用spawn_optional_service_generation；spawn_bound_optional_service目前有实现和测试但未用于该生产入口。本轮已据此修正RUNTIME_EXTENSIONS.md中的过度接线描述。

## 本轮实际新增与执行

| 阶段 | 结果 | 实际关闭的局部问题 |
| --- | --- | --- |
| 独立streaming theta memory | 49/49；78值、120梯度比较；2个有限差分gradcheck | 原T×T memory矩阵可由保留原gain与state语义的流式递推替换。 |
| 完整IntegratedHX适配器 | 15/15；159值、50梯度比较；4次参考/候选功能更新 | 全部输出/state/梯度、chunk与严格checkpoint接线一致。 |
| HIA Q48 scalar | 192,389次有效native调用精确一致；5类guard隔离进程拒绝 | 实际机器码执行接受域中的floor((qa+zg)/2^48)，保留跨乘积余数carry。 |
| HIA memory的完整模型consumer | 21/21；25,197次实际native调用；72个模型张量比较 | 已有真正实验模型调用该HIA核，包括F64模型状态的新进程续算；其边界限制另行复现。 |
| 完整整数状态与恢复 | 新35/35；21,205次实际native调用；63个F64视图比较 | 版本化codec保留完整u64状态，边界反例及同分段新进程恢复的编码字节严格一致。 |
| Plasticity处理时钟 | 已实现并新增回归；Rust执行待CI | 请求出队后重取时，避免排队过期仍沿用提交时刻进入writer。 |
| Successor生命周期预检查 | 已实现并新增回归；Rust执行待CI | 非Registered的必失败candidate在FinalUse消费前被拒绝。 |

流式递推是

\[
q_{t+1,m}=e^{-r_m\Delta t_t}q_{t,m}
+\frac{-\operatorname{expm1}(-r_m\Delta t_t)}{r_m}x_t,
\qquad y_t=\sum_mw_mq_{t+1,m}.
\]

新memory保留更新后读出和未加权mode state，推理工作状态O(BWM)，完整输出O(TBW)，autograd训练仍可保留O(TBWM)。最大值差6.537e-13、梯度差3.638e-12；没有将复杂度表说成实测速度或峰值RSS。

StreamingIntegratedHX只覆盖memory，其余初始化、forward、HX、renewal、normalization、head完全继承固定原模型。完整模型额外资格最大值差2.887e-15、梯度差1.066e-14。四次优化更新是对两条已有训练路径的功能检查，不是自然任务学习收益实验。

新HIA scalar为49个操作，生成15,128-byte ELF，使用固定clean编译器checkout；系数/循环/readout仍由host承担。111模式、三种dt、各512步的F64最大读出差约7.972e-13。全接受域的源整数证明和有限native执行分别保存，未声称完整lowering独立refinement已完成。

完整模型HIA consumer的25,197次调用包括父进程21,867、独立子进程3,330；全部模型张量最大差5.729816621169448e-11，采用运行前固定的atol=2e-9/rtol=2e-11。宿主显式检查no_grad、F64 CPU、状态/驱动/系数域和整数输出界，再进行ctypes调用；15项拒绝检查通过。

高状态样本观察到最多64个Q48 word的F64导出再量化差。独立复核进一步构造并用5次真实native调用复现：连续两步 `U→U−1→U` 合法，中途F64保存却将U−1恢复成U，后一步需要U+1并被拒绝。仅1个word的舍入就会改变接受性；原21项有限结果仍保留，不能外推为全域分段等价。

随后新增明确opt-in的 `ExactQ48State` 与codec，保存完整u64 words及有序mode/rate/weight/量化系数、dt、源与image身份。新协议首轮35/35通过，真实调用21,205次；两个新进程分别验证边界序列及完整模型8+11分段恢复，完整codec bytes严格相等。63个F64视图比较最大误差6.366462912410498e-11，原先固定的atol=2e-9/rtol=2e-11未改；整数与codec比较不使用容差。

这关闭了该实验路径的整数状态丢失和恢复接受性缺口。完整模型的embedding/head/renewal参数、外部clock和owner lineage仍由上层绑定，codec不提供原子整模提交或生产权限；其余模型仍在Torch。完整模型任意分段的浮点前端也不具有普遍逐bit等价声明。

两项Rust改动已进行独立源码审查。新successor检查不保证实际start/migration成功；含Quarantined节点的测试先遇到Ready ingress，且拒绝时host的既有Drop清理仍可调用stop。实际Cargo/rustfmt不可用，不能把源检查记为编译或回归通过。

证据入口：

- [memory与49项执行](../../tools/hcsn/streaming_theta_20261230/README.md)
- [完整可训练模型与15项执行](../../tools/hcsn/streaming_theta_20261230/ADAPTER.md)
- [HIA scalar证明和执行](../../tools/hcsn/streaming_theta_20261230/native/README.md)
- [HIA完整模型consumer与21项执行](../../tools/hcsn/streaming_theta_20261230/native/INFERENCE_ADAPTER.md)
- [完整整数状态与35项执行](../../tools/hcsn/streaming_theta_20261230/native/EXACT_STATE.md)
- [独立边界反例与不变区间证明](Q48_BOUNDARY_ZH.md)

## 条件推导与真正RSI的验收

[THEORY_ZH.md](THEORY_ZH.md)复核异步共同增益条件，并给出参数漂移、迁移和动作间隔的预算。共同不变域、统一收缩q<1、参数敏感度L、扰动ε和步间漂移δ下，极限跟踪误差不超过ε/(1−q)+Lδ/(1−q)^2。结构迁移还需控制κq^Lstep等组合增益。真实全图的这些常数尚未建立；局部核稳定不能替代含RMS/residual/head、动作、学习和结构变化的全图结论。

真正RSI要检验改进器自身：同父代、同可见信息、同总预算下，继承改进器是否使后代在未见未来任务中更好。连续三代，每代做两个父代×两个改进器交叉；分别报告两个同父代效果，交互项不能单独证明改进器优越。

[RSI_ACCEPTANCE_ZH.md](RSI_ACCEPTANCE_ZH.md)规定七族/十一个role的可观察输入、状态、教学信号和独立评价，以及完整成本、失败、旧能力、冷恢复和统计功效。任务内多seed不能充当独立任务，同一谱系多代不能充当独立复现；声称方法稳定有效必须按独立谱系验证。它是后续协议，尚未执行完整三代RSI实验。

## 最新计算神经科学与相关技术

本次补检索的最新已发表原始研究到 2026-12-23；下列启示均是可检验工程假说，不是软件性能定理。

- **快学习不应被固定分配给 MEM、慢学习不应被固定分配给 PERC。** Yaeger 等在成年小鼠视觉皮层 L5 发现 plateau 相关快速塑性并进行了行为干预。建议在同一 PERC/LEARN 接口内区分稳定底层通路与快速上下文通路，做学习关闭而执行保留的消融。[R1]
- **执行与学习应能分别冻结。** Majumder 等对细胞类型特定塑性的干预显示学习和已学行为执行可分离，且不同类型塑性具有互补作用。七族消融应分别阻断 state transition、参数更新和反馈通道，不能一次关闭整个 cell 后把所有差异称作“学习贡献”。[R2]
- **教学信号需要对象和方向。** 树突向量教学以及异质 dopamine 研究支持分离前向活动、反馈和局部更新，但不消除 credit assignment 的来源与精度问题。[R3,R4]
- **局部学习尚需深度/recurrence 验收。** GLE 的当前分层模拟与 gBTSP 的速度限制要求 HCSN 强复发场景单独验证；不能以“符合生物”跳过该项。[R5,R6]
- **抑制机制可在 CTRL/Router 与 LEARN 之间提供局部误差路由。** 2026-12 的 E/I 研究是计算模型，应以标量广播/打乱路由作对照。[R7]
- **replay 可以分布在不同学习子系统。** 组合规划、人类 ripple 和独立程序性 replay 支持比较 MEM 中央回放、ACT 局部回放和两者组合；生成式压缩还需测事实失真。[R8,R9,R10]
- **可塑性与类型数量均由结果决定。** 持续学习塑性丧失和人类迁移/干扰研究要求同时记录新学习和旧保留；NTAC 提醒类型还依赖连接关系，不能只按内部公式划分。[R11,R12,R13]
- **慢速资源图是合理假说。** 星形胶质网络的区域选择性和可塑性支持考察独立的资源调节图，但落地应复用 CTRL/LEARN/VERIFY owner，不另设绕过现有模块的中央系统。[R14]


## 依赖顺序与未闭合的blocker

| 优先级 | 交付对象 | 关闭条件 |
| --- | --- | --- |
| P0 | 一个完整HCSN profile进入typed Cell owner | kernel/input/checkpoint/clock身份一致；普通请求真实消费并冷恢复。 |
| P0 | learner→独立评价→采用→后继消费 | 真实候选和效果，拒绝与恢复完整，评价来自独立outcome。 |
| P0 | live split ports | 完整child table、native genesis、source fence、目标ready、durable route观察及独立witness共同绑定。 |
| P0 | 新Rust修复的当前提交验证 | 编译、格式化、针对性回归及合并候选检查终态通过。 |
| P1 | HIA完整数值与状态链 | 完成各profile的系数、矩阵、readout、整模checkpoint与生产consumer；本轮整数memory codec已完成，required claims保持。 |
| P1 | 学习与分化的任务收益 | 同信息和全成本强对照，跨来源/时长/干扰，保留负结果。 |
| P1 | 全图条件 | 实际共同域、增益、旧读/公平性、动作/事件间隔和迁移常数。 |
| P2 | 改进器跨代效益 | 连续三代、独立未来任务与独立谱系中的可重复净收益。 |
| 架构登记 | compiled-use正式产品边界与owner | 命名生产/消费端、frame与最终效果owner后同步规范登记；GOV-01目前开放。 |

本轮优先尝试HeptaRuntime资源入口；HIA manifest及进程启动返回 `job start index unavailable; no new launch`。追加健康查询确认desktop可达且SSH认证成功，但host/job列表超时，已知ROG历史job状态返回Internal error；插件目录未找到其他现成Colab/Kaggle入口。没有启动Colab/Kaggle作业。小型功能资格使用已有本地Torch CPU及HIA编译器，未以长时间空转、排队或定时任务替代研究。

代码与完整执行记录按独立提交推送至 [PR #8899](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8899)。main受保护，Rust尚无当前提交的通过记录，PR保持draft等待已有CI。没有将全部RSI blocker或40小时持续工作登记为完成。

## 源码与仓库证据

- [S1] [当前七族 role binding](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f6e3c9529bd8f1e450b5b7be42dfb9327211b1cc/codex-rs/hepta-neuron/src/cell_role.rs)。
- [S2] [CellKernelV1](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f6e3c9529bd8f1e450b5b7be42dfb9327211b1cc/codex-rs/hepta-neuron/src/cell_kernel.rs)；[mixed dispatcher](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f6e3c9529bd8f1e450b5b7be42dfb9327211b1cc/codex-rs/hepta-neuron/src/cell_mixed.rs)。
- [S3] [既有架构与 RSI 审计](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f6e3c9529bd8f1e450b5b7be42dfb9327211b1cc/research/cell_system_review_20261229/ARCHITECTURE_AND_RSI.md)。其中 REG125、四格协议和其他分支执行属于其引用来源，本稿未重新运行。
- [S4] [HCSN direct_stem model](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f6e3c9529bd8f1e450b5b7be42dfb9327211b1cc/tools/hcsn/direct_stem_20261227/upstream/model.py)。
- [S5] [既有两状态收缩和极性复核](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f6e3c9529bd8f1e450b5b7be42dfb9327211b1cc/research/cell_system_review_20261229/validation/HCSN_OPPOSED_INCREMENT.md)。
- [S6] [已有异步共同增益条件证明](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f6e3c9529bd8f1e450b5b7be42dfb9327211b1cc/research/cell_system_review_20261229/continuation_7ecbb/ASYNC_THEORY.md)。

- [S7] [新leased stem及固定执行证据](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6d341283fb8c4eda5b147f77b4c8fb09c7e305ef/tools/hcsn/leased_stem_20261230/README_ZH.md)；[实际owner](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6d341283fb8c4eda5b147f77b4c8fb09c7e305ef/tools/hcsn/leased_stem_20261230/owner.py)。

- [S8] [最新有限belief28实际资格与范围](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6d341283fb8c4eda5b147f77b4c8fb09c7e305ef/research/ndu_portfolio_continuation_20261229/exact_finite_belief28_local_actual_v1/README_ZH.md)。

## 原始研究参考文献

- [R1] Yaeger et al. **Dendritic plateau potentials drive rapid plasticity and learning in the neocortex.** Nature, published 2026-12-23. https://doi.org/10.1038/s41586-026-11327-4
- [R2] Majumder et al. **Complementary roles of cell-type-specific plasticity in shaping neocortical dynamics for learning action timing.** Nature Communications, 2026-07-06. https://doi.org/10.1038/s41467-026-74869-1
- [R3] Francioni et al. **Vectorized instructive signals in cortical dendrites.** Nature, 2026-02-25. https://doi.org/10.1038/s41586-026-10190-7
- [R4] Liebana et al. **Dopamine encodes deep network teaching signals for individual learning trajectories.** Cell, online 2025-06-11, issue 2025-07-10. https://doi.org/10.1016/j.cell.2025.05.025
- [R5] Ellenberger et al. **Backpropagation through space, time and the brain.** Nature Communications, online 2025-12-26, volume 17 (2026). https://doi.org/10.1038/s41467-025-66666-z
- [R6] Cone, Clopath & Costa. **Theoretical frameworks for credit assignment via behavioral timescale synaptic plasticity.** Nature Communications, 2026-11-14; peer-reviewed accepted article online. https://doi.org/10.1038/s41467-026-79000-y
- [R7] Rossbroich & Zenke. **Encoding local error signals by breaking the balance of excitation and inhibition.** Nature Communications, 2026-12-08; peer-reviewed accepted article online. https://doi.org/10.1038/s41467-026-79423-7
- [R8] He et al. **Human hippocampal ripples coordinate planning sequences and compositional representations in neocortex.** Nature Neuroscience, 2026-05-06. https://doi.org/10.1038/s41593-026-02291-3
- [R9] Spens & Burgess. **Hippocampo-neocortical interaction as compressive retrieval-augmented generation.** Nature Communications, 2026-06-25, version of record 2026-08-07. https://doi.org/10.1038/s41467-026-74357-6
- [R10] **Replay of procedural memory is independent of the hippocampus.** Nature Neuroscience, 2026-07-23. https://doi.org/10.1038/s41593-026-02362-5
- [R11] Dohare et al. **Loss of plasticity in deep continual learning.** Nature, 2024-08-21. https://doi.org/10.1038/s41586-024-07711-7
- [R12] Holton et al. **Humans and neural networks show similar patterns of transfer and interference during continual learning.** Nature Human Behaviour, online 2025-10-30, 2026 volume. https://doi.org/10.1038/s41562-025-02318-y
- [R13] Schwartzman et al. **NTAC: Neuronal type assignment from connectivity.** Nature Communications, 2026-01-06. https://doi.org/10.1038/s41467-025-68044-1
- [R14] Cooper et al. **Astrocytes connect specific brain regions through plastic networks.** Nature, 2026-04-22. https://doi.org/10.1038/s41586-026-10426-6

# 原 joint 到登记控制、共享 gate 与真实 live 执行的最小接合

状态：SOURCE_ONLY。本次没有 import、AST、候选调用、模型前向/反向、风险/H 求值、provider 或参数更新。新增四个独立模块；原 R381 的所有冻结文件、64-context 菜单、checkpoint 和既有结果均不改写。

## 1. 已完成的源码结论

本轮完整读取的 17 个原件及其精确身份见 SOURCE_READ_LEDGER.json。joint 原件来自完整 PUBLIC blob 4b0b8e23593b0e251dbfad56daf0d99ca08a5ebd；其底层原件来自固定 31c70c29434b8b7a9a356b827a359b0cbcb4e429。不是以模块名字猜当前实现。

| 层 | 真实入口 | 已有行为与缺口 |
| --- | --- | --- |
| 数据与初值 | model_data.module_types；training_models.pair；composite_checkpoint | 原 48 个 body/ContextHead 张量严格恢复；参数、数据与 RNG 有完整 Fence。不存在缺 head 时静默补新权重的合法路径。 |
| 编码与状态 | ContextStream.encode_once / advance_one | 图像 28×28、语音 PCM4096；各一次编码，context 为32维，两个真实 HCSN state pair；advance 调原 stem._forward_blocks。 |
| 真实输出 | ContextStream.decode → HCSNImage/Speech.decode | 各使用128维真实状态瓶颈，经已加载 decoder 产生图像/波形。两个 decoder 都不接受物理控制 u。 |
| 共享概率 actor | composite_training.JointGate.forward | 324→6 同一参数模块；2 latent weights 和4 rates。它不是 STOP/控制ID/物理u selector。 |
| 状态价值 | fixed_policy_value | 可接每个物理状态的 STOP、FixedMask 或二分量有理 allocation；保留概率、费用、续值及完整 H。 |
| 原固定 runner | joint_runner.run_one | 六路径基线与 target oracle 在 backward 前计算保存；实际训练/live 都使用固定 (1/2,1/2)。没有消费组合器的 chosen_control_id。 |
| 真实动作 | LiveCompositeEpisode.tick / tick_fixed / stop | tick 仅执行所选模态的 advance+decode；tick_fixed 仅免原 gate；00 消耗一个 tick，STOP 真终止。 |
| 组合器 | nested_control_cover.py 的 result | 只给 control_id 等外部见证标识；没有 plant、checkpoint、actor realization 或完整机器误差的自动接合。 |

特别排除了一个同名来源风险：实际 training_models.py 为 8586 字节、blob 77a119db5359172231959ec154464404a806fa60，pair(loaded, architecture, pinned_types)。source_history 的8598字节旧接口不能替代此文件。

stem 的 affine_coefficients 是冻结输入 rates 时对旧 b/ready 的局部仿射递推；当前流内的 normalize、channels、where、clamp 与 near 分支仍存在。此来源不是“完整网络对新 u 仿射”，也没有由此得到一般 first-passage reset 控制端口。

## 2. 新增的实际消费模块

### 2.1 frozen_actor_controls.py

ExecutableControl 必须显式选择：

- STOP：没有 continuation payload；调用原 live.stop。
- FIXED_MASK：两个真正执行 bits；调用原 live.tick_fixed。
- SHARED_GATE_MASK_LAW：两个非负 Fraction 且和为1；调用当前同一参数点的原 live.tick(gate, allocation, word)。

PHYSICAL_CONTROL 与其他未知语义都拒绝。u 不会被重命名成评分权重或 allocation。allocation=(1,0) 仍是原 Bernoulli law 的资源参数，不冒充 FixedMask(1,0)。

ControlRegistry 将最多64个排序且唯一的 ID 绑定到上述完整 payload。FrozenStateActor 固定覆盖四个非强制状态：
(0,0,2,2)、(0,0,2,1)、(1,0,1,1)、(0,1,1,1)。
所有强制状态使用原直接 STOP。固定 mask 在每个登记状态都先验证预算/前缀可行性。

这里的 FrozenStateActor 是可审的状态 lookup，不是新训练的共享神经 selector。真正原共享神经计算依然只发生于 JointGate。原48张量、原gate张量均不构造或重置。origin 必须声明目标访问；RETROSPECTIVE_TARGET_ORACLE 可以离线计值，但 execute_bound_policy 在任何 live 编码前拒绝部署该来源。DECLARED_TARGET_FREE_POLICY 是调用者必须以来源证据支持的合同；字符串本身不证明训练数据来源。

### 2.2 composite_control_binding.py

bind_control_target 完整绑定：

- context metadata、原 source rows、split/ordinal、全48张量恢复身份、Fence generation；
- 原 gate 两份完整 tensor identity、requires_grad、eval mode；
- 原 profile 每个 binary64 常量的 hex 表示与固定 tick rate；
- registry、状态策略、原完整费用合同及新预付费用；
- 一个新的 episode_id。

它不运行模型/H。evaluate_bound_policy 才调用原 fixed_policy_value，或恰一次原 differentiate_context。没有新 solver 或替代梯度。

调用原 backward 前先捕获完整 prefix 输出、encoder context 与 fast-state 身份；BACKWARD_CONSUMED 后，后继只读这些保存身份及已有 graph，不再调用 table 的受 _ready 守卫 API，不会暗中重建 table。

fixed-policy VJP 保留原 probability / path / continuation / H 项；它不求状态 lookup 的导数，不求外部 argmax 的导数，也不宣称已训练一个新的 ID selector。allocation 和本次 invoice 均是预先冻结的有理常量。

### 2.3 control_event_join.py

此模块只读取已生成的 tensor words/identity，不调用新模型、风险或 H。

- 每个 live 节点的两模态输出、encoder context 与全部 fast-state，接到同 generation 的原 prefix 身份。
- 每个已执行 mask 接到同 state 的原 law row、全部条件 mask-cost 向量和已实际选择的分支。
- 从保存的 gate p、kernel softmax(log p) 两组 binary64 words 分别精确提升并归一；把实际 2^32 sampler counts 转成精确分布。
- 保存 gate-word→sampler 与 normalized-kernel-word→sampler 的 TV；独立核同一 uint32 word 在冻结 mask 顺序里选择的事件。
- 不把任何上述归一 word law 叫成机器 risk 的严格实数值；浮点矩、log/softmax、sqrt/H 与未舍入波形 MSE 的误差仍分开。

### 2.4 composite_control_live.py

execute_bound_policy 只消费同 point 的新 backup 与原 live 接口，最多两次 lookup/两次 continue。

先 durable 保存 valuation，再 fresh live encode；每次控制 ID 的选择记录先保存，随后才调用原真实动作，动作返回后再保存完整状态/输出与事件接合。主动 STOP、固定00继续、强制STOP是不同分支。

失败记录区分 action_entered 与 action_returned。若已完成真实动作但随后保存失败，已返回计数不被抹掉。原模型/stream 首错、最终 identity 错误、最终 retention 错误分别保留；没有自动重试或重新采样。终端调用也单列 entered/returned，避免强制 STOP 的异常前缀漏计。

## 3. 选择、规划与 setup 的同一消费账本

原固定条件目标保持：

Fδ(Y)=E Y−βδ(sqrt(1+Var(Y)/δ)−1)，
H(v)=(1+δρ)v+δλlogcosh(v)。

当前 profile 的参数来自原 binary64 常量，δ=1，β为 Python .1 的确切机器常量。此模块不替换为χ² envelope、不将 .1 自动改成数学1/10、不改变 H 或 tick rate。

对 continue 节点，原式是

V(s)=H^{-1}(Fδ(V(s_b)−c_mask(s,b)) + δ r_tick)。

直接 STOP 使用当前真实两输出 terminal，且不再附加一个 continue H。初始 mandatory setup 仍有单独的一原子、rate=0 的 H：

J=H^{-1}(V(root)−C_setup)。

新增固定费用 I=I_selector+I_replanning，通过一个新的 CostContract.extra_setup_fee 加入：
C_setup,new = C_setup,old + I。
I 在每个已绑定的初始 episode 收一次，STOP 同样保留已支付的 setup。不能把非线性 H 外的“J−I”当同一目标。

这是一份预先冻结的共同 tariff/reserve。它不是逐事件测量，不退款，不按实际访问次数再扣；live 的最多两个 lookup 记录都引用同一 invoice。原 FixedMask 只豁免 1944 个原 gate dense MAC，不能免这份 selector/replanning invoice。include_planner_charge=False 也不会删除 extra_setup_fee。

费用随事件变化、在线 replanning 次数可变或另有 action-dependent selector 工作时，本版不支持把它们伪装成固定 I。必须另版将真实费用放到对应事件分支，并重新评价。运行时替换 actor/registry/模型参数点同样拒绝，不能叫在线免费重规划。

evaluate_bound_policy 核原 graph.setup_cost 与原 setup_cost 返回的完整 ledger 一致；live 接同一成本对象，并记录同一 initial invoice。live terminal 是递归费用之前的真实样本 terminal，不再次减初始费用，也不将一路样本叫作期望NDU。两处 ledger 表示同一目标费用，不是重复收费。

新 tariff/策略或参数点都意味着新 target binding。旧严格带、旧 gap、旧接受记录不自动继承，即使数值费用为0。所有 scope 继续说明 host、identity hashing、retention、backward、内存、energy 与真实硬件费率未由 model-MAC proxy 测得。


## 4. 从 control_id 到执行：已经闭合与仍需拒绝的层

一个合法 ID 必须先在同一 ControlRegistry 中有完整 payload，随后在 FrozenStateActor.rows 中绑定原四个物理状态。live select 返回的不是一个无语义字符串：它重新 resolve、验证状态可行性，记录 registry/actor/parameter point，再进入对应原函数。

当前 registry 不会自动接受 nested cover 的抽象结论。该组合器的 chosen_vertex_id 是声明的实数 gate 顶点，chosen_control_id 是外部见证标识；其自身输出 machine_numeric_bridge_established=False 和 shared_neural_realizability_established=False。不能只忽略 vertex_id、保留 control_id，再说当前共享 NN 已实现该实数控制。

因此直接把其 ID 写入本 registry 只是在明确 payload 后提出一个新的候选策略，必须重新做本 point 的原 backup。不得继承旧 real band/gap。若目标是“部署的就是该 cover 见证”，还缺少相同 context/continuation/cost/setup/profile 下的 actor realization、当前 machine admission 和误差桥；这些缺失必须记录 MISSING，不能由 ID 相等补出。

共享 NN 在各 context/state 的 gate 权重相同，不保证所有状态都能同时实现各自最好的实数角点。FrozenStateActor 不解决这项共享参数实现性/训练问题；它给下一步训练/蒸馏提供一个清楚的策略接口。状态 lookup 的来源也不能被替换成目标访问 oracle 后仍标记为 target-free。

连续物理输出组合将由独立、已审的 terminal-only port 接入。此版未注册该语义，继续明确拒绝 PHYSICAL_CONTROL。未来版本必须把缓存来源、真实生成的同模态输出、混合计算与存储费用、最终输出和 STOP 评价一并绑定；不能让全 counterfactual PrefixTable 充当 live 免费缓存，也不能把 raw source/target 当 decoder 产物。若组合结果还会回灌 hidden state/gate，则需要另一个确切状态更新算子。

## 5. 实际同事件 law、费用与输出的接合界限

对原 mask law，目标是在一个构造 ordinal context 内共同生成两种输出，不是旧 image64/speech64 各半的128任务 mixture。context 权重仍由外部原64任务菜单固定；本接口不重加权“容易”样本。

每个已访问 state 的 gate law、hard-budget 支持、mask费用与两模态输出属于同一事件。join_realized_event 从已有 graph 读 p 和 softmax(log p) 的完整向量，而不是只读选择结果或边际均值。固定mask要求单原子且无随机字；共享gate则验证真实 counts/CDF/word 所对应的 mask。

记 p_word、p_kernel 是两组保存 binary64 word 精确归一后的分布，p_draw 是 counts/2^32。新模块会保存这三个分布及精确 TV 距离。它不会把 p_kernel 的机器求和、未归一的机器矩或原80步 H 值伪装成这些概率法则上的严格实值。需要严格区间时仍要接已有 strict-H 与相应 risk/波形误差合同，不能因为 bytes 相同就跳过误差项。

输出/状态 join 使用真实 prefix tensor bytes 的 SHA 身份；同一原 Fence 和 source+environment 下的确定路径一致是这个执行比较的前提。该身份记录不是证明任意硬件或新Torch版本逐位相同。保留旧 Python/Torch/单线程正常准入，不把本 SOURCE_ONLY 接口当新环境迁移资格。

## 6. 可直接接入的最小调用顺序

新模块的调用接口完整，但不构造输入、模型或 runtime：

1. 按原33源和新4源的 freeze、原环境与15个private inputs恢复原模型和 ContextHead。module_types 仍只加载一次。原 JointGate 由外部已冻结来源提供，禁止补一个未声明 selector head。
2. 外部冻结 ExecutableControl tuple、完整四态 ID rows、origin/source ID 和 PrepaidSelectionInvoice。使用新 episode_id；不得事后随结果改费用。
3. 原 CompositePrefixTable.prepare 一次；若本轮仍包含既有基线/oracle，按原顺序先在 no_grad 下完成并保存。目标访问 comparator 不会变成部署 actor。
4. bind_control_target(table, gate, actor, base_costs, invoice, episode_id, binding_journal)。
5. evaluate_bound_policy(point, table, gate, fresh_trace, backward, evaluation_journal)。backward=True 时仅一个旧 fixed-policy autograd；全梯度返回给原 owner 聚合。新 evaluation_journal 仅保完整逐 tensor identity，不为64contexts额外强塞64份全梯度进96MiB。
6. 原 owner 在 live 前保存完整 prefix、graph、law、trace、逐context gradient registry；保持既有完整最终聚合梯度约定。所有Tensor/波形仍为私有产物。
7. execute_bound_policy(point, evaluation_journal, loaded, predictors, fence, mean_image, checkpoint_binding, gate, two_words, word_source_id, retain, execution_journal)。
8. owner 保存完整执行 journal、每个选中动作的输出/状态与首错、未用随机字、源/参数/输入后核。没有自动参数采用。

retain 是被审 owner 提供的数据专用同步回调，签名 retain(phase, payload)。它必须先有界保存本阶段声明的完整私有记录、flush/fsync/目录同步及读回，再返回且仅返回 {bytes, sha256, durable:True}。每个返回引用≤4MiB。payload 中的 live 对象只允许序列化其 journal/输出/状态，不得调用 prepare、advance、gate、optimizer 或修改任何Tensor。

“完整记录”遵循明确的原保留范围：完整prefix/输出/graph/law、每context梯度registry和最终完整aggregate；不冒称已保存64份个体全梯度，也不靠hash独立重加这些未保存的向量。retention回调声明不是独立证明fsync或文件系统行为；必须由实际owner源审与实际回执接合。此包没有新owner/普通provider提交权限。

不能把4个新 .py 直接塞到旧 R381 HERE 目录：原 COMPOSITE_ENTRY.own_sources 对全部 .py 做精确集合校验。后继必须使用新的隔离source目录/manifest和入口绑定，保持原目录及旧freeze原字。此包只提供新增模块和调用合同，未修改原 frozen runner 或原 normal request。

## 7. 有界工作与失败语义

每次绑定最多64 control records；策略恰四个非强制态；最多两次 live lookup、两次continue及一次终端调用。所有强制终态不执行额外 selector/gate。每个continue仍遵守总advance预算2；00消耗时间，不产生decode。

原完整prefix table每模态1encode+2advance+2decode，共10个 stream API calls；一个 live episode为2encode加至多2advance和2decode，共最多6个。共享gate在一次完整递归计值最多4次，在live最多2次。每次原计值最多5个scalar forward，backward若请求则最多5个scalar backward；invoice/hash/identity接合不新调风险/H。

这些是源码导出的单context上界，不是实际成绩，也没有为本模块新增固定算例。真正将其放入64contexts时，owner仍须计全原基线/oracle、梯度聚合、保存、加载及所有原工作，并遵守正常profile；不能只用本节上界声明整任务合格。

失败前缀有三层：

- bind/registry 拒绝：尚无模型/H调用，但原 caller 的先前prepare工作不能被归零。
- 原 backup 或 backward 进入后失败：保 Trace 和原 table flags；不能根据没有返回 graph 推断0科学工作。
- live动作/终端已进入后失败：保原stream/tick日志、action/terminal entered/returned。后续保存失败不覆盖已经返回的动作，也不重派。

每个episode的首错、identity后核错和最终保存错分别保留。重用非空journal拒绝；这不是跨进程权限或永久一次性运行机制，正常owner仍负责唯一新请求/资源/源前后身份。硬杀或全盘不可写不由一个内存journal解决。

## 8. 下一步的确切门

这四个文件使“登记控制 → 固定状态actor → 原共享gate/真实mask → 真两输出 → 同事件费用 → 保存point”具有具体可调用消费端。它们没有新增模型参数、改变原收益评分或重跑旧科学。

尚未通过的是：Python import/实际接线资格；新的真实64-context入口与费用合同的正常执行；从实数角点/连续u到当前共享NN的可实现映射；strict numeric band与真正机器风险的桥；新的物理终端组合port；shared selector的训练和采用。这些都以明确状态保留，不将一个小控制接口称为全部多模态训练或全NN全局最优已经完成。

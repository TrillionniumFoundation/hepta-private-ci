# 真实轨迹到在线 Cell、Circuit 与链结算：生产接线独立审计

工作日期：2026-12-21（America/New_York）。本次为固定源码、调用链和已保存执行证据的只读审计；没有启动训练、数值求解、模型前向、Rust/Python 功能测试，也没有修改 Git。

## 1. 结论与固定范围

**已有多项真实组件，但“普通第三方 agent 的轨迹进入当前产品，在线更新后经独立效用评估进入 Circuit，最后由链结算”尚不是已资格的端到端生产路径。** 最直接的两个断点是：

1. 外部会话观察已经接在真实 AppServer 导入 RPC 上；当前两个可核对的普通运行时构造却都没有安装 observation owner。现有观察接口也不自带用户许可、保留权限或 Replay 授权。下一项可独立验收的改动是具体的、持久且由 host 控制的 consent/capture owner，加上显式 Agentd bootstrap 注入。
2. 当前 source-aware Circuit 接口只持有首跳 g2 loaded 类型和原 Replay scope。g3 产物的 Q24 数值接口可以兼容；缺的是 g3 的真实当前 owner、双来源义务与版本合同接线，而不是已证明必须更换数值编码。不能把 generation==2 改成 >=2 来解决。最小新版本可先只接全部已采用 g3 的成员，明确拒绝混代。

本次代码基线：

| 项目 | 固定身份 | 本次结论的使用范围 |
|---|---|---|
| Hepta | ea82c475e24e50d8132e6c3ff38f46399506b2cf；root 46a8cbb46efb2eb3f7de628a6ac4b895567c25c9；codex-rs 586a6dcace5e36fe877adb8c8a649fb1c49b9364 | 本文所有 Hepta 代码链接固定于此提交 |
| Chain | 961a67c380841b82f90af3824a0f7a157fae578f；root 3512ffe81ccd9a72623295750efcae177e7e8cb5 | 已发布桥接资格与 checkpoint/gate 的固定基线 |
| 后续 Hepta 发布 | 根代理已确认 e712e91d5f4c0303027fadd0a550cd4b4d029674，parent 为上述 EA82；新增 1247 路径均位于 experiments/trace_useful_learning_v2，codex-rs 不变 | 不把研究/候选材料的发布称为生产模块安装；本次代码结论不变 |
| 后续 Chain 发布 | 根代理已确认 f1c354e86cd016b27ef607189ad21142ce8a0ef1，parent 为上述 961a，tree fed1b57587526b4f723bed47fa80901f69215f92；shared-history 保持 opt-in 未激活 | 本文不把存储改进外推为模型、效用或结算授权 |

后两项是根代理的固定发布回执通知，本次没有重新执行这些发布。已先读取原[综合审计报告][H00]关于原始轨迹、实际 owner、多代边界和 PoUW 的结论，再沿入口检查其当前生产可达性。77 份固定文件的完整字节副本及 Git blob/SHA256 在 SOURCE_MAP_V1.json；其中包括原综合报告。完整文件留存不等于全仓逐行覆盖，具体阅读范围另列在 CALLER_COVERAGE_V1.json。

## 2. 闭环逐段：哪些调用是真实的，哪里还断开

| 边 | 可核对的实际能力 | 尚未闭合的接线 |
|---|---|---|
| 第三方 session → 原始可见观察 | ExternalAgentConfigImport RPC → 实际 session importer → 可选 observation host；有有界原字节、parser、revision、tool-use/result 记录 | 普通 AppServer 和 Agentd AppRuntime 均未安装 owner；未发现于本次实读构造链中的生产 consent/retention owner |
| 原始观察 → 可训练行 | Memory 精确 revision 的 Replay grant；原 Ledger 的 AuthenticatedDecisionV2；数值行编译与原 Generator 关系 | 原始外部工具记录不自动成为真实 Hepta Decision 或成功标签；没有这个通用文本/工具轨迹到现有 ridge schema 的已接入转换 |
| 行 → 在线更新/采用 | 固定原始 anchor 的统计状态、g2→g3 实际 readout publication/load/adoption/forward；EA82 还有有界 g3→g4 fit 接口 | 这些为显式 native owner API；不是公共 Agentd 训练 RPC。g4 publication/adoption/Chain bridge 的后续组合候选不能用未完成门槛代替资格 |
| 候选 → 独立效用评估 | 真实 fenced holdout 消费、明确 artifact provider 合同、签名评估输入和独立 selection 角色 | 未在所审产品构造链发现“实际 registered readout → 同目标独立 holdout → 当前 selector → adoption”的具体 host adapter |
| 已采用 readout → Circuit | g2 router/children、一次编码、selected-only、learned abstain、Automation ACK/fence/source recheck | CircuitMember/State 固定 g2 loaded/source 类型；实际已采用 g3 owner 尚无此 Circuit adapter；没有自动结构生长资格 |
| 效用结果 → Chain → 付款 | Python gate、真实 native checkpoint CAS、保留失败/完成历史；独立 settlement kernel 确实存在 | gate 明确不认证执行或独立性、不授 reward/consensus/activation；没有本次已资格的真实 Rust readout→Chain wire→原生付款闭环 |

这些是组合边界，不把所有显式未支持 profile 都称为漏洞。已有的拒绝行为通常正是防止错误授权。

## 3. 断点一：观察接口确实可达，但当前产品没有实际 owner

### 3.1 真实入口与实际构造

AppServer 的 MessageProcessor 处理 ExternalAgentConfigImport，再由 external_agent_migration/processor.rs 的实际后台任务调用 SessionImporter。后者在已有 blocking preparation 中调用 session_observation::prepare_session_import。不是只有一个研究 parser 或未引用的库函数。[H01][H02][H03]

这个函数在 host=None 时维持原显示导入路径；有 host 时，把实际 import/request、configured codex_home、选中 parser、canonical source path 和 metadata mode 交给 owner。callback 只能调用一次，必须匹配 owner 绑定的完整原始 revision、长度和显示 fallback。捕获失败不会静默降级成一次成功 capture。[H03]

但现有实际构造是：

- AppServerRuntimeOptions::default 在 lib.rs:685 明确 external_session_observation=None；普通 app-server main 使用默认剩余字段。
- Agentd runtime.rs:270–277 调 run_app_server；后者 app_runtime.rs:45–50 调 app_server_runtime_options_for_agent；最终 app_server_runtime_options_with_writer 的字段构造停在 :166 的 ..Default::default()，没有设置 external_session_observation。
- 当前 AgentdConfig 的字段 :74–98 没有 observation owner/bootstrap。它已支持 production writer、plasticity、shared-terminal、intuition 和 intelligence provider，但不能因此推断这个新观察能力被安装。[H04][H05][H06]

现有 RPC 测试明确注入 FixtureOwner，并在 mutex 下保护 test-fixture grants；源注释明确这些不是实际用户同意，也不是训练权限。该测试证明接口接线与修订检查，不能证明普通 Agentd 启动已经保留了第三方轨迹。[H07]

这项判断限于上述实读构造链和配置字段，不宣称整个仓库的所有嵌入者都不存在自定义 owner。

### 3.2 现有类型是否已经足够授权

答案是：**足以承载显式 host 接口，但不足以单独证明 opt-in、保留范围和持久授权。**

| 已有类型/API | 实际提供 | 不能由它推出 |
|---|---|---|
| ExternalSessionObservationHost(Arc<dyn Owner>) | 一个由嵌入者显式放入运行时的 owner 引用 | 任何具体 source 已获用户同意；数据可保留或训练 |
| Request / bind_revision / Revision | 实际运行时与精确字节修订的比较值 | URI、路径、digest 或请求本身是 grant |
| ExternalSessionObservationOwner | 要求当前明确 consent；capture 到 acceptance 期间须守住授权/撤回边界；同步 callback 至多一次 | trait 的存在就是实际 durable consent owner；Captured 就是 Replay grant |
| CognitiveAccess | agent/workspace 访问上下文 | 第三方文件的用户许可、用途/保留条款 |
| SharedExperienceGrantV1 | 对已存在的 current Verified Memory 精确 revision、consumer workspace、Recall 或 Replay scope、expiry 的原 owner 授权 | 原始外部文件允许读取/落盘；Recall 能升级 Replay；任意外部记录已经是 Verified 成功证据 |
| AgentdProductionWriterHost | 已验证生产 writer/lease/目标，显式 mutation 与 durable writer | 自动获得 observation consent；能够从一个 JSON 字段铸造外部 FinalUse grant |

观察 trait 自身逐项否定 training、retention、model update、tool execution、reward、teacher authenticity；bind_revision 的注释也说它不签发或验证许可。SharedExperience 的 grant 要从实际 CognitiveStore 的原 owner 授权路径进入，并在事务内检查 current revision/verification；policy 是持久 CAS，不是输入 session 的声明。[H03][H08][H09][H10]

还不能把 AgentdProductionWriterHost 与 Replay Memory 随意当成同一个实例：前者实际依赖 production cognitive-store writer，现有 Replay 接口持有自己的 CognitiveStore/consumer。若未来用前者负责保留并向后者发布 Memory，必须给出真实相同存储或显式投递/回执桥；本次未证明这种外部 capture 桥已经存在。[H09][H10]

### 3.3 最短可实施改动：具体的 capture owner 和显式 bootstrap

建议把下一项独立工程交付限定为“**一次真实导入 RPC 的原始观察，在显式当前许可下被实际 durable owner 接受，并可冷读/去重/撤回**”。它关闭第一条生产边，不冒称同时完成通用轨迹训练。

拟增接口名仅是实现规格，当前源码中不存在：

1. 新 concrete AgentdExternalObservationOwnerV1，实际实现现有 ExternalSessionObservationOwner。它持有 host 注册的真实 Agentd identity、spawn generation、workspace/home、原生存储句柄和当前 consent owner；不接受 source 文件内声明的权限，不以可反序列化 namespace 字符串自授能力。
2. 新显式 AgentdConfig::with_external_session_observation_owner(...)，检查同 agent/generation/home、禁止重复挂载。runtime::run 在 config.into_parts 前取得这个能力，沿 run_app_server → runtime-options helpers 传入 Some(host)。默认保持 None。现有 AppServer 导入 RPC 和 callback 无需改成默认收集。
3. 必须实现真实许可入口：由可信本地产品动作/host bootstrap 建立 capture grant，绑定允许的 source/parser/workspace、用途、有效期、最大字节/记录、保留上限、撤回 revision；这个 grant 与未来 Replay grant 分开。若产品尚无这样的许可 issuer/控制入口，那就是本项必须补的具体代码，不能用测试 signer、bool enabled 或任意路径配置代替。
4. owner 的 durable acceptance 记录至少绑定：授权 revision、host scope、原始完整 revision、每记录原 prefix/byte range、parser/context、capture disposition、durable sequence。整文件 SHA 变化不能把已接受 prefix 再当新训练样本。新的 append-only revision 只接受原 parser/context 下严格已确认 prefix 之后的记录；截断、改写、parser/fallback 变化必须另行拒绝或走明确新源授权。
5. 同步 callback 在已有 blocking import preparation 内执行。具体 owner 应使用同一持久 owner 串行化 grant/revoke/capture 的线性化点，或已有可证明的等价事务；返回 Captured 前取得真实落盘/回读结果。不能“先把原文写到无界队列，稍后再检查同意”。若借异步 writer，应使用有界 native owner 服务和明确 ACK，避免在普通 async worker 中 blocking 等待或靠未完成 future 冒充已接受。
6. 冷启动从原可信 bootstrap 加实际文件重开权限 owner；日志可证明历史 capture，但不能把历史 grant 字段直接恢复成当前许可。错误/取消要区分“未提交”和“已提交但 ACK 不可见”，精确重试不能重复接受原记录。
7. 当前 RPC 是导入时的 snapshot 观察。上述改动还不是自动 tail watcher。持续在线接入还需要明确授权、背压和 source rotation 合同的增量通知/原生 watcher；不由本次配置注入自动成立。

存储实现可以复用经验证的持久 primitive，但须真正实现上述语义。若仅另开一个 trait、返回一个声明或把 None 替换成默认 owner，本项仍未闭合。

### 3.4 必要的独立验收

这份报告没有运行这些测试，也不预报测试数。最小验收应包含：

- 用生产 concrete owner 和真实 Agentd/AppServer composition 启动进程，走原 ExternalAgentConfigImport RPC；不能只直接调用 helper，也不能只换上 FixtureOwner。
- 未配置 owner 和未给当前许可时保持显示导入语义，capture store 不新增；明确许可时 exact source 字节、tool-use/result 原块和 identity 落到真实 store，可由第二进程冷读。
- 同请求重试、完整同 revision 重导入、append 后重导入分别证明不重复旧记录；prefix 改写、截断、parser/context 变化、超限、错误 source revision 均真实拒绝。
- 错 agent/home/workspace/generation、过期许可、capture/acceptance 间撤回、错误存储 owner 的拒绝；不能以 import 连接还在或已断开代替许可状态。
- 持久写成功但响应丢失的真实阶段恢复，保留原结果和成本；不恢复成第二次 capture，不从日志重签许可。
- capture 成功后 Ledger Decision、模型 artifact、registered readout、Circuit 和付款均不得隐式变化。后续每种使用要经过各自真实 owner。

这是正向功能与负向边界的验收，不是为了通过测试去放宽原权限。

## 4. 从原始记录到训练行仍有独立语义边界

external-agent-migration 的 observed_source.rs 保留有界原文、行/byte/prefix identity 和源声明的 tool id，不从邻近记录补造 tool execution 成功，也不把导入数据当已认证 teacher。appended_records_since 能检查合法 suffix，但它不承诺跨进程 durable exactly-once；去重必须由具体接受 owner 负责。[H11]

现有 SharedRidgeProfileV1 使用 hepta.numeric-observation.ridge.v1、固定 identity 数值 encoder、有序 feature/action IDs、Q24 特征、原始 anchor 和固定 λ。rows 编译器要求 observation 指向 Ledger 中真实 AuthenticatedDecisionV2；动作集合必须完整一致，目标是原 selected action 的 one-hot，不是任务 reward 或完整 teacher trace。sample identity 绑定原 Decision record/event，额外/重复 observation 被拒绝。来源绑定还要求原 Generator 关系与实际 Memory/Ledger 当前读回。[H12][H13][H14]

因此，不能把外部 agent 的 tool-call JSON 直接塞入已有训练接口，或者签成看似原本存在的 Hepta Decision。最小后续训练 profile 必须公开定义：哪个已授权可见状态变成哪些特征；哪一条源动作是模仿标签；它仅代表“观测到这个动作”还是经真实环境 owner 验证的结果。定义新 profile、原始关系和 current Replay grant 后，才可声称输入进入对应学习路径。没有隐藏推理链、logits 或模型权重时，也不能声称已经复制了那些内部对象。

AgentdMethod 的当前公共方法全集虽包含 Run/Automation/MemoryFederation 等，未包含通用外部轨迹 Train/Ridge 命令；shared_terminal_runtime_protocol 自述 native typed values、非公开 wire。把 native Rust 库接口列出来不能替代一个产品调用者。[H15][H16]

## 5. 断点二：Circuit 不是因为 g3 数值格式不兼容才被挡住

### 5.1 当前阻塞不是一行 generation guard

当前数据链：

SharedRidgeCircuitMemberV1
→ LoadedSharedRidgeModelV1
→ into_circuit_parts()
→ SharedRidgeCircuitMemberStateV1 { SharedRidgeSourceV1, LoadedCellRidgeArtifactV2 }
→ bind 时原 Replay/source 复验
→ head.generation()==2
→ CellCircuitRoutePolicyV1
→ Automation Decide ACK/fence
→ selected child。

Member/State 的 loaded 类型、source profile、source bundle 都是首跳实现，不只有 :200 的 generation 判断。revalidate 只持有这一代的 source 和 artifact owner；删除 generation guard 不会凭空增加 descendant 的旧/新 Replay obligations、ancestor artifact 状态或 installed epoch。[H17]

native policy 还有另一层明确合同：所有 child 与 router 必须同 generation、encoder、input width，child action width 相同；一个 SharedFeatureBatchV1 只有一个 generation，evaluate_selected 再比对它。故混合 g2/g3 的异步逐 Cell 升级不能直接沿用当前 batch/roster 语义。[H18]

### 5.2 为什么同 schema 的全 g3 路径可以复用现有 artifact

已发布 CellRidgeReadoutArtifactPinV3::validate 固定验证：

- 原 anchor 为 g1，部署 predecessor 为真实 g2，candidate 为 g3。
- 三者的 Cell、encoder、输入宽度、动作宽度和规范 head identity 相符。
- candidate 保留 g2 的 abstain threshold 及全部非 action coefficients；payload 继续使用现有 CellHeadV1/Q24 编码。
- target 的 parent binding 还包含有序 feature/action schema、normalization、固定 g1 objective/λ 和 action-only mask。
- SharedRidgeProfileV1::features_for_head 按实际 head.generation 构造 batch；它本身不要求 g2。[H19][H20][H21]

所以本次没有发现“同 profile 的 g3 必须另造数值 artifact 格式”的依据。V3 已经负责区别数值原始 anchor 与部署 parent。所需新工作是 **Circuit 成员/执行 owner 合同**；不要另造一个仅凭头维度猜测 schema 的 shim。

同样，此结论不适用于新增 feature、encoder、normalization、动作位置、量化表示，或任意 g4/gN。研究用 P15/f64/226 参数 profile 也不能仅因为数值实验成功就装进此 Q24 identity-encoder 合同。那些改变需要自己的新 profile 和授权/兼容性证明。

### 5.3 最小合法的 g3 Circuit 实现边界

建议保留 V1 原样，新增明确“所有成员均为当前已采用 g3、同输入合同、一次 router→selected child”的 V2 owner adapter。先不支持 mixed generation、自发拓扑变化和在悬挂 run 中热换模型。

可复用的真实资源是：

- RegisteredRidgeReadoutOwnerV1：由 host 注册的实际文件对和 Memory/Ledger/artifact/selector owner 构造；serialized registration identity 是观察，不是权限。
- RegisteredRidgeReadoutVersionV1：实际 namespace、active binding、head digest、epoch；普通 inference journal tail 增长不改变 model CAS。
- DescendantRidgeReplayHostV2 与 LoadedSharedRidgeReadoutCandidateV3：原/新 scope 完整复验、cold binding、g1/g2/g3 artifact current 检查。
- execute_v1：对实际已持有 g3 做 durable Begin→真实 native head forward→Complete；取消/错误不会把持有的旧权限对象无条件放回。[H22][H23][H24]

**不能把 LoadedSharedRidgeReadoutCandidateV3 直接命名为 adopted member。** 它的源码明确只有 published/cold-loaded candidate；实际 adoption 要另经 registered owner 的当前版本、selector、源义务和 durable AdoptG3。[H23][H25]

建议的具体模块边界如下（均为待实现规格）：

1. 在 registered readout 的私有同层模块增加 Circuit-use adapter，取得真实 &mut RegisteredRidgeReadoutOwnerV1 及预期 model version；检查当前确为 g3、无冲突 pending、同实际 namespace/owner。不能公开 raw-head 构造器让外部加载的参数绕过注册采用。
2. 新 Circuit V2 binding 记录完整成员 vector：Cell/namespace/active binding/head/epoch，ordered feature/action/encoder/normalization，旧新 source frontiers、artifact ancestry、learned-abstain 映射，以及原 Automation definition/resource admission。源码中已有 V3 pin 可复用，不改其含义。新 binding/domain 必须与 V1 回执隔离。
3. router 与选中 child 的实际数值执行走各自 registered owner execute/readback；从 owner 返回的原结果建立私有、request/input/head/version 绑定的 Circuit frame。可以从现有 CellCircuitRoutePolicyV1 提取纯 winner/margin/learned-abstain 映射 helper，但 helper 的输出仍只是数据；它不接收 wire 提供的 logits 作为已执行证明。不能为了复用 policy 再执行一次 router，或跳过原 owner 的 Begin/Complete 生命周期。
4. 先持久化/读回 Automation Decide，再调用选中 child；每个 await 的前后复验模型 version 和实际来源，保留 one-shot/错误关闭。原 ACK 不确定时只读回原 owner，不根据本地新 logits 重发。旧 epoch/head 或任一 ancestor/source 撤回后，旧 frame 拒绝使用。
5. inference tail 可增长，model CAS 不应等同 journal sequence，否则正常请求会无意义地使训练或 Circuit 失效。真正 epoch/adoption 变化应使旧 capture/frame 失效。
6. 如果将一个已有 Circuit 升级成新版本，必须使用实际 Automation/Fleet owner 的新定义与当前 admission；当前 V1 definition 的 predecessor/compatibility 都是 None、max_rounds=1、max_activations=2，不能把新数值 binding 当作已安装的 graph revision。[H26]
7. cold reopen 必须由新的进程重新打开原固定 file/owner、用原 signature/payload 及来源 claims 读回；无需 A 进程的 Arc 地址，但不能重新 fit/sign/publish 来伪造恢复。

若只实现“全部 g3 candidate 可只读组合”，那是有价值的中间资格，却仍不是“已采用 readout 的生产 Circuit”。两者需要分开命名、分开测试。当前批次没有实施或测试上述 V2。

### 5.4 必要的 g3 Circuit 验收

- 正向：真实各 Cell g2→g3 publish/selection/adopt，全部同 schema；实际 registered owner 产生 router result；真实 Automation Decide ACK 后仅选中 child 执行一次并形成 Exit。
- learned-abstain 位于首/中/尾、margin 拒绝与 native uncertainty 拒绝分别覆盖；learned stop 不执行 dummy child，也不计 ExitSuccess。
- schema/encoder/normalization/action-order/consumer/owner 错误拒绝；全部 g3 正向与混合 g2/g3 拒绝均要有实际例子，不能把所有版本统一改成同一个数字伪装。
- 只 published 未 adopted 的 candidate、旧 head/version、错误 namespace、旧 run frame、旧 definition/fence 均不能接纳。
- 在 Decide 前、ACK 后/child 前、child 完成后分别撤回原/新来源或 ancestor artifact，保留已经发生的原 durable 历史，拒绝其后使用。
- 真正两进程恢复：重开 Memory/Ledger/artifact/registered file pair/Automation；禁止 B fit/sign/publish/adopt 来“重建”已发生事实。
- V1 的既有 generation2、domain、回执和 learned-abstain 行为保持；新增路径不能以回归旧拒绝合同换取通过。

当前 source-aware Circuit 的实际 source recheck、claimed activation、durable ACK、fence 和 selected-only 路径已有具体代码；上述改动应沿它们扩展，而不是用新的 bool authorized 简化掉。[H17][H27]

## 6. 独立效用评估与 selection：已有组件，但不能自动拼成提升证明

ProductEvaluationRunnerV1 确实持有 FencedFinalHoldoutOwnerV1，在向 provider 暴露 holdout observations 前先进行持久消费；之后执行 temporal comparison/metric gate。它的结果仍是 DENY_ALL。ArtifactProductHoldoutProviderV1 的文档要求执行必须来自实际 payload bytes、保持原行为/结果，预算和独立性义务由具体 host 执行；仅冻结 bytes/digest 不证明模型真的执行，也不认证独立 holdout。[H28][H29]

Agentd 有签名 independent-evaluation 输入处理；实际 canonical stage 要求 current learning.eval owner、已激活 trust 和对应证据。当前 main 创建的 AgentdIntelligenceProductRunnerV1::new 把 evaluation_trust 设为 None；with_evaluation_trust 是显式 host 接口，不能由 request 自装 evaluator key。[H30][H31]

现有 selection verifier 区分生产者与 selector，验证实际 registry/time/trust，但 selection 声明只允许指定 immutable artifact load，不自动给 activation、reward、consensus 或其他 authority。Registered owner 的 adopt_g3_v1 另行执行采用规则；它的参数不是一个独立 holdout receipt。没有错误地信任未知签名的证据，但有一个产品耦合缺口：哪个真实 evaluator 运行同一任务/成本协议、怎样把评价对应到 exact candidate 与当前 parent、哪个实际 selector 因此签出选择，以及怎样在 adopt 前重验它。[H25][H32]

最短后续应实现具体 registered-readout holdout provider 与 evaluator→selector/adoption 的绑定器，覆盖 candidate/parent、任务与 feature profile、受保护旧任务、去重曝光分组、总成本/失败预算和 current authority。不能把已曝光训练样本上的 CE 或拟合残差改善替代这个输入。该工作依赖真实授权和任务合同，不由一个通用函数名自动解决。

## 7. Chain：真实 checkpoint 资格与付款资格必须区分

固定 961a 的 hepta_g4_trial_record/bridge 限定 generations、parent、source member exposure、任务组、成本维度，并连接真实 TrialOwner。桥自身明确不执行模型、不签许可、不采用或付款；record parser 只能验证所收到事实的结构，fresh/current/authenticity 必须来自实际 Hepta owner 和可信调用者。[C01][C02]

useful_learning_gate 的 finish 输出即使是 EligibleForOwnerReview，也保留：

- execution_authenticated=false；
- independence_authenticated=false；
- reward_authorized=false；
- consensus_work_admitted=false；
- production_activation=false。

这是固定候选、已报告分组统计和预算的可复核 gate，不能仅凭其 JSON 结果称为 PoUW 已认证。Plan/Challenge/Finish 的来源、独立性与实际任务执行还须由原 authority/owner 证明。[C03]

961a 保存的执行记录确实是 69/69 Python/native-checkpoint 功能测试通过，使用实际 checkpoint daemon/CAS；测试明确数据、分数和 meter facts 为 synthetic fixture，未运行实际模型训练或付款。它不能代替 Hepta 后续 g4 wire 的实际生成与跨语言互操作。[C04]

Chain 的 trnm-service-settlement 并非不存在。它有实际 bilateral usage/escrow、AdmitReceipt/AdmitRollup/Settle 和 durable store；该包明确是 reusable candidate、本地单调 commit/replay kernel，不是 consensus activation，native budget adapter 也不会自动把 portable rollup 变成付款 authority。所审 learning bridge/gate 没有直接调用它形成实际结算路径。[C05]

后续付款接线至少要分开：允许且真实发生的计算/评价费用，与达到预定增益/采用条件后的额外奖励。NoGain 不等于“合法资源消耗不存在”；反过来，有消耗也不产生增益奖励、投票权或模型采用权。

已保留的后续 Hepta main-port FINAL_STATUS 原件显示：预期 124 active 加 6 helper，实际执行 0；唯一正常 gate 在依赖编译中被取消、exit -15，target 已退休。它不是 0 条失败等于通过；不得用原先不同组合的部分 PASS 或 Chain 的 69 项补齐。对应三个 Rust→Chain native wire 未取得本组合资格。候选发布进 experiments 也不修改这个结果。Chain 后续 shared-history opt-in 改进的是对象/历史持久化，不自动解决这些模型和付款接线。

## 8. 推荐的实际推进顺序

| 优先级 | 下一项交付 | 独立完成标准 | 本次状态 |
|---|---|---|---|
| 1 | Agentd concrete consent/capture owner + 明确 bootstrap + 真实导入 RPC | 本文 §3.4：真实持久接受、冷读、prefix 去重、当前许可和错误边界 | 设计；未实施 |
| 2 | 一个明确可见轨迹的数值学习 profile | 原始 observation→合法特征/标签→原 owner 来源关系→current Replay；无伪造原 Decision | 必须先选具体任务语义 |
| 可并行 | 全 g3 registered-owner Circuit V2 | 本文 §5.4；所有旧 V1 兼容，实际 owner/Automation/fence/来源与版本检查 | 设计；不需要为同 schema 重造数值 payload |
| 3 | 真实 registered-readout 独立评估 adapter + selection 接线 | 真实原候选/parent、独立曝光和完整成本、原 selector 当前权限 | 未在本次调用链证实闭合 |
| 4 | 原 g4 候选完整组合资格与 Rust→Chain wire | 新合法资源生命周期下的确切正常门槛；不复活退休 target，不借旧部分成绩 | 现有 main-port 0/124，仍未通过 |
| 5 | learning receipts→实际原生结算 owner | 支出/奖励分开、资金来源/真实 meter/当前允许目标/原 CAS/冷恢复；无“JSON=true”提权 | 未证实端到端已接入 |

第一项可立即作为小型可审工程实现，不必等待新的 foundation-model 研究。全 g3 Circuit adapter 也有明确的现存数值与 owner 基础，但不是一行代数检查修改。无论两者何时完成，都不能因此声称新 foundation model、任意网络稳定、自发分工、所有 teacher 优势汇聚或普遍 BP 速度优势已经成立。

## 9. 本次审计的覆盖与证据限制

- 固定获取并留存 77 个文件的原字节；覆盖实际 AppServer/Agentd 构造、外部 migration/import、native terminal/source/ridge/Circuit、g3 artifact/owner、evaluation/selection、Chain bridge/gate/checkpoint 与 settlement 关键文件。
- 核对固定目录树用于定位；没有完整可声明的 EA82 宿主 checkout，因此没有声称对全 codex 做 rg、穷尽所有调用者或逐行全仓审计。关键“默认 None”“全 g2 类型”“公共 enum 未含训练方法”来自实际完整定义/构造，不来自默认分支关键词搜索。
- GitHub 固定文件复制时在 main 重算 Git blob 身份，并记录完整 SHA256/size；这是字节身份核对，不是密码分析。所有新增文件都是本审计的证据副本和报告，不改源码/冻结包。
- 保留对旧候选 source 路径的实际 ENOENT/读取失败，不重建旧路径，不推断所有证据已丢失。采用仍可读的 FINAL_STATUS、原 FREEZE、已发布固定 Git 文件和根代理已确认发布回执陈述资格。
- 本次没有新功能测试、新科学计算、新抓取真实用户轨迹或生产激活。测试通过数字只引用保存的原执行记录；未来规格明确标记待实现/待验收。
- 所有 source/pending-observation 元数据在 SOURCE_MAP_V1.json、PENDING_SOURCE_MAP_V1.json、CALLER_COVERAGE_V1.json 和 FIXED_REFS_V1.json，可逐项复核。

## 固定源码引用

[H00]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ea82c475e24e50d8132e6c3ff38f46399506b2cf/experiments/trace_useful_learning_v2/SYSTEM_AUDIT_AND_RESEARCH_20261221_ZH.md
[H01]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ea82c475e24e50d8132e6c3ff38f46399506b2cf/codex-rs/app-server/src/message_processor.rs#L1081-L1100
[H02]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ea82c475e24e50d8132e6c3ff38f46399506b2cf/codex-rs/app-server/src/external_agent_migration/processor.rs#L178-L307
[H03]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ea82c475e24e50d8132e6c3ff38f46399506b2cf/codex-rs/app-server/src/external_agent_migration/session_observation.rs
[H04]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ea82c475e24e50d8132e6c3ff38f46399506b2cf/codex-rs/app-server/src/lib.rs#L518-L536
[H05]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ea82c475e24e50d8132e6c3ff38f46399506b2cf/codex-rs/hepta-agentd/src/app_runtime.rs#L33-L167
[H06]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ea82c475e24e50d8132e6c3ff38f46399506b2cf/codex-rs/hepta-agentd/src/config.rs#L74-L98
[H07]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ea82c475e24e50d8132e6c3ff38f46399506b2cf/codex-rs/app-server/tests/external_session_observation_rpc.rs#L118-L180
[H08]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ea82c475e24e50d8132e6c3ff38f46399506b2cf/codex-rs/hepta-memory/src/cognitive_model.rs#L23-L70
[H09]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ea82c475e24e50d8132e6c3ff38f46399506b2cf/codex-rs/hepta-memory/src/shared_experience.rs#L177-L268
[H10]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ea82c475e24e50d8132e6c3ff38f46399506b2cf/codex-rs/hepta-agentd/src/production_writer_host.rs
[H11]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ea82c475e24e50d8132e6c3ff38f46399506b2cf/codex-rs/external-agent-migration/src/sessions/observed_source.rs
[H12]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ea82c475e24e50d8132e6c3ff38f46399506b2cf/codex-rs/hepta-agentd/src/shared_ridge_profile.rs
[H13]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ea82c475e24e50d8132e6c3ff38f46399506b2cf/codex-rs/hepta-agentd/src/shared_ridge_rows.rs#L52-L170
[H14]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ea82c475e24e50d8132e6c3ff38f46399506b2cf/codex-rs/hepta-agentd/src/shared_terminal_source_binding.rs
[H15]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ea82c475e24e50d8132e6c3ff38f46399506b2cf/codex-rs/hepta-agent-protocol/src/lib.rs#L574-L688
[H16]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ea82c475e24e50d8132e6c3ff38f46399506b2cf/codex-rs/hepta-agentd/src/shared_terminal_runtime_protocol.rs
[H17]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ea82c475e24e50d8132e6c3ff38f46399506b2cf/codex-rs/hepta-agentd/src/shared_ridge_circuit.rs
[H18]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ea82c475e24e50d8132e6c3ff38f46399506b2cf/codex-rs/hepta-intelligence/src/cell_circuit_route.rs#L100-L161
[H19]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ea82c475e24e50d8132e6c3ff38f46399506b2cf/codex-rs/hepta-intelligence/src/cell_ridge_readout_artifact_v3.rs#L154-L215
[H20]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ea82c475e24e50d8132e6c3ff38f46399506b2cf/codex-rs/hepta-agentd/src/shared_ridge_descendant_target.rs#L109-L160
[H21]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ea82c475e24e50d8132e6c3ff38f46399506b2cf/codex-rs/hepta-agentd/src/shared_ridge_profile.rs#L168-L211
[H22]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ea82c475e24e50d8132e6c3ff38f46399506b2cf/codex-rs/hepta-agentd/src/shared_ridge_readout_registration_types.rs
[H23]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ea82c475e24e50d8132e6c3ff38f46399506b2cf/codex-rs/hepta-agentd/src/shared_ridge_readout_cold.rs
[H24]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ea82c475e24e50d8132e6c3ff38f46399506b2cf/codex-rs/hepta-agentd/src/shared_ridge_readout_registered_execution.rs#L13-L100
[H25]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ea82c475e24e50d8132e6c3ff38f46399506b2cf/codex-rs/hepta-agentd/src/shared_ridge_readout_adoption.rs#L82-L240
[H26]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ea82c475e24e50d8132e6c3ff38f46399506b2cf/codex-rs/hepta-agentd/src/shared_ridge_circuit_binding.rs#L31-L106
[H27]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ea82c475e24e50d8132e6c3ff38f46399506b2cf/codex-rs/hepta-agentd/src/shared_ridge_circuit_execution.rs#L61-L334
[H28]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ea82c475e24e50d8132e6c3ff38f46399506b2cf/codex-rs/hepta-intelligence-eval/src/product_runner.rs#L389-L488
[H29]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ea82c475e24e50d8132e6c3ff38f46399506b2cf/codex-rs/hepta-intelligence-eval/src/artifact_product_runner.rs#L170-L245
[H30]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ea82c475e24e50d8132e6c3ff38f46399506b2cf/codex-rs/hepta-agentd/src/intelligence_evaluation.rs
[H31]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ea82c475e24e50d8132e6c3ff38f46399506b2cf/codex-rs/hepta-agentd/src/intelligence_product_runner.rs
[H32]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ea82c475e24e50d8132e6c3ff38f46399506b2cf/codex-rs/hepta-learning-artifacts/src/selection.rs
[C01]: https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/961a67c380841b82f90af3824a0f7a157fae578f/qualification/trajectory-useful-learning/hepta_g4_trial_record.py
[C02]: https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/961a67c380841b82f90af3824a0f7a157fae578f/qualification/trajectory-useful-learning/hepta_g4_trial_bridge.py
[C03]: https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/961a67c380841b82f90af3824a0f7a157fae578f/qualification/trajectory-useful-learning/useful_learning_gate.py#L252-L300
[C04]: https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/961a67c380841b82f90af3824a0f7a157fae578f/qualification/trajectory-useful-learning/g4_completion_20261221/README.md
[C05]: https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/961a67c380841b82f90af3824a0f7a157fae578f/trillionnium/crates/trnm-service-settlement/README.md

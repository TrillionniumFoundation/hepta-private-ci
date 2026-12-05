# LocalRead 生产启动：真实调用链、不可代替的信任输入与最小接线计划

状态：`SOURCE_AUDIT_AND_PLAN_ONLY`。本文件不安装 writer、不发行 lease、不执行 teacher、工具、Cargo 或模型。本轮没有新增 bootstrap 生产代码。已有 L1/L2/Da/Db/Dc/E1、epoch、布局修正及 CAS 候选各保留原冻结身份，不能由本报告继承原生资格。

## 1. 已经可以复用的路径与仍未闭合的位置

已有库可以完成实际 LocalRead 状态、获准 teacher、私有 join、同 owner Memory 保存、当前 Replay、独立 ModelUpdate 验证和原 journal/fitter。E1 又把真实 driver 的成功结算接到了同一 sealed SourceOwner，并在保存取消、超时或 ACK 不确定时保留原 Native 结果及确切 handle。这些是真实实现，仍然需要实际生产宿主把能力接到入口。

本次全文读取的两个非 test 入口没有做这件事：

* `hepta-agentd/src/main.rs` 从环境构造 `AgentdConfig`，加载已有 AuthBus、intelligence、evidence、plasticity 等配置，最后调用 `codex_hepta_agentd::run`。它没有调用 `AgentdProductionWriterHost::open_with_recovery` 或 `with_production_writer_host`。
* `hepta-infer-worker-host/src/bin/hepta-infer-worker.rs` 的显式 LocalRead 模式，通过真实 Agentd 取得 label source，调用 `run_local_state_label`，最后输出真实 Native 结果和 join 摘要。它没有取得 E1 的 sealed source owner，也没有发行或安装 ModelUpdate verifier。JSON 中 `authority: deny_all` 保持正确。

因此当前 blocker 是具体的安装与信任来源，不是少一个 `pub fn`。再增加一个只被夹具调用的 wrapper，最多能验证组合方法，不能作为默认 CLI/daemon 已完成生产启动的依据。

所有逐字节来源、读取范围及当前/历史关系在 `SOURCE_READ_SCOPE_V2.json` 中。该索引逐 body 对照最后完整核验的 Q3 652ab 及 root V4 的局部源码组合；V4 是离线投影，不表示当前远端已装入。旧三个修复的 UNKNOWN 执行不因本报告而改变。

## 2. 同一 Memory writer 的实际传递链

`AgentdProductionWriterHost::open_with_recovery` 接收真实 `AgentdConfig`、`CognitiveRecoveryRequirement`、`ProductionAuthorityLease`、`Arc<dyn ProductionAuthorityVerifier>`、lease id 和 generation。它依次完成：

1. 原 `CognitiveStore::open_with_recovery` 校验独立保留的确切当前 cut，并在恢复后的 store generation 上保留独占 fence。
2. `ProductionDurableWriter::open_with_live_verifier` 持有实际 live verifier，建立同一个生产 writer。
3. 原 writer 产生 sealed `ProductionCognitiveMutationCapability`。宿主只能通过 `production_mutation()` 取得其 trait object；不公开 raw store。
4. `AgentdConfig::with_production_writer_host` 检查 agent id、spawn generation 和重复安装。
5. 原 `runtime::run` 在拆 config 前取得该 host；有 host 时直接复用 `cognitive_runtime`，不按路径另开第二个 store。`app_runtime` 把同一 mutation 能力接到实际 AppServer/ordinary Memory host。

E1 所需的 `NativeLocalSourceOwnerV1::new(writer, maximum_resident)` 可以使用步骤 3 的同一能力。这里的“同一”指实际 Rust owner/Arc 传递，不能用 UDS 回包里的 owner id、路径、digest 或 JSON 重建。

`ProductionAuthorityLease::from_verified_parts` 本身只检查字段形状；名字不证明调用者拥有发行权。opaque authority token 不参与 serde 恢复，冷 JSON 不能复原原 capability。qualification-only 的 `open_with_store` 不保留 live verifier，`mutation` 为 None，也不能代替生产路径。

原 recovery API 还要求独立的当前性来源：`CognitiveRecoveryAnchor` 可以序列化，但 `ExactCurrentCut` 的有效性依赖宿主独立保留并认证它。不能从待恢复目录自己算一个 witness，再宣称它证明该目录最新。已读接口也不是“首次创建任意空生产库”的自动 bootstrap；首次登记和后续 current witness 维护仍属于外部持有者的责任。

## 3. Replay 与 ModelUpdate 分别走现有 owner

### 3.1 已有真实 Replay 控制入口

`AgentdControlServer` 先检查私有 UDS 的实际 peer，再接收和分派控制帧。`state_replay_control::grant_shared_replay` 使用已注册 owner/consumer/workspace，并把 source id、revision、content、scope、purpose、expected policy revision 和期限交给原 Memory 事务重新检查。后继宿主可以复用这个明确的操作员控制路径。

同 UID 是本地操作员边界的一部分，不是“该策略适用于任意文本”的证据。Caller 仍须提供正确的 current request；不能从 teacher 输出、join 的推荐 action、历史 DENY_ALL 或 arbitrary namespace 字符串自动生成 Replay policy。commit 后 owner_current 为 false 的 ACK 也不能翻译成没有提交。

### 3.2 Dc 已经计算确切 ModelUpdate 请求

`NativeLocalTrainingContextV1` 从 live stored sources 建立完整 context：同一个 SourceOwner、完整 canonical parent、LocalRead profile、consumer/workspace、训练/retention 划分及原总行数界。它给出实际 Replay purpose，并读取原同 writer/current Replay。不同 row id 不能绕过原 numeric input disjoint 规则。

后续 `NativeFiniteTrainingExecutor::prepare` 使用原 journal 和原 preview。私有 `LocalSources::required_model_binding` 先核 preview 的 request、parent、binding、supervision、numerical recipe、training/source owner 和 context，才计算以下确切 binding：

| 字段 | 实际语义 |
| --- | --- |
| principal | 当前 consumer 的 agent id |
| operation | `cell.local-read.action-only.fit.v1` 或 `cell.local-read.action-only.dual-fit.v1`，由已选定 fit profile 固定 |
| destination | `hepta-neuron.cell-head-training` |
| scope | 使用带 framing 的 typed tuple 绑定 training owner、consumer/workspace、request scope、context、parent、profile、binding 和 numerical recipe |
| payload | 该原始 preview 的 `use_digest` |

该 binding 是给发行方审查的请求，不是 grant。已有 `AuthorityLeaseVerifier` 可读取当前 lease/frontier、校验 exact use 并在原 executor 的读取点再检查，但 verifier 没有 admin mutation 权。source 读取与 ModelUpdate 读取为有顺序的多个 cut，不构成跨 owner 原子授权；之后的撤回也不能抹除已经实际写入候选参数的信息。

## 4. 已找到的 authority 代码为什么不能直接补成发行方

### 4.1 原 lease registry 可以复用，外部信任接口不能假造

`AuthorityLeaseRegistry` 是不可廉价 clone 的 administrative owner；`verifier()` 才是给消费者的只读 clone。强入口 `open_state_dir_with_trust` 需要 `AuthorityClock` 与外部 `AuthorityFrontierStore<AuthorityLeaseFrontier>`。接口正文要求：

* 时间来自受保护或 attested 的来源；`SystemAuthorityClock` 明说是兼容/测试实现，不能改名为可信时间。
* frontier CAS 必须独立于本地 authority 目录的回滚域。外部 CAS 成功后本地提交失败会 fence；不能重新打开时把本地旧快照当权威覆盖外部 frontier。

本轮没有在已读实际入口中找到这两个生产提供者的安装闭环。这个结论只覆盖索引范围，不能推广成整仓不存在。Supervisor 的一次完成搜索扫描了其选定 61 个 Rust 文件，命中的是 qualification 测试；另一条 Agentd 搜索没有返回 search id 即超时，状态保持 UNKNOWN，没有作为阴性证据。

现有 registry 还存在本会话已修复的 CAS 前驱/饱和边界。原修复已精确匹配当前 652ab 和 V4，并独立包装为 `authority-lease-cas-current-layer-v1/source-layer-v1`，两个 source body 没有 rebase。三个测试仍未执行。任何后继发行路径必须携带该单独层及其原门，不能因为修复源码已审就声称运行中的 registry 已修复。

### 4.2 AuthBus policy owner 是可复用基础，尚不是 LocalRead lease issuer

已读 `hepta-authbus/src/authority_store.rs` 提供真实 policy create/replace/revoke、预期 revision、事务和有效期检查。它可以作为明确授权决策的来源，但其正文没有把任意通过的 policy 自动转换为本次 LocalRead exact binding、生产 Memory authority token 或 ModelUpdate lease。新转换必须有独立 domain、明确 issuer 权和 current 检查；不能只把相同 agent id 当作连接证明。

### 4.3 现有两个签名/许可产品有自己的狭窄 domain

* Supervisor 的真实 `hepta-authority-signer` 需要操作员显式 `--sign` 和外部私钥。已读签名产品围绕 H7 upgrade/rollback/release 等请求；它没有 LocalRead Memory write/ModelUpdate 的同义授权，不能把新请求塞入旧 domain。
* Worker 的 `UnixFinalUseAuthorizer` 是真实独立 UDS 发行连接，具有 peer/nonce 等现有边界，但当前操作硬绑定 `runtime.codex.turn_start`。它可继续授权 teacher 请求；不能把一次成功 FinalUse 回包当作后续训练或 Memory 写入许可证。

两者都说明仓库已有“外部发行、内部校验”的实际模式，也都没有提供本次缺少的 exact ModelUpdate 安装链。test issuer、固定 clock、允许所有的 verifier 和同目录 frontier 不能补这个缺口。

## 5. 最小可实施的组合位置与依赖方向

当前 Worker 的 production 依赖已经包含 Agentd、Memory、Neuron、Contracts。Agentd 对 Worker 仅有 dev-dependency。因此，把 Worker 的实际 teacher/fit 实现放回 Agentd production 会形成反向依赖问题；不建议把 private join 改成通用序列化 DTO 来绕开它。

最小组合应位于 Worker 的上层产品宿主，或在其上增加一个单独 composition crate。它与 Agentd 在同一进程里持有真实 host/能力，再通过现有 AppServer/Agentd 协议运行实际线程。这个位置能直接调用已有 `codex_hepta_agentd::run(config, arg0_paths)`，保留原 Agentd runtime，也能调用 E1/Dc。它无需重开 Memory、无需 Worker↔Agentd production 环、无需跨进程伪造 Arc。

这仍有一个不能隐藏的入口条件：外部产品宿主必须先提供实际通过验证的 writer host、实际 current recovery provenance、只读 ModelUpdate verifier 和独立的发行通道。当前两个默认 main 没有这样的提供者。因此本计划不建议立刻往 Worker CLI 增加一个读 JSON 然后自动开启生产写入的 flag。

### 5.1 拟议 F1：真实同进程宿主纵片

这是下一可 author 的具体 source slice，但只有带真实 admission inputs 的 embedding 能调用；默认 CLI 生产安装仍 OPEN。它必须包含实际 runtime/driver/executor 调用，不能只做预测或存储 facade。

| 文件 | 具体工作 | 保持的边界 |
| --- | --- | --- |
| `hepta-infer-worker-host/src/native_local_product_host.rs`（新） | 持有实际 `Arc<AgentdProductionWriterHost>`、唯一 E1 SourceOwner、原 Native control、原 training executor；验证 config 身份后由同 host 安装 Agentd，安排已授权 LocalRead job；保留所有 source/Native/fit handles 的生命周期 | 不接受反序列化 capability、不创建 store、不 mint permit |
| `hepta-infer-worker-host/src/native_local_product_job.rs`（新，若第一文件超自然审查边界） | 实际调用 E1，等待已知保存结果；使用 Dc 完整 context 产生审查请求；从明确 operator Reply 取得原 policy ids 与确切 lease id/revision，再调用原 executor | 请求不等于授权；Unknown 仅 Query；不能自动重发 teacher/重写 source/重 fit |
| `hepta-infer-worker-host/src/native_local_product_host_tests.rs`（新） | 复用实际 Agentd/TestHost 和原 mock provider，明确测试 issuer；核同 host、cap 缺失/不匹配早拒绝、撤回、保存 Unknown、exact-key 查询 | 不新增数值 solver，不以 fixture issuer 宣称生产安装 |
| Worker `lib.rs`/现有模块声明 | 暴露必要的已 admitted composition 入口及结果类型 | 不扩展 private join 构造，不导出 raw store |

F1 的真实非 test 路径是“外部宿主交入实际 admitted capabilities → 新 product host 启动原 Agentd runtime → 原 LocalRead teacher → E1 保存 → 操作员明确 Replay/ModelUpdate → Dc 原 fit”。该路径尚未实现。新增公开入口本身不表示现有 main 已经调用；这一验收必须单列。

### 5.2 F1 的启动/执行次序与预算

1. 在启动 teacher 前，检查 product config 的 agent、registered/spawn generation、workspace、唯一个生产 host、source resident cap 与原 inference/fit 上界。取得 `production_mutation()` 为 None 即拒绝，不能退回普通 store。
2. 将同一个 host clone 安装入 AgentdConfig。另一个 clone 只用于由其 sealed mutation 构建 E1 SourceOwner。不能为每个 request 另建 owner 来重置 32 resident 上限。
3. 原 `Agentd::run` 的 readiness/registered generation/epoch 决定是否可用。job 通过原控制面读取真实 readiness；没有 ready 不能提前发起 teacher。启动失败不是已授权 action 的重试信号。
4. 每个 job 遵循原 L1 固定只读动作、LocalRead typed state、独立 FinalUse、label 线程一次 claim 和 E1 reservation。继续保留 teacher timeout 与独立 `(0,60s]` write deadline；保存超时不覆盖原 teacher settled status。
5. 对已保存来源建立原 Dc context。向操作员展示完整 required Replay purpose 与 ModelUpdate binding。这个阶段只产生 preview，不产生 authority。
6. 明确授权到达后，先经过原 current Replay，再经原 ModelUpdate verifier 和同 journal。fit 仍是原 at-most-once，保留两次 retention/原 numerical admission。任务取消后已启动 fit 的终态只能用原 exact key/query 查询。
7. job 或宿主退出时不能把 `SubmittedUnknown` handle 丢成“未发出”。如果当前进程只能冷读历史、不能恢复 live join/capability，启动必须如实 HOLD，不从冷 ACK 重建可训练 join。epoch 退役也不能消灭外部 clone 或自动撤销合法历史 Replay。

新增默认执行次数为零。F1 的首轮真实 integration 定义应复用既有两个最小场景和其预算，不追加长训练：原同 numeric 两 join 作为拒绝负例；独立两 episode/两真实 L1/两 mock/两 FinalUse 为正例。新增测试若需更多 teacher 调用，必须另列具体上界，不偷换已冻结 fixture。

### 5.3 拟议 F2：真正的默认产品入口必须有具体 trust adapter

F2 不能仅以 F1 的成功 fixture 关闭。它至少要交付以下真实链条：

* 非 test 发行/安装 owner 及调用方身份认证：谁有权为哪一 agent/workspace/request 作 Memory write 与 ModelUpdate 决定。
* 受保护时间、外部 CAS frontier、当前 recovery anchor 的生产提供者与失败协议。远端消息的签名只能认证谁签了，不能凭签名自动证明它仍是最新 frontier。
* 独立 type/domain 的 issuer API，输入来自原 Dc exact preview，不从任意 namespace digest 合成；ModelUpdate registry admin 保留在发行方，worker 只取得 verifier/受限 handle。
* 同进程安装，或一个新经过审计的跨进程 capability 协议。当前 sealed Memory trait 不允许 Worker 自己实现一个 socket proxy 当生产 capability。后一条是单独功能，不能藏在本计划的“小改动”里。
* 真实 main/daemon 从明确配置取得以上实现，并调用 F1；默认 None 行为保持原样。缺任一输入 fail closed，不能装 `SystemAuthorityClock`、`AllowVerifier` 或自签 key 作为便捷 fallback。

本次没有已读证据可指定某个现有 production adapter 同时满足这些条件。建议先对现成产品宿主是否能提供这组真实 owner 作定点确认；若不能，则把 F2 的 trust adapter 作为明确新项目切片，而不是先提交一个永远缺 provider 的 CLI。这个 OPEN 是源码里实际缺少的生产来源，不能由更多 mock 测试消除。

## 6. 可验收结果与不能承诺的结果

F1 源审应能沿具体 caller 走到原 Agentd run、原 Core ToolRuntime、真实 private join、同 writer save/current Replay、原 executor，不经过 raw store 或伪 DTO。验收需保存每层实际 before/after、原依赖与构造参数，以及 runtime/current/Unknown 的失败语义。only-source 和实际门仍分开。

F2 只有在真实 issuer/clock/frontier/current-witness 实现及非 test main caller 均可达时，才能说生产安装入口闭合。即使全部完成，也不能从候选存在推出 Candidate 已被采用，不能从低维有限任务损失下降推出 foundation 能力，不能把 teacher FinalUse 当隐藏 CoT 或生产 ModelUpdate，不能把 memory 撤回说成参数信息已被删除。

当前最确定的下一步是保留已完成的 E1/Dc 真实纵片，独立纳入 CAS 修复，继续限定 F1 组合实现，同时维持 F2 的真实 trust provider OPEN。任何更广的默认产品完成主张都超过现有源码和本轮只读证据。

## 7. 本轮收证范围与失败保留

本轮执行的只有本地源读取、stdlib 哈希/元数据/归档工具和精确 h 只读；没有执行本报告所述生产方法。所有 `FULL_BODY` 与 `SELECTED_BLOCKS` 在索引分开记录，完整文件 SHA 不代表全文语义审阅。

先前宽搜索的 entry/result limit、一次没有 search id 的 Agentd timeout、早期错误猜测文件名以及实际 Q3/投影来源区别均保留；不从这些失败输出推“全仓没有”。最新 runtime 使用 epoch 后的实际 body，app_runtime 原 Q3 body仅作为历史参考；CAS after 是单独 source layer，尚未进入 V4/远端安装。没有因静态成功重分类原 native FAIL 或 UNKNOWN。

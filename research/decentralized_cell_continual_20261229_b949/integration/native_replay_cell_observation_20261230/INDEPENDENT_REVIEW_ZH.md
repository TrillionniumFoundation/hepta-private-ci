# Native Replay 到 Cell 候选链的独立审查

## 固定来源和实际状态

初始审查源为 4f2915109efd19f53b0a8d87dcf6957800cd4c54（基底 37d9dfa6d032a1a324ead3c2e4ffa88ef61af3b4）。核对 SOURCE_SCOPE 的 15 个 Rust blob，完整阅读新增生产模块、组合测试/四个 support、原 CellUpdatePort/CellStateOwner/current-bundle API，以及两个既有入口的导出差异。没有执行 Cargo、Rust 测试、fix 或 fmt；下述是静态审查，不是原生通过结果。

发现并交实现者修复的两个明确类型阻塞：

| 位置 | 原问题 | 修复后的源 |
| --- | --- | --- |
| hepta-agentd/src/cell_head_observation_host.rs 的 require_training | 对 current() 的 Option 调 map_err | 明确 ok_or(Binding("no current parameter bundle")) |
| hepta-agentd/tests/support/native_cell_owner_fixture.rs 的 new | 在 TestResult 中对 Option 直接使用 ? | 明确 ok_or("missing current parameter bundle") |

原 CellParameterBundleOwnerV1::current 的实际签名是 Option<&CellParameterBundleV1>，blob 为 3d1386a8eeacd7580a955bf365c3e01b5df90792。实现者的代码修复为 2f8a1736ebfe3b6e5a06443e437024a9c60ceec7，最终文档后继为 5e0232689e1847e84ad226885a42c5aeb357bb90。已独立回读两个修复 blob：0a70e836b9ec9db493a320379a4e2aaa69662a20、6f8e4ed8314e52dbb5b1d45ab4d49bd8926f922d；与初始源逐字比较，恰为上述两个显式错误转换，未改 owner 公开 API 或放宽空 owner 拒绝。

## 已核对的真实调用关系

NativeReplayTurnV1 仍由原 opaque NativeObservedTurn、实际 Memory revision 和独立 Replay grant 建立。新 original_record 要求真实 DurableInferenceControl 的 Released、成功且未取消记录，并比对原 request/principal/generation、dispatch、source-admission、session/connection、provider/model 和完整输出序列化。另一个同 ID 的伪造 journal 记录不能只凭字段形状替代原 opaque capture。

编码输入为完整原 TurnStartParams 字节的明确 Q24 传输 profile，非空且最多 4096 字节，超过即拒绝；没有隐式截断或用 terminal label 充当特征。原 SharedEncoderOwner 真正接收完整 request，返回 batch 再核 request_id、canonical input digest、encoder/generation；严格 Native trajectory parser 绑定真实终态标签和 action map。profile 不是 tokenizer，声明的 teacher version 也不是权重执行证明。

CellHeadObservationHost 持有实际 artifacts、bundle、selected semantic record、numeric head；current_contract/declaration 复用原 full V2 current view、独立 selector、真实组件和当前 head 的检查。propose 另核 Cell definition 的 head/encoder/generation/cell/feature width，真实 bundle、source frontier、dataset/credit 与完整 action-row 顺序，再进入原 propose_cell_update。原 writable fence、scope、definition、InferenceOnly、mask、generation 和预算门都仍在该调用中；没有用 semantic selection 替代训练来源或 Cell owner。

## 等待后的来源窗口、缓存和成本

SourceWindowPort 是原 CellUpdatePort 的窄包装。propose_cell_update 经过实际 owner require_writable/snapshot 后才调用该 port；包装在此点重新取真实时钟并检查原 SharedExperienceUse 的窗口，拒绝时保留 Source 错误且不进入 ridge solver。最终 Memory revision/policy、current declaration 和 owner readback 后，再检查源时间窗口。新 controlled regression 将第二次真实 owner snapshot 延迟到窗口结束，所有 owner 方法仍委托原 CellPartitionOwner。

此处没有跨 Memory、artifact、bundle、Cell 的全局锁，也没有声称任意跨 owner 外部状态在同一个原子瞬间固定。长期发布、采用和 FinalUse 仍要在自己的真实边界重新验证来源/current/权限；不能把此次候选返回当作后续授权。

缓存至多保留一个 PreparedCellHeadUpdateV1。相同 proposal ID 必须匹配完整 request、当前 declaration 和统计 digest；不一致直接拒绝。重放依旧运行真实 source/owner 门，报告 solver_invocations=0，且返回完整原 receipt；不同请求不能仅因数值 payload 相同而沿用缓存。旧 frontier 被真实 owner 更新后，缓存不能绕过原更新门。

原求解器 last_attempt_cost 在失败后仍可保留；pre-solver 拒绝不会伪造一个 solver 调用。Encoder 成本表示进入现有 Encoder owner 的一次调用及该阶段耗时，不是 GPU kernel 数量、计费或端到端时长。proposal 中携带的 encoder_attempt 是此前同一 observation 的历史编码成本；重复提议不能把该字段再次相加算成新编码收益。这里仍没有跨进程/跨 Cell 的持久曝光去重或奖励系统。

## 必须保持的边界

新增组合测试使用真实 Codex executable/local HTTP 请求、真实 Native capture/Memory grant、签名 artifact/current owner 和已 admit 的 CellPartitionOwner；但响应、ByteMean driver、初始 weights、签名 key、calibration/runtime 数值都是明确夹具。它验证接口组合，不能证明实际预训练 shared-base/backend 执行绑定、模型质量、普通 CLI 默认安装或七 owner 产品装配完成。

结果保持 DENY_ALL；源码不自动发布、选择新权重、采用 active head 或发奖励。数值训练仍是单 generation 当前 head 的有限 ridge 候选，未接入跨代 anchored campaign，也未证明全模型训练、Neural Circuit 自组织或无需 BP 的全面优势。

## 统一资格范围

Ubuntu qualification 在第 06 阶段增加 native_replay_cell_head，与 cell_head_native_trajectory、native_turn_replay 共用第 05 阶段从同一受测 source 构建且前后核验的 CLI；minimum-tests 从 2 增至 3。沿原 just test --locked，不使用 cargo test，不改变 nextest timeout/retry。原 Python controls 与 Rust 通过数分开；全部原生阶段成功后才 scoped fix/fmt，后处理不重测，也不自动提交。

本审查没有创建或重复派发原 Mac e468 队列。Mac 索引对账仍未知；独立 Linux 结果仅归实际合并后的 Git SHA。

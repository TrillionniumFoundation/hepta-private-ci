# §9C.1 / §9C.2 实施协议 v1

日期：2026-12-21（America/New_York）。这是新任务协议，不是功能通过报告。

## 冻结基线与工作区

只在 main:/private/tmp/hepta-ridge-runtime-owner-d01ae8c518bc/source 修改。初始源由已固定的 ee850 archive 顺序应用原 §9A/§9B 两 patch 重建，实际 job 1a29bfe4f99-d253-7bea exit 0。整树为 8a93482db2f40823ed85ddbdb7a16adedb122411，codex 为 0c6ac7368da92e1b0d6964357a185526cdf1ad88，13,594 个文件/符号链接；原完整清单 SHA256 11a9356ee2254a8b445de2142329eebde4c285c76e77bc8605bfed14ee793a94。原 §9A/§9B 包、ROG 源码、已取消 target、publisher 不改。

独立设计依据为 research_evidence 的 DESIGN_REVIEW_9C_20261221_ZH.md，21,531 B，SHA c59335728d8c79381574d57fd50964fd8ace1d56731940e771fb3f5e8cbd672a。该报告没有运行本片代码或测试。

## 本片可交付能力

A. 将已存在的固定原始 g1 数值状态，在真实原 g2 published parent 下，获得对一次精确 g2→g3 目标的全成员新授权与原 Generator 新关系，生成有界、可复验的输入。保留原 g2 与所有旧 V1 grants 的当前性。没有 grant 或原签者不再可用就拒绝；库不签名、不代发授权。

B. 新建实际持有并运行 g2 head 的同 Cell readout slot。该服务通过现有 identity encoder 和 native CellHeadV1::evaluate 执行 Q24 forward，持久保存模型绑定、epoch、未决调用与已提交历史，再从原真实 owners 冷恢复。其 installed observation 仅说明该 readout 服务持有并消费该模型，不能说明 canonical CNS、完整 CellDefinition/bundle 或既有 population run 已切换。

本片不开放生产 g3 fit、g3 publication 或 g3 adoption。旧 V1 首跳 guard、Split 同 Cell 禁令、Selection/FinalUse 权限保持原语义。NoNewRows、未来 NoParameterChange、Candidate 与 Adoption 不合并。

## 拟改文件

- 新 hepta-agentd/src/shared_ridge_descendant_target.rs：exact one-hop target 与私有原/new scope host composition。
- 新 hepta-agentd/src/shared_ridge_descendant_sources.rs：完整双闭包输入编译/复验，复用原关系 verifier 和唯一行构造。
- 新 hepta-agentd/src/shared_ridge_readout_slot.rs：真实 g2 readout owner、epoch observation、实际 forward/pending/完成/历史接口。
- 新 hepta-agentd/src/shared_ridge_readout_journal.rs 及必要的 codec/类型小模块：有界持久 slot 状态与实际 FileAnchorWitnessStore。
- 小范围原模块改动：lib.rs 导出；shared_terminal_cell.rs 的私有同 owner scope composition helper；shared_ridge_parent.rs 保留由真实 load 验过的 g1 ancestor binding；shared_ridge_fixed_anchor_state.rs 的私有子模块接线/内部重建复用。不改变旧公开方法判定。
- 独立测试模块 tests/support/shared_ridge_descendant.rs、shared_ridge_readout_slot.rs（真实原 owner fixture）；必要的持久 codec 单元测试另文件。

数值 solver、签名/密码原语、Cargo.lock 与已有生产 authorization verifier 不修改。若实现暴露需要额外依赖或权限，将先给出精确接口阻断，不静默扩大。

## A. 精确目标与双授权合同

新目标只接受真实 g2，successor 固定 3。规范内容绑定版本/domain、Cell、consumer/workspace、真实 Ledger/trust/principal 域、原 g1 artifact/manifest/head/contract、λ、ordered feature/action schema、normalization、action weights/bias mask、g2 artifact/manifest/head。新的 parameter_scope 使用独立版本前缀和规范摘要，保持 Memory 现有 128 字节上限；旧 scope 不重新解释。

公开 factory 先取出 parent 的 live consumer，再经旧 host 实际 Memory/Ledger/artifact 复验后构造 target。两个 host 从同一原生 composition 复制 Arc<CognitiveStore>、consumer/workspace 与 recipient，仅各自 purpose/scope 不同。调用者不能用另一个 Memory store 的同名 receipt 替代。Target 自身不是 grant。

输入准备取出原固定锚 state，使失败关闭。通过原 host 按原 batches 全量重建，要求原 snapshot、成员、数值、Ledger/consumer/principal 域完全一致。新 host 对每个新 policy 读取真实 grant、原 frozen dataset、精确原 Generator 签的新关系，再调用原 compile_rows。新行集合必须和已选原 state 的语义成员与完整行值逐项相同；不是只比较 G/B 或最终参数。换 wrapper 不增加成员，同 key 改值拒绝，另一个 Decision 的等值行仍保留。

规范化新闭包单独绑定新 policy/revision、relation digest、row source 与 target；原 g2/V1 dependencies 继续保留。union≤64，批数/行数/源字节继续有界。完整固定 g1 statistics 必须精确相等。每次后续使用/重验重新读两套实际 owners；失败关闭 prepared input 和本次 parent。只复制已验证数据，不 fit 或 publish。

## B. Readout slot 的实际服务与持久边界

最窄消费入口是 shared_ridge_publication.rs::predict_ridge：真实来源前检查 → 真实 loaded.with_head → profile.features_for_head → head.evaluate → 来源后检查。新服务保持这个执行语义，同时由同一 slot owner 留存模型及持久版本，不能只存一个 installed=true。

slot identity 至少绑定 slot ID、真实文件存储对、Cell、consumer/workspace、Ledger/trust/principal、原 artifact/manifest/payload 描述、head/generation、identity encoder/schema 与运行来源 frontier。与未来 training closure frontier 分字段。没有完整 g2 CellDefinition 接线时明确为 readout model binding，不以合成标签声称已有全 Cell runtime bundle。

日志与独立高水位 witness 都由原生 host 提供已授权 regular File handles；不从模型或 sidecar 解码路径、trust root 或当前指针。采用现有 FileAnchorWitnessStore 的真实 append/CAS，scope 绑定新 readout journal 域；epoch、operation 与 checkpoint head 来自同一实际日志/witness 对，不使用调用者 supplied expected checkpoint 冒充可信高水位。真实文件 identity 应区分错误文件对/克隆副本；同进程重复 descriptor 与跨进程独占也需明确拒绝。

第一片仅 bootstrap g2 与同模型 epoch 生命周期：bootstrap 从真实 current published parent 重验后持有 actual loaded model。恢复重新冷读原 artifact/payload 与 Memory/Ledger，核日志模型绑定后才能服务；不重新 sign、fit、publish。旧提交若存在而来源失效，历史保留并报告 unavailable，不谎称从未提交，不自动启用旧模型。

API 分出 begin/complete 或等价 pending handle：pending admission 实际落盘后才执行该 head，完成前再检查当前来源。pending 期间拒绝 epoch 切换；旧 epoch/错误模型/错误 caller/storage 的预期绑定拒绝。显式同模型重开/retire 会推进单调 epoch，内容相同不允许 ABA。未知或崩溃中断的调用保留原 operation，不换 ID 自动重演。成功提交后丢 ACK 可从同日志读回原身份，不重复 forward。

全部追加有容量边界；先保留所需 completion 空间。完整丢 ACK frame 恢复须验证高水位后承认原提交；已见证前缀缺失/冲突、完整坏 frame、错误 schema 或绑定拒绝。任何跨 Memory/Ledger/artifact 检查仍为 point-in-time 前后观测，不声明跨存储原子撤回。后检查失败丢弃新结果并关闭当前 consumer；已提交历史不能删除。

原 witness 的 host 保护/独立 rollback domain 假设仍成立；本片不声称能阻止有权修改所有存储及 witness 的宿主同时回滚一切，也不引入新密码算法。

## 必要的真实 owner 场景

1. 原 Decision/event bytes 不变；真实新 Memory grant + exact 原 Generator 新关系；全成员/矩与 9B 一致。
2. 旧 grant、新 target 少源、旧 relation、错误原 key/epoch、错 consumer/真实双 Ledger binding 均拒绝；无 fit/publish。
3. 同语义成员换 policy/wrapper 不增行；不同 Decision 等值保留；冲突值和额外/遗漏成员拒绝。
4. 准备后撤回旧 Memory / 更正旧 Ledger / 实际 ancestor 失效；即使新 grant 尚在仍拒绝。仅新 grant 撤回也拒绝。
5. 从实际 g2 owner bootstrap，forward 与原 loaded 原生 readout 相等；实际 feature 改变应影响结果。
6. 真实文件冷重开同 payload/来源；旧 epoch、相同权重不同 artifact、错 owner/文件对、scope mismatch 拒绝。
7. pending 时切换拒绝；原 operation exact retry/readback；相同 ID 不同输入冲突；同模型重开后旧 observation 不能通过 ABA。
8. 保留已提交历史后的源撤回关闭服务；不把历史 ACK 当当前许可。
9. 截断、已见证历史丢失、完整坏 frame、错误 witness、容量/epoch overflow；真实持久读写，不能用 mock CAS/bool installed 替代。
10. 冷恢复如仍为同进程，必须如此报告；若做 A/B 进程证据，B 不重签/fit/publish，严格记录 fixture trust/clock 建立行为。第一片不借独立样例声称整条 g3 链通过。

## 执行与封存

先发稳定源码给 root/独立 reviewer 静审。新编译之前读取最新清理 marker/真实资源与工具，明确这是新的 9C 代码资格，不恢复被取消 ROG 门槛，不写旧 target，不修改清理控制。正常 just test 走仓库默认；仅覆盖新增真实 owner 场景与必要旧回归。随后 scoped just fix 和 just fmt，保留原始日志；按 AGENTS 不在 fix/fmt 后重复功能测试，用精确格式映射与全源身份连接资格。

所有失败与成本保留；不设时长目标。root 独占 publisher/Git push。本协议后续若需调整持久格式或平台边界，追加有版本的 delta，不能把已有协议/失败证据改成未发生。

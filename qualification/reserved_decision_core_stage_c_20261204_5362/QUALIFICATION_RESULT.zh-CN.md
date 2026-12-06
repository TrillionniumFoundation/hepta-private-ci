# Stage C：保留原输入预约祖先的 Decision V3 原生资格结果

## 已取得的结果

本候选固定原生最终树 65af794fa946ac569aba6afea3c052c12d2bb3a8，共 11798 个叶条目。13 个 Rust 源文件及原 README 的 14 份实际 bytes/mode，与通过 Ledger 151 个用例、Decision Replay relation 8 个用例的输入一致。两个实际门禁均 exit 0；JUnit 中没有失败、错误或 skipped 节点，必需用例名逐项存在且唯一。Ledger 另有 1 个既有 ignored 用例未执行，它不计入 151 个实际用例。

这是一项 pure V3 Ledger core 资格：保存精确预约祖先，保持冷编码、永久 episode 占位、撤销投影和旧消费者拒绝边界。它尚未提供生产 V3 后置签名、私有 worker completion、自动 Agentd 入口、实际训练奖励或完整 PoUW。三个输出承诺在 core 层仍是调用方提供的结构内容；这里不证明其来自真实执行。

原 README.zh-CN.md 和 ORIGINAL_SOURCE_REVIEW.json 保留最初冻结输入的历史状态与身份，未改写成当时已通过测试。本结果文件及 FINAL_SOURCE_AND_TEST_RECEIPTS.json 才描述后续真实原生资格。原独立源码审查针对初始草稿；随后准备映射、初始格式审查、夹具修复和实际门禁证据均保留，不能把旧审查哈希冒充最终源码哈希。

## 实际变化和覆盖范围

新的外层事件采用 tag 11，完整保留原预约 record ID、sequence、event digest、chain digest 和 input context digest，并核对原 Generator、Controller、证书链、公钥、scope、authority epoch 与根信任分发身份。祖先可以不是当前最新头，但必须来自同一实际历史且仍活动。原预约撤销同时使依赖它的 V3 活动投影失效，永久 episode 占位保留。

新 decoder 在递归调用前检查有界内嵌长度、原 domain 和精确 tag 7，拒绝错误及递归 tag、严格前缀和尾随字节。旧 V1/V2 事件的字段编码与新域保持明确区分。旧 Outcome、Credit、PromptDelivery、dataset 和 Replay 等消费 profile 不得抽出内层 V2 后丢失预约祖先；已有只读历史事实不因此自动得到新的执行权限。

151 个 Ledger 用例包括 5 个新 V3 用例：非最新头祖先与冷重放、精确身份和祖先替换拒绝、旧 consumer profile 拒绝、恶意/有界编码、真实 DurableLedger 文件关闭和恢复。8 个 relation 用例来自既有实际 Decision Replay integration target，用于检查原关系行为未退化；它们不等于生产 V3 worker 或新的 Memory Replay source relation 已接通。

## 原失败、唯一修复及 UNKNOWN

第一次原生 Ledger job 1a244465c29-e37d-d308 实际 exit 100，151 个执行用例中 150 通过、1 失败，另有 1 个既有 ignored 用例。失败发生在 other-run 测试夹具复用了 old-decision 的 record ID，原唯一身份检查先于预约排斥分支。

v3 只向该夹具增加：

    other.record_id = id("other-decision");

完整差分为 FIXTURE_REPAIR_V3.patch。原失败源码、JUnit、stdout/stderr、配置、ready tree、修复前后身份及独立审查全部封存。生产源、失败预期和原 151/8 门禁命令没有为此改动。后续是新冻结候选的实际运行，不是把失败解释为通过。

原启动 1a245322697-e37d-e111 保留 launch_unknown，没有因工具泛错把它标成失败或成功。只读诊断 1a245353342-e37d-e14b 观察到原 job 目录、unit 与原输出证据不存在，随后才有显式 continuation 1a24538a1da-e37d-e1a6。这是资格阶段启动记录，不是对训练、支付或原生事件重新发放执行权。

## 最终 fix/fmt 的真实过程

最终 scoped fix exit 0，但其原 source_unchanged 字段为 false：它暂时机械修改了 cell_split_owner_tests.rs 和 cognitive_context.rs 两个无关 Agentd 文件。原流程已按核准旧 bytes 恢复这两份文件，完整 restoration 回执保留。不能把这次 fix 写成全程没有文件变化。

恢复后最终 fmt exit 0、source_unchanged=true。冻结的 14 份文件在两个测试门禁、final fix 前后和最终 fmt 前后全部相等；实际工作树与最终完整树也相等。最终 fix/fmt 后没有重跑测试。这里依据的是恢复后最终内容与已经通过的输入相同，而不是凭重跑结果掩盖差异。

## 发布父树和证据完整性

逻辑发布父为 B a244f62095c24d3bd87cd73b5f8f731b29654320 / tree 2a47379734fcecca5da163c22e3cededb6f4797e，PR base 为 fix/learning-reservation-writer-audit-20261204-5362。原生 source-only 父为 tree bb551b4f8de8564be7fbe8a465c59d816df00cce。两者的所有源码与构建输入相同，差异仅在 qualification 文档；精确差异逐叶列在 SOURCE_PUBLICATION_MAPPING.json。

完整父树离线重建链为 source-only 9bfe → 加回原 27 份文档后的 8eef → A3 464ab → B2 2a473，共 11843 个父叶条目。Mac 离线核验已解码原 A3/B2 payload 的全部 24/19 份 blob，并复算父提交及 API body 的精确 message LF；原 B 分支实际发布回执也按固定 SHA 读回，见 PUBLICATION_PARENT_BYTES_RECONCILIATION.json 和 B_PARENT_PUBLICATION_RECEIPT.json。本包仍未发起新的 GitHub 请求或创建 C 分支。

原生归档含 71 份文件、2706974 字节原内容；控制归档含 39 份文件、471214 字节原内容。包括 v2/v3 完整日志、JUnit、source/tree 导出、唯一修复、准备脚本和各级独立审查。每个 tar 成员已重开核对名称、长度、SHA-256 与权限；分片按 seal 所列顺序连接，再核整个 tar.xz SHA-256。归档不包含 Cargo target、完整工作树或其他切片 F/G 的草稿。

当前仅准备审查分支 fix/learning-reserved-decision-core-audit-20261205-5362 的发布包，未创建 PR、未修改 main、未启动新的编译或实验。

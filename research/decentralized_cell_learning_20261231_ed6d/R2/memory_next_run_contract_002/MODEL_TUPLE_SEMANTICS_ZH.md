# RunStart model_tuple_digest 原义核查与合同001更正

固定基线：2448f2b538120938a0441955357dc4666dc6ae40。GitHub默认分支索引仅定位路径，31个匹配中15个非tests Rust文件已逐个回到固定SHA取源。SOURCE_FIELD_MAP.json保存全部15项；这不是完整固定tree的全文搜索证明，不能声称排除了未索引或已删除于当前main的旧路径。

## 必须更正

合同001把 RunStartSnapshotV1.model_tuple_digest 直接要求等于 Cell definition table 的新digest，这个约定不安全，撤回。它是原已签Objective body的一部分，写入既有run journal/replay projection；PromptModelTupleV2又已经定义模型、tokenizer、template、tool schema、context profile、locale的明确计算域，prompt registry/current snapshot、optimizer/pricing/portfolio都比较该元组。字段在部分宿主只透传并不赋予新模块改释语义的权限。

原 model_tuple_digest、prompt_registry_digest、artifact_set_digest、七owner配置和全部默认验证保持原值与原算法。candidate002将Cell表绑定放到独立的、有版本的Memory run support descriptor，使用已有ArtifactManifest.support_digest及独立SignedArtifactSelectionV1的原签名覆盖；不改RunStart wire，不构造selector，不复用一份仅承诺旧model的selection。

## 已核实际构造/传输/消费点

| 固定源码 | 已读用途 |
| --- | --- |
| hepta-agent-protocol/authbus.rs | AuthBusObjectiveBody字段。完整body序列化后被原签名覆盖 |
| hepta-agentd/objective_runtime.rs | active路径校验签名、解析model_tuple_digest、传给ObjectiveRunBindings；feature-gated frozen_credit另消费相同原digest；objective_payload对整body序列化 |
| hepta-intelligence/objective_run.rs | 原值进入RunStartSnapshotV1；与编译后的objective、admission和认证身份同journal提交 |
| hepta-learning-ledger/run_start.rs | 非零验证，canonical编码、持久摘要、解码恢复保留该字段 |
| hepta-agentd/objective_input_replay.rs | exhaustive投影/还原中的原字段，不能换成Cell表摘要 |
| hepta-prompt-registry/v2.rs | PromptModelTupleV2定义8个模型/提示相关字段；digest域hepta.prompt-model-tuple.v2；snapshot_v2/read_compatible_v2按真实tuple重建并逐项比较当前snapshot |
| hepta-prompt-optimizer/canonical.rs | candidate、pricing、portfolio与delivery的model_tuple及digest绑定 |
| hepta-prompt-optimizer/verified_validation.rs、verified_pipeline.rs、verified_types.rs | registry_snapshot/真实tuple/digest一致性与verified portfolio context；输出保留原模型tuple |
| hepta-prompt-optimizer/resource_portfolio.rs | profile、input、priced候选model tuple必须相等，组合报价保留该tuple |
| hepta-prompt-optimizer/policy_contracts.rs、policy_digest.rs、policy_enumeration_pricing.rs | 另一个已有PromptModelProfileV1的明确digest与候选收费合同；也不能当任意Cell表槽位 |
| hepta-agentd/objective_ingress.rs | 仓内旧Objective入口源存在ProductionRunBindings映射；当前2448 lib未声明这个模块，按遗留源记账，不把它算作当前实际启动路径 |

七owner组成另核 intelligence_ingress/state/intelligence_product_runner/canonical：现调用链验证RunStart objective/authority/generation/fence，并沿CanonicalSnapshot的configuration/owner绑定做freshness；在已读片段中没有把RunStart.model_tuple_digest换算成Cell表的代码，也没有发现可授权我们覆盖此字段的扩展约定。research中的recovered patch出现更直接的Prompt tuple==RunStart digest校验，仅作为历史候选，不借作本基线生产资格。

## candidate002的独立绑定

Memory run support descriptor v1将精确run_id、原admitted_source/signed_body、原完整RunStart snapshot字段（包括未改的model_tuple）、clock epoch、完整有序Cell definition table digest绑定为独立support digest。每个Model artifact现有manifest的support_digest必须一致承诺该descriptor，compatibility_digest承诺该行原完整definition，content/generation承诺其HMCELL3。现有ArtifactSelectionVerifierV1已将support/compatibility/content/generation和当前registry/witness/trust逐项校验并验签，新模块只消费其opaque VerifiedArtifactSelectionV1。

这要求host先发布并独立选择本profile的新模型manifest；如果现有选择只支持旧manifest，构造器应拒绝，不能重标旧token。该descriptor说明该已授权任务被host选入这套模型表，不将选择权交给source/wire，也不宣称默认宿主已安装此profile。

本轮所有所谓合法RunStart测试都将明确是合成fixture经原库真实签发/验证，不称真实用户任务。没有模型执行或原生测试。

# SharedFeature V2 main 水位线增量 → 研究分支兼容审查

## 结论与精确应用对象

可作为单文件防御性候选推进：在实际研究 source c18cb2b1140ee13fb15e2c64334f5c8bbba2df9d（tree 01c034cdd326e52fccf7842b766b24dbad976cd7）把 codex-rs/hepta-infer-core/src/shared_feature_v2.rs 从 82617b24b7e136e11ec88c6a68a9efd7f91f475b 替换为当前 main 的完整 962147b3d3e517d7ce1fcc8364e313135a03a624。候选不改 Cargo、锁文件、Route A、Group、owner/native grant 或 worker dispatcher，不合入整个 main。

前像 637 行／23,802 B／SHA256 51aceadba5a145f353d359e9cd6995e0ea2bf9d31bcc34a05cf12ae408b67fa6；后像 793 行／30,093 B／SHA256 2fcf3fd29e62d105222df0d2711a4f9750a813bf1572b4dd7ff2e05beacf7cc6。精确统一差分十段，+160/−4；正向／逆向纯文本重建全部原字相同。旧十个测试没有删除或改字，增加三个现存 main 测试。生产正文由 320 行到 386 行，其余为原 inline test module，未引入新非测试大文件。

这是静态兼容结论，不是已编译或已运行结论。当前仓内已核调用点无需源码跟改；未知下游若穷尽匹配 public SharedFeatureErrorV2，新增 Fenced 会要求处理该 variant。无法从本审查保证任意仓外下游的源兼容或稳定 Rust ABI。

## 版本与规则依据

正常 git/ref/heads/main 和 branches/main 都返回 45f4d808197b04a6a68ba4b2ac3d6f0c80944573。7c2c37af4de526e2e8372eb06b54ccb6bb0fafb6 是其较早真实祖先，7c→45 ahead442／behind0；7c 的目标文件仍为研究版 82617，而 main45 为新 962147。没有把 PR/workflow 旧元数据当最新 main。

fresh 研究 ref 为 c18cb2b；正常 e096905059ce961ff6c96b56d84f7b17aefd5a56→c18 比较 ahead4／behind0，共192路径，没有 codex-rs 产品文件变化。实际 codex-rs tree 3cfb3ea79961f6438db5b042f214e40e1a682cf8、11,584 entries、truncated=false；既有六 crate 的401个 Rust前像均与此树相同。

实际根 AGENTS.md 是 faa57cc0db48123e1011f1eb47692cd3bbbcfc3a，全文已读；完整 codex-rs 树中没有 codex-rs/AGENTS.md、hepta-infer-core/AGENTS.md、hepta-infer-core/src/AGENTS.md。此候选164改动行低于单次非机械800界；生产386行低于500目标。现有 inline tests 不为组织规范额外搬迁。当前明确限制禁止候选执行，所有 just test/fix/fmt 留给 ROOT 正常工程门。

## 公共 API、类型和 feature

11个 public function 的多行声明逐字相同；SharedFeatureIdentityV2、其 digest 实现、ImmutableFeatureSnapshotV2、feature_content_digest_v2、Error 的 Display/StdError 实现均逐字相同。512维、±8Q24、身份域、有效期、Arc只读共享与原载荷 resident 口径不变。现有 snapshot/request 字节和身份摘要不会因此换格式。

新 public API 差异只有 SharedFeatureErrorV2::Fenced；错误仍 Clone/Copy/Debug/Eq/PartialEq，Display仍统一Debug。文件无 serde/repr/wire编码；不宣称隐式 enum 整数判别值或进程内布局稳定。新 ScopeFence、map 和 exhaustion 字段为私有，不能由外部构造 Cache 字面量绕过 new。

当前 core Cargo d89bf7c4764cdaaa4b040a447a295965ea0142c5 没有 feature 表，依赖仍 types/serde/serde_json；本差分不新增 feature、依赖、build-time文件或OS分支。types identity 5dd1c69efc956909c17662932ce08daf973c178c 的 Generation 由原 macro 派生 Copy/Ord，StableId 已 Clone/Ord且有128字节界；可满足 max、Option复制及BTreeMap key。scope_fence_mut 的借用在 map closure 产出 copied epoch/Generation 后结束，再调用 retain，没有把可变引用带入第二次 self 借用。

仓内原 toolchain 917d2492264a35bc9c0feaef41878d8825870866 为1.96.0，edition为2024；新增方法只用现有 std collection/Option/Ord。这里是源级类型与语法兼容推理，没有编译器验证。

## 真实调用者与 Route A／e096 兼容

固定 codex-rs 树内220份 Cargo.toml 已完整取回并逐件 bytes/SHA/Git 核实；仅做文本依赖定位，不运行 Cargo resolver。直接声明 core 依赖的是 Agentd、worker-host、Neuron、intelligence。加 core 自身，共398件 Rust／5,630,826 B，全部同固定树原字；本轮按 shared_feature_v2、四个类型名及 core re-export 作 literal 定位。命中10文件，其中 native_app_server 的四个 re-export 实际属于另一个 durable_control 模块。SharedFeatureErrorV2 只在定义文件与其内测试命中，没有实际外部穷尽 match 或错误重编码调用点。

这不是398件全文语义审查，也不证明宏生成、未纳入 codex-rs 的独立包或仓外消费者无其他用法。已有401文件审计账与本次 dependency 定位表分别保存，不能把 inventory 数当阅读数。

| 实际消费者 | 固定 blob／范围 | 本增量影响 |
|---|---|---|
| core sequence_feature_v3.rs | 55bf53df54f361d91877c7ebfe34b2fc3a21019d；base identity 与 digest/reader实际块 | 只复用未变Identity；其Sequence cache独立，不自动获得V2新fence |
| core sequence_feature_cache_v4_tests.rs | 75a282420a8fc9307df651a7fb29a828d7641d88；已完整读 | 构造未变Identity，V4自身fence独立，未换reader |
| host model_worker_shared_v2.rs | df3adf7c49f57e40fcf39c4ed2ab995054b5d400；1–654及原cfg/export | 公共request只携Arc snapshot；driver/dispatcher仍cfg(test)。测试frame新建空cache、正常insert，不消费新Error variant |
| host model_worker_gated.rs | 29b52848170191c3b4d1442471366a0e16eed085；实际cache构造/insert三个测试段 | 新建缓存、正常身份、不设fence，原有效路径不变；没有由此打开生产dispatcher |
| host public_q24／sequence_v3／stem_v4 tests | 4398a145cda18266840a4045c3f70f7292217db5／cc2ceb442eb417869b3eab352dc34a7879d78c2d／475848c3d045dd7513901098a1d8aed20a80409c；已完整读 | 复用Identity或初始insert，原断言与权限边界不变 |
| Neuron Route A | e0ce0da2edb7f385d6e94136c7ac3279c68b79c5；已审原完整源码，当前原针 | 使用NeuronFeatureRequest/Receipt及Cell控制；不使用SharedFeatureCacheV2/Error |
| intelligence Group consumer | 11034211e18a394e2337e11eb5077ea21f9ba4df；当前实际绑定/比较段 | 使用原Neuron receipt verifier、RouteAInput/Attempt；未变，仍不认证caller quality/cost声明 |

原 e096 native-history 改动位于 durable native、capture 与receipt恢复路径，Group增量在 intelligence；V2文件前像未受这些提交改变。SharedFeatureCache 的私有内存布局没有被这些路径持久序列化。此次不是迁移 V3/V4 cache，也不改变已提交 Cell/Group 所用输入、数值核或授权。

## 有意的行为收紧及费用边界

minimum_epoch=0 只回收 retired账，不建立新floor；正epoch调用保存monotonic最大值，旧epoch再insert返回Fenced/get返回None。generation fence 保存最大一代，旧generation调用不能回滚；不把“任何更高generation”都直接放行，必须匹配owner保存的有效generation。

fence作用域仍由既有方法的 principal/purpose 决定，跨其中scope_id的覆盖与旧删除范围一致。水位线不随entry退休/expiry消失，但只是当前Cache实例内存，不是持久跨进程恢复；原owner仍负责真实scope验证与final-use admission。

新map的scope数最多maximum_entries。要新增第maximum_entries+1个scope时，缓存进入exhausted状态；以后insert为CapacityExceeded、get为None，所有scope复用都拒绝。既有Arc不突变、旧载荷仍按原retired规则收费；len仍可非零，不能将len解释成可命中数。这个“拒复用而允许上层既有fallback”是main明确行为；本候选不新增fallback调度、不补重训。

resident_bytes仍只报告feature载荷与保留reader，不包含新bounded map元数据或完整RSS；没有把maximum_bytes偷换为全部OS内存硬限额。不增dimension/head/worker预算，不把cache miss或Fenced当模型实际失败成本为零。

## 后续正常 CI 的最小验证范围

应用前 ROOT 应再次核真实研究head、目标前像82617、祖先规则；只替换该一个100644路径。不要套入本审计的旧core注释候选6007…，也不要改变当前运行/排队事件的source。

最小行为工程范围是两个完整crate：just test -p codex-hepta-infer-core -p codex-hepta-infer-worker-host。保留原worker-host真实CLI依赖准备与正常短TMPDIR，按既有同source工具及预算，不只筛三个新用例。随后 scoped just fix 仅core，fmt只此实际source增量；postprocessed source是否tested照原门如实false。

必须在实际JUnit辨认以下原main新叶：
- shared_feature_v2::tests::late_producer_cannot_reinsert_a_revoked_epoch
- shared_feature_v2::tests::late_producer_cannot_rollback_a_generation_fence
- shared_feature_v2::tests::exhausted_fence_capacity_seals_future_cache_access

同一whole core执行自然保留原十叶，包括held-reader收费、scope隔离、expiry重入、identity/content冲突与4096共享reader；host whole覆盖其实际cache/Arc consumer测试。新增三叶不是绕过正常失败或test范围的filter。

若 ROOT 选择复用现有四crate工程门，可保其whole infer-core/worker-host/Agentd/intelligence范围并仅级联新source/pins/三个required；这额外覆盖实际Agentd/Group依赖，Neuron作为真实依赖编译。本文不自动触发该门、不增加旧预算、不宣称旧四crate或RouteA成功覆盖此新source。任意仓外Fenced穷尽match仍需其自身编译契约。

## 本次范围

目标793行与完整前像/差分已读；公共方法、具体consumer/traits、依赖/feature/规则均按上述实际范围核。无 candidate AST/import、Rust编译/测试/fmt、H或ref操作；不存在已运行本候选的主张。一次自有纯数据核验脚本曾语法错误，尚未调用任何nested工具，修正后继续；未执行或修改候选源。

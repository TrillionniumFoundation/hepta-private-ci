# Batch16 逐文件完整阅读矩阵

固定提交 `9b849ab60cb26677831b3fcac409317093e9585e`。以下 50 件均有本地原字节、正常完整 Git fetch 与完整可见阅读账本；测试和文档均未执行。每件的英文语义笔记保留审阅原文，主中文结论见 REPORT_ZH.md。

## codex-rs/hepta-memory/TERMINAL_RECONCILIATION.md

- Git blob：`e669da47884ae1fb5ecc2c43fc9274c8a2d54581`
- SHA-256：`dd524f5bfd2e5ffca6e04a9c98c56ecb23ee6bd166068308eba556507dad6173`
- 字节 / 行数：3014 / 58
- 完整阅读段：b16r001 (1–58)
- 范围：full semantic documentation read; no execution

Terminal observation retention binds operation/destination/payload and current writer fence in the original transaction, with escaped total payload ≤65536 and no bare terminal fallback. Document explicitly assigns proof of terminality to the target observer and says persistence does not independently authenticate effect completion; no redispatch/rearm/retirement permission. It documents just test -p codex-hepta-memory as the original test entry point, without evidence here that tests ran. Supports separating F15-03 observer terminality from journal retention.

原文定位：3–34 durable payload and unknown/error semantics；36–46 target owns terminal verification；48–58 regression scope and just test entry。

## codex-rs/hepta-memory/migrations/0005_local_lease_outbox.sql

- Git blob：`e740740ad241685c6118924dcfa25ead14eb63c4`
- SHA-256：`a6bdc1d4d8cbc569e134bfc944428e1a8b9323661629186cb11a980294a83527`
- 字节 / 行数：6790 / 172
- 完整阅读段：b16r002 (1–172)
- 范围：full semantic SQL source read; no execution

Append-only lease/event/outbox tables; exact one admission per occurrence and one event kind per occurrence. Lease single-active rule is explicitly writer BEGIN IMMEDIATE/latest-head CAS, not a unique partial index. Outbox FK binds admission event, dispatch_state remains queued and is not an effect acknowledgement. Positive sequence has no upper count/sequence cap in this migration; must check all later migrations before final capacity conclusion. SQL text length constraints are character counts; current Rust byte admission is a separate layer.

原文定位：1–7 local-only intent boundary；9–51 lease table and writer-owned single-active rule；53–112 events/admission/transition uniqueness；114–172 queued outbox/FK/append-only。

## codex-rs/hepta-memory/migrations/0011_kernel_operations.sql

- Git blob：`918195da1b30ce7ebb432df54a7bc247f5154a63`
- SHA-256：`023db27bbd6a7f2908cf58155a3f0c10b16053c2f33b07a98b32487a4233a387`
- 字节 / 行数：2550 / 31
- 完整阅读段：b16r003 (1–31)
- 范围：full semantic SQL source read; no execution

Actual durable OperationIntent identity table binds immutable semantic/payload/scope/predecessor to exact event/outbox and owner/generation/epochs. Unique operation and semantic identities, plus event/outbox foreign keys, enforce storage shape. It adds no dispatcher, target receipt, training payload or operation-row capacity guard; those remain writer/runtime contracts.

原文定位：1–27 identity fields, uniqueness and FK；28–31 append-only and lookup indexes。

## codex-rs/hepta-memory/migrations/0012_kernel_operation_dispatch_claims.sql

- Git blob：`b8d06d5ca867f6d5b32d78f5276f9a1b4f11f5cc`
- SHA-256：`0623618b23fd84a8373c0e47da18803706664abec9a2b1f01c0b2ac4ba0c0207`
- 字节 / 行数：2424 / 54
- 完整阅读段：b16r004 (1–54)
- 范围：full semantic SQL source read; no execution

Append-only operational claim lease schema has attempt cap1..64 and exact ledger FK. Entered means external boundary may have been crossed and only reconciliation may settle; no resend/rearm is authorized by this schema. SQL enumerates states/digests/positive sequences but does not itself replay transition order, predecessor digest or expiry/backoff semantics; those depend on code verification. No full-history validation is established merely by this table.

原文定位：1–7 entered/no resend contract；9–34 schema, attempt cap and FK；36–54 append-only and lookup indexes。

## codex-rs/hepta-memory/migrations/0016_atomic_semantic_commits.sql

- Git blob：`b1186c6721b1ab1bbe52058c5519e09f169a0f0c`
- SHA-256：`f335c0b42a578dc00407e7eea7e3a9760501374ea1e0fd7ab0232d62e0f26f99`
- 字节 / 行数：2546 / 51
- 完整阅读段：b16r005 (1–51)
- 范围：full semantic SQL source read; no execution

New private atomic semantic commit ledger binds operation, original/commit events, outbox, exact cited memory/source and projection generation by uniqueness/FKs, with immutable history. Deliberately no legacy backfill because adjacent journal rows alone do not prove same-transaction domain commit. SQL shape does not by itself attest which writer transaction inserted rows; production private call path and readback checks provide that functional contract. No effect/model execution here.

原文定位：1–3 no fabricated legacy atomicity；4–41 identity/FK bindings；43–51 immutability。

## codex-rs/hepta-memory/migrations/0004_local_compact_events.sql

- Git blob：`7a86650dc53cd631c36e3068e1e196638170277f`
- SHA-256：`7249080fce511fb1b1cbedb6a3e6eaeb297a05ee01eaaeb299aeba4b7ae050e6`
- 字节 / 行数：1762 / 44
- 完整阅读段：b16r006 (1–44)
- 范围：full semantic SQL source read; no execution

Local compact checkpoint event journal stores bounded JSON plus owner/fence/generation/history; explicitly not a KG fact or effect authority. Its checkpoint is context-compaction metadata, not a tensor/parameter checkpoint load. Positive sequence has no4096 upper bound in this schema; later epoch/binding migrations must be checked before capacity conclusion.

原文定位：1–5 explicit scope；6–31 columns/positive sequence；33–44 append-only indexes。

## codex-rs/hepta-memory/migrations/0007_local_lease_compact_binding.sql

- Git blob：`ec3aa77dd08067904ac72e9c1624024ed3bd1d91`
- SHA-256：`ae0682c0c106405023c37ab6f456a02f4f9875d8514bdcf5e032e7c7f051b208`
- 字节 / 行数：2299 / 55
- 完整阅读段：b16r007 (1–55)
- 范围：full semantic SQL source read; no execution

Adds nullable authority/owner epochs, expiry and compact→lease/head/predecessor/binding columns for legacy inspection compatibility. Rust bound loaders, not SQL NULL acceptance, must enforce complete bound profile. Binding digest is explicitly a consistency witness, not a secret or authority source. No row-count cap, model parameter storage or checkpoint loading is added.

原文定位：1–8 compatibility and bound-loader obligation；9–22 lease epochs/expiry；24–55 compact cross-journal binding。

## codex-rs/hepta-memory/migrations/0010_logical_turn_registry.sql

- Git blob：`16a0aec7def811acba72102f3c51a4eb6b73015a`
- SHA-256：`ae74af600eed253e088ac54ad6a8bf4ecf5e0a3aae99a8252a3cef9df82d2046`
- 字节 / 行数：6248 / 155
- 完整阅读段：b16r008 (1–155)
- 范围：full semantic SQL source read; no execution

Immutable logical identity plus physical-attempt transition stream. Only initial row shape and active/superseded fields are constrained in SQL; Rust owns one-winner transaction, complete stream/head replay and exact historical lease binding. The registry explicitly grants no scheduler/provider/effect authority. Positive registry_sequence/attempt_no have no16384 upper bound in this schema; later migrations pending complete review. No model checkpoint loading or reward path.

原文定位：1–10 local qualification and writer obligations；12–44 identity table；46–123 attempt metadata and row-level checks；125–155 immutability/indexes。

## codex-rs/hepta-memory/migrations/0002_memory_federation.sql

- Git blob：`6d1ea6616147946a906ff99ce7a15ea311ab9d49`
- SHA-256：`f66233bd93449442a484b0a64b85755b80b9a6dfbaf6382bbca615d48ca6d325`
- 字节 / 行数：2020 / 45
- 完整阅读段：b16r009 (1–45)
- 范围：full semantic SQL source read; no execution

Federation grant/revoke event revisions and current-head revision are both capped1..1024. Scope and distinct owner/consumer checks are explicit; event history immutable and head FK exact. Unlike the later separate shared-experience schema, no reserved terminal revision appears here; need check grant/revoke Rust consumer and tests before concluding boundary exhaustion affects withdrawal. No active recovered-file identity is stored by this schema.

原文定位：1–25 events, shared grant/revoke revision cap and scope；27–42 immutability and capped head；44–45 index。

## codex-rs/hepta-memory/migrations/0008_h7_trajectory_events.sql

- Git blob：`037e0edcc3ed3d72f8ddbb89ec5231480fba4e88`
- SHA-256：`adb66da205ecaab11f16c62899e283653e153abf28d601e6b86cb4681b3256ee`
- 字节 / 行数：6830 / 171
- 完整阅读段：b16r010 (1–171)
- 范围：full semantic SQL source read; no execution

Historical H7 trajectory base schema includes feedback/reward/propensity/support fields and causal lineage, but explicitly prohibits effect/KG/production authority. It stores state/policy/model-receipt digests and JSON, not trained tensors or a checkpoint loader. Base feedback fields cannot be treated as an active feedback→training path because the next migration009 imposes a narrower typed observation guard. SQL cap shapes and positive sequence alone do not prove actual lineage generation; Rust writer supplies exact event/lease validation.

原文定位：1–8 qualification scope；17–78 base feedback/reward/support fields；79–138 lease/model-receipt identity and row checks；140–171 immutability/indexes。

## codex-rs/hepta-memory/migrations/0009_h7_trajectory_observation_guard.sql

- Git blob：`a42f62de7bde2af2a184e7a7b6629669851426ac`
- SHA-256：`fb5c21f87ba34a5638b2c7a4060b53cf6c1c606422369ea1bade5d23e67af2ae`
- 字节 / 行数：735 / 13
- 完整阅读段：b16r011 (1–13)
- 范围：full semantic SQL source read; no execution

Explicit H7-LQ observation-only migration says typed feedback contract is future work. BEFORE INSERT rejects non-turn_start/terminal, nonzero reward and missing later causal parent digest. It does not itself ban non-null propensity/support columns; the stricter Rust typed API/reopen validation does. Do not loosen this guard to manufacture a training path.

原文定位：1–5 explicit future typed feedback and loader scope；6–13 exact trigger predicate。

## codex-rs/hepta-memory/migrations/0001_cognitive_plane.sql

- Git blob：`1663c269ae7b62667d007fae7cb76a023e9c36ab`
- SHA-256：`419bb84ead777610ce5604abe8c856683fc1cb8bdb2269923851a3bc14a7dbbf`
- 字节 / 行数：6979 / 185
- 完整阅读段：b16r012 (1–185)
- 范围：full semantic SQL source read; no execution

Base cognitive schema stores immutable owner/source/memory/citation history with revision predecessor and scope shape checks; source_revision is fixed1, while mutable heads/FTS/projection provide derived current views. Verified/provisional is a stored enum, not automatic evidence verification. Legacy KG nodes/edges are revision/source-linked, with no learned extractor or encoder. Later migration003 adds explicit immutable per-revision facts and revokes legacy derived graph rows while retaining compatibility projection tables.

原文定位：1–46 owner/source immutability；48–119 memory revisions/citations/heads；121–186 lexical and legacy KG projections。

## codex-rs/hepta-memory/migrations/0003_cognitive_kg_revision_facts.sql

- Git blob：`0604d43310d45f997225141e7b057f2b1b467a32`
- SHA-256：`89b5b52d48a213b6d3cafa7586bfd880a1928f1fb94287457d9b209ea2abc4a9`
- 字节 / 行数：17990 / 471
- 完整阅读段：b16r013 (1–200)；b16r014 (201–400)；b16r015 (401–471)
- 范围：full semantic SQL source read; no execution

Immutable per-revision fact-set/entities/relations carry exact citations, canonical identities and declared counts; insert triggers prevent facts exceeding declared counts and publication requires complete triggering facts/scope. Legacy unreceipted projections are revoked, every legacy memory revision gets an explicit zero-fact header, and subsequent graph generations/receipts become immutable with a monotonic current pointer. The SQL count/shape checks do not infer facts, validate language semantics or provide encoder training. Later migration014 changes physical storage and must be read together.

原文定位：1–111 fact headers/entities and count guards；113–209 relations/FKs；211–331 generation receipt/scope/counts/identity；333–373 legacy revocation and zero-fact headers；375–471 immutable generation and current pointer guards。

## codex-rs/hepta-memory/migrations/0006_compact_fence_epochs.sql

- Git blob：`f9beb2c7934311d90411282f0778ca59f7c0c45b`
- SHA-256：`2853ff1e24bd18ece95cba64c411c38c3e2c8def8be8ac0e91a934a3c0ab3ffe`
- 字节 / 行数：614 / 13
- 完整阅读段：b16r016 (1–13)
- 范围：full semantic SQL source read; no execution

Adds nullable authority/owner epochs only for schema compatibility; documentation requires legacy NULL/mismatch rejection rather than guessed authority. New typed executor writes nonzero epochs. No checkpoint parameter payload/loader or count cap.

原文定位：1–6 legacy epoch rejection contract；7–13 exact added columns。

## codex-rs/hepta-memory/migrations/0013_kg_generation_semantics.sql

- Git blob：`17fb37aafb2d8576a1d298b1ee6b43c29d94ebc1`
- SHA-256：`fa24b62529cb78eefb77c654b4734af571f23d3d8618c29e82cee0dac1fbc662`
- 字节 / 行数：2742 / 64
- 完整阅读段：b16r017 (1–64)
- 范围：full semantic SQL source read; no execution

Immutable companion binds each physical projection generation to canonical KG source/vector/profile/generation/publication identities. Update of current generation requires a companion receipt, while existing generations remain legacy history until next write. These are graph identity/consistency records, not measured quality or model checkpoints. Trigger is specifically on UPDATE; Rust writer/readback adds full current semantics validation.

原文定位：1–37 semantics table/FK；39–50 immutability/index；52–64 current-update and legacy boundary。

## codex-rs/hepta-memory/migrations/0014_kg_incremental_generation_storage.sql

- Git blob：`1a78321beb35e3a927d2c4c06f883c0647aeef3b`
- SHA-256：`302df10bc9ad7080851fbc034ff04af84534a1a1951f5d3b03579435c85163b2`
- 字节 / 行数：8341 / 200
- 完整阅读段：b16r018 (1–190)；b16r019 (191–200)
- 范围：full semantic SQL source read; no execution

Incremental KG storage records revision-facts witness and counts selected latest triggering revisions rather than copying graph rows per generation. Revision entity FTS is indexed once; retrieval must still apply current-head/scope checks. Current pointer triggers accept either compact witness or complete legacy materialization; comment that every new generation uses compact witness is enforced by current writer convention, not by that OR predicate alone. This is graph storage optimization, not model compression/checkpoint load. No measured performance claim.

原文定位：1–38 compact storage witness；40–95 exact history-selected count predicate；97–115 revision FTS；117–200 new pointer triggers retain legacy OR branch。

## codex-rs/hepta-memory/migrations/0015_shared_experience_use.sql

- Git blob：`7aba239af63d28dc9c357d1a16e7f34fdb2b5dcc`
- SHA-256：`315941f36c22815c3fd8874783e90cc7d0e104ff988b973462353e53e22bb59b`
- 字节 / 行数：1875 / 30
- 完整阅读段：b16r020 (1–30)
- 范围：full semantic SQL source read; no execution

Separate purpose-specific exact-memory-revision grant schema, not recall federation. Unlike federation migration002, it explicitly reserves revision1025 only for revoked=1 and restricts active grant revisions to≤1024. Recall requires empty parameter/artifact fields; Replay requires them. This records qualified future uses; it does not execute training, load weights or undo learned parameters.

原文定位：1–2 separate owner domain；3–22 purpose/exact revision/reserved terminal slot；23–30 immutability/index。

## codex-rs/hepta-memory/src/cognitive_canonical_identity_memo_tests.rs

- Git blob：`db6170d37f2a0488e356ee9beede9e2596dc526f`
- SHA-256：`e62e211051b9e6e14f2c540a0dcee8a39fc149de7ef9755b52339962a9c6a04a`
- 字节 / 行数：15138 / 368
- 完整阅读段：b16r110 (1–190)；b16r111 (191–368)
- 范围：full semantic Rust memoization-correctness test source read; no execution

Expected canonical identity memo must still compare every stored ID, including noncurrent rows and uncached values. Keys retain owner/scope and ordered relation endpoints/predicate; test exceeds1024 entries with1088 authored identities and expects64 uncached checks. It verifies a bounded performance cache preserves functional validation; no reduced integrity policy or cryptanalytic claim.

原文定位：54–195 repeated historical IDs remain checked；198–305 owner/scope/relation context distinctions；307–368 bounded cache exhaustion falls back to checking。

## codex-rs/hepta-memory/src/cognitive_compact_tests.rs

- Git blob：`d6f61eee17a20c467eb4e4d4cb8d194c5655ffb5`
- SHA-256：`1dd84f63250b64770aa34b0d6a8b65ad3f43e2df364c489a2faeb5b57990eb52`
- 字节 / 行数：15517 / 433
- 完整阅读段：b16r096 (1–200)；b16r097 (201–400)；b16r098 (401–433)
- 范围：full semantic Rust test source read; no execution

H5→H6 handoff is deterministic shadow proposal+SuggestOnly decision with digest binding and governance receipt host_accepted=false/outcome=Aborted. Compact post-hook returns NotStarted plan and verifies parent/owner/generation. It explicitly uses no model, KG mutation, scheduler or external effect; authored model receipt digest is not loaded parameters. This is a typed identity boundary useful for later NDU integration but not an end-to-end neural training/forward proof.

原文定位：47–160 compact checkpoint, identity and CAS；162–332 H5/H6 shadow-only typed handoff；334–383 rehydration plan and protected-reference/fact-admission gates；385–433 runtime read-only/sanitized hooks。

## codex-rs/hepta-memory/src/cognitive_fact_digest_batch_tests.rs

- Git blob：`2204d09ea272cc2de2163533e25613e834983abd`
- SHA-256：`15d53918d9e5fa150e82714ceb4269598790f288af032a22ba52ff76e79c915e`
- 字节 / 行数：9886 / 257
- 完整阅读段：b16r108 (1–180)；b16r109 (181–257)
- 范围：full semantic Rust batching-correctness test source read; no execution

Paged canonical fact verification is compared against original entity/relation queries in one SQLite read snapshot. A second real pool appends after first32-row page, but the current read remains33 revisions/two pages; later cold reopen includes34 plus tombstone. Historical non-current fact consistency remains checked. This is batching/serialization equivalence for integrity maintenance, no cryptanalytic work or new hash-security claim.

原文定位：76–142 page boundary and concurrent independent writer；143–206 exact original-query equivalence/snapshot；207–257 all revisions/tombstone and historical consistency。

## codex-rs/hepta-memory/src/cognitive_federation_tests.rs

- Git blob：`c9488e979b089f27bec79da150477a2367709473`
- SHA-256：`c1051a6438f6bf5ef7431ca85692d2f143be012b1f071105893b1d8b7fc9e0e5`
- 字节 / 行数：18338 / 536
- 完整阅读段：b16r021 (1–190)；b16r022 (191–380)；b16r023 (381–536)
- 范围：full semantic Rust test source read; no execution

Real SQLite federation tests cover owner-written exact scope, explicit five-agent consumer allowlist, immediate revoke→physical-send revalidation, expiry and corrupted-binding rejection, and scope filtering before top-k. They use initial cognitive store paths only; no recovered generation active-pointer switch or revision1024 withdrawal case appears in this full file. Tests assert read-only consumers, not model training or cross-owner parameter sharing.

原文定位：24–168 exact owner/workspace grant/read；170–262 revision1→2 revoke revalidation；264–345 expiry/corruption fixture；347–430 five-agent explicit consumers；432–536 scope-before-ranking。

## codex-rs/hepta-memory/src/cognitive_intelligence_writer_tests.rs

- Git blob：`abae2702c47fb03790ffa972fb12c720fb52f005`
- SHA-256：`4013b36f3d7ea90f8c053b625be89b85b84c201d047101f4749355fe4b02f823`
- 字节 / 行数：26702 / 732
- 完整阅读段：b16r099 (1–200)；b16r100 (201–400)；b16r101 (401–600)；b16r102 (601–732)
- 范围：full semantic Rust test source read; no execution

Typed memory/KG writer fixtures cover atomic source+revision+fact+projection writes, stale CAS, tombstone nonresurrection, shared canonical entity label conflict and exact known identity/fact-digest compatibility. Projection scope capacity is explicitly checked before committing a new scope, preserving existing scope updates—unlike the three journal writer gaps. Reopen fixtures check schema definitions, current pointer, FTS and canonical fact consistency. All entities/facts/Verified values are authored; no learned extraction or training.

原文定位：24–205 deterministic drafts and remember/correct/forget rollback；207–382 projection scope write preflight vs reader overflow；384–527 canonical identity, order and conflict；529–732 clean/rejecting reopen checks。

## codex-rs/hepta-memory/src/cognitive_kg_benchmark_tests.rs

- Git blob：`44ef4b5f7357123fa6a3f4e2c12025508aab01a1`
- SHA-256：`abfb970c3931af5c7de8219762425fb2fe94d1c9455806976191c5044b390716`
- 字节 / 行数：21192 / 547
- 完整阅读段：b16r105 (1–200)；b16r106 (201–400)；b16r107 (401–547)
- 范围：full semantic Rust ignored benchmark-test source read; no execution

Ignored bounded PERF fixture measures durable KG writes, read/reopen, contention and process/storage counters with no host-independent latency claim. Every write reuses the same16 entity keys and128 relation definitions; receipt logicalNodes/logicalEdges are writes×per-write occurrences and should not be cited as distinct topology diversity. SelectedEdgesCloned=1 is explicitly separated from full validation/scanned work; small output is not constant-time proof. Config values outside bounds silently default, so receipts must retain actual menu. No benchmark result measured here.

原文定位：33–81 fixed menu/fact reuse/percentile convention；137–224 ignored real-store benchmark procedure；227–285 per-write fact row counts and no snapshot copying；287–338 retrieval and distinct validation/selection work；340–453 concurrency and reopen menu；455–547 prospective counters/measurement-only scope。

## codex-rs/hepta-memory/src/cognitive_kg_history_tests.rs

- Git blob：`6c25e1a74eb7e83751b2019ee1a04bf389f9a9b6`
- SHA-256：`a1b1b0dd64ac6472f2e8504d921c73c16724e456388d94ebbb722e9b6a56105f`
- 字节 / 行数：9992 / 248
- 完整阅读段：b16r103 (1–180)；b16r104 (181–248)
- 范围：full semantic Rust ignored qualification-test source read; no execution

Bounded long-history fixture repeatedly corrects one memory, checks current-only retrieval and generation, records immediate phase timings, tombstones and checks three later reopens do not resurrect. Default128/max4096 corrections are configurable test menu; benchmark receipt fields are prospective output, not measured here. activationGranted remains false and no actual model-weight unlearning is measured.

原文定位：27–127 ignored menu, one-memory history and checkpoints；128–234 tombstone/reopen/nonresurrection assertions；235–248 prospective timing receipt and no activation。

## codex-rs/hepta-memory/src/cognitive_kg_oracle_tests.rs

- Git blob：`2298a8a467918d0f484618a803019e38ed6ae358`
- SHA-256：`2b68fb785bc1278f173e913898ad9b5c3e161caa370a0f81db009a4e502d64ce`
- 字节 / 行数：20842 / 586
- 完整阅读段：b16r112 (1–200)；b16r113 (201–400)；b16r114 (401–586)
- 范围：full semantic Rust graph interoperability test source read; no execution

Real SQLite authored fact generations are compared with canonical KG V2 query/publication/incremental-delta contracts across correction, reopen and tombstone; same canonical entity keeps identity while supports change. delta_to is derived from already loaded predecessor+target, so this is consistency/interoperability, not independent learned extraction or broad semantic truth oracle. Simultaneously live incompatible label rejects; correction can change shape after old support leaves current cut.

原文定位：47–197 canonical load/delta derived from both endpoints/checks；199–253 publication history reconstruction；255–508 SQLite↔V2 correction/reopen/tombstone chain；510–586 live conflict vs explicit shape evolution。

## codex-rs/hepta-memory/src/cognitive_kg_store_tests.rs

- Git blob：`4a322d333003a44930c275f908dfc8bf6900c9c6`
- SHA-256：`63bf89ec0d13eadf4f380182eadc6ea8b86336a2127b03c2fe331a88bf39b328`
- 字节 / 行数：5576 / 158
- 完整阅读段：b16r081 (1–158)
- 范围：full semantic Rust test source read; no execution

Remember/correct_with_kg tests owner scope, FTS5 materialization, immutable historical relations and rollback of invalid dangling relations. Current graph drops corrected relation while historical fact remains; retrieval needs current-head/scope filters. Authored entity/relation drafts do not demonstrate neural extraction or training.

原文定位：20–85 authored fact input and FTS；87–123 corrected current vs immutable history；125–158 invalid relation transaction rollback。

## codex-rs/hepta-memory/src/cognitive_memory_store_tests.rs

- Git blob：`9f6293c3a1e5fbd74a56f35f186cab424b4824b2`
- SHA-256：`2d8f986ba20d8b87434c56db9b956bd96feb56f793c5368473cfda6fc7d02ec5`
- 字节 / 行数：4505 / 137
- 完整阅读段：b16r080 (1–137)
- 范围：full semantic Rust test source read; no execution

Legacy memory API appends stable-identity revisions then tombstone and advances projection generations with explicit legacy_memory_api_zero_v1 fact receipt. Stale revision and mutating immutable revisions reject. Authored Verified state and exact string facts are fixtures, not semantic truth validation or trained forgetting/unlearning.

原文定位：17–68 first revision and legacy zero-fact receipt；70–121 correction/tombstone generation；123–137 stale-CAS/immutable rejection。

## codex-rs/hepta-memory/src/cognitive_path_tests.rs

- Git blob：`d7e5ac377bc82c67bd415b725e8d2e6f50ba804d`
- SHA-256：`fd7c55f420653e40d52a4aa4723d77939ac2d36d87fbb40cc3d8561acdf21e56`
- 字节 / 行数：4890 / 137
- 完整阅读段：b16r079 (1–137)
- 范围：full semantic Rust test source read; no execution

Native/OS canonical roots must identify the same owner store and source replay; Unix redirection and Windows junction fixtures must reject without source mutation. No recovered-generation pointer or federation reader case, so root path canonicalization coverage does not close Batch15 recovery-consumer discrepancy.

原文定位：12–61 same local-store identity/replay；63–137 platform-specific redirection rejection。

## codex-rs/hepta-memory/src/cognitive_retrieval_observation_tests.rs

- Git blob：`86799a559e233d12094cb7a39ee3858d221cda21`
- SHA-256：`86a844d382b6fe9363c49a3e99423dcc8d97b245958d4bb4854d759bed34ecfb`
- 字节 / 行数：22346 / 625
- 完整阅读段：b16r119 (1–200)；b16r120 (201–400)；b16r121 (401–625)
- 范围：full semantic Rust retrieval-observation test source read; no execution

Observation preserves bounded candidate union, top4 compatibility, pre-dedup channel saturation and omitted-tail content identity. Entity channel may report1 candidate with LimitReached because33 entity hits refer to one memory; omission is measured within the bounded returned union, not the unseen whole database. Typed causes/procedure/contradiction channels are authored relation labels, reuse exact transaction-local generation but recheck temporal visibility and seed binding; they are not causal discovery. Ignored1024-record/200-iteration latency probe has no measured result in this audit.

原文定位：47–152 saturation before dedup/top4；154–404 typed relation channels/cache/current correction/withdrawal；406–475 scope/time/withdrawal filters；477–553 omitted-tail content bound；555–625 ignored target-host latency procedure。

## codex-rs/hepta-memory/src/cognitive_retrieval_tests.rs

- Git blob：`b0a0c3b6c9b73512624f877cb7d842dcb05e18fa`
- SHA-256：`07ee84661d2d00019a1da776ed24913c19b70d875c8f89fa211ccbfee9657c03`
- 字节 / 行数：24231 / 679
- 完整阅读段：b16r115 (1–200)；b16r116 (201–400)；b16r117 (401–600)；b16r118 (601–679)
- 范围：full semantic Rust retrieval test source read; no execution

Deterministic RRF fuses memory/entity FTS, one-hop graph and recency; candidates bind source/head/projection and revalidate with one read snapshot. A later fresh call detects concurrent generation drift. Correction/forget removes one support while preserving independent peer support. Graph channel has one32-candidate global limit, dedupes canonical seeds, and deliberately favors first seed group20+second12; deterministic does not mean seed-order-invariant or complete coverage. No learned retrieval/NDU policy training.

原文定位：44–197 deterministic channels/explanation/revalidation drift；199–247 owner/workspace access；249–389 one snapshot and fresh drift；391–539 independent supports after correction/forget；541–679 bounded seed-order-dependent graph channel。

## codex-rs/hepta-memory/src/cognitive_runtime_identity_tests.rs

- Git blob：`6e9b4d9d668761f4c6eca44457c7238af70bc2d6`
- SHA-256：`00567edf0055a9a4dc3798effc06e9c2b2ef1d3d79e7d0a18fb386ff7e6e9784`
- 字节 / 行数：4796 / 143
- 完整阅读段：b16r082 (1–143)
- 范围：full semantic Rust test source read; no execution

Runtime capability equality is Arc/installation identity rather than equal database paths or bytes; federated equality includes consumer enrollment, omitted-owner count, profile and order-independent layouts. Absent differs from unavailable reasons. Host profiles may narrow budgets/admission but widening/invalid fields reject. Identity equality tests are not proof of reopened active-generation federation routing.

原文定位：13–35 installed capability identity；37–90 federation enrollment/profile identity；92–143 absence and bounded host profile。

## codex-rs/hepta-memory/src/cognitive_runtime_tests.rs

- Git blob：`e9d95645fbb93a262e7ec2e9dcd54889b43d6b4b`
- SHA-256：`ac216c4de94cb52cb36cc2129478cc92416cf4345f7caa5f428e9f9cebf266c2`
- 字节 / 行数：18937 / 496
- 完整阅读段：b16r083 (1–200)；b16r084 (201–400)；b16r085 (401–496)
- 范围：full semantic Rust test source read; no execution

Product V2 federation tests explicit grants, physical-send revalidation after normal revocation, omission/peer truncation and no legacy downgrade. Failure coverage deliberately classifies corrupted unobservable owner during discovery as discovery_unavailable; it is not a clean empty retrieval. Fanout test uses20s installed fixture budget and expressly does not prove production-latency performance. Does not rotate recovered owner database or hit grant revision cap.

原文定位：29–48 sanitized runtime status；50–229 explicit grant/read/revoke/revalidate；231–320 legacy boundary；322–395 failed discovery vs scope non-enrollment；397–496 omitted layouts/peer truncation and budget scope。

## codex-rs/hepta-memory/src/cognitive_schema_tests.rs

- Git blob：`589f322fb9e85ece7898fbc9fd1d77d6c4fa0f9d`
- SHA-256：`9d682b69bba3ecd0127446e308c1e89cfffd65a81d58f96704227ac83992be60`
- 字节 / 行数：6590 / 150
- 完整阅读段：b16r077 (1–150)
- 范围：full semantic Rust test source read; no execution

Independent fixture is derived from compiled 16 migrations and compares required tables/definitions with schema oracle. Batched lookup explicitly preserves original required-only and unordered first-row behavior even with an extra same-name trigger or index; not a universal prohibition on all additional schema objects. Missing/wrong-class required object rejects. Exact inventory count131 is a test gate for future migration changes.

原文定位：7–49 compiled migrations and schema definitions；51–83 original-selection equivalence；85–150 same-name extras/missing/wrong class。

## codex-rs/hepta-memory/src/cognitive_store_recovery_read_only_tests.rs

- Git blob：`1bcd82a012961d73e84349c7003d1975ad12b17c`
- SHA-256：`beb9e87922f6874d8535539d042096c27a6e5f8ff1b48902fe4952b18975294f`
- 字节 / 行数：8389 / 230
- 完整阅读段：b16r075 (1–200)；b16r076 (201–230)
- 范围：full semantic Rust test source read; no execution

Tests cold exact-current read-only snapshot preserves source tree bytes and metadata, retains owner access, rejects stale/forgotten/revoked cut and changed logical content despite file metadata coincidence. Pending WAL returns Indeterminate with no source mutation; a child exits after canonical owner connection solely to specify the test fixture. No case establishes safe automatic WAL replay or model reload.

原文定位：4–119 exact current read-only and forgetting/revocation；121–170 content vs metadata validation；172–230 pending WAL refusal。

## codex-rs/hepta-memory/src/cognitive_store_recovery_tests.rs

- Git blob：`ca8f63bd038f04e358addc48214b0776b2947841`
- SHA-256：`ce4122a956a1689017f066b3410b8178326f3b4702798bfb026b7f1a49f9e7b0`
- 字节 / 行数：20942 / 640
- 完整阅读段：b16r072 (1–200)；b16r073 (201–400)；b16r074 (401–640)
- 范围：full semantic Rust test source read; no execution

Shows successful recovery activates a distinct writable database and ordinary open follows the active pointer, supporting Batch15's cross-generation federation-consumer concern. Tests require exact current cut/exclusive store fence/owner authority, reject prior or revoked witnesses, preserve Indeterminate after uncertain pointer publication and preserve candidate data. Read-only failure fixtures guard metadata/bytes. Verifier is local test fixture owner equality; no production authority deployment or real recovery run asserted. No test reconnects federation handle to the recovered generation.

原文定位：38–100 fixture verifier/authority and seeded memory；143–204 activated recovered generation followed on normal reopen；206–387 uncertainty/current witness/exclusive admission；389–490 unsupported platform and file identity functional rejection；492–640 bounded/registered snapshot and physical integrity checks。

## codex-rs/hepta-memory/src/cognitive_test_support.rs

- Git blob：`6a42772721a3e6a7d85c6c0b9b136e46a2f6116d`
- SHA-256：`e2fa239a2ceb57e3750068ea9d3f995cb25ed16d9dd7bf4dcb7b22af90a1c29f`
- 字节 / 行数：3337 / 106
- 完整阅读段：b16r078 (1–106)
- 范围：full semantic Rust test support source read; no execution

Deterministic fake agent/source/revision fixtures and task-local monotonic lease test clock. Verified enum is authored fixture data, not model truth assessment. Clock scope restores nesting and is explicitly not inherited by spawned tasks; no global time override or production sampling.

原文定位：13–55 fixture constructors；57–106 scoped clock and restoration test。

## codex-rs/hepta-memory/src/compact_persistence_tests.rs

- Git blob：`36ab75a4853d68204407e93e2992a4701c2ff44e`
- SHA-256：`b28ad494bf1a754007462b0d7999d6797e50e4d0bfbae3c85ef21483bb10aa81`
- 字节 / 行数：6871 / 209
- 完整阅读段：b16r059 (1–200)；b16r060 (201–209)
- 范围：full semantic Rust test source read; no execution

In-memory compact journal tests exact parent/fence CAS, idempotent intent/commit/rehydration witness, unknown quarantine and reopen integrity. Checkpoint consists of context/protected references and summary/model/policy digests; rehydration is a witness for a context revision, not loading a model tensor checkpoint. Explicit local-only, no external-effects/KG authority.

原文定位：25–51 context checkpoint fixture；53–152 intent/rehydration CAS；154–209 unknown/reopen/negative authority。

## codex-rs/hepta-memory/src/h7_artifact_qualification_tests.rs

- Git blob：`db33c776105c09b32bd02aa7251949c65f0aede6`
- SHA-256：`c630071ceea8520a8ac7c8ca01f0e2630c434b346b6b0d510c57f49aef420358`
- 字节 / 行数：27042 / 758
- 完整阅读段：b16r024 (1–200)；b16r025 (201–400)；b16r026 (401–600)；b16r027 (601–758)
- 范围：full semantic Rust test source read; no execution

Entire module explicitly test-only and defines its own private h7-qualification.sqlite3 schema/types/functions, separate from durable H7 production observation writer. Authored rewards4000/8000 yield mean6000; Artifact contains identity/evaluation/generation/phase/authority flags only. transition_artifact reload/rollback performs a CAS update of runtime_state ID/digest/generation metadata, not a model/tensor/optimizer checkpoint load. Tests cover approval, metadata reopen, generation fences and altered-payload rejection. This test fixture cannot establish actual feedback→training→weight-load integration, and none of its tests ran here.

原文定位：1–6 test-only qualification boundary；24–72 local artifact/runtime structs without weights；171–239 separate private SQLite fixture；241–341 authored trajectory and integer mean；397–582 artifact metadata and CAS transition；589–759 tests/reopen/reload/rollback。

## codex-rs/hepta-memory/src/h7_feedback_tests.rs

- Git blob：`ef4bcd94ed7c07b15d2840b25fd75e46fe857a98`
- SHA-256：`0806d2ab92519b6a7f51d15704dfffafb1795f57d5f46591be0dd0b4fc656945`
- 字节 / 行数：11788 / 459
- 完整阅读段：b16r028 (1–190)；b16r029 (191–380)；b16r030 (381–459)
- 范围：full semantic Rust test source read; no execution

Tests exercise in-memory H7FeedbackOracle with authored action/attempt, propensity, support and reward values; exact clipped self-normalized weighted example returns700 versus direct250 and coverage10000. Append can store in_support=false, but evaluate rejects it; successful evaluation coverage therefore describes the accepted records, not unobserved action support. Tests cover causal predecessor/sequence, lease scope, duplicate idempotence, serialized identity and credit conservation. No durable H7 feedback insertion, policy sampling, gradient, optimizer, parameter checkpoint or load occurs.

原文定位：19–67 authored bindings/record builder；69–120 exact weighted estimate；122–225 replay and attempt/causal binding；227–252 append false support/evaluate rejection；254–459 authority/serialization/ledger/sequence tests。

## codex-rs/hepta-memory/src/h7_trajectory_store_tests.rs

- Git blob：`11740d023fb66cd73a96e64383ca5e1e1322a46e`
- SHA-256：`0c3420cb96b8a903e490c9af75b9f4a235c6a4e7b7b8f37a4f671eec996653d6`
- 字节 / 行数：26239 / 812
- 完整阅读段：b16r031 (1–190)；b16r032 (191–380)；b16r033 (381–570)；b16r034 (571–760)；b16r035 (761–812)
- 范围：full semantic Rust test source read; no execution

Real SQLite typed H7 observation tests append exactly turn-start/terminal, retain causal hash/fence/receipt identities, replay idempotently, reopen and distinguish expired recovery reads from explicit timeout CAS. Mixed lease generations and stale bindings are rejected. Test compact_checkpoint is a context snapshot/protected-reference/summary digest object with authored model/policy labels, not serialized model weights. Explicit tests reject propensity_json, Feedback, nonzero reward and production flags. No policy training or tensor checkpoint loading; tests were not executed.

原文定位：29–57 authored compact checkpoint metadata；59–172 bound store/lease fixtures and model:none；174–362 exact terminal shape and durable reopen；364–562 expired recovery-read/timeout separation；564–704 prior-head/mixed-generation refusal；706–812 propensity/feedback/reward/authority rejection。

## codex-rs/hepta-memory/src/lane_c_snapshot_tests.rs

- Git blob：`68f023de83eb31c8f32e5e84094d0b7797229920`
- SHA-256：`6c4c7ad0476b20a2c806a80b0a9b9dfb1c67209d609f4bfe485256125908c3c4`
- 字节 / 行数：17571 / 507
- 完整阅读段：b16r122 (1–180)；b16r123 (181–360)；b16r124 (361–507)
- 范围：full semantic Rust snapshot interoperability test source read; no execution

Lane-C pages preserve full-cut frontiers/ancestry and reject continuation after owner-state drift. Tombstone removal is immediate despite future validity label; provisional/time/scoped facts exclude. Context vector model/encoder/tokenizer/profile digests are a fixed synthetic external profile, not real model initialization. Ordinary open can validate an internally consistent older backup; independently retained cut revalidation detects lost freshness. This is a state-identity contract useful to an encoder, not proof of Markov sufficiency, execution or weight loading.

原文定位：28–48 synthetic external profile vector；50–183 pages/global tombstone frontier/continuation；185–344 old SQLite interoperability and tombstone persistence；346–445 scope/time/lease window/clock binding；447–507 retained current cut vs internally valid older backup。

## codex-rs/hepta-memory/src/local_atomic_witness_tests.rs

- Git blob：`c7f721bfe0730d5c6abe8423985f10452189571d`
- SHA-256：`17ed24bc2ac4568f700b8a798c39c0d73f15219d4324fe81a11daea439f1de3a`
- 字节 / 行数：8427 / 250
- 完整阅读段：b16r089 (1–200)；b16r090 (201–250)
- 范围：full semantic Rust test source read; no execution

Atomic local context witness couples existing committed compact intent to exact live lease in one transaction; tests replay, injected rollback, stale/fence rejection and receipt shape. It explicitly remains no external effect/KG write/lifecycle registration. Context checkpoint carries digests, not weights; witness presence cannot establish deployed model loading.

原文定位：31–119 context+lease setup；121–194 witness/replay/confirmed rollback；196–250 stale/fence and explicit boundary flags。

## codex-rs/hepta-memory/src/local_compact_executor_tests.rs

- Git blob：`ea45275a1032ab046bd1298c864008c00ede04a0`
- SHA-256：`7c2f82651f2386ada60282779d3b42b6061bcc4e06f5f7d2a62701cb804b1d50`
- 字节 / 行数：77704 / 2115
- 完整阅读段：b16r061 (1–200)；b16r062 (201–400)；b16r063 (401–600)；b16r064 (601–800)；b16r065 (801–1000)；b16r066 (1001–1200)；b16r067 (1201–1400)；b16r068 (1401–1600)；b16r069 (1601–1800)；b16r070 (1801–2000)；b16r071 (2001–2115)
- 范围：full semantic Rust test source read; no execution

Bound executor checks current lease for every mutation, verifies compact history during terminalization, keeps historical journals after terminal lease, and requires explicit new journal ID on generation rotation. SQLite rehydrate returns a context plan plus immutable witness, not model-weight loading. Two ignored qualification stress suites distinguish clean reopen from actual child-process kill and explicitly disclaim syscall/power-loss/production evidence; both use <=4000/3000 events and do not test a write crossing 4096. No loosening of unknown, epochs, legacy NULLs or bound lease required.

原文定位：62–138 checkpoint and lease fixture；395–899 bound mutation/terminal/expiry/rotation gates；901–1022 context rehydration witness/replay；1024–1306 ignored seeded 1000-operation reopen stress <=4000；1308–1645 ignored process-soak and explicit scope；1647–1766 pure read vs witness append and unknown reconcile；1768–2115 source identity/epoch/history validation。

## codex-rs/hepta-memory/src/local_lease_outbox_tests.rs

- Git blob：`38195d147db10f80c5f8cda1914c58df3b6c52a1`
- SHA-256：`03a9cba1b1a4f3547491ed0185814d2155eaa7f952185a88361c77a9e0d76e7b`
- 字节 / 行数：102753 / 2953
- 完整阅读段：b16r038 (1–190)；b16r039 (191–380)；b16r041 (381–475)；b16r042 (476–650)；b16r043 (651–850)；b16r044 (851–1050)；b16r045 (1051–1250)；b16r046 (1251–1450)；b16r047 (1451–1650)；b16r048 (1651–1850)；b16r049 (1851–2050)；b16r050 (2051–2250)；b16r051 (2251–2450)；b16r052 (2451–2650)；b16r053 (2651–2850)；b16r054 (2851–2953)
- 范围：full semantic Rust test source read; no execution

Covers exact head/epoch CAS, normal unresolved-current lease guards, explicit expiry quarantine, replay without redispatch, child-journal pairing and reopen validation, transactional admission and operation/outbox faults. The H4 child-process probe is ignored, qualification-only and explicitly excludes power-loss durability. Capacity test covers event/outbox bounded_next_sequence, while final lease-history fixture explicitly commits authentic 4097/4098 lease rows then expects the shared loader to reject them as Corrupt; this is reader overflow coverage, not proof that ordinary lease append rejects before mutation. No inherited-production-reconciliation terminal guard case added here; Batch15's proposed regression remains separate.

原文定位：381–616 exact bound reopen and epoch CAS；618–943 current unresolved vs expired prior generation；1063–1359 unknown and replay semantics；1361–1901 child verification, paired rows and terminal transitions；2006–2651 qualification-only ignored crash probe；2653–2700 event/outbox capacity only；2728–2877 transaction/full storage tests；2879–2953 authentic lease overflow accepted by append helper and rejected by loader。

## codex-rs/hepta-memory/src/logical_turn_registry_tests.rs

- Git blob：`5239e62b8a6e5d6d598787d09b9359b277c66e31`
- SHA-256：`d7f861d81b4a2d9c2807a82a1cd9c7250f69e94631dde97445c43726a5b8fb75`
- 字节 / 行数：27289 / 776
- 完整阅读段：b16r055 (1–200)；b16r056 (201–400)；b16r057 (401–600)；b16r058 (601–776)
- 范围：full semantic Rust test source read; no execution

Exercises stable identity replay, read-only inspection, live-attempt exclusion, zero-evidence expired takeover, exact historical lease binding, transactional rollback and concurrent one-winner behavior. Seeded evidence intentionally blocks takeover even when only count-level evidence is present; not evidence of successful external effects. No 16384-row capacity-boundary test. The test named bad_digests substitutes a valid fallback digest then asserts it valid; actual negative request case is authority_epoch=0. No real model checkpoint or optimizer loading.

原文定位：71–339 replay/inspection/head drift；341–512 attempt exclusion and expired takeover；514–704 identity conflict, rollback, integrity rejection, evidence blocking；706–733 two-pool one-winner fixture；735–776 validation/qualification limits。

## codex-rs/hepta-memory/src/model_receipt_tests.rs

- Git blob：`21dab17f423dd7200f75001159267fbed075deaa`
- SHA-256：`51e6c41c27251fbb748b70d03afa21b8047c43f9e89d7a5c1b8b008a8a198792`
- 字节 / 行数：7081 / 220
- 完整阅读段：b16r036 (1–200)；b16r037 (201–220)
- 范围：full semantic Rust test source read; no execution

Authored model/artifact/input/output labels are hashed into qualification receipt fixtures. Tests explicitly require L0_BASELINE_L1_SHADOW_CONTRACT_ONLY, DETERMINISTIC_SHADOW_CONTRACT_FIXTURE, NOT_MEASURED, NO_EFFICACY_CLAIM, NOT_APPROVED and no runtime/production/effect/promotion authority. They exercise JSON shape, parent/sequence and digest/authority checks; no model checkpoint bytes are opened or used in inference/training. Receipt consistency is not a measured model efficacy result.

原文定位：18–55 authored bindings and qualification constructor；57–104 explicit claim/evidence/approval statuses；106–157 parent/authority/identity checks；159–220 immutable chain/atomic failures。

## codex-rs/hepta-memory/src/production_cognitive_marker_tests.rs

- Git blob：`542b0d38ba566a7d7d597b72d0ed84a5672b2b43`
- SHA-256：`12489ffe8dfa079f8ed091628880abcee711d875de1a228a8a0b8efe34b311b9`
- 字节 / 行数：12039 / 335
- 完整阅读段：b16r086 (1–200)；b16r087 (201–335)
- 范围：full semantic Rust test source read; no execution

Exact domain write plus separately committed generic journal is deliberately UnprovenHistoricalCommit before and after migration16; no historical atomic marker backfill. New typed domain write is marked/read back only through dedicated capability. Injected marker failure specifies full transaction rollback and explicit retry after confirmed rollback, not absence-based retry of UNKNOWN. Corrupt stored binding remains rejected without repair. These tests need production façade/test-module reachability from Batch14 and do not prove deployment.

原文定位：1–169 generic terminal and legacy migration remain unproven；171–227 marker rollback plus explicit retry after proven local failure；229–335 immutable/corrupt marker readback。

## codex-rs/hepta-memory/src/production_terminal_journal_tests.rs

- Git blob：`c7f6234ba9ec82f86fe082bb04156a11b7aa3e13`
- SHA-256：`11a16105ddf7b4d299331f33db6500fc6679f388d89418e5ed69f8d564ceede2`
- 字节 / 行数：6679 / 186
- 完整阅读段：b16r088 (1–186)
- 范围：full semantic Rust test source read; no execution

ObservationOnlyTarget cannot dispatch and returns authored terminal observations. Tests retain exact request binding and rejection reason, forbid overwriting terminal history, leave Indeterminate on oversized/escaped-invalid/unavailable observation. This validates journal transport/serialization of a supplied observer decision, not destination proof that absence is quiescent NotApplied; Batch15 negative-observer gap is not closed by the mock.

原文定位：9–34 observer mock forbids dispatch；36–89 exact journal/request fixture；92–142 rejection metadata and terminal immutability；144–186 invalid/unavailable leaves unknown。

## codex-rs/hepta-memory/src/shared_experience_control_tests.rs

- Git blob：`4d34713e54ef950ca86e11edfd1eb0067ab59968`
- SHA-256：`50725ae20e06db1c1a3480086521def36f59c5089a20b7b55720c18eb81e7262`
- 字节 / 行数：10220 / 312
- 完整阅读段：b16r094 (1–180)；b16r095 (181–312)
- 范围：full semantic Rust test source read; no execution

Cold Replay withdrawal requires exact current policy CAS and exact owner scope; it cannot withdraw Recall. Explicit new owner grant after a revoked revision is permitted only using the current revision, while stale withdrawal must fail and source forgetting blocks subsequent use. Expired policy can still be withdrawn without renewing expiry. Tests operate policy rows and memory records, not gradient rollback or parameter deletion.

原文定位：14–160 cold withdrawal/replay/current renewal/source forgetting；162–213 Replay control cannot alter Recall；215–312 expired policy scoped withdrawal and immutable history。

## codex-rs/hepta-memory/src/shared_experience_tests.rs

- Git blob：`301fd1e8f94d29f8cf661cd192be4c737f85fd5b`
- SHA-256：`4fd1ecd1599bbac36c8872309c56db5abb0bac23a4cce83b7a89e553d32b6882`
- 字节 / 行数：17328 / 512
- 完整阅读段：b16r091 (1–200)；b16r092 (201–400)；b16r093 (401–512)
- 范围：full semantic Rust test source read; no execution

Separates Recall from Replay permission (parameter scope and artifact consumer), exact revision/owner/workspace, idempotent lost ACK and revocation. Shared-experience specifically tests last active1024→reserved revoked1025 and restart, in contrast to federation lacking a terminal slot. Time-only receipt check never renews or discovers live revocation; owner revalidation is still necessary. Returned memory evidence does not perform training or undo learned weights after withdrawal.

原文定位：10–193 exact purpose/consumer/revision/revoke boundaries；195–271 source withdrawal persists；273–365 reserved terminal revision and restart；367–458 real expiry retained across observation；460–512 memory expiry and time check vs live revocation。


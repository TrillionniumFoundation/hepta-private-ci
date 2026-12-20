# 固定 main bbe2：Neuron 实现全文覆盖补齐（第 1 批）

## 1. 结论与范围

本批新增全文语义阅读 37 个自研实现文件，合 12,622 行、450,283 B；与此前 13 个 Neuron 实现文件的逐字阅读记录合并后，固定 bbe2 的 hepta-neuron 实现候选 50/50 已覆盖。此前全仓 94 文件账没有重算为本批工作，合并全文账为 131 文件。

固定 commit：bbe2f802c42748a3fbc53ad04937058f0dc459d9；tree：620a80deab45f92a0787461bcfd299b4ef337e26。本批所称“全部”仅指此 commit 下 hepta-neuron 的 50 个实现候选，包括 3 个 bin 源；不包括尚未全文读的 51 个测试/测试支持文件和 4 个 examples，不代表整个 crate 已通过运行验证。

独立纯元数据 reader 实际做了 155 项身份/覆盖核对：本地完整字节、Git blob、size、行数、与旧账无重复、50 个实现集合全覆盖。它没有导入、编译、执行任何仓库代码，没有 AST、模型、solver、H/HIA、CI 或 ref 操作。各文件全文范围与精确 blob 在 SOURCE_MANIFEST.json。

本批没有确认一个应立即修改的新增生产缺陷。下列是已由源码闭合的能力/契约边界，不能将其改写为“全模态生产链已经闭合”，也不能仅凭搜索缺少命中声称实现孤立。

## 2. 可复核的真实调用边

| 固定源码与完整 blob | 实际函数/调用 | 能证明什么 |
|---|---|---|
| runtime_prepared.rs — 108f8ba75c2ed18ff796aac36a2448db46676bec | prepare_model → preflight → model.execute → validate_model_output → journal.preview；commit_prepared → journal.commit → witness CAS | 一次模型执行与持久化提交分离；CAS 不确定进入 pending，reconcile 不重执行模型 |
| inference_control.rs — 4a18bed8ebb8299de2e23001f89924a14a6ecf03 | InferenceControlModelPort::execute → execute_neuron_feature_view → verify_neuron_feature_receipt_view_v1 → 真实 receipt 转换 | 真实请求/输出身份有明确验证调用；infer-core 内部验证和 worker 后端仍须在下一批逐字追到 |
| cell_batch.rs — ed84aa1f01093b3236f4a9ca6037b233765c63d6 | 每 Cell durable admit → 新时钟读/host queue age → execute_feature_batch → authenticated receipt adapter | 共享计算不等于共享状态采用；未能持久化测量的 queue age 保持 unknown |
| cell_journal.rs — 279897dd1d2bb5a719f8aa265d984f0daa868aa8 | admit_inference/record_host_queue_age/commit/reset → persist → sync → 独立 witness | 模型调用前的 admission 与结果提交是持久接口；恢复重聚合数值状态而不执行模型 |
| cell_journal_codec.rs — ea797a9a92e0f24b3321c9f3789e3173c1b51c0a | apply_record → validate_admission_model / sparse_tick / owner.commit | 恢复重复核同一个冻结 model tuple、完整成本字段与策略记录；旧 tag 2 的 host queue age 是 None |
| bin/hepta-cell-population/models.rs — f8ccc8057eb200f8be88d5607e53005ccb2312cd | Population::evaluate → SharedEncoderOwnerV1::encode_for_cells → IdentityEncoder → CellHeadV1::evaluate | 这是确实调用共享 encoder owner 的原生 reference 消费者，不是仅有 export |
| bin/hepta-cell-population/main.rs — a2a5186c2a4fc03a3f6c7e979c0031f9e2773905 | 单条 JSON command → Store::execute | 文件明确声明不启用 Agentd、不授权模型/工具，不承诺 exactly-once compute |
| memory_model.rs — c56f0e472acdc7568bbb7776a7c528cddbc29997 | MemoryCellModelPortV1 implements NeuronModelPort；execute → predict_q12 → canonical_model_output_digest_v1 | 有真实 int16/Q12 参数计算；不是仅使用摘要代替模型，也不是浮点多模态 decoder |
| protocol.rs — 1c5b783f268c8ad5c14f723cb065d318b1d0d217 | runtime-bound canonical_checkpoint_v1 → exact committed state/tick summaries → V1 DTO | 跨模块 DTO 有真实生产者约束；公开 DTO/摘要本身不认证 owner 或持续新鲜度 |

这里的调用名取自固定原文；没有用当前搜索索引中的分支内容替代 bbe2。GitHub 搜索目前返回 e833 索引，仅用来发现候选路径，不能用其空结果证明 bbe2 没有消费者。

## 3. 与原全模态/NDU目标直接有关的契约差异

### 3.1 输入缺失与输出请求属于不同接口

multimodal_stem.rs（624e4fcbd86d3d0b6604015db547d0a416b3afa9）完整 638 行是有界 Q24 affine projector：输入带 modality slot；缺失 slot 输出零块并附 missing-mask 值。它不接收 requested output modality。shared_encoder.rs（de693d7e60bbee25ce132f63c6c93d643e65f5a7）的请求则是已编码 Q24 feature vector 和其 digest。

因此不能把该 missing mask 当作实验 two-mask 的 output request，也不能把一次 encoder output 的哈希当作完整四模态 payload/质量/机会律事实。上游 stem 保留 source/manifest/stem identities；跨到 SharedEncoderRequest 时，若消费者需要这些来源，必须由实际 owner 同时保留，不能从 feature digest 反推。本批未据此认定现有调用已发生来源丢失。

### 3.2 已有 Cell V1 的持久策略域是确定性选择

cell_journal_codec.rs 的 apply_record 对策略要求：selected candidate 恰有一个 probability_ppm=1,000,000，全部候选概率和也等于 1,000,000；非 allowed 的概率必须零。故可恢复 V1 记录是完整菜单中的 one-hot 选择。

这不等价于新的 P50 D16/whole-policy mixture 控制类。也不能把该一条已发生 Cell observation 直接充作 32 条分 context/modality 的 own-law quality floor。原 cell/CellEvidence/Group 消费边已在旧账中阅读全文；本批新增 journal 证据使“不能直接替换策略域”的理由可在实际持久格式上核查。

最小下一步是继续读真实 Group/Agentd utility owner 的生产入参，明确哪一现有生产者能交付原 payload、完整合法菜单、chance law、cost timing 与 requested outputs，再决定是否需要版本化接口。当前不新增无人消费的 shadow wrapper，不改 Cell V1 格式或 canonical 顺序。

### 3.3 数值 profile 不能仅按维数互换

| 模块 | 已实现的数值域 | 不可自动推出 |
|---|---|---|
| multimodal_stem | Q24 checked i128 dot；除法向零截断；缺失输入零块 | 不是 NDU Q32 RNE，也不是 Torch F32 的逐词等价 |
| sparse / population（旧完整账） | Q24 RNE 的 recurrent/top-k/inhibition/homeostasis/eligibility；纯机制 | 不是一般 BSDE driver g、媒体 decoder 或严格完整树 CE |
| memory_model | HMCELL3 int16 权重、Q12 hard-tanh、bit/logit readout；Q24→Q12 floor-half-up | 不等价于新浮点 memory MLP；zero prediction 是公开的无 forecasting head 约定 |
| task_head_native | 固定 F32 I/O＋F64 accumulate/GELU profile；text+image 必须存在；state zero；SHADOW_ONLY/DENY_ALL | 不认证四模态完整输出或当前科学后端数值一致 |
| weight_edit | 最多 256 feature、16 output、512 rows 的 F64 row-QR；检查 represented norm/residual | 不保证实际 decoder/量化/F32 shared head 可实现，更不证明下游 NDU/quality 改进 |

上述原字分别为 sparse 1eec6d5e67f94876f723ca91bf37b13986aa5f5a、task_head de86c6716dc495f257f16b3f17fea66d13f7b232、weight_edit 3deb8df3bb722d27858d9dd0929b35af0ba8ed06。它们的范围限制不是新增 bug；部署时必须保持各自 profile、owner 和 actual output 验证。

### 3.4 Credit 统计已有实现，但权重采用仍由另一个真实 owner负责

plasticity.rs（e8918cea2b8eee409bbdc122c0fa4fdd42a2edca）实现 eligibility 平均、独立 modulator 投影、三因子乘积以及逐 group/global L1 限制；它不读取或改写 selected 参数。cell_update.rs（98450a43ac2306f79dfe309628be23108f020094）验证 dataset、mask、generation、资源和 changed IDs 后返回 candidate，不能据此声称已经采用。

temporal_credit.rs（4fa8526ddc0de488366f243de065049d5e11c4aa）和 real_time_credit.rs（67bdf0779194abe5e56d394a61fb02a584bfc402）保留 action/feedback 对齐、训练/评估分离和 cutoff；两者明确是只读研究比较器，owner/source 声明不是独立证明。前者分开完整 transcript 与 causal_training_digest，frozen wrapper 拒绝未来 feedback；后者仅把可见 feedback 送入共同数值核，并独立绑定四种时钟与原序号。所有未来 action 会在共同核中被拒绝，不能误报成“未来 action 混入 causal 摘要”。

下一批须全文核 hepta-plasticity 与 Agentd plasticity host/evidence/bootstrap 真实 producer/consumer，才能判断当前选择/梯度/提交链如何闭合，不能把现有模块导出或测试实现当作生产采用证据。

### 3.5 成本、时钟、历史与权利分账保持明确

runtime_prepared/resource receipt 的 execution 计时不自动覆盖 ready wait 或 witness reconciliation；cell batch 另记 host queue age；memory_model resident/transient 是 owned storage 估计，明确不是 RSS。metrics.rs（b8a7cb59d4cb0f1e773f55b9e176ceef3f06f847）用 measurements_mask 表示是否实际测得 CPU/RSS/lock wait，未测字段零值不代表已测零成本。

Cell journal 要求 host 保留 monotonic clock epoch。当前导出的 shared-frame anchor 与分区数值 checkpoint 不同；witnessed_checkpoint、readback、history 均在返回观察前核独立 witness。历史 checkpoint 的可读性不授权未来训练，reset/deletion plan 也不自行认证真实数据撤回。相关源都显式保留 DENY_ALL 或不授予权利的类型边界。

## 4. 已修/未修/待验证分类

- 已有研究分支 coordinate projection 窄修仍按旧发布记录处理：旧 23c1 候选撤回，不重复 apply；main/research integration gap 没有在本批升级为新未修 bug。
- 本批新增代码缺陷：没有确认可立即修改的一项；这不等于宣称无缺陷或未读测试通过。
- 明确的能力差异：Cell V1 one-hot receipt、Q24 missing-input stem、整数 memory backend、F64 affine compiler、研究 credit comparator，各自均有实际实现，但不足以独立组成全模态完整机会律/四模态 quality floor/一般 recursive g 的默认生产闭环。
- 待验证：实际 infer-core/worker receipt producer、Group/Agentd utility consumer、plasticity owner 发布闭环、各机制的现有测试与 CI gate。没有触发任何新测试来补这个未知。

## 5. 剩余覆盖

在固定完整 tree 下，更新后的全文账为 131 文件。49 个 Hepta crate 仍有 781 个 implementation candidates、590 个 tests/test-support、24 个 examples 未在本账完成语义全文阅读。优先 16 目录仍有 286 个实现、279 个测试/支持、9 个 examples；目录级完整数字在初始 inventory 与本批 manifest 可机械复算。

其中 hepta-neuron 实现已是 50/50；其 51 个测试/支持和 4 个 examples 仍单列。全部 CI 定义也不能因某个既往成功 run 自动视为新源已读或已通过。vendor/generated/results/archive 不纳入本批自研实现覆盖。

本批可发布文件只有报告、37 原字身份/覆盖 manifest、155 元数据核与其 reader，以及搜索索引范围说明；不修改生产源码、测试或配置。

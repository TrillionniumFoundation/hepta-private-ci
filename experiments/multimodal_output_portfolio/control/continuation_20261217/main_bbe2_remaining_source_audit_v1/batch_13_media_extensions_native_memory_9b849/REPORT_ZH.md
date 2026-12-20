# 全仓静态语义审计 Batch 13：媒体、扩展、记忆及有限 Cell 实现

## 结论与覆盖边界

本批固定提交 **9b849ab60cb26677831b3fcac409317093e9585e**、树 **87bc796d1993c52fb13ebd1a45edd7b0cc446af2**，完整阅读新增 **50 个源码文件、13,547 行、510,802 字节**。其中实现类 42、独立测试或测试支持类 8；实现文件中的内联测试随正文完整阅读，不另计路径。继承 Batch 12 的 594 个同树同 blob 已审路径，累计 **644 路径**。来源、逐段覆盖及每件语义结论分别保存在 SOURCE_IDENTITIES.json、READ_SEGMENTS.json、SOURCE_READ_NOTES.json；CURRENT_COVERAGE.json 是继承与本批合并后的清单。继承依据为 Batch 12 覆盖 blob 698e64768ddd1dca5b28822fc715d0b2bca07d48，交付 blob 275791445577150f691f39f4262872dbcc6ac8a4。

本批最实质的结论是：仓库有真实媒体准备与外部图像生成调用，有受控记忆检索和有限 CTMC 数值传播/状态恢复；这些链条表达的状态、成本、训练和证据层级各不相同。把它们接成用户提出的“encoder 初值 → 多输出生成过程 → 动态 NDU 组合决策”仍需明确适配器和真实效果观测。不能把文件存在、数据合同、shadow 收据、检索排序或有限模型实验设计直接算成完整全模态训练与推理已经集成。

本批没有运行项目代码、AST、编译器、测试、科学实验、H、Colab/Kaggle 或云作业，也没有修改 Git ref。仅使用字节/JSON/摘要/覆盖元数据验证和不可变 Git blob 保存。元数据验证正常退出只说明文件身份与覆盖记录一致，不代表源码测试通过。冻结的 F32 transport-v4 科学包没有被本批改动。

## 1. 原始媒体进入产品时完成的处理

本地图片会读取和限量检查字节，调用图像准备函数；Original 保留几何尺寸，其余 detail 走 ResizeToFit，最终写入数据 URL。图像库确实解码、按边长或 patch 预算缩放、编码 JPEG/PNG/WebP，并有格式转换、EXIF/ICC 保留与编码字节缓存。未缩放的 PNG/JPEG/WebP 可以保留原字节；GIF 等格式会变成静态 PNG。这里有真实像素处理，但没有共享学习编码器、时序视频表征或到 Cell 的 feature sequence 生产调用。[S01]、[S03]、[S05]

本地音频快照按 wav/mp3/m4a/webm/ogg 扩展名决定 MIME，检查 50 MiB 上限，封装 base64。该分支没有解码声波、重采样或验证时序语义。相关测试有意使用字面量 audio 字节检查包装；不能从这些测试推导真实声学编码质量。媒体缺失时有明确的 image/audio omission 上下文片段，未来生成状态需要携带这类可用性信息。[S01]、[S02]、[S06]、[S09]

历史压缩使用图像估计成本，并把图片与相邻 harness 标签成组保留；最新图片超预算后不回填旧图。它明确把 InputAudio 的成本设为零以保留音频。这是历史保留策略，不是音频计算、网络或能量为零的测量；不能直接作为全局输出组合资源约束。[S10]、[S11]

本批媒体准备与图像工具没有 raw video 解码和时间对齐实现。判断只覆盖所列源码，不能推成整仓不存在视频实现；后继需沿真实生产者和消费者补齐调用证据。

## 2. 空注册表、实际产品安装与能力门槛

ExtensionRegistryBuilder 默认各 contributor 为空，需显式加入。trait 默认生命周期通常不做工作，context 返回空片段，provider policy 的默认 lease 不执行持久写入。注册 API 提供集成接口，可调用本身不证明模型已接入。[S12]、[S13]、[S14]

为避免把“空 builder”误解为“产品从不安装”，本批额外复核已在前序完整覆盖中的 App Server extensions.rs 第 1–260 行，新增覆盖计数为零。thread_extensions 确实调用 Hepta memory 的 install_with_turn_writer 和 image generation install；后者将 config.codex_home 作为保存根。HeptaExtensionBindings::absent 设置 CognitiveRuntime::Absent、无 production mutation、无 local/qualification writer，并在组装时再次验证 qualification writer 全部条件。实际功能仍由配置和宿主 capability 决定；本批没有擅自把尚未重读的 feature 默认值设为 true。[A01]

图像扩展在 thread start/配置变化时建立状态，只有提供方支持条件满足才产生工具。backend 每次解析 active provider/auth，通过 ImagesClient 调用外部 generate/edit。工具固定 gpt-image-2、auto 背景/质量/尺寸，接受提示词和最多五张路径图片或最近历史图片；两种引用方式互斥。结果只取 data 首张图片，发布开始/完成/失败及图片结果。保存失败使 saved_path=None，已成功返回的图片仍是成功工具输出。这是真实单工具生成和包装，未实现多模态 output portfolio 联合控制或训练。[S22]、[S23]、[S24]、[S25]、[S26]

可复用的位置是动作执行与结果回传。执行成功、保存成功、内容质量和用户效用应以不同字段进入训练/评估，单个 completed 状态不能替代它们。

## 3. 记忆链的具体绑定与训练边界

HeptaMemoryThreadConfig 只有 memory_enabled 时才存在；governance 与 read_only 控制文本附件，governance 与 write 独立控制写能力。普通 install 显式传入 production mutation=None、qualification writer disabled。非 Absent CognitiveRuntime 会停用旧同线程附件，注册 cognitive/tool 或 combined federated ephemeral contributor；本批已确认安装分支，具体 cognitive producer 正文列入后继审阅。[S27]、[S28]

旧同线程回忆只串接 UserInput::Text，要求精确父 turn、唯一 primary 环境、绝对 workspace 和匹配来源线程。后端读取限时两秒；准备阶段只留 digest/revision 绑定，不将原始摘要挂入历史。每次 physical send 重新读来源，检查 revision、workspace、token claim 与 context-window，再产生小型 String proposal。通用 proposal 的绝对上限为 999 字节和 999 token claim，接口并不承载一段图像、音频或视频 latent sequence。[S15]、[S17]、[S28]、[S29]

CognitiveRuntime 默认为 Absent。V2 federation 区分本地 store、旧兼容 federation、product V2 和不可用原因；默认总预算两秒，上限三十秒，owner 和并发有界。发现阶段最多消耗一半 retrieval 预算，已完成的发现可进入读取。每次物理读经 canonical execute_once，保留 completed/failed/partial/truncated/omitted 覆盖，不将失败折成空结果。最终 reciprocal-rank 排序、去重并限量。pre/post_compact 等函数只构造或验证计划，真实 CAS/event/SQLite 写入由其他代码负责。[S31]、[S32]

SQLite → memory.retrieval 适配器是真实连接：将已观测的七个渠道排名映射到精确 Lane C snapshot，匹配 record/revision/content，要求渠道数量一致。分数为固定的 61/(60+rank) Q32 表示，七渠道各 1/8 权重，最多十六项，有 contradiction abstention。该适配器的 OOD 直接取零，没有输入编码器的实际 OOD 估计。来源绑定和生成版本可复用，固定 rank fusion 或字段 objective_digest 本身不是学习后的全局 NDU。[S33]

HNMF learning 定义 engram、replay、outcome、Q16 weight/threshold proposal、topology、forget 合同，包括七类 population、最多四步 recurrent settling、每次 weight delta 的界限和 generation 递增。PlasticityBatch 要求当前 snapshot 不变、production_activation_allowed=false；本文件没有反向传播、优化器运行、checkpoint 应用或原始模态 encoder。迁移表中 cognitive.read/store 为 CanonicalShadow，其余三个为 RegisteredPendingCutover；五项均未标 CanonicalAuthoritative。[S36]、[S37]

## 4. 收据、预算、执行事实和权重写回

CognitiveWriteReceipt 的对象是 memory revision、source revision 和 KG projection。ModelReceipt 则是 qualification-only 合同，唯一 claim 为 L0 baseline/L1 shadow contract，evidence_status=NOT_MEASURED、NO_EFFICACY_CLAIM，所有执行/生产 authority 位要求 false。append-only attempt chain 的顺序和 predecessor 校验不能替代真实模型调用。[S30]、[S35]

ShadowModelRuntimeBinding 明列 schema gaps：旧 receipt 不测量 backend、device、invoked、outcome；artifact、model head、artifact-manifest digest 不能互猜。RunStartSnapshot 的 timeout/rss/energy 是预算，构造函数不测量消耗，也不取得 lease、安装 artifact 或调用模型。未来 Cell→NDU reward/cost producer 必须携带真实来源、单位与缺失状态；将预算或摘要改名不产生实测数据。[S34]

训练目标至少需要四段具体证据：输入特征确实产生；生成动作确实执行；质量/资源实际被观测；新参数确实写入且后继推理实际加载。本批确认了部分接口、包装和研究状态 checkpoint，实现全模态训练到默认产品加载仍需闭合全部连接。

## 5. 有限 Cell 的数值实现

native/core.rs 实现有限状态 f64 row-vector CTMC。它检查 Q 非对角非负、行守恒和 p 的单位质量，用 uniformization/有限 Poisson 展开传播；每段均值上限 16、最多 16,384 段，以 exact-real Poisson tail bound 截断，使用补偿求和并检查质量误差。传播不归一化以掩盖误差。observe 提供缩放后的 Bayes 更新，拒绝不能归一化的观测。这给 forward process 提供有限模型原语，但没有 continuum 收敛证明、所有浮点误差的区间证书或 learned Q/encoder。[S38]、[S39]

events.rs 对同一有限 Q 做 Gillespie 轨迹，保存待发生事件、PRNG 状态、时钟和 jump 类型。期望占据概率和一条采样路径是不同对象。两个 CLI 确实实现输入、advance/observe、精确浮点位 checkpoint、源版本绑定和 create-only 持久发布；普通 CLI 明确是 research runner，不是生产 NeuronRuntime admission。checkpoint 保存 Q 和运行状态，并非新训练的全模态权重。[S40]、[S41]、[S42]

native 测试设计含独立 SciPy expm/Frechet、解析平稳解、Bayes 比例不变性、semigroup、独立进程恢复与 exact bytes 对照。成本基准区分 ctypes/分配/完整验证的 native 与预缓存矩阵乘法，单列 expm setup；明确不声称 GPU、Joules、financial-kernel cost、production 或 native FP32 qualification。本批完整阅读测试，未执行，未新增数值通过结论。[S43]、[S44]


## 6. 数值训练、策略评估与确认

stable32.py 对完整 R11 HX 数值求值做候选修复：近 stopping boundary 用固定二十四点 Gauss 积分评价同一 equity ODE，处理近等量相减，再在受限区间混合接回原公式。它保持原 admitted parameter box，float32/float64/mixed32 分别选择内部 dtype；扩展域 flag 仅记录诊断，不扩大训练/部署资格。check_joins 检查分段和混合边界，声明不是 unseen holdout。[S45]、[S46]

experiment.py 保留十二个最差旧失败与指定角点，以八十位 reference 和导数步长减半对照。fit 包含十二次 Adam 更新，更新三个有界金融参数，目标为三个状态的解析 teacher 输出，向 JSON 记录 loss/theta/gradient/optimizer dtype。它是实际优化逻辑，目的和规模明确；不训练 recurrent 任务、原始模态 encoder 或统一输出 decoder，也不把权重自动写入生产模型。[S47]

policy_expectations.py 在明确的有限 truth/candidate 模型上递归积分 READ/WAIT/ANSWER：真成本/真转移与 candidate belief 分开，观测分支完整展开，延时费 0.01*dt，追踪 utility、accuracy、reads、unavailable reads、waits。mechanisms/run.py 区分“单决策 regret 后接最优 continuation”和整条压缩策略价值，并说明构造概率分布未必在实验 prior/sensor 下可达。二者 formal_gain_acceptance=false。run_fits 以验证 posterior CE 选择 ordinary core，冻结来源/fit/native binary 后才确认。这支持继续有限模型对照，不证明所有 horizon/模态和全局 NDU 的最优性。[S48]、[S49]、[S50]

## 7. 对目标架构的实现含义

下表是根据已读调用链的工程推论，不是本批新增实验结果。

| 接口 | 已有可复用部分 | 仍需闭合 |
|---|---|---|
| raw media → 初值 | 图片字节/像素准备、音频封装、媒体可用性提示 | 各模态解码、时间轴、缺失信息、学习特征、版本和形状；视频真实时序 producer |
| 初值 → forward state | 有限 CTMC/Bayes 与 checkpoint | encoder 输出如何满足 p/Q 约束；离散或连续动力学选择；参数与状态各自归属 |
| 动作 → 输出 | 外部图片生成/编辑、provider/tool 生命周期 | 文本/音频/图像/视频联合动作集合；异步完成、缺失与保存状态 |
| 输出 → quality/cost → NDU | 事件、usage、有限模型真 payoff/read cost、测量报告接口 | 真实质量标签、成本单位、未观测处理、跨模态一致性与终端效用 |
| NDU → 动态 policy | 有限 horizon 递归控制与诊断 | 实际状态/预算连接；证明适用域；近似误差及相对 baseline 的真实改善 |
| 学习 → 下一次加载 | fit 源、proposal、artifact/receipt 绑定与状态恢复 | 参数训练、验证、持久 checkpoint、真实加载及后继效果的完整观测 |

Merton 类比可以组织状态、控制、动态目标与预算；固定 rank、单工具生成或有限 READ/WAIT/ANSWER 动作集不会自动成为连续 portfolio problem。应先冻结状态/动作定义、真实 utility/cost 单位和可验证有限子问题，再引入跨模态生成与近似控制。现有 failure/unknown/provisional/shadow 表达应保留到目标函数数据层，避免未观测质量被当作零损失，或预算被当作实耗。

本批没有新增 HIA 编译/解释器源码或运行证据。若 HIA 承载输入形状、状态转移、动作合同、预算和证据类型，它可作为配置/编排/验证载体；可用实现仍须以真实 HIA 调用链为准，语言合同不替代数值训练与效果观测。

## 8. 本批关闭与继续事项

关闭的是五十件源码的全文语义覆盖，以及媒体准备、扩展安装分支、记忆绑定、shadow 证据层级、有限状态保存和训练诊断范围的辨识。**全仓审计未完成；所有科学 blocker 未闭合；production qualification 未取得。** 实现候选仍有 3,756 路径、测试/支持仍有 2,004 路径未覆盖；Hepta 前缀实现候选剩 481、相关测试 571。其余类别见 CURRENT_COVERAGE.json；未自动给文档、fixture 或 vendor 全文信用。

READ_PROGRESS_11/29 是历史部分进度，不能单独上调覆盖。b13r007 被外层工具截断后已撤销全部信用，由 b13r008–011 重新读取；b13r040 在 dispatch 前被父任务消息中止，没有读取信用。两者保留在 HISTORY/READ_SEGMENTS。App Server extensions.rs 辅助复核只重用继承路径，不增加本批五十件计数。

NEXT_SCOPE_PLAN.json 给出 **49 件、948,297 字节** 的互不重复未读源码集合，优先 feature 默认值、App Server turn、HNMF 模态/Cell、实际 cognitive producer 和 feature sequence 对照。该集合尚无语义信用。ROOT 最新指令将本批保全后的优先级改为对照真实 F32 失败与此前 import-only 合同的静态诊断。Batch 12 的 format_allow_prefixes UTF-8 字节上限最小功能修复及 Unicode 测试保留为较低优先级；两项均不执行科学代码或改冻结包。

## 9. 五十件全文来源索引

下列链接固定同一提交。静态已读指语义阅读，不表示测试或科学执行通过。逐文件详细结论另存 SOURCE_READ_NOTES.json。

| 序号 | 源码 | 行 / 字节 | 类别 | 语义焦点 |
|---|---|---:|---|---|
| S01 | [codex-rs/protocol/src/local_media.rs][S01] | 93 / 3301 | 实现 | 本地图像/音频快照与格式/字节边界 |
| S02 | [codex-rs/protocol/src/local_media_tests.rs][S02] | 128 / 4107 | 测试/支持 | 媒体快照与输入不变性测试 |
| S03 | [codex-rs/utils/image/src/lib.rs][S03] | 449 / 15714 | 实现 | 图像解码、缩放、编码与缓存 |
| S04 | [codex-rs/utils/image/src/error.rs][S04] | 63 / 1780 | 实现 | 图像处理错误类型 |
| S05 | [codex-rs/utils/image/src/image_tests.rs][S05] | 374 / 12682 | 测试/支持 | 图像格式、metadata、预算与缓存测试 |
| S06 | [codex-rs/utils/audio/src/audio_preparation_tests.rs][S06] | 163 / 5496 | 测试/支持 | 音频包装与格式失败测试 |
| S07 | [codex-rs/tools/src/image_detail.rs][S07] | 42 / 1253 | 实现 | 按模型能力净化 image detail |
| S08 | [codex-rs/tools/src/image_detail_tests.rs][S08] | 118 / 3673 | 测试/支持 | image detail capability 测试 |
| S09 | [codex-rs/core/src/context/unsupported_media.rs][S09] | 42 / 1052 | 实现 | 媒体缺失提示片段 |
| S10 | [codex-rs/core/src/compact_remote_v2_images.rs][S10] | 100 / 4108 | 实现 | 历史图片原子保留及 audio=0 计费 |
| S11 | [codex-rs/core/src/compact_remote_v2_image_budget_tests.rs][S11] | 162 / 4916 | 测试/支持 | 压缩预算与 no-backfill 测试 |
| S12 | [codex-rs/ext/extension-api/src/lib.rs][S12] | 128 / 5508 | 实现 | 扩展 API 出口 |
| S13 | [codex-rs/ext/extension-api/src/registry.rs][S13] | 316 / 11906 | 实现 | 空默认 registry 与显式注册 |
| S14 | [codex-rs/ext/extension-api/src/contributors.rs][S14] | 484 / 19062 | 实现 | 生命周期/input/tool/provider 合同 |
| S15 | [codex-rs/ext/extension-api/src/contributors/model_provider_input.rs][S15] | 242 / 8334 | 实现 | 单次临时文本 proposal |
| S16 | [codex-rs/ext/extension-api/src/contributors/model_provider_policy.rs][S16] | 203 / 6945 | 实现 | provider attempt 与 terminal 类型 |
| S17 | [codex-rs/ext/extension-api/src/contributors/turn_input.rs][S17] | 24 / 898 | 实现 | turn 输入及环境描述 |
| S18 | [codex-rs/ext/extension-api/src/contributors/turn_lifecycle.rs][S18] | 162 / 5263 | 实现 | Pending/Allowed/Blocked gate |
| S19 | [codex-rs/ext/extension-api/src/contributors/thread_lifecycle.rs][S19] | 90 / 3558 | 实现 | thread 生命周期宿主事实 |
| S20 | [codex-rs/ext/image-generation/src/lib.rs][S20] | 9 / 196 | 实现 | 图像扩展命名和入口 |
| S21 | [codex-rs/ext/image-generation/src/artifact.rs][S21] | 46 / 1725 | 实现 | artifact 路径与有界提示 |
| S22 | [codex-rs/ext/image-generation/src/backend.rs][S22] | 122 / 3576 | 实现 | 真实 Images API 调用 |
| S23 | [codex-rs/ext/image-generation/src/extension.rs][S23] | 123 / 4172 | 实现 | 按提供方条件暴露工具 |
| S24 | [codex-rs/ext/image-generation/src/tool.rs][S24] | 654 / 25001 | 实现 | 图片引用、生成、首图结果与保存 |
| S25 | [codex-rs/ext/image-generation/src/tests.rs][S25] | 355 / 11444 | 测试/支持 | 图片工具参数/历史/输出测试 |
| S26 | [codex-rs/ext/items/src/image_generation.rs][S26] | 41 / 1403 | 实现 | 图片结果序列化类型 |
| S27 | [codex-rs/ext/hepta-memory/src/lib.rs][S27] | 111 / 6340 | 实现 | Hepta memory API 出口 |
| S28 | [codex-rs/ext/hepta-memory/src/extension.rs][S28] | 871 / 33200 | 实现 | 同线程 recall、逐次重读与 writer 门槛 |
| S29 | [codex-rs/ext/hepta-memory/src/extension_tests.rs][S29] | 938 / 30534 | 测试/支持 | 记忆 feature/来源/预算/注册测试 |
| S30 | [codex-rs/hepta-memory/src/cognitive_model.rs][S30] | 454 / 13354 | 实现 | source/memory/KG 与写收据 |
| S31 | [codex-rs/hepta-memory/src/cognitive_runtime.rs][S31] | 1602 / 62115 | 实现 | Absent/V2 federation/预算/只读 compact |
| S32 | [codex-rs/hepta-memory/src/cognitive_runtime_identity.rs][S32] | 59 / 2337 | 实现 | runtime identity 比较 |
| S33 | [codex-rs/hepta-memory/src/cognitive_retrieval_adapter.rs][S33] | 446 / 18401 | 实现 | SQLite 七渠道到精确 snapshot |
| S34 | [codex-rs/hepta-memory/src/shadow_model_runtime.rs][S34] | 722 / 28288 | 实现 | shadow snapshot 与 schema gaps |
| S35 | [codex-rs/hepta-memory/src/model_receipt.rs][S35] | 592 / 24345 | 实现 | NOT_MEASURED receipt/attempt chain |
| S36 | [codex-rs/hepta-cognitive-types/src/hnmf_learning.rs][S36] | 808 / 27678 | 实现 | HNMF recall/replay/plasticity 合同 |
| S37 | [codex-rs/hepta-cognitive-types/src/consumer_adapters.rs][S37] | 231 / 8699 | 实现 | shadow/pending consumer 迁移表 |
| S38 | [tools/hcsn/unified_cell_r12_20261031/native/core.rs][S38] | 191 / 6082 | 实现 | 有限 f64 CTMC 与 Bayes |
| S39 | [tools/hcsn/unified_cell_r12_20261031/native/lib.rs][S39] | 68 / 2291 | 实现 | 成功后写 output 的 C ABI |
| S40 | [tools/hcsn/unified_cell_r12_20261031/native/events.rs][S40] | 198 / 6823 | 实现 | Gillespie 与 pending-event 状态 |
| S41 | [tools/hcsn/unified_cell_r12_20261031/native/events_main.rs][S41] | 196 / 7311 | 实现 | 事件 CLI exact checkpoint 与 trace |
| S42 | [tools/hcsn/unified_cell_r12_20261031/native/main.rs][S42] | 247 / 8900 | 实现 | 研究传播 CLI create-only 状态保存 |
| S43 | [tools/hcsn/unified_cell_r12_20261031/native/build.py][S43] | 50 / 2603 | 实现 | rustc 与构建/二进制身份收据 |
| S44 | [tools/hcsn/unified_cell_r12_20261031/native/test_native.py][S44] | 223 / 12348 | 测试/支持 | 独立数值与进程恢复测试设计 |
| S45 | [tools/hcsn/unified_cell_r12_20261031/numerics/stable32.py][S45] | 132 / 6519 | 实现 | 同一 HX ODE 的 Gauss 候选 |
| S46 | [tools/hcsn/unified_cell_r12_20261031/numerics/check_joins.py][S46] | 48 / 2465 | 实现 | 数值分支/混合边界检查 |
| S47 | [tools/hcsn/unified_cell_r12_20261031/numerics/experiment.py][S47] | 238 / 12975 | 实现 | 失败重放、reference 与 Adam 诊断 |
| S48 | [tools/hcsn/unified_cell_r12_20261031/mechanisms/policy_expectations.py][S48] | 97 / 4955 | 实现 | 有限真模型完整策略期望 |
| S49 | [tools/hcsn/unified_cell_r12_20261031/mechanisms/run.py][S49] | 208 / 11581 | 实现 | 开发机制与投影 regret 范围 |
| S50 | [tools/hcsn/unified_cell_r12_20261031/run_fits.py][S50] | 84 / 3585 | 实现 | 隔离 fit 与确认前冻结 |

## 10. 状态声明与来源定义

完整覆盖采用 path + 固定 blob 身份；文件名、schema、注释或测试数不能替代正文。本文描述未执行代码的实现和测试设计，不新增测量或通过状态。ROOT 是唯一 H/云/科学 launcher 和 ref writer。

[S01]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/protocol/src/local_media.rs
[S02]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/protocol/src/local_media_tests.rs
[S03]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/utils/image/src/lib.rs
[S04]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/utils/image/src/error.rs
[S05]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/utils/image/src/image_tests.rs
[S06]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/utils/audio/src/audio_preparation_tests.rs
[S07]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/tools/src/image_detail.rs
[S08]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/tools/src/image_detail_tests.rs
[S09]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/core/src/context/unsupported_media.rs
[S10]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/core/src/compact_remote_v2_images.rs
[S11]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/core/src/compact_remote_v2_image_budget_tests.rs
[S12]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/ext/extension-api/src/lib.rs
[S13]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/ext/extension-api/src/registry.rs
[S14]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/ext/extension-api/src/contributors.rs
[S15]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/ext/extension-api/src/contributors/model_provider_input.rs
[S16]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/ext/extension-api/src/contributors/model_provider_policy.rs
[S17]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/ext/extension-api/src/contributors/turn_input.rs
[S18]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/ext/extension-api/src/contributors/turn_lifecycle.rs
[S19]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/ext/extension-api/src/contributors/thread_lifecycle.rs
[S20]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/ext/image-generation/src/lib.rs
[S21]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/ext/image-generation/src/artifact.rs
[S22]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/ext/image-generation/src/backend.rs
[S23]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/ext/image-generation/src/extension.rs
[S24]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/ext/image-generation/src/tool.rs
[S25]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/ext/image-generation/src/tests.rs
[S26]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/ext/items/src/image_generation.rs
[S27]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/ext/hepta-memory/src/lib.rs
[S28]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/ext/hepta-memory/src/extension.rs
[S29]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/ext/hepta-memory/src/extension_tests.rs
[S30]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-memory/src/cognitive_model.rs
[S31]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-memory/src/cognitive_runtime.rs
[S32]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-memory/src/cognitive_runtime_identity.rs
[S33]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-memory/src/cognitive_retrieval_adapter.rs
[S34]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-memory/src/shadow_model_runtime.rs
[S35]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-memory/src/model_receipt.rs
[S36]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-cognitive-types/src/hnmf_learning.rs
[S37]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-cognitive-types/src/consumer_adapters.rs
[S38]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/tools/hcsn/unified_cell_r12_20261031/native/core.rs
[S39]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/tools/hcsn/unified_cell_r12_20261031/native/lib.rs
[S40]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/tools/hcsn/unified_cell_r12_20261031/native/events.rs
[S41]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/tools/hcsn/unified_cell_r12_20261031/native/events_main.rs
[S42]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/tools/hcsn/unified_cell_r12_20261031/native/main.rs
[S43]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/tools/hcsn/unified_cell_r12_20261031/native/build.py
[S44]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/tools/hcsn/unified_cell_r12_20261031/native/test_native.py
[S45]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/tools/hcsn/unified_cell_r12_20261031/numerics/stable32.py
[S46]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/tools/hcsn/unified_cell_r12_20261031/numerics/check_joins.py
[S47]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/tools/hcsn/unified_cell_r12_20261031/numerics/experiment.py
[S48]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/tools/hcsn/unified_cell_r12_20261031/mechanisms/policy_expectations.py
[S49]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/tools/hcsn/unified_cell_r12_20261031/mechanisms/run.py
[S50]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/tools/hcsn/unified_cell_r12_20261031/run_fits.py
[A01]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/app-server/src/extensions.rs#L40-L241

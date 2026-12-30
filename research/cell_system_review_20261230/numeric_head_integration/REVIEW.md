# Numeric head integration：独立发布前审阅

日期：2026-12-30。本次只读审查 15 个源码/测试文件、公共 API、原测试登记及 Bazel 规则；没有修改 Rust、暂存、提交、运行测试/模型或访问 ROG。

## 1. 结论

未发现本次 15 文件中需发布前修正的确定性实现缺陷。可以按依赖拆成 neuron codec/analysis、intelligence candidate、coordinate/evaluation 三个代码提交。后两组共用 intelligence 的 lib.rs，必须分别暂存对应 hunk，不能在第二组提交整个 lib.rs。

## 2. 独立身份复核

固定 base 为 `76c27c9f4eaaef35b37c26a02ce45646fe375446`，donor 为 `0cc431a7592f3a6c322dce02d26cbe3b7a8ff785`。本次实际逐路径读取 `git show <donor>:<path>`，15/15 Git 字节、当前源码与 port manifest after SHA 完全一致。重新比较原 manifest 的 175 个保护路径，当前大小/SHA 175/175 无差异，包括两个 Cargo.toml、BUILD.bazel、其它已跟踪 src 与原 Cargo.lock。

审阅绑定 [NUMERIC_HEAD_INTEGRATION.json](NUMERIC_HEAD_INTEGRATION.json)，SHA256 `1058ddcb1848199b9d236f53330c10e5903022cdc8122c95a3d4c9e7c0e8f203`。完整 [SOURCE.patch](SOURCE.patch) SHA256 为 `a4fd95bb6e9b523dab3de5995ea4c4aa6cd77180f3bcc3514c368ef44249ec2d`。若 fmt/fix 后源码变化，应另存实际 diff 与最终身份，不能自动沿用此冻结版本的资格。

构建 owner 在审阅期间报告：phase4 原 workspace 资格 exit 0，Neuron410、Intelligence118、Agentd334、Worker191；后两 crate 合计525并保留6个原 ignored，31个最终源文件测试前后不变。其 record SHA 是 `8034c44071ac7db0740a8f020104cf87f9d0ed36f0404a3dcaff899d57933e2d`。这是 owner 进度消息，本审阅没有自行读取尚未取回的完整原日志，最终执行证据仍以其 validation 材料为准。原 port 文档的 not_run 是移植代理当时的记录，不是最新执行状态；也不能借用 phase2/3 的通过记录。

## 3. 实现与公共 API 审阅

**Codec。** cell_head.rs 将原 preimage 提取为 encode_head 并增加 canonical_bytes，字段顺序、长度前缀、大端表示与原 digest 函数签名不变；247-byte fixture 固定原 digest。codec 在总大小/pin 之后检查 domain、ID长度、generation、shape、checked 参数数、完整 vector extent 与尾字节，之后才分配 ID/参数 Vec。最大合法编码590209 bytes；zero encoder、threshold/参数越界仍由原 CellHeadV1::new 拒绝，最后重新编码检查 canonical。未发现先按非法声明长度分配的路径。

**Analysis。** 原 evaluate 在 bias*S 和全部乘积求和后只作一次 trunc0；feature 顶点±8*S给出精确行端点 b±8Σ|w|，成对差界 |δb|+8Σ|δw| 有效。cell/encoder/shape错配拒绝，generation可不同但实际执行仍须各自绑定batch。uncertainty下限0，abstention gap还计入threshold差；没有把score相同当作abstain位相同。全box性质没有被称为encoder可达性。

**Candidate。** expected base及严格next generation、edit数量、全局parameter ID去重、typed address别名和索引都得到检查。Q32 raw必须非零、在增量bounds内且能被256整除，负值也精确转换，无rounding/clipping。最终head仍走原构造器参数界。稳定地址排序下，请求digest绑定完整base、下一代、typed address及全部原delta字段。base不变。materializer不承诺全box输出有效，原测试明确覆盖“参数合法但部分feature上输出越界”；该资格由analysis/coordinate检查。

**Coordinate/evaluation。** 先用原rows重建Gram/RHS并与传入statistics完全相等，再检查原合同的encoder/generation/width/action绑定。训练合同width≤64、rows≤65536，不把合法head最大width4096误称为全训练支持。full-box半径、输出差预算与Q32增量界取交集，signed ceil/floor正确；凸二次a*h*h−2*b*h比较裁剪后的floor(b/a)及下一整数，tie break与声明一致。NoSignal/NoChange/SurrogateNotImproved无successor。关键宽中间量使用checked运算且有最大row-count覆盖。

evaluation要求原有序rows的完整digest/数量一致，两份batch的features都等于原row，之后调用各自head.evaluate保留generation/encoder/Cell binding。原测试显式包含相同moments但不同实际loss，以及surrogate改善但trunc0 loss不变。sample_id在原合同中并未定义为encoder input digest；未强制二者相等不构成本接口确定性bug，身份pin也不认证样本来源。

模块仍是private mod，仅增加明确V1 re-export；既有API签名与线格式不变。Candidate/Proposal及pair analysis的内部head/绑定/bounds私有；部分request/decision/loss描述性字段公开不产生owner/adoption token。两个scale/cap常量仅扩大为pub(crate)。本次diff没有隐式采用调用，也没有把head bytes等同完整runtime bundle。

## 4. 完整原测试清单

已提取当前相关 `#[test] fn` 名称，并将既有 cell_head_tests 与固定 base 作集合差。新增集合及次序与 [ORIGINAL_TESTS.json](ORIGINAL_TESTS.json) 完全相同，其 SHA256 为 `3d2960a417d87a9f8d991f91c3bcf8dfcc9473371977102471a0d689074be47f`。完整 30 个函数名及验收对象见该文件与 [TEST_ACCEPTANCE.md](TEST_ACCEPTANCE.md)，没有遗漏或虚列。

| 文件 | unit | integration |
| --- | ---: | ---: |
| cell_head_codec_tests.rs | 6 | 0 |
| cell_head_analysis_tests.rs | 7 | 0 |
| cell_head_candidate_tests.rs | 8 | 0 |
| cell_head_coordinate_tests.rs | 7 | 0 |
| cell_head_tests.rs 新 digest 回归 | 1 | 0 |
| tests/cell_head_codec_allocation_probe.rs | 0 | 1 |
| **合计** | **29** | **1** |

原测试通过对应模块的 cfg(test)/path 或独立 integration target 注册。evaluation 的覆盖位于 coordinate tests，不应另注册第二个顶层 evaluation module。这是存在性、注册和内容检查，不是本审阅执行了这些测试。

## 5. Allocation probe 与 Bazel

已直接检查当前 defs.bzl、两个 BUILD 及依赖宏。defs.bzl SHA256 为 `e50295ae5155e5ec28ae102edb7aa3b054dde494e6332e7a2e551862de1cf813`。

- `src/**/*.rs` 覆盖新 source/test modules，显式 path 均指向同目录文件。
- `tests/*.rs` 每文件生成独立 executable，`crate_root=test`、`srcs=[test]`；probe 的 global allocator 不会与其它 integration tests 合并。
- 公开 label 为 `//codex-rs/hepta-neuron:hepta-neuron-cell_head_codec_allocation_probe-test`。
- macro 在有 library 时把自身加入 maybe_deps；原 normal/dev dependencies 覆盖 neuron/types、pretty_assertions、serde_json，无新增依赖或 lock 变更。
- `tests/**` 已进入 data/compile_data。probe 在内存构造 fixture，不使用 neuron BUILD 额外列出的 bin/golden/hcsnq 文件。
- 重扫全部 15 文件，无 `include_str!` 或 `include_bytes!`，没有本次遗漏的 compile-time data 标签。

probe 在测量外准备 bytes/pin，使用常量初始化的线程局部 Cell 观察当前线程，allocator 原样转发 System，guard 在正常返回与 unwind 关闭计数。合法 decode 必须有正分配，排除死探针造成的假零。零分配仅针对探针中的畸形 extent，不是所有语义非法输入或合法解码零分配。

以上是静态 wiring 检查，没有执行 Bazel。真实分配次数/字节须来自 owner 保存的 HEPTA_HEAD_CODEC_ALLOCATION 输出，不能从源码推算后冒充实测。

## 6. 建议 stage 范围与精确 lib.rs hunks

### A. neuron codec 与 analysis

建议主题：`feat(hepta-neuron): expose canonical head codec and exact box analysis`。一次暂存以下 9 个文件的本轮完整改动：

```text
codex-rs/hepta-neuron/src/cell_head.rs
codex-rs/hepta-neuron/src/cell_head_tests.rs
codex-rs/hepta-neuron/src/cell_head_codec.rs
codex-rs/hepta-neuron/src/cell_head_codec_tests.rs
codex-rs/hepta-neuron/src/cell_head_analysis.rs
codex-rs/hepta-neuron/src/cell_head_analysis_tests.rs
codex-rs/hepta-neuron/src/shared_encoder.rs
codex-rs/hepta-neuron/src/lib.rs
codex-rs/hepta-neuron/tests/cell_head_codec_allocation_probe.rs
```

neuron 的完整 lib.rs diff 均属于此组：

```diff
--- a/codex-rs/hepta-neuron/src/lib.rs
+++ b/codex-rs/hepta-neuron/src/lib.rs
@@ -21,6 +21,8 @@
 mod cell_evidence;
 mod cell_fence;
 mod cell_head;
+mod cell_head_analysis;
+mod cell_head_codec;
 mod cell_inference;
 mod cell_journal;
 mod cell_journal_codec;
@@ -83,6 +85,12 @@
 pub use cell_head::MAX_CELL_HEAD_PARAMS_V1;
 pub use cell_head::MAX_CELL_HEAD_Q24_V1;
 pub use cell_head::canonical_cell_head_digest_v1;
+pub use cell_head_analysis::CellHeadAnalysisErrorV1;
+pub use cell_head_analysis::CellHeadPairBoundsV1;
+pub use cell_head_analysis::CellHeadRowBoundsV1;
+pub use cell_head_analysis::analyze_cell_head_pair_v1;
+pub use cell_head_codec::CellHeadDecodeErrorV1;
+pub use cell_head_codec::decode_cell_head_canonical_v1;
 pub use cell_inference::CellInferenceReadbackPortV1;
 pub use cell_inference::infer_cell;
 pub use cell_inference::infer_cell_with_clock;
```

### B. intelligence candidate

建议主题：`feat(hepta-intelligence): materialize typed head parameter candidates`。完整暂存以下两个新文件，再仅暂存下方 intelligence/lib.rs hunk：

```text
codex-rs/hepta-intelligence/src/cell_head_candidate.rs
codex-rs/hepta-intelligence/src/cell_head_candidate_tests.rs
```

原 candidate 测试使用 neuron 的 codec/analysis，因此此组须位于 A 之后。

```diff
--- a/codex-rs/hepta-intelligence/src/lib.rs
+++ b/codex-rs/hepta-intelligence/src/lib.rs
@@ -47,6 +47,7 @@
 pub use canonical::validate_current_snapshot;
 
 mod cell_circuit_route;
+mod cell_head_candidate;
 mod evaluated_shadow;
 mod ndu_stochastic_admission;
 mod neuron_observation;
@@ -57,6 +58,12 @@
 pub use cell_circuit_route::CellCircuitDecisionV1;
 pub use cell_circuit_route::CellCircuitRouteErrorV1;
 pub use cell_circuit_route::CellCircuitRoutePolicyV1;
+pub use cell_head_candidate::CellHeadCandidateErrorV1;
+pub use cell_head_candidate::CellHeadCandidateV1;
+pub use cell_head_candidate::CellHeadParameterAddressV1;
+pub use cell_head_candidate::CellHeadParameterEditV1;
+pub use cell_head_candidate::CellHeadRowV1;
+pub use cell_head_candidate::materialize_cell_head_candidate_v1;
 pub use evaluated_shadow::EvaluatedShadowError;
 pub use evaluated_shadow::EvaluatedShadowReceiptV1;
 pub use evaluated_shadow::EvaluatedShadowRequestV1;
```

### C. coordinate 与 evaluation

建议主题：`feat(hepta-intelligence): solve bounded head coordinates and verify row loss`。完整暂存以下三个新文件，再暂存 lib.rs 剩余的 coordinate hunk：

```text
codex-rs/hepta-intelligence/src/cell_head_coordinate.rs
codex-rs/hepta-intelligence/src/cell_head_coordinate_evaluation.rs
codex-rs/hepta-intelligence/src/cell_head_coordinate_tests.rs
```

```diff
--- a/codex-rs/hepta-intelligence/src/lib.rs
+++ b/codex-rs/hepta-intelligence/src/lib.rs
@@ -48,6 +48,7 @@
 
 mod cell_circuit_route;
 mod cell_head_candidate;
+mod cell_head_coordinate;
 mod evaluated_shadow;
 mod ndu_stochastic_admission;
 mod neuron_observation;
@@ -64,6 +65,14 @@
 pub use cell_head_candidate::CellHeadParameterEditV1;
 pub use cell_head_candidate::CellHeadRowV1;
 pub use cell_head_candidate::materialize_cell_head_candidate_v1;
+pub use cell_head_coordinate::CellHeadCoordinateDecisionV1;
+pub use cell_head_coordinate::CellHeadCoordinateDispositionV1;
+pub use cell_head_coordinate::CellHeadCoordinateErrorV1;
+pub use cell_head_coordinate::CellHeadCoordinateLossV1;
+pub use cell_head_coordinate::CellHeadCoordinateProposalV1;
+pub use cell_head_coordinate::CellHeadCoordinateRequestV1;
+pub use cell_head_coordinate::evaluate_cell_head_coordinate_rows_v1;
+pub use cell_head_coordinate::propose_cell_head_coordinate_v1;
 pub use evaluated_shadow::EvaluatedShadowError;
 pub use evaluated_shadow::EvaluatedShadowReceiptV1;
 pub use evaluated_shadow::EvaluatedShadowRequestV1;
```

这些 hunk 从固定 base 与当前实际文件在内存生成；去掉 coordinate 再去掉 candidate 后，已断言精确回到 base。未修改工作树源码，也未暂存。后两组各自引用的 lib.rs 是同一文件，不能在 B 一次 stage 其全部改动。

coordinate 通过 path mod 引用 evaluation，原测试也实际调用它；不建议另把 evaluation 拆成晚于 C 的第四代码提交，否则需改源或临时移除测试。以上三组是静态依赖完整性的结论，未冒称每个中间 commit 都执行过构建。

### D. 研究证据

本目录 manifest、完整 patch、原测试清单、报告和最终 validation 可在代码之后独立提交。SOURCE.patch 描述完整 15 路径，不应称为任一中间 commit 的单独 patch。不要连带 agentd、Worker 或其它阶段文件。最终整树与当前 15 项身份一致时，可绑定 owner 的最终组合树资格；不必虚构三次中间测试。

## 7. 执行边界

本审阅没有提出需改源码的新 blocker。发布使用唯一 build owner 的最终源身份、fmt/fix 状态和完整原日志；若源发生改变，应按真实差异处理。本次新增编译、Rust 测试、allocation probe、模型和 ROG 执行次数均为 0。

## 8. 对 head 更新稳定性推论的独立核对

另行只读核对了 [HEAD_UPDATE_STABILITY_REVIEW.md](../HEAD_UPDATE_STABILITY_REVIEW.md)，最终审阅版本为5925 bytes、SHA256 `b83238f9fb7e07102945595e8531ffd783602366390015e9c9b3515efd5fd821`。其核心源码依据成立：materializer复制完整weights/bias后只改显式地址；coordinate仅接受一个Action weight/bias地址，Value、Uncertainty及其它未选坐标保留；NoSignal/NoChange/SurrogateNotImproved不生成候选。materializer本身支持Value/Uncertainty，不能把coordinate的限制说成整个候选库的限制。

### 8.1 p≥1 的精确条件和源码级见证

在同一数值状态、同一训练rows及固定所选地址下，假定共同域内存在两份合法材料，其参数只在一个held坐标j不同，且每份材料分别具有正确的base digest/generation/合同绑定。若调用方只采用返回候选或保留原参数，则输出j坐标差保持原值。在固定参数最大范数、正权重最大范数，或矩阵最大行和与bias最大范数的max组合下，输入差仅在j上，故输出距离至少等于输入距离。因此任何对该域统一有效的参数Lipschitz上界p必须≥1。

一个未执行的最小源码级见证：取input_width=action_width=1，generation=7，同一cell/encoder，weights均为[0,0,0]，bias=[0,v,0]，两边分别v=0与v=1（全部为Q24 raw整数）。一条训练row取feature=S=2^24、action target=1；分别用各自正确base pin，固定Action(0)/feature0，Q32增量界[-256,256]、输出差预算8。两边均通过全box检查，coordinate的a=b=S²，整数最优step为1；输出weights都为[1,0,0]，Value bias仍分别0和1。输入/输出完整参数距离都为1。原head和候选的Value/Uncertainty均合法。此为基于源码公式的公开推导，没有运行新fixture或测试。

域限制不能省略：“held坐标存在两个合法值”本身不充分，必须在其它坐标与同一状态保持不变的合法截面内允许该差。若域用约束把held与active坐标绑定，或固定全部held坐标并只度量active子空间，应另作分析。也不能固定旧head digest再改参数，把必然拒绝的请求当作有效G输入。NoCandidate不是库已经执行HOLD；p结论对其扩展成保留参数的G时，以调用方确实保持原参数为前提。

这只是p的下界，不是其有限上界，更不是不稳定性或损失不下降的结论。完整空间p<1的严格二维小增益条件不能通用安装在上述保留坐标的路径上。head参数也不是本轮HCSN drive/time/gate/out四类block参数，不能把checkpoint的α/γ直接挪用；没有head/环境反馈时，单纯head参数变化不进入该recurrent state方程。

### 8.2 固定参数差和有限下降

若针对同一个参数空间/范数已经独立获得 `e_(n+1)≤γe_n+αdθ`，0≤γ<1、α≥0，两条运行各自冻结参数，则几何递推正确给出

\[
e_n\le\gamma^n e_0+\alpha\frac{1-\gamma^n}{1-\gamma}d_\theta.
\]

它约束瞬态及limsup；时变外部输入下不保证误差收敛到某个常数。状态范数转换仍需保留相应权重系数。此式不将head与HCSN参数空间混同。

固定action、原始数值features/targets，并且每轮成功evaluate只接受实际非负整数loss严格下降时，每次采用至少下降1，成功采用次数至多L0；若数值参数集合有限，无重复采用路径也至多集合大小减1。generation/digest不是该数值参数集合。源码只返回loss及比较方法，没有实现这个循环采用策略。

严格下降单独保证的是“成功采用次数有限”，不是“调用循环必然停止”。caller若在NoChange或未改善后无限重试，成功采用0次也可能永久运行；整个过程有限终止还需停止规则或有限搜索/重试条件。上述域截面条件与接受次数/循环终止区别已向root提出，并已在其上述最终稿中落实；本审阅再次只读确认对应文字，无剩余阻断项。本审阅未修改其报告或生产源码，也未执行新例子或重跑实验。

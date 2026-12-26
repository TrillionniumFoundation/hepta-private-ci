# 原 MiniLM 资格的范围及 v4 observer 后继

## 结论

本后继保留原 8 个纯 Rust 用例、4 次真实 ORT forward 和 1 个含两份真实 packet 的 ignored Rust 用例。它补上已接受的 v4 observer 原件到资格入口的机械接线。所有新的资格执行结果仍为空；既有安装 H0 只证明离线环境安装，observer 的一次构造也只提供当前已加载文件目录。

“13 项”是历史科学清单的计数：8 个纯用例 + 4 个 forward 调用 + 1 个 Cell 用例。它不是 13 个互相独立的数值测试。原 Owner 命令也合计 13，但分组不同：build 的 Cargo、两个 list、八个 exact 共 11；integration 的一个四-forward Python 命令和一个 ignored Rust exact 共 2。本后继不增加这些命令，不重新下载、安装或训练。

## 固定来源

- 原完整资格 INDEX：3d370fc715ec8c3b34e80e660d33bdf0e197e10e；ENTRY 父 8c4cc937a963989e3c8e3aa8ff7849dfdeb9def2。
- 原科学 INDEX：65b8b62099a644c2040b3a7075100862d0eca23b。
- 八个纯 Rust 测试：d8facb1828e98485b15487842f668840a6183681。
- 真实 Cell 测试：ba5a90f49aa56676b18bf89bd22fb6896394ff1c。
- 原 encoder：4d5bd376f006ffae458822005bc27584421a1874；原 frontend：88b674fb5da2102d04979affca2e7eb6fe9bddd9；四次调用检查：b5a7907964cdbf9f6e1d1b91ba2e928ef8cd67ca。
- 原当前 epoch 资格代码：a5f122db50c4e1baf02d6020aebe4deb3429b7d0；numeric child：afb4b50ee589ef017d40ca4dbe4075b2be43a28c。
- 本次实际安装来源：acba85e37d2cb8586640201db761d0da34d57a50。observer 来源：5197d81f35d2e8c68a3683b350eac77702c4a541。新的 observer 实际 H、MF、结果和候选目录未填。

## 八个纯 Rust 用例

所有名字均在 minilm_text_sequence_v1::tests 命名空间下，原完整 all/ignored list 仍须证明每个 exact 存在且不是 ignored。每例必须实际运行一个测试，不能将空过滤器算通过。

| 原函数名 | 覆盖的具体内容 | 使用的数据 |
|---|---|---|
| minilm_q24_exact_ties_signed_zero_and_subnormal | binary64→Q24 的整数 RNE、正负 ties、signed zero、subnormal、边界 | 构造的浮点字 |
| minilm_q24_nonfinite_range_and_noncanonical_words_reject | 非有限、范围外、非规范 hex 拒绝 | 构造字 |
| minilm_packet_preserves_full384_shared_allocation_and_raw_identity | 完整 384 维、共享 allocation、原始请求身份 | 构造 packet |
| minilm_packet_scope_epoch_request_and_runtime_cannot_be_rebound | request/principal/scope/epoch/generation/runtime 绑定及 expiry | 构造 packet |
| minilm_packet_last_word_mismatch_and_dimension_truncation_reject | 末字或量化字不符、维度截短不能通过 | 构造 packet |
| minilm_packet_token_masks_profile_and_unreturned_forward_reject | token mask、profile、未返回 forward 记录拒绝 | 构造 packet |
| minilm_packet_external_pin_and_extra_field_reject | 外部完整 pin、额外字段约束 | 构造 packet |
| minilm_packet_raw_text_and_source_selection_are_independent_exact_inputs | 原文与 selected source 分别绑定 | 构造 packet |

这些用例没有调用 ORT，也不证明真实模型输出质量。实际代码全文来源和完整名字另存 SOURCE_BINDINGS 与 EXECUTION_PLAN，未改一字。

## 四次真实 forward

固定文本是：

1. The agent will report the result on 2026-12-22.
2. alpha 加空格重复 160 次。

顺序为 text0 legacy、text0 observed、text1 legacy、text1 observed，单次 batch 始终是 1。legacy 与 observed 都调用原 MiniLMEncoder.encode；后者额外填调用方持有的 trace，不替换原数学算子。

原 encoder.py 的 encode 实际执行 normalize_request → tokenizer.encode → 构造三个 int64 输入 → session.run → 取 float32 token 输出 → 原 attention-mask mean pooling → 原 L2 除法。模型输出要求形状为 1×token_count×384。frontend 另要求最终 pooled dtype 为 float64，完整输出 384 个 binary64 原字和 384 个 Q24 整数。两份 packet 合计 768 个 binary64 word 比较及 768 个量化 word。

原 minilm_text_real_checks.py 对第一段文本核日期规范化后的精确字符串；对第二段核实际 token 数等于 128。每段 legacy 返回的全部 384 原字必须与 observed packet 完全相等，不能用容差取代。四次成功 forward 的返回计数必须恰为 4，不额外 warmup。

这里实际测试的是同一数值实现的无 trace/有 trace 两条调用路径在两段固定文本上的一致性，参考并非另一套独立数学实现。数值库、映射库、源、模型及输入都要通过前后完整身份门。

### 不能从该清单推出的结论

- 没有 batch>1，也没有交换两个样本顺序或 batch 切分的对照。
- 同一文本的相邻 legacy/observed 是有限重复对照，不能推广为任意调用历史下的重复稳定性。
- 原代码实际执行 L2 normalization，但没有独立的“范数必须在某容差内等于 1”的断言；epsilon floor 也允许零向量保持零。因此不得宣称本清单认证了所有输入的单位范数。
- masked pooling 和 L2 运算使用实际 NumPy/ORT 路径；逐字一致性不等于跨机器、跨 compiler 或跨数值库的统一 bitwise 保证。
- intra/inter-op 的固定参数不证明整个进程只有一个 OS 线程。
- 没有 held-out 任务质量、训练后风险、语义准确率或真实双输出学习结果。

## 一个真实 Cell exact 用例

完整名字在 EXECUTION_PLAN 中，以 minilm_real::minilm_two_real_packets_use_original_cell_and_single_completion 结尾。它逐份消费刚刚保存的真实 packet 和 invocation 原件，完整核 SHA、长度、形状及 request/runtime/source 绑定后接原 NativeMiniLmTextReaderProviderV1、Reader/Cell/currentness/lease/完成链路。

每份 packet 通过原 Cell 提交一个完成；四种 pre-dispatch 错误拒绝不能花费或调用 driver；重复完成与 reset 后旧 Cell 拒绝也保留原行为。两份合计两次 Reader/Cell commit、两次 driver load/run/unload、两次 validator、两次 reset，且两份 receipt 的 packet SHA 必须与 Python 原件相接。

测试明确使用定值 384 维 head 和 uppercase UTF8 echo fixture driver。它会拒绝错误的 64 维 head，却没有加载经过语义训练的 384 维 causal-value head。完成过程中的成本和初始 budget 也是可审的协议 fixture。原测试输出 trained_head=false、semantic_decoder=false，outer 不允许将其改为 true。

## NDU 与两输出训练的真实接点

当前 bridge 保留完整 384 维编码并进入原 Sequence Reader provider。evaluate_native_current 接收调用者给出的 ContributionSet，在绑定完整 query 与 source/currentness 后委托已有 Native evaluation。它不从文本自动训练或计算这些 continuation contributions。

已有原训练接口报告 TRAINING_INTERFACE_ZH.md（0384b8eaeb1fe3c6e30a050dbadd17374bf306a1）明确区分 memory Router 的 F64 classifier 与 hepta.sequence-reader.head.v1 的 causal Q24 四向量 head。这次并未重新独立审读该历史 trainer；采用的是其已冻结接口结论和本次实际 Rust 接口源码。现没有可在此资格后自动接入的已批准英文 head、384→64 训练投影或语义 completion decoder。

要接真实 NDU forward 初值，当前可复用的边界是已绑定模型/输入/runtime 的完整 384 字 packet 与原 provider；后续仍须指定可观察目标、数值单位、head 参数化、完整贡献来源、失败 law 和任务 driver。要接两输出联合训练，还必须定义两侧联合状态及目标/共享预算如何从这些输入产生，并保存训练后原件。此包没有凭 fixture 补造这些对象，也没有把 PEN 的另一个已验证状态接口视为文本任务已训练。

## 失败与数值 epoch

原 legacy encode 的失败可能发生在 forward 前或内，故记录有界但未知的 0..1 forward 前缀；observed 路径保留精确的阶段计数。本后继不把未知前缀置零。原 Owner 对每个真实命令必须 wait、双 EOF、ECHILD、原进程组消失及恢复 subreaper；任何 Owner 关闭失败会否决本阶段，即使 Rust assertion 已通过。

observer 的候选目录只包含实际观察到的加载集合。资格进程仍在导入前逐个全文核准候选目录，在四次 forward 前后重查实际 Python 模块、映射库和文件。新的懒加载库若不在原批准目录，必须失败并保留原件，不能自行扩大来源或重放 forward。

本次只有源码、精确差分和源级字段核查；无候选执行、无宿主/网络/安装、无实际资格通过声明。

# Batch 09：Prompt / Provider / Intuition / NDU 与 OPE 的真实实现边界

## 1. 结论与审计身份

这批读到了若干真实算法和真正的主机接口：有限候选策略选择、Q32 的 IPS / SNIPS / DR / ESS、有限轨迹的 PDIS 与反向 DR、上下文实际字节的 tokenizer 调用、App Server 对文本 turn 的观测与恢复。它们能成为后续训练和评估基础设施。当前这些代码不能单独提供“全模态 encoder 初值 → NDU 动态控制 → 多输出组合最优生成”的闭合实现。

核心区别在于谁产生科学对象。NDU 良定性模块校验外部提交的假设字段，收敛模块校验外部提交的数值和证据摘要；本批没有发现它们求解 SDE / BSDE、生成 Lipschitz 或稳定性证明、运行 HJB 求解器，或学习输入到输出过程的状态转移。真实 OPE 算法确实计算估计量，但它依赖外部提供的 logging propensity、模型预测、完整性和独立性前提。Context Compiler 实际选取并绑定待发送的输入上下文，不能将这一输入组合直接称为输出生成过程的最优组合。

冻结源码 commit：`9b849ab60cb26677831b3fcac409317093e9585e`。冻结树：`87bc796d1993c52fb13ebd1a45edd7b0cc446af2`。本批完整读取 48 个互不重复文件，19,073 行，706,046 bytes；其中 44 个实现文件、4 个独立测试文件。继承的 398 条覆盖逐条核对同一冻结树的 blob 与长度，累计为 446 条。继承覆盖 blob：`8b5f28c66c9b21cb83168f010d86c6982f08a7cc`；完整树清单 blob：`dd2065c4d76fe919e0f649046336ae1fd76b380a`。

本批执行范围只有只读源文件取回、全文阅读、局部静态提案、stdlib 字节身份 / JSON / 差分元数据，以及不可变 Git blob 创建与全文等值回读。没有仓库代码 import、AST、Rust 编译或测试、科学计算、H / Colab / Kaggle 作业，没有修改 ref。新增测试源是尚未执行的建议，绝不计为测试通过。此前冻结 Torch 科学包没有改动。

## 2. 覆盖新增及继承

| crate | 本批实现 / 测试 | 累计实现全文覆盖 | 当前范围的意义 |
|---|---:|---:|---|
| hepta-intelligence | 8 / 0 | 23 / 23 | 实际资格验证、shadow append、outcome / credit、prompt 物化与 delivery 编排 |
| hepta-intuition | 7 / 0 | 7 / 8 | V1 到 V4 决策逻辑及运行身份；剩余一个实现继续跟进 |
| hepta-context-compiler | 8 / 1 | 8 / 8 | legacy 与 V2 编译、规范序列化、最终 provider 请求绑定 |
| hepta-codex-adapter | 6 / 0 | 6 / 6 | 文本 HMI、App Server 观测 / 恢复及接口契约 |
| hepta-intelligence-eval | 11 / 3 | 11 / 29 | NDU 证据门、OPE、顺序估计、风险预算、真实 host runner 接口 |
| hepta-learning-ledger | 4 / 0 | 6 / 25 | 因果记录形状、dataset projection、retrieval assignment 与真实 shadow append |

分类计数在同一冻结树上从 prior 398 的已固定分类增量继承；没有重新伪造丢失的早期分类 inventory。新文件分类简单且明确：本批四个独立 `*_tests.rs` 属测试，其余四十四个属于实现。之前已读的相同源码不重复计数。

累计之后尚未全文读完的 Hepta 分类为：实现 538，测试或测试支持 583，构建 / 接口定义 96，文档 / 许可 50，示例 24，其它数据 75，fixture 或已存输出 43，路径标注 generated 3。这个剩余量是审计债务，不能用已读 crate 的完成状态替代全仓完成。

逐文件全文读取 chunk、Git blob、SHA256、字节数、行数及语义结论分别保存在 `READ_NOTES.json` 和 `SOURCE_IDENTITIES.json`。全部累计路径、剩余分类及按 crate 计数在 `CURRENT_COVERAGE.json`。

## 3. 与原始研究目标最直接的科学差距

### 3.1 NDU 良定性与收敛目前是证据消费端

[ndu_well_posedness.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-intelligence-eval/src/ndu_well_posedness.rs) 要求 Generator / Evaluator 身份及独立性相关资格，检查 objective / domain / artifact / 时间等绑定，并要求六类 externally supplied 假设为真：平方可积、系数边界、Lipschitz、单调性、终端 Lipschitz、solver stability。还检查提交的 martingale absolute mean 小于固定 Q32 阈值约 0.02，及非零 support 等条件。

这些是有用的拒绝条件。但字段为 true 并不推导相应数学命题；一个无条件样本均值门槛也不能单独替代给定 filtration 的条件鞅性质。模块没有提取待证明模型的系数并计算其上界，没有构造条件期望估计器，也没有证明当前 encoder / policy / dynamics 属于声明的函数类。

[ndu_convergence.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-intelligence-eval/src/ndu_convergence.rs) 检查给定迭代次数不超过 64、给定 residual 不超过 2^-20、给定谱半径上置信界低于 0.95、守恒误差不超过一个 raw Q32 单位，以及 perturbation / stability 等绑定。这里没有实际迭代、Jacobian 计算、谱半径估计或置信界构造。两个独立测试文件使用输入 fixture 验证接受 / 拒绝形状，静态阅读不构成定理或数值实验。

原目标仍需要一个明确的 producer：从版本固定的状态转移、价值函数与可行控制集合得到假设常数、残差定义和数值误差证据，再与这两个消费门绑定。连续策略、离散化网格、优化器迭代、观测统计和输出模型不得只通过同名 digest 被视为同一个对象；需显式保持模型参数、数据、profile 与实际执行的对应关系。是否满足这些条件由 ROOT 的独立科学结果决定，本批不代填。

### 3.2 真正实现的 OPE 可用于基线比较，但有适用条件

[ope.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-intelligence-eval/src/ope.rs) 真正计算 IPS、SNIPS、doubly robust 及 ESS。实现采用确定性 Q32 舍入，约束数据规模与动作数，检查 propensity 支持、数值范围与重要性比值上限，并用较宽整数处理 ESS。它处理的是已经给定的 decision rows，不训练行为策略、不估计 logging propensity、不训练 outcome model，也不从原始模态数据产生 reward。

[ope_confidence.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-intelligence-eval/src/ope_confidence.rs) 真正计算预注册的一次性 holdout cluster Hoeffding 区间：至少两簇、family alpha 上限、预注册比较数上限、所有动作的重要性权重包络检查，使用 cluster size 平方和、向外整数平方根和固定舍入余量。SNIPS 分母下界不足时返回宽区间。该代码并不自动验证 cluster 独立性、policy 在 holdout 之前固定、outcome model 的独立训练或未来状态下仍成立的权重包络。也不能把这一个固定评估计划直接改称任意停止规则有效的 sequential inference。

[sequential.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-intelligence-eval/src/sequential.rs) 与 model / step 文件确实实现有限 horizon 的 PDIS 和反向 DR。限制 horizon 1–128、最多 4,096 条轨迹 / 65,536 步，验证历史链和 terminal，拒绝缺失或删失结果，检查累计权重及 longitudinal ESS。Q(history, action) 仍是外部输入，V 是该 Q 对目标策略的加权值；这些文件没有拟合 nuisance model，也未生成区间。

因此可以复用这部分做“固定候选策略与基线”的受控比较；不能把估计量代码存在、一个高 ESS 或一个 accepted receipt 当作全局 NDU 最优性及跨模态生成质量的证明。

### 3.3 风险预算、角色及 selection 有真实状态逻辑

[risk_budget.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-intelligence-eval/src/risk_budget.rs) 通过 CAS 验证一次只追加一项、禁止无变化提交、维护同一历史和 fence，并使 alpha ppm 总量受限。[metric_roles.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-intelligence-eval/src/metric_roles.rs) 区分预注册 primary improvement、non-inferiority 与 absolute constraints，按宽整数比较，不把不同指标都混成一个收益。

[self_evolution_selection.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-intelligence-eval/src/self_evolution_selection.rs) 绑定 ledger dataset、资格与多个角色，构建不透明 selector token，最终使用时重新核对当前 trust / 时间；rollback 需要新的 generation 和独立 Evaluator。这是实际选择与激活资格边界，仍不是模型 trainer 或 provider executor。

[artifact_product_runner.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-intelligence-eval/src/artifact_product_runner.rs) 借用不可变 candidate / baseline artifact bytes，将其绑定到 plan、runtime 和 adapter，在 holdout 状态被实际认领后调用 host 提供的执行接口，并检查返回身份。重试允许相同计划再次调用 host，不应声称 exactly-once 模型执行。其测试确有持久化 CAS / 恢复夹具，但 artifact 是字符串、OPE row 是合成值；本批没有执行它们。

## 4. 默认应用链、Prompt Portfolio 与 Provider 的真实关系

### 4.1 Intuition 控制的是有限候选选择

[lib.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-intuition/src/lib.rs) 的 legacy 决策按既给 utility、confidence 与 ID 排序，再应用 confidence gate；不是从文本 / 音频 / 图像 / 视频产生 utility 的网络。calibrated 路径逐步过滤 legal / veto、OOD、confidence，再选择确定性最大项或使用 host 提供的 draw 采样已给分布。高风险控制走 slow path；它没有自带 RNG 生产者或可训练 scorer。

[qualified.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-intuition/src/qualified.rs) 绑定模型、schema、scorer、calibration、OOD 数据集、阈值、风险类别及 generation；[production.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-intuition/src/production.rs) 将候选身份、score 内容与 assignment / RNG 的 owner commitment 分开，保留原风险分类。[intuition_qualification_v3.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-intelligence/src/intuition_qualification_v3.rs) 则在消费时重新验证三角色原始签名材料及当前 trust / 时间，然后调用 V4 决策。

这证明“分数和随机选择有明确绑定并被消费”，不能证明分数是由模态 encoder、全局 NDU critic 或最优控制求解器产生。剩余一个 Intuition 实现文件继续审阅，不在本批用推断补全。

### 4.2 Shadow、outcome 与 credit 有实际 ledger append

[evaluated_shadow.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-intelligence/src/evaluated_shadow.rs) 校验资格、dataset manifest、当前 Evaluator 的 candidate artifact 及 Generator 的 decision 绑定，通过 host 提供的前置端口后由实际 LedgerWriter append。它加入 abstain / slowpath，限制候选数。candidate completeness 仍是相对声明生成器的集合完整性，不自动证明开放世界全部可行动作已列举。

[outcome_credit_v2.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-intelligence/src/outcome_credit_v2.rs) 先持久化 outcome、再持久化 credit；第二步失败时保留已落盘 outcome 回执，精确重试通过 reconciliation 补齐，不重新 dispatch。reward 观察与 credit 数值仍由外部提供。ledger causal_v2 校验 pending / censored / terminal 和 credit 守恒，守恒等式自身不是因果识别证明。

[dataset_receipt_v3.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-learning-ledger/src/dataset_receipt_v3.rs) 对 authoritative ledger projection 重新冻结并比较完整 manifest；retrieval_assignment 要求 delivered 是 selected 子集，exposure 与非空 delivery / digest 相符，默认无 exposure。这些有利于未来实验可追溯，但尚不产生原始模态样本与模型训练目标。

### 4.3 Prompt Portfolio 是上下文组合，必须与输出组合区分

[prompt_pipeline.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-intelligence/src/prompt_pipeline.rs) 的真实路径从 durable registry 重新 exercise / dereference prompt，把 selected portfolio 放进 mandatory 约束，对实际内容调用 tokenizer，并检查此前成本。delivery 时再次 exercise 和物化，要求字节相等，核对 serialization 中的顺序、完整 framing tokenization 和 admission successor。

[vertical.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-intelligence/src/vertical.rs) 从 objective、cognitive/context 记录构造贡献，并聚合给定 utility、risk、resource 以及 max uncertainty，产生只读 advisory plan。这里没有模态 decoder、输出流调度或在线环境动态。

[Context V2](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-context-compiler/src/v2.rs) 的 optional packing 是 expected_value / token 的贪心算法，先保留全部 trusted instruction、schema 与 mandatory group，再择优装入其余项，最后按规定角色 / ID 放置。它不是带互补性、冗余和交互收益的全局 knapsack 最优求解；expected_value 也是 caller 输入。最终 framing 使 token 超预算时直接失败，没有再优化或自动缩减过程。

应保留这一模块作为已获资格的输入上下文控制层。原目标需要另外定义输出动作：例如何时给哪个 decoder 分配计算、生成多少片段、暂停 / 回退 / 终止，动作对状态和价值的影响，以及跨模态语义一致性和预算的可验证约束。具体新的最优化实现不由本批静态代码阅读推定已经完成。

### 4.4 字节身份、tokenization、终态证据各有不同职责

V2 编译限制候选 / group / 字节 / token 数，调用实际 tokenizer 得到不可随意构造的 receipt，验证 admission 的同域、同 verifier、时间 / epoch 单调及撤销不复活。规范 serialization 检查 exact selected item 的角色与 content bytes，再对包含 framing 的最终 payload 计量。合法的模型 profile 和 host tokenizer / serializer 实现仍需由调用方真实提供。

[provider_request.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-context-compiler/src/provider_request.rs) 更进一步绑定最终请求：provider / model / tokenizer version 与二进制、词表、normalization 身份，final wire bytes 及其 digest、segmented coverage、canonical coverage 和 semantic request 身份。segment map 检查全范围连续覆盖及 selected ID 的唯一对应；其中“原内容如何变成 JSON 编码或其它 wire 片段”的语义仍由 host formatter 实现。摘要和连续覆盖不能自行解释编码语义。

这一层的 `prepare_provider_bound_delivery_v2` 合并上下文 preparation、最终请求 proof 和 current successor；在该函数内没有把 final tokenizer 的 provider / model 逐项对照 model profile，也没有把 final token_count 再与 profile context limit 比较。这是需继续追 Core / Agentd 实际 consumer 的边界记录，**不据此宣称整个默认调用链缺少检查**。

同样，`ProviderBoundDeliveryReceiptV2::observe_record` 接受调用方传入的 terminal enum 与非零证据 digest，并验证记录绑定 / 时间。它不同于 V2 的 `ContextDeliveryReceiptV2` 路径，后者要求已验证 ProviderInvocationReceipt 和独立 delivery verifier。必须继续查真实调用者如何取得 terminal evidence，不能只看 receipt 存在就称实际 provider 完成。

### 4.5 Codex Adapter 读到真实文本执行观测，但无四模态 codec

[hepta-codex-adapter/lib.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-codex-adapter/src/lib.rs) 将 admission 视为尚不确定；最终完成需要 RemoteAppServerObserved 提供的实际 connection / version / home / thread / turn 身份。恢复可使用新的 connection，但仍需同 home、version、thread、session，唯一匹配的 client ID 与原始输入。safe pre-admission overload 与已不确定的内部失败采用不同 disposition。

HMI 从现有线程 connect / resume，要求非 ephemeral 与同一 session 身份，输入是有界 text。request ID 绑定 principal / device / logical session，用户消息观测才能绑定 turn；输出事件有代次和 session 检查，断开或不确定状态会停止输出。取消处理覆盖排队、已有 turn 以及迟到 admission。这里实际读到的是文本请求与文本事件；没有音频 codec、图像视觉 encoder、视频帧 / 时间编码或对应输出 decoder。

adapter 的旧 prompt helper 仍接受 caller 的 terminal 描述，不能替代当前 provider evidence 路径。真正调用 `turn/start`、物化最终 provider request 并提供具体模型身份的 owner 需要在 Agentd / Core 剩余文件继续核对；本批不把 trait 声明当作默认实例已构造。

## 5. 一处具体静态修复提案

本批发现的窄问题在 `record_canonical_serialization_v2` 原 358–410 行：先将原始 realization vector collect 成 BTreeMap，然后仅比较去重之后的 map 长度与 selected 数，接着按 selected ID 重排，再进入已存在的规范 `record_serialization`。这改变了原始集合的含义：重复项在进入规范 validator 之前已被覆盖。

现有 `v2::validate_realizations` 原 2202–2251 行已有完整规范：原始数量必须完全一致、逐项字节限制和 aggregate 限制、重复 ID 拒绝、每个 selected item 的 role / content 匹配以及没有多余项。提案直接复用这个 validator，再构造 canonical payload，避免维持第二套容易偏离的前置规则。

提案共三个文件、三个 hunk：

1. canonical 入口先验证 compiled，再调用同一个 realization validator；删除它自己的 map normalization / clone 重排。
2. validator 仅提升到 `pub(crate)`，供本 crate 的 sibling module 复用，不新增外部 API。
3. 增加一个未执行的普通契约测试源：对原始 realization 集合的额外重复项要求规范 set mismatch，并确认 tokenizer 未被调用。现有合法重排序测试仍应保持其语义。

产物：`CANONICAL_REALIZATION_VALIDATION_PROPOSAL.patch`、`proposal/` 中三个完整修改后文件、`PROPOSAL_SOURCE_IDENTITIES.json`。这是静态修复提案；未改当前 main、未移任何 ref、未执行 Rust 测试或进行行为重现。可观察的错误类型会从部分场景的 SelectedSetMismatch 改成 Context 包装的规范 error，交由 ROOT 在真实修复分支考虑兼容性和执行有意义的验证。本提案不涉及冻结 Torch 方法、预算或数值后端。

## 6. 接下来应关闭的实际接口

| 尚待核实或实现 | 本批明确已有 | 下一步可判定的闭合标准 |
|---|---|---|
| NDU 假设与数值证据 producer | 消费和绑定已有 | 从确切模型 / 数据 / solver 运行构造所需常数与统计证据，绑定实际输出，不能人工填 true |
| 多模态状态到控制 / 输出 | 文本 HMI、有限动作决策、context packing | 四模态 encoder 的真实 bytes / sequence producer 接到 Q24 / neuron，再有实际 decoder 与可微或受约束控制 |
| 训练与评价同一策略 | artifact bytes / plan / runner 身份及 OPE 算法 | 训练后权重回写、加载与 evaluation / inference 使用同一 frozen artifact；对 holdout 与 nuisance training 作明确定义 |
| 最终 request 的真实默认消费者 | exact-byte proof 与 tokenization 接口 | Core / Agentd 实例化真实 tokenizer、profile budget 检查、provider / model 一致性与真实终态来源 |
| 可执行 HIA 角色 | 本批已有 typed objective / prompt / policy 的消费边界 | 继续把语言表达与真实 runtime / gradient / solver producer 对齐；本批未新增 HIA 编译器审阅，不宣称其能解决数学缺口 |
| 全仓审计 | 累计 446 路径，多个 crate 实现已读完 | 继续逐批全文审阅剩余实现、必要测试与构建入口；每条覆盖绑定固定 blob，避免用目录扫描替代全文审计 |

## 7. 校验、历史与交付

已全文阅读的元数据 helper 只使用 collections / difflib / hashlib / json / pathlib。正常调用 `3809ea` exit 0，766 项检查通过，确认 48 个原 blob、全部长度 / SHA256 / 行数、398 个继承身份、没有路径重合、44 / 4 分类、446 总数以及提案精确三文件三 hunk。这个结果是元数据验证，不是 Rust / 科学验证。

保留的过程异常：最初第 25 个 source fetch（hmi.rs）失败，错误位置被记录，后续只读重取正常，全部 48 源文件经 `8bc0c2` 身份核对；原错误响应正文未留存，日志明确注明。一次 OPE 合并读取输出被上下文截断，未据此计全文，随后完整分块重新读取。一次 adding-notes / read-selection 的 functions 调用在 dispatch 前中止，恢复后核对 notes 数量再补记。evaluated_shadow / vertical 的一次外层输出截断通过缺失范围重读补全。所有这些都不是科学任务失败，也没有被删除或当作正常实验结果。

18 文件进度 blob：`e1d368fad637a5726d12c05e8379c52a4d7582fd`；39 文件进度 blob：`85699e398f7dc150c6395fbb3f8327cfeef0a794`；selection blob：`3b51ec80b416778d43e82838634d18d8e5c5e35d`。最终 DELIVERY 会列每一项 payload 的不可变 Git blob、SHA256、字节数和完整回读结果。各项源码身份及全文笔记与本报告一起交付，不用报告篇幅代替覆盖证据。

本批成果是源码实质审计、一个具体修复提案及可继承覆盖；研究结论和所有 blocker 是否闭合仍按真实证明 / 推导 / 实验 / 默认运行链分别判断。没有编造持续时长、GPU 使用、实验成绩或“全仓完成”。

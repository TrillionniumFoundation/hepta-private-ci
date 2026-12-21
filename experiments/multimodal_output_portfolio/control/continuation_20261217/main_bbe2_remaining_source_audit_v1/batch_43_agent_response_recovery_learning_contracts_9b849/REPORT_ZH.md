# B43 全文语义审计：真实 agent/response 消费者、恢复副本与学习合同

## 交付结论

本批完成固定 main `9b849ab60cb26677831b3fcac409317093e9585e` 上 50 个未读文件：499,673 B、12,705 行。111 个完整可见段覆盖每个文件的 1..EOF；四个显示截断尝试保留零信用，分别由新段 b43r112–115 完整替代。没有用 fetch 成功、摘要或元数据代替语义阅读。

发现一处可直接定位到真实消费者的普通错误清理遗漏，已准备最小源 postimage；另一项是 F42-03 的文档延续，修正公开 V2 与内部 V3 被混写的状态，并补齐 B42 文档提案残留的一句话。其余事件交错、容量串行和 transport 诊断观察保持明确未确认状态。没有执行旧缺陷复现、项目测试或模型实验。

## 1. 版本、覆盖和证据身份

固定源 tree 为 `87bc796d1993c52fb13ebd1a45edd7b0cc446af2`，包含 12,636 个 blob 路径。前置 B42 候选 COVERAGE 为 `ec29fa4ac7dc1fcf877aeb46f05b678d7bc9e098`；其 2,093 路径与本批 50 路径精确不交，得到 2,143 候选路径，剩余 10,493 个原树路径。

ROOT 最新正式接收仍为 B36：固定树 1,793、DD25 snapshot 1,795，ROOT_REVIEW `ae801034864bc22fbda509ac240188d6e87338ab`。B37–B43 的 350 条固定路径是待 ROOT 接收的增量。DD25 只迁移同 blob 的 348 条；两条已变化的旧 prompt tests 不自动继承，DD25 候选也为 2,143。没有迁移到后来观察到的 7e606 main。

本批 23 implementation、9 tests/test support、18 documentation 是逐路径原有分类词表下的本批说明。继承的 25 条原 classifier 未决路径仍未猜测归类；精确路径并集不依赖这项分类未决。Hepta 剩余 172 条非本批路径，类别总数继续保留旧 partial/unallocated 边界。

另一个可复算的范围事实：固定树中所有以 codex-rs/hepta- 开头且以 .rs 结尾的 1,535 个路径，均已在当前候选并集中。该断言只表示候选静态全文路径覆盖，仍待 ROOT 对后继批次接收；它不等于全仓完成、测试通过、生产接通或模型能力闭合。见 HEPTA_RS_PATH_BOUNDARY.json。

## 2. F43-01：新 recovery file 的错误清理责任登记过晚

原 state/src/sqlite_recovery_image.rs（Git `fdbc37d391ed5b6d7568e44ee66291ec1969cd66`）125–158 行先创建文件，再写入和 fsync，之后才把该路径加入 created。如果普通写入或同步返回错误，当前新文件未进入逆序清理清单；此前已完成的文件才被清理。这是可由控制流确认的错误原子性缺口，不需要运行破坏性情景。

实际 consumer hepta-memory/src/cognitive_store_recovery.rs（`f246bcc9df6cf2beeeace5f0f332d68018e75c71`）163–164 行在 materialize 失败时提前返回。它后面 273–300 行的 candidate reconciliation 覆盖更晚的验证/激活失败，不能替代此次提前路径的清理。

最小提案只将清理登记放到成功 create_new 后、write/sync 前，保留所有文件权限、exclusive creation、retained descriptor、资源上限、current-cut、authority、lease/fence 和 UNKNOWN 条件。source postimage 是 `61b3a82f68978c279387f10f38f9ebd62bad3861`。清理仍是 best effort，不宣称掉电或 remove_file 失败也能无遗留。完整差分、pre/post SHA 与 gate/普通回归设计在本包；尚未应用或运行。

## 3. F43-02：沿 F42-03 继续对齐 evaluation 文档

hepta-intelligence-eval/EVIDENCE_ADMISSION.md 19 行称 V2、V3 都是内部 primitive。已核固定 src/lib.rs 197 行 public V2 和 391 行 pub(crate) V3，以及 Agentd intelligence_evaluation.rs 124–130 行对 supplied signed V2 bundle 的实际调用。ProductRunner 从 sealed estimator receipts 构造统计量，与此消费者并非同一绑定强度。

本包纠正文档，同时补齐 B42 已冻结 NATIVE_MAPPING 提案漏改的一句 crate-internal。B42 原件不覆盖，addendum 显式绑定旧/new proposal。该项是同一事实的文档延续，不能另算一个新运行时错误。没有改变 verifier、身份、权限或统计门；public export 也不代表可以越过 normative product contract。

## 4. 与全模态 NDU 训练/推理目标直接相关的结论

本批确实读到实际文字 queue、model-visible trace、AgentControl、response/code-mode adapter、SQLite recovery 与 durable-learning 文件消费者。与此同时，media URL、preview 标签、RolloutItem、Typed numeric profile 或 signed learning record 都不能证明新 encoder 执行、数值参数更新或真实 neural checkpoint 冷加载。

特别要保留三组区别：

- Durable roundtrip 的 native worker/文件读写是具体集成 fixture；它训练和加载的是合成事实排序策略，文档不声称 NDU/真实任务效用。
- CellSplit migration/production adapter 有结构、资源与 owner 合同；仓内默认没有全部真实外部 owner 接线。
- Compiled-use 只有 deny-all proposal 与进程内队列；没有机器码、OS shared-memory adapter 或真实 effect。HIA 后端能力应按具体 tensor/整数/梯度/utility 运算的实际实现和执行证据判断。

TRAINING_CONSUMER_CHAIN_ZH.md 给出逐环节映射，避免将数据结构、协议接入和科学模型混为一体。本批没有生成新的 NDU 分数、梯度、参数或训练完成记录。

## 5. 有限观察与没有取得的证据

agent begin/end 与 recipient model-input 的交错需要继续确认正常 dispatcher 顺序；execution limiter 的 check 与 guard increment 是否被上游串行保护也仍未证明。这两项只列观察，不作缺陷结论，不写并发/网络复现。HTTP stream 的失败序号可能改变诊断，但仍返回 Err，不是静默成功。

没有把旧文档的未执行当作后来 ROOT gate 的状态；也没有拿后来 gate 反写原快照。真实测试、科学任务与 Git ref 写入都仍由 ROOT 统一执行。本批只进行了静态源码、普通元数据以及 immutable Git 正文保全。

## 6. 下一固定批次

B44 已固定 50 个未读路径、906,192 B：32 份 shared encoder、HNMF、NDU/FBSDE、plasticity/learning/readiness 原文，加 18 个 rollout/thread-store 的实际 model-context 与持久化消费者源码/测试。应优先核理论声明与已读实现的对应关系、真实模型权重与 conversation state 的区别。没有为这些下一路径预记语义信用。

完整源身份、read ledger、四个拒绝尝试、补段、逐文件摘要、精确并集、同 blob 转移、patch 和 gate 全部单独保存；ROOT 正式接收前不把 2,143 写成正式完成数。

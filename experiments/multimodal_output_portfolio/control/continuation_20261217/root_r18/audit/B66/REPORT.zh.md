# B66：固定提交下的 50 份项目状态与实现契约完整审阅

## 结论与范围

本轮完整语义审阅了 ROOT 批准的 50 份文件：984,005 字节、21,809 行、50 个唯一 Git blob。源码基准为提交 `9b849ab60cb26677831b3fcac409317093e9585e`、根树 `87bc796d1993c52fb13ebd1a45edd7b0cc446af2`。范围 manifest 为 `85dfccd1b7a7324156c05b354db630644b11cf6b`。

这是一轮项目文档、注册契约与实现映射审阅，不是又一次全仓完成声明，也不是原生测试结果。50 个路径与原正式 3,193 路径索引以及 B65 50-file 范围均无重叠。新正式覆盖暂记 **0**，由 ROOT 完整接收并接受后决定。没有 H 调用、原生构建/测试、科学运行、分支更新或提交。

审阅确认了四项文档/身份问题，另有一项措辞澄清。最直接的资格阻断是：279 条 `sourceObjects` 中有 34 条与固定树不符，涉及 12 份实现映射。旧映射不能作为当前候选的精确源码证据。另有 60 个操作级 `sourceBlob` 中 40 个已过时，分布于 4 份映射；这些映射使用默认 `path_only` 模式，该字段本身不被操作级验证器强制核验，但并不免除独立的 `sourceObjects` 当前性检查。

## 阅读和验证方法

全部 50 源文件均正常获取全文，逐一验证 Git blob、SHA-256、字节数及固定树中的直接父目录条目；每文件完整范围和语义判断保存在 readset。JSON 的部分大文件以完整 JSON 值分组显示，省略的只有格式空白，所有字段、操作、数组项和状态都实际阅读。记录区分这种显示方式，不把哈希或关键字搜索当成语义阅读。

固定根树、docs 各层树、24 个直接父树及 31 个相关源码子树均有正常 Git 元数据证据。源码子树证据保留全部路径、mode、type、SHA 和 size，仅去掉非身份信息的 API URL。树元数据本身没有获得任何语义覆盖。

对既有 `scripts/hepta-implementation-maps.py` 只作必要的局部依赖阅读，固定 blob 为 `014dba8dba70170d677bcb563f2dcae554b1e7a3`，完整已取回但不算新的整文件审计。关键规则：

- 364–369 行：`current_source_objects` 对相关路径取被测 HEAD 的实际 Git 对象。
- 1408、1422–1436 行：默认 `path_only`；只有 `exact_blob` 模式逐操作检查 `sourceBlob`。
- 1504–1531 行：qualification 对 `sourceObjects` 作当前完整列表的精确比较；过时则报 `stale source objects`。
- 264–305 行：历史 sourceBase 与当前 observedAtHead 的含义有明确模式约束；历史集成 provenance 不是当前 path pin 的替代品。

正常保存的独立 JS 校验器执行了 **613 项断言，全部通过**。这里“通过”指范围、身份、完整阅读区间、树对应、比较总数和派生状态一致性，不是说旧 pin 全部正确，也不是说 Python/Rust qualification 已运行。另完成 205 个合同、58 个关键协议的结构核对：协议/字段无重复、关键字段拒绝未知项、引用合同存在、可变长字段有界、所查协议 authority 均为 false。learning.plasticity 的 CURRENT_STATE 七项投影核对与实现映射一致。

## 四项确定问题和一项澄清

### DOC-02：Cognitive Store 的旧恢复说明仍声称 writer recovery 未实现

`docs/modules/cognitive.store/PRODUCTION_CLOSURE.md`（`eb7f395ec724d50ad428e7e761a1957e6accaa9a`）80–91 行说 `open_with_recovery` 仍返回 Unavailable，等待 descriptor-backed SQLite VFS、非重连连接和 writer fence。

同树 `TECHNICAL.md`（`df2b85789980b950511d8d7ac3ff56403095fe79`）61–66、204–206 行则描述已经有 retained FD、独占/共享 fence、有界 DB/WAL/journal 复制、current-cut 比较、SQLite 完整性与 checkpoint、外部生产 authority 和原子 generation 发布；实现映射亦记录该源级实现。

这是当前说明之间的可复核矛盾。建议将旧 PRODUCTION_CLOSURE 明确归档/限于旧版本，或更新为当前契约。独立 current-cut witness、真实外部 authority 和目标主机故障验证仍不能省略。此项不宣称原生恢复已通过。

### DOC-03：四份映射保留 40 个未受当前模式核验的旧操作 pin

涉及 cognitive.read、utility.ndu、learning.artifacts、learning.ledger。完整逐操作 old/current 对照在 findings 和 verifier result 中。

例如 cognitive.read 的两个 authoritative 操作仍指 `7b84d401…`，固定树实际为 `b188a755…`；final_use_revalidate 仍指 `494043d2…`，实际为 `3fc00b99…`。cognitive.read TECHNICAL 第 39 行关于每个操作绑定当前 HEAD 的说明因此过强。NDU 的 projection/protocol/conversion、artifact 的 owner/storage/selection、ledger 的 writer/witness/run-start 也有同类旧标识。

全部相关映射都是默认 path_only。准确影响是文档导航/身份语义误导，不是绕过 qualification：另外的 current sourceObjects 规则依然存在。建议经实际源码审阅后刷新或删除旧操作字段，并说明当前模式到底验证哪些字段；不能靠切换模式或降低整体当前性检查来“修复”。

### DOC-04：Supervisor 当前恢复 runbook 与签名恢复契约不一致

`RECOVERY_AND_QUALIFICATION.md`（`a880558016f4b937b9db3dadf98124339dc05e59`）49–98 行说当前唯一终结动作是 fence 后 abort，并给旧 inspect/abort sidecar 流程。

`TECHNICAL.md`（`d94806d04f81f8ebc52b5ce7226b3f95a198bf7e`）177 行以及实现映射（`9418030ad0f87042aba3269f80ea4a60f15e0cb6`）295–326 行则有独立签名 committed/rolled_back 决策，要求绑定 grant、intent、transaction、真实 release bytes、当前 lifecycle、authority epoch 和再校验 Fleet frontier。

不能从“进程正在目标版本运行”推断成功，这一点两者一致；过时的是未标明版本的“当前只有 abort”流程。应明确旧兼容 profile，或按当前独立签名流程更新运行手册；本轮未执行任何 recovery 命令，也没有推断安全绕过。

### DOC-05：12 份当前 sourceObjects 映射有 34 条漂移

按固定树逐条核对所得分布：

| 映射 | 不匹配条数 |
|---|---:|
| cognitive.read | 1 |
| cognitive.store | 3 |
| memory.retrieval | 3 |
| knowledge.graph | 4 |
| runtime.agentd | 1 |
| runtime.codex | 1 |
| neuron.runtime | 4 |
| utility.ndu | 1 |
| learning.plasticity | 7 |
| learning.eval | 5 |
| learning.artifacts | 3 |
| learning.ledger | 1 |
| 合计 | 34 |

这些差异包括 package 根树，也包括实际源文件和测试。它们不自动等于运行时 bug；它们确定地使声明的当前对象列表不同于固定树。当既有 qualification 运行到该比较时，应拒绝这些 tuple。建议在最终候选冻结并审阅对应源变化后重生成，再运行原验证器；本轮不伪称该 Python 命令已经失败或通过。

### DOC-01：自评估措辞只作澄清

DEVELOPMENT 第 571 行允许 self-evaluate，而 ARCHITECTURE 第 40 行禁止 adaptive module self-evaluate。结合 learning.eval 的独立角色、fenced holdout、signed qualification，以及 plasticity 的 generator/evaluator/controller 分离，合理边界是：内部诊断/测试可以自评，正式独立评估、接收和选择仍需独立角色。建议把 DEVELOPMENT 用语明确成 diagnostic self-evaluation。这不是已确认的运行时授权缺陷。

## 对全模态 NDU 训练/推理目标的实际含义

### 已具备的工程承载能力

这些文档指向了真实的有限工程模块：有界 Neuron 状态/稀疏 journal/外部 witness；持久 inference 请求、slot、dispatch 与 terminal observation；冻结目标/硬约束及有限候选 utility/Pareto 评估；条件矩协方差回归与坐标/Q24 投影；有限 tabular operator/world-model 训练；owner-derived dataset/terminal-cell freeze/fit；artifact 发布/撤回/加载；独立 holdout/OPE/longitudinal 评估接口；parameter/topology proposal、anchor journal 和受约束的 live topology apply/recovery。它们可以作为下一阶段模型实验的承载层。

但每一层仍要按实际作用解读。接口、条件、来源记录或签名 receipt 类型不是质量结论；声明 convergence/well-posedness 的独立决策接口不等于已经获得对应数学和实验证据；注册 encoderDigest 不等于真实 multimodal encoder 已训练。

### 尚未在本范围证明落地的连接

| 目标环节 | 本轮看到的实际边界 |
|---|---|
| 原始多模态输入进入共同状态 | DEVELOPMENT 243–274 行是 shared frozen encoder/backbone + adapter/head + bounded recurrent state 的目标；memory.retrieval 明确尚缺真实 current encoder/vector-index owner，不能拿 lexical/graph/ranker 充当 vector 证据。 |
| 共同参数的生成模型训练 | Neuron V1 owner/PopulationSparseV2 与 tabular/terminal-cell 子集存在，但 daemon lifecycle、真实 feature model、设备与 selected artifact 接入仍有未闭合项。 |
| NDU 动态控制 | finite candidate aggregation、damped preference solver、covariance/Z conversion 有映射；local termination 明确不是 NduConvergenceCertificate。 |
| 自动学习闭环 | learning.operator 明确默认 freeze→train→independent evaluate→select→new-process load 尚未接成；plasticity 明确真实 IterationEnvelope/self-iteration production trigger 未接成。 |
| 全局最优组合 | 架构明确限制 registered smooth subspace、固定外部目标与 hard constraints；没有把 nonsmooth/Hamilton/codec/effect 边界自动视为可微，也没有全局最优或普适 FBSDE 收敛声明。 |
| 实际外部运行和持久性 | host trust、设备/内存、provider reconciliation、独立 rollback domain、power-loss、future-window efficacy 和部署 canary 仍需各自证据。 |

因此，文档支持“以固定目标、共同状态、资源约束和明确梯度契约构造有限可检验的 output portfolio 方法”作为研究路线；它们不能支持“已有全模态大模型训练/推理闭环”或“已经解出 Merton 式全局最优”的结论。Backward utility recursion、parameter backpropagation 与 stochastic Z sensitivity 在 DEVELOPMENT 220–239 行被明确区分，后续实现必须保持这种区分。

B66 没有审阅 HIA 解释器/编译器实现，因此不对它是否已能执行上述模型给出结论。语言可表达一个契约与运行时确实执行、可微训练并通过约束验证，是不同的待证事项。其他轮次的新科学候选与原生执行结果应由各自原始 receipt 决定，不能从这些固定基准文档推导，也不能被本轮旧基准状态覆盖。

## 建议的后续处理顺序

1. 先修 DOC-02/04 的运行手册版本边界，避免操作者按过时流程判断恢复能力。
2. 最终 source candidate 冻结后重生成 current sourceObjects 和操作导航 pin；保持原资格检查不放宽，实际执行再接收结果。
3. 把已有研究候选逐项绑定到真正 encoder/生成路径、共同参数、同一 utility 定义和固定约束门；保留“不改善/无可行更新”结果。
4. 对默认学习闭环、真实设备/权重、独立评价及 target-host 持久性分别提供真实执行证据，不把一个模块的通过转授给其他模块。

全部逐文件语义判断、精确 source pin、完整阅读区间和必要依赖区间均在 accompanying readset；问题定位及 old/current 全表在 findings；固定树证据和实际 JS 校验器/结果可供 ROOT 直接复核。正式覆盖、原生通过和科研接收仍由其各自证据流程决定。

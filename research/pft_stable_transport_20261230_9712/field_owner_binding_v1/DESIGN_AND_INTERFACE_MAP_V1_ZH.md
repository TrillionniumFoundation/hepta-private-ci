# 固定 F32 研究 field 的 typed owner binding

## 1. 交付与适用范围

本包实现纯标准库 `field_owner_schema.py`，验证固定F32 field的声明、请求/恢复计划、发布/回滚计划在结构和引用上是否一致。它不运行模型、不计算量化或门、不接触存储或网络、不签发lease/grant/Outcome、不调用生产owner，也不执行CAS。公开入口为：

- `validate_bundle(raw: bytes)`
- `validate_inference(bundle_raw: bytes, plan_raw: bytes, clock: dict)`
- `validate_transition(current_raw: bytes, next_raw: bytes, plan_raw: bytes, clock: dict, retained_raw=None)`

成功结果始终保留 `authority_verified=false`、`durability_verified=false`、`payload_bytes_verified=false`、`native_output_verified=false`、`dispatch_authorized=false`、`publication_authorized=false` 和 `production_adoption=false`。这只是进入真实owner检查前的一道有限schema检查。失败抛出带明确代码的SchemaError，没有补写、重试或副作用。

源码状态为source-only：没有import、AST/编译、资格、gate query、模型、生产调用或ref修改。根AGENTS.md已全文读取；仅新增research文件，没有修改Rust、原科学源码或生产接口，没有运行Rust fmt/tests或模型。

## 2. 固定生产源码中的真实接口差异

依据PUBLIC仓库固定commit [99041e08440d9952b81fee198cb62eea6642189c](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/99041e08440d9952b81fee198cb62eea6642189c)。完整文件身份和阅读范围见REVIEW_SOURCE_IDENTITIES.json；目录发现不算全仓审阅。

| 原接口 | 已读合同 | 本次F32 field边界 |
|---|---|---|
| [CellHeadV1](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/99041e08440d9952b81fee198cb62eea6642189c/codex-rs/hepta-neuron/src/cell_head.rs) | Q24特征/权重/bias，输入最多4096、动作最多16，i128累加后整数除Q，另有value/uncertainty/abstain | F32 hidden128、50304词表、untied无bias全head和三行绝对patch是另一输出类型；Q16 router也不是Q24运算 |
| [SharedEncoder](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/99041e08440d9952b81fee198cb62eea6642189c/codex-rs/hepta-neuron/src/shared_encoder.rs) | 一次encode产生同generation/encoder/input身份的共享Q24特征 | 可沿用一次body、同hidden原则；不能把F32字节直接装成Q24字段 |
| [NeuronFeature](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/99041e08440d9952b81fee198cb62eea6642189c/codex-rs/hepta-infer-core/src/neuron_feature.rs) | Q24输入/drive/prediction，宽度至多512；receipt view校验自身不认证worker；DENY_ALL | 不可将50304词表塞入drive/prediction，也不能以research摘要冒充原receipt编码 |
| [RuntimeConfig/ModelPort](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/99041e08440d9952b81fee198cb62eea6642189c/codex-rs/hepta-neuron/src/runtime_types.rs) | 完整model/encoder/head/weights/tokenizer/preprocessor/quantization/runtime/device/校准身份、真实调用与output验证 | 需要显式F32词表端口和真实证据；只返回摘要的stub不满足原ModelPort语义 |
| [CellInference/Owner](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/99041e08440d9952b81fee198cb62eea6642189c/codex-rs/hepta-neuron/src/cell_inference.rs) | durable admission先于请求；原request readback；完整snapshot CAS；scope/frontier/epoch；过期abstain | 可映射生命期和只读恢复，新F32输出仍需新类型，不调用private setter绕开owner |
| [NDU owner](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/99041e08440d9952b81fee198cb62eea6642189c/codex-rs/hepta-ndu/src/owner.rs) | utility/risk/resource等Q32语义；FinalUseAuthority/SignedFinalUseGrant限制变更；policy/principal/fence绑定 | NDU评估不是词表或LLM质量事实，projection选择也不自动安装field权重 |
| [Outcome/Credit](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/99041e08440d9952b81fee198cb62eea6642189c/codex-rs/hepta-intelligence/src/outcome_credit_v2.rs) | 活动Decision、run/episode、AuthenticatedOutcome及signed evidence；LedgerWriter是事实owner；Outcome/Credit分开持久化 | 这里只接受已有receipt引用和精确subject绑定，不构造Outcome或将研究通过门映成生产质量 |

head_learning_contract的Q24 unit-weight/bias-one统计限制feature64、action16，不是本次3×128/76约束的parameter-shard Gramian。plasticity的Q24统计和独立modulator证据也不是任意LLM头写入口。这些差异不会因重命名字段或增加digest而消失。

## 3. 不可拆开的 field generation

bundle使用自己的 `pft.research-field-bundle.v1` schema和独立域规范JSON摘要，不等同Rust生产Digest32的wire codec。

固定语义：hidden F32LE/128、词表50304、untied无bias全head、编辑行[0,2502,4797]、Q16尺度65536、域绝对值256、12闭球、所有命中选同一绝对patch一次、非法query回parent、last position、每请求一次body。full-scan/early-exit由router artifact区分；新实现必须新generation，不能在冻结运行中替换。

12角色全部入bundle摘要：model、body、parent_head、tokenizer、preprocessor、gate_rules、gate_body、patch、router、head_kernel、software、source_freeze。role是实际owner验证的原始工件或规范manifest，不能用随意新SHA代替真实payload/语义核验。body/parent_head不得漏共享权重或持久buffer；kernel/软件身份须排除Torch、HIA、量化或设备之间的结果误认。

本版硬锁rules2391B/`4d408add4bf6764dd6daeea5272c6fe1ca68f3900f3ee6f39b815ea152acad01`、body7776B/`61ae99a3bbdfcab023833442ab3c9e2effd0cde38b4841c145db41a2661b8744`、patch1536B/`3b02be7c8a3504e9b51f84e45128973757061883c976f5b83a06f52c9b62d4a7`。同schema不能换W1或调半径。parent_only保留这些工件历史，仅显式停用路由；模式变化也改变bundle身份。

owner分别固定field owner、Cell、principal、lease authority、publication authority、独立witness owner和Outcome ledger owner。没有把lease发行者错误假定为Cell owner。authority由真实owner认证，schema仅核引用；两个不同字符串不证明物理独立。

## 4. 请求、durable intent与只读恢复

prepare_dispatch计划包含完整request身份、输入pin、bundle、scope、clock epoch、issue/deadline、原owner snapshot、lease和durable intent引用。snapshot绑定definition/frontier/writer epoch/revision/checkpoint，pending单独检查；intent绑定原request、原snapshot、原lease及实际写回receipt引用。要求lease issued≤request issued≤intent recorded<deadline≤lease expires，检查时尚未过deadline。任何pending阻止prepare_dispatch；已有observation不能改名重新派发。

这没有证明intent真的落盘。接线仍须按原infer_cell_with_clock顺序，由durable owner完成admission并同步，再查可信时钟及enclosing Circuit的live lease/queue deadline，最后调用真实model port。校验至派发间的竞态只能由owner/lease机制处理。相同ID是否历史上完成过必须由owner查完整ledger；一份空observation不能证明“从未执行”。

readback只接受同一pending request，复用原request/lease/snapshot。lease到期不禁止只读原receipt，但过期结果不能成为新的及时决策。unavailable/pending/unknown保持pending和“只查原身份”，不转成0执行或零成本。cost缺项保持null；只有终态且三成本有值才允许声明完整成本，这仍需宿主receipt认证。

现有[CellPartitionOwnerV1](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/99041e08440d9952b81fee198cb62eea6642189c/codex-rs/hepta-neuron/src/cell_owner.rs)是有界内存owner；durable宿主须使用其指定journal合同。schema不会将内存对象伪装为持久化实现。

## 5. 发布、回滚与Outcome

发布绑定current/next整个bundle、expected snapshot、live lease、successor及真实permit/witness/Outcome引用。本研究严格要求generation=current+1、revision+1、writer epoch+1、新frontier、无pending和同owner。不是仅比较head SHA。真实CAS必须在owner锁/事务中比较完整原snapshot，失败不得部分替换活动root。

回滚传入保留旧bundle，要求next工件/语义/mode逐字段等于旧bundle，但以新generation/epoch发布。不能倒退journal revision、重写旧事实或复活旧lease。旧bundle证据仍标原generation，不能改名声称新generation已执行native验证。

Outcome引用明确ledger owner、run/episode/decision、objective、subject bundle/generation、evaluation scope、输入、decision/native/outcome receipt和ledger head。evaluation run与发布run可不同，但各自scope必须精确绑定。本schema不提供质量值、不造签名/evidence，不把“成功JSON”变成Outcome。真实ledger还须验证活动Decision、签名、权限和事实链；NDU若参与，原FinalUseAuthority必须授权精确目的地/payload。

[NeuronRuntimeBindingV2](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/99041e08440d9952b81fee198cb62eea6642189c/codex-rs/hepta-neuron/src/runtime_binding.rs)明确新generation完整tuple/journal/独立witness，只读recover不能修补不可确认partial commit。本实现仅引用generation record和witness，不调用bootstrap/recover、不转译其native配置。真实发布中断时应只读原generation record/journal/witness判断完整提交或unknown；不能据本schema重发或隐式修补。

## 6. 有限预算及剩余可执行步骤

仅标准库hashlib/json/re；无shell、文件、网络、native import或隐含调用。每份JSON≤65536B、ASCII，拒绝duplicate key、float/NaN/Inf、负整数、超uint64整数；深度16、节点4096、容器64项、字符串512字符、key96。规范JSON也≤65536B。transition最多四份原件，总262144B；其他入口更少。clock由caller提供同一可信单调epoch，本函数不读时间。

最多14次有限长度SHA是结构上界，不是实测CPU。JSON解析、比较和hash均有成本。假设可信串行Python，无外部线程同时改clock或模块常量；这不是内存隔离/沙箱。失败不改输入或状态，资源耗尽仍可能异常；本模块不承诺进程级终态回执。

下一步具体缺项是：实际owner给出合法authority/ledger/lease引用和12角色payload核验；建立明确F32词表model port及wire类型，不能复用错误Q24形状；在另一次准入下验证schema边界与真实owner接线。当前没有填造可被误读为真实授权的正例receipt，也没有读取私有owner ledger或凭据。模型和离线路由结果保持原scope，不能由本模块升级为production adoption。

# Copy15 → Copy5 实现提案与可观测验收 V1

## 1. 范围与当前状态

本文件与 COPY15_TO5_DOMINANCE_V1_ZH.md 组成独立 SOURCE_ONLY 候选。没有修改 Copy15 core/资格，没有运行 graph builder、native、Decimal、Tensor、模型或媒体解码。以下模块名和字段是后续新源码的具体设计，尚未实现或得到执行资格；原十五计划资格继续按原 source/RUN 独立推进。

第一版仅考虑 fresh full-capacity query：原四成员、原八 generation 槽和 setup、同 train-only CellLaw、同 decoder family、copy 当前已知 frame3、完整原十五计划仍作为问题目录。新实现只在证明覆盖十个 omitted 计划后对 copy0…4 求一个真实 native group。B10 前缀进一步裁剪是另一个后继 profile，不混入首次五计划算法。

## 2. 源码依据与必须变化的入口

SOURCE_PINS_V1.json 给出真实文件字节 SHA。关键关系如下：

| 原实现 | 当前真实职责 | 新版本需要的变化 |
|---|---|---|
| copy_catalog.all_plans/catalog | 十五计划、四轴/owner 操作过滤和全部费率 | 保留同问题目录；不得把目录改成五项后声称自动覆盖原十五项 |
| copy_graph.encode_group | 固定 law、终端 floor、八槽、最多五计划；产出原名义 FrozenGroup | 新 graph wrapper 增加 full-catalog/proof-scope 身份绑定；数学费率/终端不改 |
| copy_selector.CopyConditionalSelector.select | 遍历全部可行计划，每五项一次真实求解 | 新选择器先生成/验证 omission certificate，然后只求保留五项 |
| conditional_values.GroupValue/parse_group | 仅接受真实 native 输入/输出、状态/动作区间及 W | 原类型和 parser 保持；不能往其中添加未求值计划 |
| conditional_values.select_values | 要求传入的每一计划都有一次真实区间 | 可对五项使用原函数；另外以可复核解析证书建立十五目录 regret |
| copy_decision.CopyPaidDecisionAdapter.validate | 完整十五目录、ceil(n/5)份证据、实际 W、原 schema/费用 | 新独立 decision 类型/保存 schema；显式核“5 evaluated +10 covered”，不得放宽旧 validator |
| copy_native.CopyStochasticRunner | 最多三次、每次原 binary/work/deadline，真实失败留存 | 新单组 runner 上限为1；不把旧三组 receipt 重标签为新执行 |
| copy_session / JointForward / JointOwner | 四成员 binding、真实预扣、共同提交和恢复 | 新 source/objective/support/resource identity；复用原名义 owner/codec，不能新造免费预算 |
| ImageChoiceAdapter / DeferredVideoAdapter | 真正 raw-after-pending 与原神经/复制执行 | 动作和物理费用不变；新 objective 的 admission guard 必须接受且逐项验证新 plan schema |
| JointOwner.complete_batch / DurableOwner._retain | 在 commit 时检查实际 serialized state/outbox 净字节 | 提供新 proof/state 所需容量的保守前置证据，继续保留 commit 的真实拒绝 |

这不是修改一个 catalog 列表便可完成的工作：旧 selector/factory/decision 有精确 type 和 schema 门，旧 admission 也验证已保存计划。新 namespace 应复用真正 PaidQuery、CellLaw、FrozenGroup、GroupValue、Binding/Cost/Frontier 类型，不能以同字段新类冒充。新的 selector 与 decision 名义类须一起显式接线；禁止 monkeypatch 旧模块或清空 module cache。

## 3. 第一版遗漏证书的具体合同

建议新增独立 schema hepta.copy-dominance-cover.v1。它是解析覆盖证据，不是 native value。证书必须由当前真实 paid query 和同一 law 重算，字段包括：

| 字段组 | 必需内容 |
|---|---|
| source/theorem | 新源冻结、定理文件身份、原 Copy15 core 身份、完整 catalog identity |
| problem | 原名义 query 的 digest、objective/decoder family、同 bank/cell/law/support/counts 身份、精确 Profile F64 words、S、八槽、价格合同 |
| owner anchor | 原 admitted batch/tickets、四成员 binding/frontier digest、physical remaining、used/max operations、独立 retained-capacity evidence digest |
| evaluated | 按原 k 顺序的五个 copy plan keys、每个完整计划 digest |
| omitted | 恰十行；omitted key、mapped copy key、两完整 plan digests、证明 rule、逐槽整数 fee 差、终端改善下界、可行性依据 |
| guarantee | quantized finite-model generation dominance、同 setup 条件、真实条件律误差 null；无执行权限 |
| accounting | 证书构建/校验工作单位、host wall/bytes；是否进入 utility tariff 的明确版本 |

规则只允许 learned_to_copy_v1 和 absent_to_copy_v1。learned 行必须重核 m∈[0,1]、逐原子 floor 单调、费率差 [3924640,1583680,0,0,0,0,0,0]。absent 行必须重核终端差恰 S/2、费率差 [0,131360,0,0,0,0,0,-100000]、对应 copy 真的可行。禁止 caller 任意传一个“dominates=true”。

证书中的有理下界应以严格 canonical numerator/denominator 或可重算表达式保存；不能用就近舍入的打印 float 当严格下界。固定 d/C 来自原 binary64 参数的精确有理数。若需要 F64 输出，另做向外转换并保留精确表达式身份。

验证器应遍历 full catalog 一次，确认每个可行计划恰属于 evaluated 或 omitted，集合不交、无遗漏、无重复；每个 omitted 的 mapped plan 必须在 evaluated。核验 current query、law 和所有 plan 身份，拒绝跨请求、跨 bank/cell、跨费用、跨 source 或跨预算复用。

第一版目标是条件成立时恰 15→5。条件不满足时采取明确的 fail-closed 路径。不能在已收费规划失败后偷偷改为三组、抬高预算或免费重试。若另需通用 full-catalog fallback，必须预声明另一合法阶段/费用/最大三组合同，保留原失败账本；本候选不提供该后继功能。

## 4. retained 容量缺口如何具体闭合

现有 PaidQuery 只携带四物理余额和 owner 操作数，无法证明序列化容量。新实现可保留原 PaidQuery 类型，并新增不可变 ProofScope 对象，绑定真实 owner.storage_receipt、全部当前 frontier 与事先冻结的 serializer/shape 上界；graph 的第四 binding/state-map 同时绑定该 scope 的 digest。

上界需要覆盖：controller 与 decision 中保存的 plan/law/证书 JSON、四个最新 snapshots、所有未 ack outbox、ImageChoice 内外 history 的实际复制语义、video state/cache/history、每步 envelope 和 serializer 开销。逻辑输出 3,136 B 或 52,288 B 不能替代这些项目。新增 certificate 必须仍满足 value_json 的有界合同；若要扩大旧 65,536 B 保存门，另立新 profile 并说明，不静默放宽。

前置 proof 不能调用未来 Torch、读取当前 future 或预演 decoder。可以从冻结 tensor shape、dtype、容器层数、固定字符串/JSON上限与 serializer 编码规则建立保守大小界，或提供更严格的新 bounded serializer。当前候选没有推导该逐步字节界，所以真实四成员存储可行性仍是后续源码前置 blocker。原 complete_batch 的容量检查必须保留，任何实际 I/O/commit 失败仍毒化、留费且不得免费 retry。

这是与 catalog 四轴可行性不同的合同。host deadline、OS 分配与外部 delivery 也不能由纸面支配推导成已保证成功；比较须明确成功完成条件及失败支出。

## 5. 保存值与原 GroupValue 的分工

建议保存 schema hepta.copy-pruned-value.v1，最少包含：

- full_feasible_catalog_keys（十五项），evaluated_catalog_keys（五项）；
- evaluated_generation_intervals_f64_bits（只有五项）；
- omission_cover_digest 和完整有界解析证书；
- 一个原名义 GroupValue 对应的真实 native input/output SHA、所有原 STATE/ACTION 及 work；
- selected_key、原完整 selected_plan、estimated_full_catalog_regret_upper；
- query/law/objective/execution generation 与原数据身份；
- native_successful_calls=1 的实际证据、native_completed_work、setup 计价明细；
- authority=DENY_ALL，true_conditional_model_error_bound=null。

可提供 omitted_analytic_upper_bounds，但必须标 evidence_kind=analytic_dominance；例如从 mapped copy 的已证上界得到 omitted 上界。这不是遗漏计划的 native 区间。更简洁的第一版可以完全不输出 omitted 值，仅保存覆盖关系与全目录上界计算证明。

选择保留原 copy k 顺序的最大下端点。全目录上界取五个真实上端点之最大值，regret 用精确 F64 rationals 相减并保守加入原 1/S 终端量化项；门仍为原 1e−8。既有 native root 的 actual-policy 区间与本完整 catalog 的 selected-plan 责任要分别保留。不得把 parser 验证、SHA 相同或证书存在本身冒充 native 已运行。

## 6. 实际费用、setup、失败和恢复

新 runner 只声明一个最多五计划 group；每次仍使用原 ELF 16c438c52bee83a2459d6a69160c3bb1ee5e16b1080e5aafa8ef8f60e558aab2、23,738,064 B、30s/10,000,000 work、host45s。实际新的 W 只来自此次成功输出/validation 交叉绑定；未求的两组不存在 receipt，不能复制旧 receipt 或计“省下了多少实际工作”。

selector fixed ticks、setup1与planning2 owner 操作保持原值的版本，声明费用仍为 1,000,000+300,000+实际 W。证书 CPU、读 bank/hash、序列化、校验和恢复遍历单列 host 资源。如果决定对这些工作收效用费用，则必须冻结新计数单位/单价并将它们写入 setup，不能称沿用旧收费合同后暗中加项或抹项。是否降低完整净值只能在实际 W、完整费用与生成 regret 已知后判断。

所有 bank/raw、证书计算、native 启动仍发生在真实 controller+decision pending 之后。失败保持已准入预算/操作和实际发生的 native/NN/host 计数；无法得到完整 W/U 时是 null。构造/验证证书失败不触发免费重构 selector。执行动作后的模型/复制异常仍按原 owner fail_batch 处理。

plan 与证书、controller phase、全部模态真实 state 通过同一原 owner commit；以后 step 只读已存计划与真实余额/进度。fresh 恢复核四成员当前 frontier/全部 binding/证书与 native 原件身份，不重新读 raw/train bank、不重新求解、不重做 encoder。恢复验证自己有 host成本；zero native 不等于零管理/CPU成本。旧请求仍用旧 namespace/Binding；不能把旧三个 native evidence 按新一个 evidence 合同 restore。

## 7. B10 后继解析 planner 的可实现接口

在五个 copy 计划内，后继可以从同一次已付 bank 读取计算
\[
\delta_{k,l}=\min_\omega
\bigl(\lfloor S Y_l(\omega)\rfloor-\lfloor S Y_k(\omega)\rfloor\bigr)/S
\]
及两个实际完整 plan 的八槽 fee 差。只用固定 train support，当前请求的 future 仍隔离。每次比较使用主稿第十节保守下界，严格正才删 shorter；弱支配涉及 tie 规则必须另核。

建议每条 B10 证书列出 k/l、same-prefix source/generation、同 atom/counts/law digest、每个原子 terminal tick 差、取 min 的索引/值、八槽正负费用差、d/C 精确值、保守下界、对应更长计划的完整可行性证明。值范围和 bit-complexity/循环次数必须先封顶。只比较 marginals、均值改善或未对齐 capture 不足以证明联合风险下支配。

这项计算有工作和存储费用。若全部候选被映射到一个计划，可另设计 proof-only-choice，但不能输出伪造 native intervals：未求的值为 null，原 native 工作计数仅在确实零启动且有实际观测时为0，整个 planner 的 host 工作及 setup 并不为0。首版建议仍用一个真实 group 获得保留候选区间；是否进一步省略 native 另立 profile/证据合同。

## 8. 新源码的有界资格应观测什么

本节定义未来验收，不执行、不借用全十五计划资格成功作为新实现成功。

1. 纯整数/有理合同核验：完整十五计划与费用差逐项匹配；所有映射覆盖；缺少 copy、费用漂移、错 source/law/cell/query、错 profile、预算/retained不足、证书可变 alias、伪 interval/receipt 均在执行前拒绝。对 output0 的反例保留 absent，不得错误证明 15→5。
2. 独立数学参考：针对同固定 finite law 对原十五和新五求值，检查最大值等式、十条严格 margin、全目录 regret。此项必须另冻结参考调用/资源，离线审计费用不回填在线 W，也不反馈选阈值。
3. 一个实际 paid native group：原 input/output/binary/SOURCE 完整核验，truthful W，与原三个 group 的工作分别列出；不得为“节省”改 kernel门。
4. 真实动作与费用：slot1 copy outbox/ack、0NN，原 video 每前缀输出相同，所有 controller/model 操作、output bytes 和实际 retained记录相符；完整费用含已付 setup与失败成本。
5. crash/fresh：在 committed plan、slot1 copy、cleanup 之后的预定边界核四 epoch fencing、无 raw/bank/native 重读，最后 close 的真实一次费用。旧请求在旧 generation 下继续，跨 generation restore拒绝。
6. 全量失败：proof guard、native、复制/模型、commit容量与超时都保留已付账本、部分结果及有限原异常；全树静止后归档。不能因只剩一个计划就省掉 admission、close或失败证据。
7. 公私边界：源码/数值区间/费率/证书摘要公开；原输入、loss原始 bank敏感材料、输出像素、Tensor、SQLite与身份秘密仍按原私有合同。artifact 存在性、单件/总量与资源须另冻。
8. 质量与条件范围：报告经验模型值、单 capture ex-post 与 host资源分别列示；原十计划已有负结果保持；原十五计划的未来实际结果另行报告，不被本候选覆盖。不宣称未知真实 law 已标定或 foundation 已成。

## 9. 建议的最小新文件分组

每逻辑提交新增手写源码少于500行，旧原件逐字依赖并列入 locations：

- proof_contract / proof_scope：原名义输入、冻结字段、实际可行性和存储上界接口；
- omission_certificate / certificate_validator：两条解析规则、精确算术和覆盖核验；
- pruned_graph / pruned_selector：新的第四 binding、一个真实 group 与全目录 regret；
- pruned_decision / pruned_admission / pruned_session：新 schema/名义类接线及四成员恢复；
- qualifier 子模块与固定协议：在源码门之后另冻结实际范围。

这里只提出具体实现边界，不在本次创建上述可执行模块，不修改旧源码，也不把部署条件缺失藏在空泛成功标志里。下一可实施节点是先补 retained 上界/ProofScope，再封一组求值的新源；实际运行仍由唯一 runtime 经 ROOT 源/运输/RUN 门执行。

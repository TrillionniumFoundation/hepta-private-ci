# 固定 main430f：NDU 评价准入与真实训练接线审计增量

## 1. 范围与新发现

固定 main 为 430f7da79585611adc14e192c1c349aa822f37ee。本轮在已交 30 文件账本 21515e30739bf39cbcc2142b0db9c3cb80c36c47 之外，完整读 12 件、144037 B、4244 行：9 个生产文件、3 个既有测试文件。Cargo.toml 23 行为重复核对，未计新增覆盖。
这只扩大明确的阅读范围，不等于全仓语义审计完成，也不宣称其他代理从未读过相同文件。全文均经正常 Git 取得并独立核 Git SHA1/SHA256/bytes；未执行源码、AST、import、Rust编译、测试、科学、H 或 ref 操作。
新发现一个具体准入不一致：非法 scalarization 在多元素 Pareto 分支会拒绝，在唯一 Pareto 或只剩 abstain 时可以生成成功 receipt；生产 owner 初始化也可能冻结此非法配置。
已准备 5 文件完整候选：3 个生产文件提取/提前复用原验证，2 个必要回归测试；+116/−10=126 非机械改动行。无新 public API、错误类型、依赖或权限。
既有研究分支的 joint-law、严格区间、Terminal-table V2 等结果仍按其固定源成立；本次 main 观察既不撤销它们，也不把本候选外推为完整一般 NDU 或全模态训练。

## 2. 全文源身份

下表路径均位于 codex-rs/hepta-ndu/src/；每件全文。完整 SHA256、bytes 与读域见 SOURCE_READ_LEDGER.json。

| 文件 | Git blob | 行 / bytes |
|---|---|---:|
| generation_rollout.rs | abf18e6da5af97fe5960c1a73e278a465f2dcd9d | 335 / 12646 |
| information_action.rs | a2fff133e3a1ef65b6a353a8700a6e0f3a90c553 | 484 / 17267 |
| model.rs | aa09d1b00bd62f484f95a464f1523edb009fa9a2 | 201 / 5862 |
| evaluator.rs | 072b84f7abd0cd4276092b0afd24af22a49f4032 | 758 / 26365 |
| scoring.rs | f47a251bdfc46bf2294bc18049c73b322f47808c | 160 / 5450 |
| coefficient_profile.rs | 6643f52aee0c689142323d967f976b76395c7c8b | 223 / 7871 |
| owner.rs | b178fa45920c465d038d57569c4f6556a2dabc84 | 400 / 12890 |
| preference.rs | e26a97ba4b9063bc85e5daa491a917b7fcc608b2 | 476 / 15865 |
| evaluator_tests.rs | 305bd25fee5ec59e2fd1708e88562d40af40ddb8 | 452 / 12843 |
| scoring_tests.rs | 663121b9069a581b9c9429ef66f68862e7a6a450 | 217 / 7633 |
| owner_tests.rs | 10e11464f64cc4cf9cb0a99046aed31bc0131f8d | 298 / 9738 |
| error.rs | 4bbfd280d1e686cc153e528caac6bbc95df9531f | 240 / 9607 |

复用此前全文 lib.rs 77b4d9f9e90c3753cfcc231222f067044e41d8fd，确认这些是非测试模块并有公开出口；export 存在不等于每个 Agentd 实例已配置该 consumer。
Cargo d92d388b0c5bd29552ed0b2719551af973b5cfc4 已有 pretty_assertions、tempfile、ed25519-dalek；候选不用新依赖。
适用 root AGENTS.md 仍为 faa57cc0db48123e1011f1eb47692cd3bbbcfc3a；沿既有全文索引/生产未改比较，这些路径无额外嵌套 AGENTS。没有改动工作树。

## 3. 准入缺陷的静态因果链

evaluator 先做 profile/envelope/policy、聚合/可行过滤、Pareto，再算 canonical_scalarization_digest，最后依 frontier 形状分支。
canonical_scalarization_digest 仅排序及拒绝重复 axis；它不接 utility profile，因此不检查轴覆盖、每项 [0,1]、精确和1。
完整检查只在 score_frontier 中。frontier 长度1或只剩 abstain 时，这段检查被跳过；非法配置仍以非零 canonical digest 出现在成功 receipt。

静态例：两轴“成功最大化、时延最小化”，abstain=(0,0)、work=(1,0)，则 work 唯一 Pareto。Some(empty weights) 经旧 canonical 函数计算 digest 后，唯一分支直接返回 work。
把 work 改为(1,1)，它与 abstain 构成真实权衡；同一空配置才在 score_frontier 返回 IncompleteScalarization。这个例子来自源码控制流推导，未运行。
owner::production_policy_digest 同样只算 canonical scalarization；owner::open 在此之后才开 projection store，所以旧代码可能先建立具有非法配置的 owner，未来随候选形状出现不一致失败。
所需规则是：明确提供 Some 时必须与该 utility profile 完整一致；None 仍合法，不能自动补权重或强制标量化。

## 4. 修订和验证边界

scoring 新增 crate-private validated_scalarization_weights，抽出既有重复轴/完整轴/范围/精确和1验证。score_frontier 沿用同一 map、逐轴 ties-even 乘法及判胜代码。
evaluator 在 profile 校验后、贡献聚合前调用；owner 在冻结 policy/open store 前调用。canonical digest 实现与 domain 不变，仅注释明确其结构性身份范围。
独立文本核实 score_frontier 的 for candidate 循环至文件结尾逐字不变。合法 Some/None 的原 Q32 算式、推荐与 receipt/profile digest 定义不变，也不重写历史 receipt。
兼容变化明确限于非法已提供配置：以前部分分支成功的调用现在拒绝；同时坏 envelope/坏配置并存时，错误优先级可能提前为 scalarization。没有声称所有非法输入的旧错误顺序不变。

新增两测试仅为候选，未运行：
- 8 类非法配置 × 3 类 frontier，共预期24次拒绝：空、缺轴、错误轴、负权、超过1、总和0、总和2、重复轴；覆盖只abstain、唯一优势、真正权衡。
- 沿用真实 owner/authority fixture，调用 owner open(empty weights)，要求 IncompleteScalarization 且新 projection store 目录仍为空，防止只在 evaluate 时补检查。

独立窄静审已封 db7319e5778ac47daf5676ea5979ce31701a928d（49行、3566 B；正确 SHA256 c4e59a9b5de12b35e820e45f28abd32a3aefff87bccfe6d3a41b873eeeef0fae），本范围无静态阻断，未运行。正常 Git 本次固定研究 head 497f712bc1a73819bac4778a173991b1163459ce，五前像逐个重新取回，Git SHA/bytes/SHA256 均与上述 main 原件一致。
ROOT 正式应用前仍须核 fresh head 的五个 preimage，再固定独立源码走正常完整 workspace 的 codex-hepta-ndu crate test、required fix、fmt。不能借用 Bellman/Agentd/cache 既有通过结果；fix/fmt 后的内容若未重测，仍须保留该限制。
完整 PATCH.diff：cf9b1219cda3d3f0cf09c1ef046eeec516251c96，8402 B，SHA256 5cfce31aeb38bee64713867e45dd909214af491b0d47f0008e7b60ebebc6ede3。五件 before/after 全身份与完整候选见 PATCH_MANIFEST.json。没有创建或触发CI。

## 5. 对真实多模态/NDU 接线的增量证据

generation_rollout 是实际非测试离线适配器：最多128个 candidate、至少两模态，非abstain必须完整 requested mask、正 measured_ns、非空支持，并绑定源/model/objective/episode及完整row。
每个 joint rollout 的 measured_ns 仅作为一条 joint organ contribution 转 Q32 秒，与 modeled units 分列，避免按四模态重复记同一墙钟。zero-effect abstain 另有精确字段核对。
但该入口明示不认证观察、不执行模型、不求动态策略、不选择artifact，结果 DENY_ALL。正时间和非零hash不能证明数据来自真实worker，也不等于全局NDU。
最小生产桥应从真实owner已完成rollout及资源回执生成字段，保留output bytes/decoder/profile来源；不能让caller自填值替代测量。研究分支count/N与strict interval还须按真实target/结果身份连接。

information_action 已有表示数的 exact Q64 backup/pre-spend：certain fee在权重和之外，outcome fee在各分支内，未归一raw weights不被擅改，mass明确返回。
它要求各law的KEEP与baseline恒等、最坏净优势严格正；price/units/normalization/cost evidence缺失为unknown而非0。已reserve的intent不能当免费新尝试。
journal仍是有界内存状态：pending/unknown不记0，测得超额保留，无refund/reset/replay；真实effect owner须在dispatch前持久化reservation并核epoch/来源。模块存在不证明所有训练真实成本已清账。

coefficient_profile 实际绑定covariance、Z conversion、units、维数、artifact/runtime/normalization与expiry，private admitted wrapper拒绝携带effect authority的Z estimate，再输出Q24和conversion/output digest。
learning.artifacts来源及current-use由产品consumer核；该模块不会凭均值构造联合law、Brownian innovation、clock或全局NDU梯度。
preference实际是bounded damped deterministic target update，eta∈[1/16,1/4]、最多64步、残差不达返回IterationExhausted；不保证所有合法初值都能64步达标，也不是神经训练器。
NduAuthenticatedOwner实际用FinalUseAuthority claim/verified-use包裹durable projection变更；不能把advisory或DENY_ALL当自动发布/参数权限。已有owner保护并不证明外部law/测量已获认证。

## 6. 本次阻塞矩阵修正

| 项目 | 实际证据 | 剩余验收 |
|---|---|---|
| Scalarization 跨分支一致准入 | 新找到漏检，完整候选/两测试已冻结；独立静审通过，497f五前像核同 | 应用前fresh核对与正常Rust gate；未运行，不标closed |
| Joint rollout→现有评价器 | 非测试adapter、一次joint成本、row身份绑定 | 真实producer/owner观测到transport的受检桥 |
| 训练/规划前净收益与cost | exact Q64、unknown拒绝、内存reservation | 校准price/law及真实durable effect-owner计费 |
| 联合统计→系数 | units/维数/expiry/Q24投影与DENY_ALL | current-use、joint/innovation/clock来源、数值与总体误差 |
| 偏好→真实学习 | 有限确定性target solver和版本链 | 梯度/可行集/owner批准/真实训练成本的独立连接 |
| 全目标 | 本轮新增12件全文 | 全模态encoder/decoder、自然控制收益和全局目标继续按既有阶段验收 |

此前30件报告“未找到新增运行时缺陷”只对原范围成立。本次补读评价器新增配置准入问题；没有重跑旧科学、改写原报告或把文件数当全仓闭合。

# NDU／多模态／Neuron：计划、数值实现与真实入口追加审计

本轮发现一个真实坐标语义问题：协方差回归已经返回原增量坐标 Z，旧 coefficient bridge 却允许将它按白化坐标再转换一次。两源修复已由 ROOT 应用为 428e2a64f20735bbf05ddaa560ee40251677462e，尚未编译测试。另一方面，仓内已有真实 owner、有限数值算法、Cell→Group 桥及研究命令行入口，不能写成“learner 或消费者全部不存在”。端到端自然四模态训练／生成仍没有被这些局部能力自动闭合。

## 1. 固定来源与实际覆盖

研究全文阅读固定在 f335b68b3397897336f259b0512a033628fc6702。正常 Git 再观察 main 得 45f4d808197b04a6a68ba4b2ac3d6f0c80944573；当次研究 branch 为 7ff9f589df37f749516012f453e64ed727470555。Z 修复按其两实际前像交付，随后 ROOT 通报已应用 428e；本 agent 没有操作 branch/ref。

研究源完整阅读40件、433,058 B、10,213行。与既有[53件生产账](https://api.github.com/repos/TrillionniumFoundation/hepta-private-ci/git/blobs/a1c72aba469a920fe78c7af49cdd9a1b7e80207b)逐路径/blob去重，仅NDU lib和Cargo两件同字，故相对该特定账新增38件；不声称对所有更早审计全局去重。main另全文读3件、28,351 B、727行。合计43个固定source/blob条目、42个路径、461,409 B、10,940行。

目录发现采用有界、分层、非递归Git tree。对研究40路径另查main的15个必要目录树：37件同blob、1件lib不同、2件研究状态文档路径不在main。不同lib与新增generation_rollout两源另全文读。文件计数、符号搜索和原件哈希不等于未读文件的语义审计。

READ_LEDGER.json逐件记录全文身份、固定ref、旧账关系和角色。部分真实生产桥沿原53件账引用，没有重复计为新增全文。GIT_OBSERVATIONS.json保留正常ref/tree、有限符号定位和事实原件；没有新科学执行。

## 2. 研究计划实际要求什么

| 原文 | 已明确的条件 | 本轮判断 |
| --- | --- | --- |
| [NDU_FBSDE_SPEC](https://api.github.com/repos/TrillionniumFoundation/hepta-private-ci/git/blobs/d7ecc62df03eb1cf9456787b5cc7d916c414b258) | 独立目标/终端结果、前后向driver联合约定、条件信息/duration/stopping/censoring、协方差/单位/Z坐标/residual，学习时间与推理深度分开 | 不是任意网络输出接到Z即可；本次bug违反已写明的坐标约定 |
| [LEARNING_SYSTEM](https://api.github.com/repos/TrillionniumFoundation/hepta-private-ci/git/blobs/69586987a4e1eb734f36f301ddc8cf2982fc9e99) | 行为propensity、watermark、censoring/confounder、ESS、时间外保留集、固定外部评价、next-snapshot候选 | 原件完整或内部目标下降不替代这些统计条件 |
| [共享实验](https://api.github.com/repos/TrillionniumFoundation/hepta-private-ci/git/blobs/63972d4e099cc64cf9f7205db8b1505b19cb7be4)／[EXPERIMENTS](https://api.github.com/repos/TrillionniumFoundation/hepta-private-ci/git/blobs/0e25d1a2d525d963b8c3b1f9f288693eba6a024b) | baseline/对照臂、注册输入、校准、host envelope | 离线/有限codec结果按固定输入类登记，不扩为自然总体优势 |
| [shared-stem设计](https://api.github.com/repos/TrillionniumFoundation/hepta-private-ci/git/blobs/dfac1dfdcd5696ba9fa7fbccd76b2aa6d453e468) | modality frontend、共享latent ABI、Cell head、明确decoder receipt、alignment/OOD、实测RSS和尾延迟 | 参数量估算不是RSS；decoder及完整成本仍须接入 |
| [ARTIFACTS](https://api.github.com/repos/TrillionniumFoundation/hepta-private-ci/git/blobs/ac2df6e72356bdc3fe200a3945519dbd3bad7d3d) | code/weights/preprocessing/normalization/runtime/state/lineage/rollback/revocation共同绑定，注册producer/consumer | digest固定字节和声明，不认证来源、充分性或部署资格 |

[ALGORITHM_STATUS](https://api.github.com/repos/TrillionniumFoundation/hepta-private-ci/git/blobs/321043a74fb2984955228a740ed10d585f59eb75)与[ALGORITHM_SPECS](https://api.github.com/repos/TrillionniumFoundation/hepta-private-ci/git/blobs/776421a7477af1e71f181cf613e245e10fd9b9f7)中的closed限定规格状态，并明确implementationState=not_implied、capabilityClaimState=unchanged。因此不应机械改为open；真正需要修正的是已被新原件否定的当前进度快照。

## 3. 论文来源与证明范围

[PAPER_TRACEABILITY](https://api.github.com/repos/TrillionniumFoundation/hepta-private-ci/git/blobs/58fc422b753dce1992bb95b80a79adeea72d486e)前三个NDU条目锁定publisher abstract，所用声明有摘要位置；theorem/equation和fullTextUrl没有虚填。Holder-Q条目锁定短文范围，另列完整arXiv链接。登记没有声称摘要验证了全部FBSDE定理。

[PAPER_EVIDENCE_BINDINGS](https://api.github.com/repos/TrillionniumFoundation/hepta-private-ci/git/blobs/ec3fce8a57b3a992d6717e8459b46d5629563020)将七份证据绑定到历史提交。本轮读完整登记及来源字段，没有重新下载、重审全部七份外部全文。此前control/ROOT的一般g、正权数值、unknown-cost、计算率和common-profile专门推导是另一证据链；不冒领其重审，也不把“本轮未重读”写成全团队从未读过。

Z是噪声敏感度，不是参数梯度。共同Brownian表示、可预测信息、联合条件分布和统一误差不能由非零digest推出。有限entropic、确定性Q32、离线rollout和一般非线性g各有不同可行类。

## 4. 真正可调用的数值路径

### 4.1 确定性递归与两个研究CLI

[recursive.rs](https://api.github.com/repos/TrillionniumFoundation/hepta-private-ci/git/blobs/e471d92e69c160f9f5c82727e1ce6b7a1be0ed2d)明确实现有限、标量、zero-noise Q32：U[k]=project(instant[k]+discount[k]×U[k+1])。它校验1..512 horizon、事件顺序/唯一性、必要摘要、边界及discount∈[0,1]，保留projection_count。没有隐藏的秒/微秒转换，也没有实现一般learned FBSDE；duration和discount来源须由调用profile另定。

[group-control CLI](https://api.github.com/repos/TrillionniumFoundation/hepta-private-ci/git/blobs/5131aa8155846acaa848fadbb985afeddaf9216a)真实解析≤16,384 B规范ASCII、1..16情景，核时间关系与完整概率质量，逐情景调用原recursive evaluator，再用向下界与STOP比较。人工terminal明确是算术零边界，forecast不是已观测outcome。输出support_certified=false、production_owner_integrated=false、general_fbsde_solved=false。

[group-replay CLI](https://api.github.com/repos/TrillionniumFoundation/hepta-private-ci/git/blobs/2a4eb100ac0b362735e20f1afac3dbea98be55b2)真实解析≤131,072 B离线序列并调用同一evaluator，返回Q32路径及摘要，没有authenticated owner、模型执行或效果派发。两个入口是实际实现，也不是四模态生产闭环。

### 4.2 条件矩、回归与已交付修复

conditional_moments、covariance、covariance_profile、coefficient_profile、z_conversion及其相关测试已全文读。条件矩中心化；Increment存Σ，RatePerSecond存Σ/Δt而cross moment仍为B。缩放Cholesky及两次三角求解最终都解ZΣ=B；中间三角变量不是最终返回的白化Z。

对m=Lξ，独立白化head满足Zξ=ZmL，转换器解ZmL=Zξ。旧bridge对已经是Zm的ZEstimate仍允许WhitenedIncrement，会再乘一次L的逆。错位在量化之前发生，小residual也不能修正错误坐标标签。

[最终两源交付](https://api.github.com/repos/TrillionniumFoundation/hepta-private-ci/git/blobs/d612c91db4ea9c939ac05d7cf65ef2f16c097c62)将6643f52a/274029ed更新为8bd0abef/6faa4760，+94/−3。生产仅在原ProfileMismatch分支要求OriginalIncrement；通用admission/converter仍允许真正独立的白化head，公开签名、digest framing、数值范围、cfg和DENY_ALL不变。ROOT已按前像应用为428e，当前645工程门不覆盖此修复。

两条新增测试实际调用moments→solve→projection：非零均值、非单位非对角协方差、Δt=1/4，覆盖Increment/RatePerSecond；负例拒绝原回归再次白化，同时验证真正白化输入正常转换。两叶尚未运行。[独立peer](https://api.github.com/repos/TrillionniumFoundation/hepta-private-ci/git/blobs/ac726e1b6996aee1c50d4954b981f66fbfc11ed7)另给有理例，说明错位可改变一般g(z)和有限一步排序；这是手推分析，不是已观测生产策略失败。

[stochastic admission](https://api.github.com/repos/TrillionniumFoundation/hepta-private-ci/git/blobs/64ce0c612f4212fa0465177a74036b1cf3667e22)及549行测试全文已读：它核projection/profile、当前artifact、独立evaluator等，不重推坐标；现有签名fixture为OriginalIncrement。DENY_ALL/currentness继续有效。新门不认证训练样本、联合分布或激活权。

### 4.3 当前main新增离线联合生成适配器

main的lib相对研究lib仅多一个module声明和五个export。新[generation_rollout.rs](https://api.github.com/repos/TrillionniumFoundation/hepta-private-ci/git/blobs/abf18e6da5af97fe5960c1a73e278a465f2dcd9d)335行与[tests](https://api.github.com/repos/TrillionniumFoundation/hepta-private-ci/git/blobs/3573a3563a4d01de6092816b9402c446bb48f23c)182行已全文读。

它将≤1 MiB、≤128候选的严格TSV，转为每个完整联合rollout一份UtilityContribution，再调用evaluate_candidates_with_policy。要求至少两模态、精确requested mask、独立modeled-units/measured-seconds上限、逐行scope digest、唯一support和精确零效果abstain；ns向上换为Q32秒。非abstain的零时长拒绝，缺模态归hard violation。

这是实际NDU evaluator入口，不能沿旧报告写“没有任何多模态结果消费者”。但它调用纯policy-bound evaluator，不是NduAuthenticatedOwner的生产激活；模型/source/metric pins由caller给出，记录未在此认证，不执行模型或动态策略。八条新测试只是定义，本轮未跑，旧3a8也不覆盖。main模块未自动合入固定研究源，不能直接用main整份lib覆盖研究分支。

## 5. Cell／owner真实链及表示断点

以下沿原53件账确认，不重复计数：

- 窄terminal已有真实源→签名训练关系→owner with_writer fit→candidate→受检发布/载入/使用。process-memory、private table、durable attempts、显式恢复分别有范围，不能说全部learner不存在。
- F32WordStemProfileV1.project保原words、slot/raw-unit/声明身份，调用实际冻结MultimodalStem；F32WordCellProfileV1.bind再将同一canonical CellStepInput、完整mask、三u64和带presence/length的有界bytes纳入私有输入。
- f32_word_cell.enter/execute走真实Cell owner/control，只读recover不重派；排队时重新观测的clock用于admission/deadline门，不重写bind当时的numeric feature。
- SharedFeatureBatch→CellHead→CellEvidence→group_cell_observation_from_evidence_v1→Group已存在；Q24 value/uncertainty扩为Q32，资源为execution_micros+queue_age_micros。
- 645aa9e把完整NDU EvaluationReceipt、Sparse checkpoint/signal经私有numeric facts从pure prepare携带到admission后；不在prepare提前执行或取得权限。

尚没有一个共同实现将自然四模态producer的真实输出词→共同profile/权重→实际head→有界输出bytes/decoder→独立outcome贯穿这些链。shared_encoder和现有model_worker_stem返回Q24/reader，不是已经持有原F32词的同一生产对象；包装caller receipt不能完成来源认证。

[共同profile设计和peer](https://api.github.com/repos/TrillionniumFoundation/hepta-private-ci/git/blobs/32520a92e82f2ac8e2899a3df529806ed7fceb73)已区分训练typed16/tanh、生产20维stem及Cell辅助状态布局；Route A具体接口由control独占推进。新维度、时钟缩放、缺失位语义须由明确profile、真实导出原字及相应训练定义承载。没有默认头、假权重或自动继承旧校准。

阶段顺序仍是utility先消费caller contributions，随后处理neural facts。保留receipt不是同轮neural输出已经反馈utility；应明确post-observation或next-decision。budget_micros的elapsed门也不自动成为效用状态。

## 6. 时钟、预算和失败成本

| 接口 | 已有事实 | 不能据此推得 |
| --- | --- | --- |
| F32 Cell bind | remaining=请求deadline−请求monotonic，不一致/下溢拒绝，时钟分limb真进feature | 排队后feature自动更新；fsync/ACK/effect时仍未过期；全局Markov充分 |
| inference owner | control调用、queue样本、pending/readback/commit；OwnerAfterControl保原Result和owner错误 | Err必然执行native；原返回已通过输出验证；缺测费用已计量 |
| process-memory V2 | OS来源、baseline、高水位前后窗口、原steps/elapsed；缺测拒绝 | 高水位差是独占本次peak；CPU/RSS已换成效用价格 |
| terminal attempt store | 原start/final、只读unknown/恢复、旧ID不自动重训 | 所有NDU/Cell入口共有durable settlement，或已得有效统计样本 |
| Group observation | 已知execution+queue微秒checked sum；future quote单独preflight | 未知失败可填0；报价是实际成本；preflight已保留预算/派发 |

[InformationCostJournalV1](https://api.github.com/repos/TrillionniumFoundation/hepta-private-ci/git/blobs/a2fff133e3a1ef65b6a353a8700a6e0f3a90c553)是已实现的纯内存有界算术账。Pending/Unknown的observed_total为None，绝非零；同intent已有reservation不重新使用，overrun可保留并阻止后续reservation。注释要求调用者派发前durable persist并fence unknown。该模块没有文件、fsync或owner dispatch，不能因名称journal就当成耐久费用结算。

同模块gross/backup/pre_spend保完整law覆盖、同目标scope、非负费用及未知拒绝，确定费用只扣一次。它没有从Cell原Result或OS rusage自动取得价格。当前main有界符号定位只命中该模块/lib/tests；这不是固定全仓“外部调用者不存在”的证明。既有53件已读文本也没有显示它与durable attempt已经组合。

[Group](https://api.github.com/repos/TrillionniumFoundation/hepta-private-ci/git/blobs/5557036931785474c250d74253cac1226d8104fe)540行及524行测试全文已读：cost_micros为u64，累计超ceiling拒绝，恰耗尽仅abstain；正gain仍要胜过合法abstain；future preflight重算同decision/current owner。应保留这些正确门。缺口是已知/未知/失败费用的typed分流、可信价格口径及实际owner reservation组合，不是删掉全部旧费用代码。

成功、失败、timeout、未知终态与删失不能随意从同一denominator删除。LEARNING_SYSTEM已有propensity、watermark、censoring/confounder、独立外部目标及时间外验证要求。历史unknown仍为null；丢掉unknown行会改变数据分布，费用总和或源码测试不能证明校正有效。

## 7. 已运行、失败、定义和证明如何分账

本轮直接解析原[3a8执行回执](https://api.github.com/repos/TrillionniumFoundation/hepta-private-ci/git/blobs/eb555741ada9be73b8279c1e851b08d772d388f8)、[JUnit](https://api.github.com/repos/TrillionniumFoundation/hepta-private-ci/git/blobs/ead3fa5ee72f95a6d48fc6a4726d7a77d9dfa792)及stderr摘要范围，没有重跑。

XML共814：Agentd317/343成功、26失败；NDU153/153成功；Neuron318/318成功。XML skipped=0，nextest另报6 skipped。整体gate=false，test exit100，fix/fmt not_started；旧失败不是新源码通过。

本轮五类旧测试的原回执source pin与审阅blob逐项相同，XML名字唯一命中：coefficient3、covariance9、information-action13、Group17、recursive12，均是该旧源实际成功。它只支持这些精确旧叶和输入；coefficient三旧叶成功没有覆盖本次double-coordinate case。新两个Z回归叶未执行，main generation_rollout八叶也不在该运行身份。

26失败均已定位同一Fleet fixture初始化。5fb的两源修复、645的carry分别已应用；[7ff RUN](https://api.github.com/repos/TrillionniumFoundation/hepta-private-ci/git/blobs/44573ad0c27da35df74e937e0e7ef1bb15a946f3)固定645、280源针/45必要叶。ROOT报告新run50450251606仍只覆盖645；428e Z修复需要自己的固定source验收。已发布不是通过，新总数未知。

V10[最终收件索引](https://api.github.com/repos/TrillionniumFoundation/hepta-private-ci/git/blobs/88c760f06d287db2a0ce97046ed73f8342f501c7)确认69业务原件972,935 B、27正常读取原件、完整115,200 B stdout与receipt原字相同/0stderr；接收端没有再次读取大媒体。该原件齐全不推出P/E、64-bank、训练或自然收益。first12、finite codec、positive/signed grid和HIA整数核各按原来源保留；本轮没有重读全部旧科学ZIP或把它们合称端到端实验。

## 8. 最小可实施后续

| 优先项 | 下一增量 | 必须保留的门 |
| --- | --- | --- |
| Z坐标修复 | 428e已应用；准备独立固定源正常whole NDU工程门，保两新叶和旧全部scope | 不改通用whitened converter，不借645通过，不改变authority |
| 共同训练/部署profile | control的Route A明确训练层、导出原字、量化/mask/clock布局，接真实既有projector入参 | 无默认随机头/假权重；未有校准则不激活 |
| 实际producer | 真实worker/host owner返回路径产生私有观测结果，再调用现成project和bind；保raw/unit、完整词、runtime/artifact/currentness与失败回执 | Q24 reader不冒充原F32 producer；caller声明不授予来源/运行资格 |
| 下一决策消费 | admission后把numeric facts交既有CellEvidence/Group或下一轮contributions，明定post-observation | prepare无持久副作用，不冒称同轮循环反馈，同query/objective/完整候选 |
| 失败费用/统计 | owner绑定Measured/Unknown/Pending与原attempt/request；已知时间走旧Group，未知走显式不可用或有可信上下界的新版本 | 不把null换0，不把报价当观测，不自动重派，保单位/删失/调用与返回的区别 |
| decoder/outcome | 真实decoder/effect receipt、完整输出bytes/时间/资源及独立observer进入下一代dataset | 缺通道保持unavailable；hash-only占位不等于四模态完成 |

本轮只为确定的坐标bug准备生产改动；其它项给真实切点和缺失条件，没有制造producer或grant。Route A由control独占，工程事件由ROOT独占。

## 9. 过时进度声明的独立文档候选

CURRENT_STATUS_20261214_ZH.md在7ff仍为d4fbc14，当前表还称3a8门queued、V10的68叶和完整stdout仍收件。原件直接否定这两个时态；645纯阶段carry和新固定事件也未写入。

随包当前快照候选仅作唯一文本替换；加入ROOT刚应用的428e Z事实，同时明确645门不覆盖它。完整“此前固定来源证据”及其后负结果逐字不变。新文档不推断新gate通过，不写P/E成功、科学环境全恢复或HIA新运行；不修改实验定义、旧回执或论文归因。精确数量以DOC_EXACT_DELTA和检查记录为准。

## 10. 未覆盖和未执行

本轮没有全仓逐行语义覆盖、外部消费者穷尽证明、全部论文全文再验证或未读接口闭合证明。main新适配器没有编译运行；main/research差异不通过整文件覆盖解决。没有新H、模型、RNG、候选AST/import、Rust编译/测试/formatter、tree/commit/ref。全部以Git原字保存，不声明离线workspace已写入。

检查仅核原字/哈希/路径/XML和文本差分。两次数据观察器错误（不存在的临时store键、把正常H原件映射误按数组计数）均保留；修正为明确commit/tree对象与Object.keys计数，未执行候选或改动原件。

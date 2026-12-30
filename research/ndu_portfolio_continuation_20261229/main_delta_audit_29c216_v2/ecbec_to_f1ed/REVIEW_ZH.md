# main 固定增量审计：ecbec8d2 → f1ed9b47

## 结论

固定增量只含两次提交：ecbec8d2b56780f706d6e0d5b44fc528086f6700 → bdd036892a582be0d55c5c093a8b592c4c91dd3a → f1ed9b4708b50828590ca4a82996b8d679c01470。完整树比较确认 **9 文件、5 目录新增，41,628B；既有文件修改/删除/mode或type变化均0**。

与上一轮仅新增理论文稿不同，本轮新增了三份 Python 原字，共315行，其中 contract.py 和 exact_update.py 构成一个可调用的精确有限联合 belief 核。它仍置于 source_drafts_v1 的恢复目录，没有 CLI、资格runner、独立oracle或实际执行记录，尚未连接 encoder、NDU critic、owner或真实自然条件律。9件全部全文审阅；本审不执行候选。

## 1. 精确树关系及覆盖

| 截止 | 根 tree |
|---|---|
| ecbec8d2b56780f706d6e0d5b44fc528086f6700 | 6f4da34c15b1275e89e46c18b99150fa15441845 |
| bdd036892a582be0d55c5c093a8b592c4c91dd3a | 3a36ca7390f8e4cbb6e9bfdf95dbf1e6fd058225 |
| f1ed9b4708b50828590ca4a82996b8d679c01470 | 13a758266ef86ef9027a6783816d816b9a757d0f |

完整 commit 原件分别确认唯一 parent。REST compare 的 ahead=2/9 additions只作发现辅助，最终结论来自 direct tree sibling 全比较：根56项中55不变；research173项中172不变；continuation原61项全部同字，唯一增加 source_drafts_v1。新子树全部展开，含 history 和 science_repo/exact_finite_belief_v1；两次分别新增4/5文件。所有16个唯一 direct tree均truncated=false，其中3个基准原返回从上轮不可变读集复用，13个本轮新读。

[CHANGE_MAP.json](https://api.github.com/repos/TrillionniumFoundation/hepta-private-ci/git/blobs/cf110ecb4162bc194cbb9e001197823c24880169) 保留全部 sibling 描述、各步与总差异、227映射继承及恢复清单关系。[ALL_GIT_ORIGINALS.json](https://api.github.com/repos/TrillionniumFoundation/hepta-private-ci/git/blobs/521f16982ac88115c218bce9b2451ae4f05962b5) 保留21份commit/tree/compare原封套和9份完整文件返回。

旧库存39,827路径（34,367 blob/5,460 tree）加本次9/5，得固定截止 **39,841=34,376 blob+5,465 tree**。这是旧完整库存加完整增量，没有重新宣称一次全仓递归枚举或全仓语义全文审阅。

fa24ba17912cf340026b16662e2a3682af198858 的完整 commit 另作辅助保留；其 parent是9dff540f8837b3dfe08f7def9da1c8a3614a04a1，未处于本两提交链。root已澄清fa24来自PR8806的base.sha观察，不是直接main ref；本报告不推断main发生非快进变化或原因。WSP文件不在本固定增量，未将其结果或大原件算成本轮新增读集。

## 2. 全文文件清单

共同前缀：research/ndu_portfolio_continuation_20261229/source_drafts_v1/exact_finite_belief_core_recovered_v1/。全部mode100644。

| 文件 | 字节 | Git blob |
|---|---:|---|
| INTERFACE_MAP_V1_ZH.md | 3206 | [83924330bc05880634518c5b8b4faa35d4d3a631](https://api.github.com/repos/TrillionniumFoundation/hepta-private-ci/git/blobs/83924330bc05880634518c5b8b4faa35d4d3a631) |
| MANUAL_CASE_PLAN_V1.json | 6072 | [dc8969f6c51d942173f03bd370049a95691d8444](https://api.github.com/repos/TrillionniumFoundation/hepta-private-ci/git/blobs/dc8969f6c51d942173f03bd370049a95691d8444) |
| PROTOCOL_V1_ZH.md | 10080 | [95b4c13195dd7d1766317ff26d700bff6fff6ed0](https://api.github.com/repos/TrillionniumFoundation/hepta-private-ci/git/blobs/95b4c13195dd7d1766317ff26d700bff6fff6ed0) |
| RECOVERY_MANIFEST_V1.json | 4350 | [c6af7e94d90a967faf59fb9d804f09ad8d334cec](https://api.github.com/repos/TrillionniumFoundation/hepta-private-ci/git/blobs/c6af7e94d90a967faf59fb9d804f09ad8d334cec) |
| history/SOURCE_CANDIDATE_V1.json | 1548 | [5d5fc17b095d72f6220e3796449a87e629fa6106](https://api.github.com/repos/TrillionniumFoundation/hepta-private-ci/git/blobs/5d5fc17b095d72f6220e3796449a87e629fa6106) |
| history/SOURCE_FREEZE_V1.json | 3547 | [0a4a6d8aaabfacf7d8fae2a7ad0dff1fe55b9952](https://api.github.com/repos/TrillionniumFoundation/hepta-private-ci/git/blobs/0a4a6d8aaabfacf7d8fae2a7ad0dff1fe55b9952) |
| science_repo/exact_finite_belief_v1/__init__.py | 85 | [4ba31740f8cf427db00eff1f29e354c266f4d25b](https://api.github.com/repos/TrillionniumFoundation/hepta-private-ci/git/blobs/4ba31740f8cf427db00eff1f29e354c266f4d25b) |
| science_repo/exact_finite_belief_v1/contract.py | 7432 | [71bcd86eb33a94e535a2e5f9e56585daf12cc6c0](https://api.github.com/repos/TrillionniumFoundation/hepta-private-ci/git/blobs/71bcd86eb33a94e535a2e5f9e56585daf12cc6c0) |
| science_repo/exact_finite_belief_v1/exact_update.py | 5308 | [914b785b1747f3477eb2cddd0d9d75a42157d467](https://api.github.com/repos/TrillionniumFoundation/hepta-private-ci/git/blobs/914b785b1747f3477eb2cddd0d9d75a42157d467) |

类别为3 Python、2 Markdown、4 JSON。三份Python分别1/198/116行，本轮只静读，未做AST/import/update。

## 3. 新增核确实实现的范围

唯一算法接口是 exact_finite_belief_v1.exact_update.update(request)。它接固定有限先验 b 和联合核 K[a][x][x′][(s′,o)]，不是接四路独立似然再相乘。隐藏状态/动作各最多8、联合观察最多16；全部概率必须 exact Fraction、非负不超1、分子分母至多64bits。普通dict键集合与tuple维度、动作/观察目录、context/origin SHA语法均严格检查。

全部动作的每个当前hidden行都必须精确归一，不能只检已选动作；prior也精确归一，不做clip-renorm。对所选a，按原代码顺序计算 m_y(x′)=sum_x b(x)K_a(x,x′,y)、q_y=sum m_y、正质量时posterior=m_y/q_y，并再次核q总和与各正质量posterior归一。三份Python的标准库及包内contract依赖在恢复文件中闭合；这里没有声称已import。

三个状态有实际不同含义：PREDICTED_ONLY不提供新提交状态；UPDATED仅在真实观察键已声明且q>0时提供posterior/s′/step+1；SUPPORT_MISMATCH保留观察q=0但新posterior/state均None。字母表外观察提前拒绝，不补epsilon、不均匀占位。预测表中的reachable分支不是已发生样本。step+1只是本核索引，不证明一次免费NDU backup或符合某个别的profile时钟。

快照及结果使用tuple/frozen dataclass，canonical wire把Fraction编为十进制字符串对，保留完整输入/结果bytes和内容hash。外部origins只做关联与语法检查，结果明确 provenance_authenticated=false、actual_encoder_connected=false、critic_evaluated=false；自然核误差、学得prior误差、校准覆盖、物理成本及integer limb work仍None。任意正确格式SHA不能认证真实episode、可见时刻、owner权限或防回滚。

工作台账不是只计所选Bayes：最大输入8192 kernel系数+8 prior，全部复制/显式gcd/归一在内。源码循环与协议的9496加法、1024乘法、128除法、82归一、最多226零构造一致。最终结果wire前的work快照与返回的最终work分别标明，后者包含结果编码/hash。这是有限Python层操作/表达式计数，未计尽Fraction库内部gcd和大整数limb，更不是wall-time、I/O或owner费用。

该实现是“给定有限联合模型下的精确belief代数”。它不证明输入prior/核是自然世界真实条件律，不计算NDU、critic、费用、风险、梯度或策略最优值，也没有训练encoder。后续continuation必须在(s′,posterior)上接同一冻结critic，不能用hidden-state均值替代。

## 4. 恢复边界和未关闭资格

RECOVERY_MANIFEST标记 EXACT_PARTIAL_ORIGINAL_RECOVERY：原8件源码只恢复6件，即3 Python+协议/手工计划/接口表。另有原candidate、freeze历史和新恢复manifest，因此当前增量共9件，不能把“9件当前文件”写成“原8件完整恢复”。

仍缺原 SOURCE_PINS_V1.json（1640B，声明SHA256 2e3ba7a3a21d9ce2e95278522095b60074c58611dee2b1ac2b92716b61c54aed）及 freeze_source_only.py（6375B，声明SHA256 36ba400c26c383b3bc75dfc110b8646ff6cfa0843e440684a4fe14423851293b）。两者不是当前update的包内import依赖，但原完整冻结/来源工具链不能称已经恢复。协议中“SOURCE_PINS随包”的历史句须连同此恢复限制读，不能当当前文件存在证明。

本审将8条恢复文件描述逐项接当前Git blob/长度，并把其中6条接回历史SOURCE_FREEZE的同字节/SHA字段。历史声明AST=4属于含冻结脚本的原包，不是本轮对3Python做的新AST。恢复来源和旧review声明均保留；原6637B core review正文当前不可用，不能重建或扩大为本轮独立资格。

MANUAL_CASE_PLAN固定8个功能/合同结果+20拒绝，共28个future update。P03明确一份联合观察反对重复独立乘积；P05是观察落在模型零支持的合同失败；P06保留稀有正支持不补epsilon；P08为最大维度工作计数。它们只有手工输入/预期设计，没有已执行28/28。恢复manifest还声明资格入口有两项阻断，但对应资格源/完整peer未在这9件中，不能猜其具体内容或由本次源码阅读宣称已关闭。

## 5. 对原训练/源码恢复映射的影响

根、research及continuation的未变sibling身份覆盖所有旧实现和旧结果。codex-rs仍899b9ba2c526fecd19c99c462736d79f7cbf3166；experiments仍cec5343fc5f6b7c793aacf3e5390a969c704d967；tools仍1a0821e1fa4756331d2f138b7d9b5270e80d8127；continuation/natural_inputs仍4a878346371c28623c2c5a5d9718812e651c8712。

因此旧24更新/384反传、语音不利结果与失败原件未被本增量改写。本轮没有新训练、模型权重、actor critic、HIA/native、owner journal/ACK或实际资格结果。新增belief核也没有替换原law-constrained训练理论或其物理条件律前提。

前轮取得的227 canonical映射全部处于experiments/tools/natural_inputs，本次这些cover tree仍精确相同；新增source_drafts不相交。故53同字/174缺路径/0不同字继续成立，继承的是旧main逐项结果与新未变子树证明，不是新发了227叶路径请求。research分支的133/94补齐统计仍单列；本轮不触该分支或owner安装源。

fa24辅助commit消息记录了matched-training失败、更低拟合loss却更差task指标、额外动作变化/可达状态及负mean interaction；这些不利陈述原字保留在辅助commit封套。本轮没有读取其大结果档或关键报告全文，不能据commit消息给WSP实际验收结论，也不把不在固定链上的WSP变化并入9文件。没有删除或美化该辅助失败记录。

## 6. 最小下一步与本次审计结论

最小可执行推进应是另立28例资格源：固定精确输入构造、独立整数/有理Bayes oracle、三种状态和20拒绝的完整结果、完整输入/输出与工作台账；在首次调用前保存有界原件，绑定实际runner、normal、CPU/AS/work/close及失败前缀。协议中的1CPU、AS256MiB、60/90/120秒目前是future proposed合同，没有现成CLI/受审外层，不可直接当可派发源。

随后才是实际episode可见证据→量化有理prior、真实联合核/共同动作→本核、(s′,posterior)→同一critic、owner计费和防回滚的适配。模型误差、支持不足、校准覆盖和过滤信息类仍需独立证据；精确Bayes代数不自动使学得encoder具备Markov充分性或真实世界校准。

审阅结论是 COMPLETE_FIXED_DELTA_AND_SEMANTIC_AUDIT。没有发现这两核心模块在声明有限模型公式内的确定新增算术矛盾；这不是28例实际通过、完整恢复包准入或训练/部署资格。已知恢复缺件、历史资格入口阻断、未接owner/critic/encoder均保留。

本轮仅Git读取、标准JSON/文本/目录元数据核验及获准immutable blobs；0本地、0H、0AST/import/update、0项目/数学函数、0Git tree/commit/ref/PR。没有追逐f1ed之后的main。全部原Git返回分件保全并完整GET同字；文件名为建议发布名，本地离线目录未写入。后续CI实际与本固定main审计是不同证据链，收到后另行审阅。

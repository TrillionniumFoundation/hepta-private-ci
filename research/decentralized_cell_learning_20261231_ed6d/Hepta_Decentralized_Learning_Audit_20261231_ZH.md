# Hepta 去中心化轨迹学习、权重编辑与 Neural Circuit 审计

R2 当前研究报告 V15 · 2026-12-31（America/New_York；状态截点 2027-01-01 04:58:37 UTC）  
最新完成全路径身份重建的 Hepta cut 为 `66140041a693869ccb76b0953eacbf12fd268857`，根 tree `f9344a70409c85db8dd17e33d4d081540279e63b`。本截点前另观察到 main `ae94c0d8bcaa4da3b396ce8c29099dcfde4c786c`，其新增部分尚未完成同等范围清单，不能混称已全量审读。Chain main 仍为 `660e56ddb933c9a30740599d86ea932d07dc6f5e`。

## 1. 当前判断与实际新增成果

**可实施的路线是：授权可见轨迹 → 可识别的局部学习问题 → 受保护的参数编辑 → 原 owner 采用 → 后继任务消费 → 独立任务收益 → 多运营商保管与结算。局部直接求解、轨迹置信界和若干真实 Rust 功能门已有原始执行证据；生产学习闭环、同预算自然任务增益及教师关闭后的 foundation model 仍未闭合。**

本次新增的联合读出实验回答了 Cell 并发训练怎样合并的问题：固定共享表示下，跨 Cell 的交叉 Gram 统计量通常不可省略；同一先验须去重；SUM 与 MEAN 目标的更新规则不同；连续最优参数必须经过实际编码再验目标与行为保护。未知轨迹研究则实际检验了同时置信界、未访问动作 UNKNOWN、候选和基线双侧误差以及量化后资源拒绝。

| 对象 | 实际结果 | 资格范围 |
| --- | --- | --- |
| 最新完整 Hepta 清单 | 44,566 blobs、7,434 含 root 的 tree 路径，身份重建 0 不匹配 | 全路径对象身份；不声称十亿字节已逐行语义证明 |
| Memory004 原项目门 | 772 通过、0 失败、6 跳过、30 二进制；PR #8923 已推送 | 固定既测源；测试后机械 fix/fmt 差异另记，默认关闭 |
| 组合003 | Bazel 与 CLI 实际 exit0；两次项目测试外层均在编译监控阶段失败 | 新项目测试通过数仍 0；失败与清理原件保留 |
| Chain C32 合法源 | 新 source gate 44/44、boundary 242/242 及 fmt/graph 通过 | 本地合法源 `0fea373f`；metadata 原请求 UNKNOWN，远端发布未闭合 |
| 联合读出 Direct001 | 18 主组、299 检查、34 typed 拒绝；47 独立 fits、656 保存值比较 | 单次 x230 执行，固定有理读出；原件 46 文件完整回读 |
| 未知轨迹 Confidence005 | 23 主控制、5 精确概率参考、4 闭式率参考；单次 exit0 | 有限合成观察律，未访问动作仍 UNKNOWN；没有自然轨迹资格 |
| 原物理 reset | 19 案例、107 检查，7 严格改善、2 同值、10 拒绝 | 原连续再生公式上的有限参数网格 |
| Circuit 占用流 | 31 案例、403 检查；最终编码资源门 | 固定有限已知 SMDP 与完整成本 |
| 内部/仿射/Markov 编辑 | 分别 9/330、8/203、7/2109 | 各自固定源与一次原执行，计数不混加 |
| Walsh 渐增 Cell 理论 | 完整平方风险一致性推导、数据/参考/外层已冻结并独审 | 本截点 0 新执行；不伪称已学 foundation |
| 原 HMM checkpoint 编辑 | 真实 actor/两份权重已静审，矩反演与 BP 源已独审 | 数据、实际拟合和原 actor 执行尚未开始 |
| HIA 联合读出 | 源审、对象构建及共享链接已有单独结果 | 新 VM/native 次数 0；原失败桥与 UNKNOWN 仍保留 |
| CI #8906 | source-head 成功；base-merge 明确失败；required 尚未成功 | 平台合并对象与事件对不一致；新显式合同仍仅源码 |

续进实际始于 **2026-12-31 08:33:04 纽约时间（13:33:04 UTC）**。本截点约 **15 小时 25 分**，尚未达到 20 小时。没有创建定时续研任务；研究继续以推导、源审、真实实验及提交推进，不将旧结果复述、只读复核或等待计作新科学实验。

V14 固定报告与所有旧失败保持可查：[V14 原版](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c90ef69931a6c90bfee6e5b04dcae18005edea3b/research/decentralized_cell_learning_20261231_ed6d/Hepta_Decentralized_Learning_Audit_20261231_ZH.md)。


## 2. 双仓最新进展：清单、源码、实际执行分开

### 2.1 Hepta 最新完整范围与阅读深度

固定 `66140041a693869ccb76b0953eacbf12fd268857` 有 **51,999 个非 root 条目：44,566 blobs、7,433 子 tree、0 gitlink**，逻辑文件总量 **1,083,954,017 B**。7,434 个含 root 的 tree 路径对应 6,714 个唯一 tree；全部 tree 对象身份重建不匹配 0。三次未截断的根/research/cell_system_review 递归读取组成完整清单，不将被截断 compare 当全量树。

完整 JSONL 为 10,387,168 B，SHA256 `6805c2fdf7416892e9046450074e53d00f7aadc62a6b2ebfc8cfc36b0c85a15a`；gzip 为 1,906,531 B，SHA256 `c8fde2bd2771fa4ca454947a9664d535cb1e689791b070f928306c940c5c322a`。相对上一完整 9bb cut，24 个 blob 路径、36 个全部类型路径变化；24 份原件共 311,925 B，全部 Git 身份核对，22 文本与 2 NPZ。变化都在研究目录，没有生产源码变化。

语义阅读集中于当前 README、canonical materialization 结果、新诊断终态、HIA frame 接口、两份 HMM actor 与诊断合同；完整路径身份并不等于全仓语义证明。原 canonical materialization 覆盖 10,802 路径、17.647461 秒 exit0，但其固定 codex tree 并非整个 main checkout。原新诊断外层 exit0、两模型 32,768 步、保存值核验另有原件；此处尚未阅读全文逐家族指标，不能据摘要宣布收益。

本截点前新观察到 main `ae94c0d8`，属于未完成同深度清单的后续增量。分支枚举窗口分别观察 Hepta 6,562 个、Chain 554 个唯一分支，读取不是原子快照，也没有因此声称每分支都完成祖先和语义合并审计。并行 HIA 分支保留。

a884 及更早完整清单、原失败和来源仍在 [既有清单](R2/latest_a884/MANIFEST.json)。新 cut 的身份摘要见 [661 清单记录](R2/V15/LATEST_COMPLETE_INVENTORY.json)；原大清单的恢复与发布另记，不以重新整理的摘要替代原清单字节。


### 2.2 新主线的 HCSN 与 NDU 成果

对 a968 新增理论、实现及原结果进行固定来源审阅，结论如下。

| 路线 | 已有证据 | 仍然开放的边界 |
| --- | --- | --- |
| 任意先验停止场 | 已知静态二元观察律上的有限赔率轨道、Bellman 解；32/64 位两个独立 profile | 自然轨迹的观察模型识别、跨 profile 兼容与真实当前性 |
| 有限观察额度 | 原单次 6,328/6,328 检查，53 个主要头、536 行；H 实测 0、1、3、6 | H=64 是允许上限，不是本次已测范围；没有真实 owner 额度/截止资格 |
| 有限终端效用 | 原 15 头、44 行、166 个 Q；13 次编译及 2 次正仿射目标变换 | 目标变换保持策略，不是同目标收益或学习新能力 |
| 多观察通道 H/M 缓存编辑 | 有限窗口、proper 策略、完整 Bellman 校验的条件理论 | 本次范围内没有对应已运行实现；单通道三对角优势不能直接搬用 |
| NDU TV24 | 原 24 候选调用：10 返回、14 拒绝；10 独立参考；原终态 exit 0 | 固定精确律/CDF，不是耦合非线性 NDU 全局极值或自然收益 |
| 两矩核、TV104 适配 | 原两个 ordinary unittest 各 8/8，通过日志和终态已读 | 51/21 个 API 位置是静态计划，不是新增动态计数 |
| 有号联合DAG/TV104-DAG | 原ordinary分别8/8、10/10，终态已读 | 固定有号联合语义，不是自然数据或全部动态策略 |
| approximate inner gap | 原22候选：8返回/14拒绝，8独立参考、原终态exit0 | 真实MP1/P256 future producer仍未接通 |
| 原四模态执行器 | FourRegistry、JointForward、JointOwner 及旧目标实际动作/恢复证据 | 新 P256 目标、配对自然数据、真实未来 producer 尚未接通 |

HCSN 的 64 位 loader 会重求解；32 位及有限效用 loader 重建对象并核 Bellman 行。成本与运行时身份不能因同名而合并。跨实现 16 案例对照在该 cut 只有派生摘要，原 JSON 尚未上传；原 Colab 请求的 allocation/execution/release 仍 UNKNOWN。

本根线程完整读取 NDU 当前架构、多个 README、TV24 参考摘要/接受/终态、两组普通测试 stderr/终态，未重跑原科学。HCSN 子审阅另有 29 个固定 blob 的完整/选段范围索引。见 [HCSN 增量审计](R2/latest_a968/MAIN_A968_HCSN_AUDIT_ZH.md)、[NDU/Cell 复核](R2/latest_a968/NDU_CELL_REVIEW_ZH.md)。

1ca 新增审读还确认：leaf9、Q32桥10、frozen family6均有各自原ordinary通过终态；计划API数量不是动态计量。Gap22实际829 attempted/824 completed primitives、1,683/1,681 checkpoints，失败前费用全部保留。新矩形下界与同点Gap11仍为source-only，不能借Gap22结果。当前tabular检索已有predict→排序→context数值消费；新Memory logits进入Intuition是另一缺口。完整来源/范围见[1ca NDU审计](R2/latest_1ca/NDU_CELL_ROOT_AUDIT_ZH.md)和[HCSN/PRED/Memory增量审计](R2/latest_1ca/HCSN_MEMORY_AUDIT_ZH.md)。

关键工程事实是：普通 Cell 决策仍按合法候选 activation 选一个输出；带有 ndu_snapshot_digest 不等于执行 M20。已有研究用组合接口也不是普通 Agentd 已采用新全局目标。源码存在、固定小模型最优、自然任务净收益是不同完成项。

最新a884另确认六组原ordinary终态：robust9、bridge11、importance-sampling12、pstar8、two-pass9、H36seven，合计**56项通过**；unittest实际时间分别0.483、0.737、0.060、1.038、0.453、0.311秒。78,814,264是two-pass静态逻辑费用上界，不是实际CPU/操作总数；H36seven仅覆盖剩余1/2槽，没有完整36层五策略家族资格。

旧H36正常原件有20次neural调用、36槽、171事件、2,532,864 dense MAC、19,536B输出，文字/图像/语音完成、video未完成。正常流程native setup为1，整个旧资格回执NDU调用为3；全科学13.712519341秒、exit0、训练更新0、尾恢复覆盖未完。两个原blob在03清单已存在，新复制不算新科学。C1后续仅格式化3.305690958秒，最终13源与旧12测试源关系另记，新增测试0，clean-main未取得资格。见[a884原件审计](R2/latest_a884/AUDIT_ZH.md)。

### 2.3 Chain当前范围与C32真实功能资格

Chain main仍为`660e56ddb933c9a30740599d86ea932d07dc6f5e`，根tree`2cf04cbc100c84c59eb8c834532816dcbf116673`。实际集成在[PR #1120](https://github.com/TrillionniumFoundation/Trillionnium-Chain/pull/1120)：C30 source=`e415a434`、metadata=`720d318e`。原34/34 publication与44/44 source控制保留，旧57项不重跑。

**16-worker、4秒压力确认门仍为HOLD_NO_GO。** 七个submission ACK不等于独立确认。C31原job`1a2ce18f20a-13a23-5e95`恢复authoritative failed/exit1，supervisor stdout2,718B无截断、stderr0；三组原门44/44、16/16、44/44通过，project boundary242方法有4失败，先触发“incomplete explicit v31 publication paths”。原失败与后续修复分开保存。

C32 revision002的7份固定源现在有真实结果：新增18方法通过，既有回归另一次24方法通过（observer7、kernel17）。原clippy `-D warnings`、fmt、preflight、diff门通过，测试源与锁前后相同。24项原job`1a2cf03820a-13a23-626d`完整stdout11,139B、stderr0、exit0已恢复；811,254B、248成员原包全部逐项核对。

该接口补同一caller Instant epoch、同步parse/import外侧累计进程CPU计数器、实际PID/TID/starttime/namespace端点、五阶段和尾段。计数器差值是所声明包含窗口的进程累计量，不等于精确request CPU、物理CPU或未覆盖child/deferred费用。原PhaseCost、容量、截止和最终资格门未放宽。

后续12路径合法source封装0fea373f已完成44/44 source与242/242 boundary原门，详见第8节；metadata原请求仍UNKNOWN，远端未发布。18+24功能结果、合法源门与压力HOLD分别记账。见[C32功能资格](R2/chain_c32_actual/FUNCTIONAL_QUALIFICATION_ZH.md)与[原件身份](R2/chain_c32_actual/ORIGINAL_ARCHIVE_READBACK.json)。

## 3. 去中心化轨迹学习应怎样接入现有系统

### 3.1 数据入口和因果条件

观察对象是用户授权的可见输入、输出、工具调用、工具返回、错误和最终反馈。MCP 事件、transport delivery、模型实际输入、decision cohort 是不同事实；当前的可见集合不能自动证明模型消费过全部成员，也不能恢复其他模型未提供的内部推理或权重。

现有 cohort candidate004 已写原 Core response owner 到 AppServer 的 21 路径接线，9 个拟测试方法尚未原生执行。并行 R3 callback-history 有其自身固定源 64/64 记录；本根线程没有重跑，也没有把它与旧公开 MCP V2 的 243 项合成新候选通过数。

一条可训练样本应由原输入/决策 owner 绑定实际可见前缀、模型/工具版本、授权范围、延迟 outcome 和缺失状态。不能把未来结果提前放进输入，不能把未观察的反事实动作当成同质量标签。工具轨迹主要教会条件动作、恢复和格式；是否获得语义能力仍取决于数据覆盖、表示和真实评价。

### 3.2 Cell 不是一个新的独立服务进程

保留现有 Agentd、single writer、learning/artifact owner、Supervisor 和操作恢复。大量 Cell 在同一宿主内共享 encoder、buffer 和不可变版本快照，数值热路径不为每个 Cell 启动 daemon/MCP 或逐步访问链。

新 Cell 需要明确：输入/输出与状态 schema、数值单位、clock epoch、完整参数元组、编辑掩码、局部学习信号、成本、checkpoint、版本转移和失败行为。当前七功能族、十一角色、十七合法绑定可继续使用；实例数由同预算收益决定。

| 功能族 | 优先职责 | 实际需要检验的改进 |
| --- | --- | --- |
| PERC | 共享表示与输入编码 | 跨来源语义对齐、压缩后的任务充分性 |
| MEM | 精确检索与神经读出 | 保持事实/撤销、检索排序、容量与干扰 |
| PRED | belief、时间状态、结果预测 | 校准、多步预测和漂移下保持 |
| CTRL | 价值、路由、规划、停止 | 同一目标与全成本下的实际动作选择 |
| ACT | 有界动作提案 | 原 effect owner 的真实终态与恢复 |
| VERIFY | 独立任务评价 | 未曝光未来任务、最差子组和保持 |
| LEARN | eligibility、局部编辑、候选生成 | 原始目标改善、实际候选字节和失败回滚 |

统一的是计算与所有权合同，可以保留连续/事件态、精确离散控制态和精确记忆三种数值语义。HCSN 不因名称或仿生外形自动成为唯一通用干细胞。

### 3.3 Memory原项目测试完成，真实评分接线继续推进

生命周期审计确认CellPopulationRun冻结完整有序definition表，reset保留旧definition，Sparse split_state是数值payload而非升级授权；原single writer、Supervisor及learning/artifact owner继续承担发布和恢复。

Memory004已实现原认证/持久RunStart → 当前性复核 → 默认None的host provider → 完整record/canonical snapshot/Cell表 → AuthBus/Fleet复核 → bounded runner → HMCELL3 forward → Cell prepare/infer/decide/commit → neural receipt。完整候选集、support descriptor、原artifact manifest与VerifiedArtifactSelectionV1在两个入口复核；CURRENT失效关闭缓存，已提交前缀保留，UNKNOWN/pending不再派发数值，同run重试读取原receipt。003的bias槽位、重入Sparse回退及候选集缺口在004修正，原错误保留。

原项目门已完成：Bazel exit0/442.367768477秒；CLI002 exit0/257.165473353秒；两项目默认测试**772通过、0失败、6跳过、30测试二进制，含10个新增方法**，job`1a2cef09563-13a23-61d5`，wall1003.907855511秒，测试源/锁前后相同。4GiB cgroup观测peak4,294,983,680B，比标称上限高16,384B，OOM0；保留实际数值。CLI001重启中断终态UNKNOWN，原stdout62,573B和含890个NUL的stderr同样保存。

按原项目test→fix→fmt要求，后续fix427.793680437秒、fmt0.664785032秒均exit0，**没有再跑测试**。最终20源相对既测19源包括三文件七处机械调整及格式化：PoisonError方法引用、最后使用Vec克隆改move、未用导入清理、整除表达式。772不是对最终20字节像的新执行。前后像与差异发布在[PR #8923](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8923)，提交`b33580b5ff20f100c9ea2462a3f244a456b530b6`，父`2448f2b538120938a0441955357dc4666dc6ae40`，43/43文件全文回读一致。

完整原件从Mac分73片恢复：tar.gz4,735,192B，SHA256 `0211840d0fd22920e204d951d7d52739d64360158c0993ae8bfa6054fd82275e`；293普通文件、解压30,018,230B全部逐项读取核对。见[实际资格](R2/memory004_actual/QUALIFICATION_ZH.md)、[发布回执](R2/memory004_actual/PUBLICATION_RECEIPT.json)、[原件恢复](R2/memory004_actual/ARCHIVE_READBACK.json)。

**已测消费者仍读取objective_function字节、输出神经trace，默认关闭；尚未证明原Intuition评分依赖新logits。** 后续Native来源侧车、effectiveRequest传递、历史连接、输入A/B和原参数选择入口已形成组合003。48源完成实际隔离冻结/preflight，cargo metadata成功且锁变化另记；Bazel与CLI已有真实成功；两次项目测试外层在编译监控阶段失败。本截点新Rust通过0，不能继承Memory004的772；完整失败与清理见第8节。

另一个正向历史链fixture002覆盖签名Objective RPC、持久RunStart、NativeAppServer、非幂等ACK、同control settle、opaque来源连接、后继RunStart、原registry/artifact选择与Memory port。编码器只是长度/字节和的两维Q24，签名者是合法合成fixture；不是实际语义学习。该12源完成独立全文审阅及macOS短socket路径修正，0编译/执行，未混入48源资格。

完成后outcome只能供后继另一次已授权RunStart使用，不能回填本次决策前输入。真实encoder、延迟目标、原评分消费、独立收益仍须证据；同run迁移另需drain、持久fence、状态迁移、新writer和route交接。见[原生命周期](R2/memory_lifecycle/LIFECYCLE_REVIEW_ZH.md)与[原字段合同](R2/memory_next_run_contract_002/CONTRACT_ZH.md)。

## 4. 最新权重编辑能替代 BP 到什么程度

### 4.1 四类问题应采用不同方法

| 问题 | 合理的直接方法 | 不能由此推出的结论 |
| --- | --- | --- |
| 固定特征线性读出 | QR/RLS、约束最小二乘、LP/二次规划 | encoder 已学会全部语义 |
| 固定有限控制模型 | Bellman、策略迭代、缓存占用统计 | 自然观察模型正确、模型识别免费 |
| 已知稳定算子局部方向 | resolvent、rank-one/Woodbury、参数场反演 | 任意大步改变、任意拓扑仍精确 |
| 一般 encoder/decoder 与结构 | 局部训练、投影、梯度或混合优化的公平比较 | 当前已取得全面无 BP 优势 |

不用网络 BP 不等于没有优化或全局信用：求线性系统、枚举/策略改进、构造目标、定位修改、验证和保护任务都要计算。对共享输出目标，局部“各自最优”也可能相互冲突。

一手材料阅读得到：COLA 官方实现仍有局部 autograd、proxy loss 和 Adam/SGD；RLSEdit 的目标向量求解有 Adam/backward；Forward Projection 的局部投影/ridge 有明确标签与表示条件；DISCO 冻结视觉骨干并训练 LoRA/router，不是语言 foundation 已涌现；所读 M-ORE 官方固定仓只有说明/许可，不能据它声称算法复现。

来源：[COLA ICML 2026](https://proceedings.mlr.press/v306/wang26be.html)、[COLA 官方固定源](https://github.com/Criticality-Cognitive-Computation-Lab/COLA/tree/837b945db9dbb599d03a27bc0745d81d80182ceb)、[Forward Projection 正文](https://pmc.ncbi.nlm.nih.gov/articles/PMC12988171/)、[FP 官方固定源](https://github.com/robertoshea/forward_projection/tree/29ea819e1661db8d3e4e683fe0beec5ffb321fc7)、[DISCO 预印本](https://arxiv.org/pdf/2609.36770)、[M-ORE ICML 2026](https://proceedings.mlr.press/v306/li26ji.html)。本轮没有运行这些外部大模型复现实验。


本轮另外读取了 Weight-Space Programming 的官方材料和固定源：所报告16条编辑轨迹覆盖7模型族、2尺度、最多50次forward请求；BF16后6/16保持，跨模型迁移与干扰并不均匀。公开源中的7份saved replay不是完整独立实验harness，尚缺其他轨迹/完整API材料，本轮没有下载并复现其大模型权重。相同forward请求预算也不等于相同CPU/GPU、token或验证预算。ASCENT材料与固定代码仓同样分别核对，所见代码仓只有LICENSE；项目所标会议接受状态未独立确认，不能称已复现。来源：[WSP原文](https://arxiv.org/abs/2611.26841)、[ASCENT原文](https://arxiv.org/abs/2610.05303)。

这些结果支持“语言Agent能提出并验证局部参数修改”作为研究路线；是否比BP有全面优势，应由同信息、同最终编码、同完整成本与未曝光任务评价。结构解析性可使一部分问题直接求解，不能自动提供未知表示、自然任务目标或通用全局优化。

### 4.2 本轮完成的内部算子编辑

固定 \(x=Ax+b\)、\(R=(I-A)^{-1}\)，编辑 \(A_t=A+tuv^\top\)。在预先给定的可逆/稳定域内，令 \(p=Ru\)、\(\alpha=v^\top p\)、\(\beta=v^\top x_0\)，则

\[
x_t=x_0+\beta\,\frac{t}{1-\alpha t}\,p.
\]

变量 \(z=t/(1-\alpha t)\) 将同一固定电路、多输入的固定输出目标转为一维二次问题；保护任务也可形成区间交集。对 \(\lambda z^2\) 有直接投影解，但 \(\lambda t^2\) 是另一目标。实际反例中 \(t=1/9\) 的 \(z^2\) 最优点，在原 \(t^2\) 目标下被 \(t=1/8\) 改善；没有把四次驻点求根当作已执行。

九组原运行还验证多边耦合：两条相反边各自按 \(t=1/4\) 更新，独立预测为 \((5/4,5/4)\)，实际联合状态为 \((4/3,4/3)\)。即使状态方向解耦，共享输出目标也可能需要联合优化。不能把两个 Cell 的单独改进直接相加。

原 source SHA256 为 `9d9f06e118e2447afb8842caa492bf38ab7d35deb3a8b872a31ec6adfab3a8cd`；RESULT 为 116,552 B，SHA256 `033ed2bcd679027e02b1b0f8a75eedfbca66ecc8b277febaffafbfc0923e5088`。科学 CPU 17,566,482 ns、wall 18,492,530 ns、max RSS 15,872 KiB；外层含启动回收约 168,546,914 ns。执行 1 次、自动重试 0、模型/用户/native/owner 调用 0。

[完整源和原执行](R2/operator_rank_one_edit/ACTUAL_READOUT_ZH.md)保留旧版及修订。发布清单曾把 string 错传给接收 byte-array 的 Git 身份函数，27 个元数据 ID 随后前向更正；源字节、SHA256、实际结果和远端内容未变。旧新映射保留于 PUBLICATION_IDENTITY_CORRECTION.json，不能抹去该更正历史。

### 4.3 本轮完成的 Markov 平稳与持有时间扩展

原 R19 的 \(Q\mathbf1=\mathbf1\)，因此不能把 \(I-Q\) 当作严格收缩可逆系统。对不可约有限行随机矩阵，令

\[
\pi Q=\pi,\qquad Z=(I-Q+\mathbf1\pi)^{-1},\qquad
Q_t=Q+tuv^\top,\quad v^\top\mathbf1=0.
\]

写 \(h=v^\top Z\)、\(a_0=\pi u\)、\(\alpha=hu\)，在已准入区间内：

\[
\pi_t=\pi+\frac{ta_0}{1-\alpha t}h.
\]

矩阵非负域、不可约性和分母分别检查。不同上下文通常有不同 \(\alpha\)，不能统一使用一个响应坐标。固定奖励下平稳均值可线性化，但改变模型/奖励/clock 后须重新推导。

固定正持有时间向量 \(\tau\) 的时间平均收益为 \(\eta=\pi r/\pi\tau\)，它与每步平均 \(\pi r\) 不同。两状态实例在同一更新后分别为 \(1/3\) 和 \(1/2\)。若改变跳率通常也改变持有时间，就不能继续借固定 \(\tau\) 的结论。

原七组只执行一次，标识 `markov_rank_one_candidate001/functions_v8_001`。26 次候选、23 接受/3 拒绝；25 次独立线性 oracle、24 成功/1 奇异；2,109 个断言与 39,201 个语义步骤保留。RESULT 32,409 B，SHA256 `b3bdaf4972e6fa6353c16323e60313cfc884e07869c0ada79c3c559e0d19d688`。V8 墙钟观测科学 13 ms、外层工厂加运行 15 ms；CPU/RSS 未测量，不借 Python RLIMIT 的资格。

见 [Markov 理论](R2/markov_rank_one_candidate001/THEORY_ZH.md)、[固定持有时间扩展](R2/markov_rank_one_candidate001/FIXED_HOLDING_TIME_EXTENSION_ZH.md)、[原运行](R2/markov_rank_one_candidate001/ACTUAL_READOUT_ZH.md)、[独立执行后核查](R2/markov_rank_one_candidate001/execution_v8_001/POSTRUN_INDEPENDENT_REVIEW.json)。

### 4.4 从抽象矩阵推进到原 HCSN 的真实 reset 参数

新推导沿原 R18/R19 物理公式，固定 \(D,\beta,\kappa,h,q>0\)，只改变 reset 位置 \(a\)。以共同标号的活动/年龄状态和同一有界输入比较，原完整 resolvent 满足

\[
R_q^{(a_1)}-R_q^{(a_0)}
=k_{q,h}\otimes(\mathcal r_{a_1}-\mathcal r_{a_0}),
\quad
\mathcal r_a=\frac{F_f(a)+\ell(a)G_g}{1-e^{-qh}\ell(a)}.
\]

分母至少 \(1-e^{-qh}>0\)。固定同一空间投影后，得到来源明确的 \(Q_{a_1}-Q_{a_0}=uv^\top\)，且 \(v^\top\mathbf1=0\)。因此可以计算真实两个 reset 端点的投影平稳变化。

这不是生成元的 rank-one 结论；改变 D/β 一般是无限秩微分扰动。中间确定位置 \(a\) 也一般不沿端点矩阵弦线。若另行允许每次随机选择两个 reset 位置，则混合概率 \(p\) 与弦线坐标是明确的非线性映射
\(s=pB_1/[(1-p)B_0+pB_1]\)，而不是 \(s=p\)。该随机规则属于一个新模型合同。

不同 reset 的 \(C_0\) 商图粘合也不同，不能无声明识别为同一 Banach 空间。每个 q 的 resolvent 差秩一不推出固定物理 T 的传播差秩一；确定不应期不能由有限固定 CTMC 隐藏阶段精确代替。独立 CTMC 稿同时区分 q-resolvent、uniformization 和固定时间指数；增加虚 Poisson 步不能产生新增 useful work。

[完整 reset 推导](R2/physical_reset_bridge/RESET_PARAMETER_BRIDGE_ZH.md)、[CTMC 扩展](R2/physical_reset_bridge/CTMC_GENERATOR_BRIDGE_ZH.md)、[范围勘误](R2/physical_reset_bridge/CTMC_SCOPE_CORRECTION_ZH.md)和主审记录已固定。四状态原物理参数控制现已按冻结源唯一执行：6/6组、533个断言，5,755个有理数构造、4,414次算术、20,911次GCD迭代。科学Date.now观测11ms、外层13ms，CPU/RSS未知。真实reset中点与端点弦线不共线的精确minor为−466/9765；显式随机reset的p=1/2对应弦线31/59。它只证明原固定投影，0native/model/用户/owner采用。见[原完整执行](R2/r19_reset_four_state_candidate001/ACTUAL_READOUT_ZH.md)。

### 4.5 原物理长期目标、投影误差与多项式矩

新的[再生推导](R2/physical_regenerative/THEORY_ZH.md)直接使用活动生成元`(D f''−β f')/s`、命中0后确定不应期h再reset到a。原周期均值为T=h+sa/β，Green密度为K=(s/β)[exp(−b max(y−a,0))−exp(−by)]，b=β/D。物理奖励是周期奖励/T，不能拿嵌入跳链平均或有限投影平稳分布代替。

对分段常奖励，在每一共同分区内R=Aa+B exp(ba)+C；H=R'T−RT'满足H'=R''T，所以非平坦时至多一个内部驻点。线性保护边界最多两个。Poisson缓存003另对固定有限投影共享基线方程，完整最终舍入误差已列明；原001记号冲突及002修正保留。

[投影桥](R2/physical_regenerative/PROJECTION_BRIDGE_ZH.md)给出`ν=µΠ`与`ρ=||νQ−ν||₁`，再由共同小化系数δ获得`||πQ−ν||₁≤min(2,ρ/δ)`，同时计分区、尾部与奖励逼近项。δ很小时界可能无用；当前没有计算实际ρ或宣称新精度达标。

[多项式矩推导](R2/polynomial_reset/THEORY_ZH.md)进一步对总次数d≥1的P(R₁/T,…,Rₖ/T)构造N=TᵈP及H=TN'−dT'N。H在实指数多项式环境空间中，非平坦驻点计重数不超过d(d+5)/2−1；d=1保留原更紧的一根界，二次类保守界6；d=0是常数退化，另行处理。保护多项式、平坦段、切点孤立可行、实际编码参数与所有系数/求根费用单列。多项式的有穷根数不等于已经实现数值根隔离。

以上全文与独立复核已保全。下一节已把一个严格限定的原物理目标推进到实际可表示参数优化；连续随机模拟与原生HIA优化器仍为0，多项式一般根隔离器没有据此获得实现资格。

### 4.6 原连续过程上的reset参数：第一次实际优化

固定原活动/年龄再生过程D=β=s=h=1，reset位置a=k/2^q∈[1/4,1]、q∈[2,12]。实际长期年龄比例1/(1+a)，尾部比例e^-1(e^a−1)/(1+a)。对冻结线性目标，H=(1+a)^2J′=wL(1−e^-1−a e^(a−1))−wA，H′=−wL(1+a)e^(a−1)，可用单峰/端点结构直接定位最佳可表示参数。主算法用24项Taylor有理区间，独立参考用负指数48项包围，主候选封存后才启动参考。

首次原job`1a2cef4b91b-13a23-61fb`正常exit0：**19案例、107检查，9交付、10预设拒绝，13独立参考、5,389参考网格行**。9交付中7项严格正收益、2项保持不变；逐案表列出各自目标与约束，不把不同目标求解混作同任务能力增长。有限网格gap上界为(16/25)(|wL|+|wA|)/2^q，实际编码与保护条件独立回读。

主求解CPU58,651,711ns、wall58,718,771ns；参考CPU11,314,798,520ns、wall11,336,125,044ns；全科学CPU11,439,491,579ns、wall11,468,105,352ns；外层wall11,510,161,605ns。RSS30,976KiB、cgroup peak32,169,984B、512MiB限额、OOM0；13,856 attempted/13,853 completed显式工作、74数值点。独立验证远贵于主求解，已计入全成本。

RESULT 7,556B，SHA256 `203cfe30eb0b1591ab532999a92b91f3088488021d561ebd5d4e6b8bb3fd2bd6`。这是原连续物理公式的确定网格优化，不是连续随机仿真、真实Checkpoint训练、HIA调用或owner采用。见[实际逐案结果](R2/physical_reset_grid_execution001/ACTUAL_READOUT_ZH.md)、[完整理论/源](R2/physical_reset_grid_candidate002/THEORY_ZH.md)。

### 4.7 直接仿射八组：原CI已结束并恢复

GitHub run`53053205769`、job`164280278094`、固定源`4e92960317ec8499e994da4d99f7ea12fc239522`正常完成，**8/8组、203断言**。科学CPU12,515,887ns、wall13,234,729ns、RSS23,380KiB；外层wall115,896,345ns。原21成员zip及20份payload逐项核对，未重派原任务。

实际557次仿射算子评价、627次矩阵向量乘、32次线性系统调用（5状态、7灵敏度列、13ridge正规、5伴随、2参考KKT），14次非线性算子评价及量化/界迭代。584项合成边标量贡献不是实测网络消息。RESULT SHA256 `aea426f12af61e06b0a2983a29daefa060a558f02923d51fc5a94429f5d3c7a0`；模型/训练/native/用户/网络均0、自动重试0。这与4.2九组rank-one、4.3七组Markov分别计数。见[原CI完整读出](R2/additive8/ACTUAL_READOUT_ZH.md)。

### 4.8 跨 Cell 联合读出：已完成的直接编辑实验

固定源包 `942e651e7a64404248407cf0d3aa1ac382c6cb36`，执行计划 SHA256 `5f5048c874cc66aaf74930de2f0ef8f8f39f0cb58ac70f425ce3f8f489ecbac8`，唯一 x230 job `1a2cf8ab6df-17916-1a8` 实际 succeeded/exit0。完整原件 46 文件、316,606 B 已全部回读；根只读 1,091 项与独立只读 1,489 项是原件验收，不是第二次科学执行。

对共同特征 epoch、数据权重和目标，保存 \(G=\sum_i w_i\phi_i\phi_i^\top\)、\(B=\sum_iw_i\phi_i y_i^\top\)、\(C=\sum_iw_i y_i y_i^\top\)、\(Z=\sum_iw_i\)。SUM 目标的正规矩阵为 \(G+\Lambda\)，MEAN 目标为 \(G+Z\Lambda\)。共同先验只计一次；跨特征分块的非对角 \(G_{ab}\) 需要实际联合观察，不能由各 Cell 的局部最优参数恢复。

实验的两组局部统计完全相同，交叉项分别 \(+3/5\) 与 \(-3/5\)，联合最优权重却分别为 \((500/481,-240/481)\)、\((500/481,+240/481)\)。原局部权重相同为 \(4/5\)。块对角近似的实际目标差为 \(576/2405\)，小于固定例的误差界 \(576/1625\)。这给出了通信应保留什么的具体依据。

重复先验把正确 \(2/3\) 改成 \(1/2\)，在原目标上从 \(2/3\) 变坏至 \(3/4\)。完全重复特征在不调整参数罚项时，看似把目标 \(1/2\) 降到 \(1/3\)；保持函数罚项的修正后仍是 \(1/2\)，该改善不能算新增信息。非线性表示 epoch 变化也不能沿用旧充分统计；一般 encoder 更新须重新建立数据与统计合同。

实际编码是最终门：连续最优 \((100/201,100/201)\) 的目标 \(1/201\)，优于已编码基线 \(1/100\)，但整数编码后 \((0,0)\) 的目标为 1，真实返回 NO_UPDATE。另一例目标改善 \(4/5\)，行为 margin 却为 0、低于 \(1/20\)，也拒绝。唯一正向资格仅为 ELIGIBLE_RESEARCH_READOUT，不是生产采用或付款。

18 主组实际 299 检查、34 预设 typed 拒绝；主结果封存后，独立原行参考完成 47 fits、656 保存值比较。参考实际调用 143 GJ、15 闭式 2×2、50 normal、59 objective、62 project，共 329；这些 API 数不是完整机器指令成本。原进程 entry wall 1.066676862 秒，RUSAGE_SELF user 1.051984 秒、system 0.028079 秒、RSS 25,336 KiB。保护为 CPU30/35秒、AS512MiB、单文件2MiB、wall45秒，另有外部 owner timeout60秒。最后写入/外部退出与内部采样边界分开。

见 [完整原运行](R2/V15/joint/ORIGINAL_RUN_BUNDLE.json)、[独立读出](R2/V15/joint/POSTRUN_READOUT_ZH.md)、[冻结全部源](R2/V15/joint/SOURCE_BUNDLE.json)。两处初版只读 reader envelope 比较错误已保留并更正；原科学文件与执行没有改变。


## 5. Cell 之间怎样形成高效而可靠的 Circuit

### 5.1 稀疏路由、共享表示与分层通信

近期合理结构是同宿主稀疏 Circuit：共享 encoder 处理一次输入，Cell 使用有版本的紧凑表示；只激活与任务相关的子图。慢路径负责候选生成、评价、迁移和参数发布，热路径消费固定版本。跨设备优先传任务级结果或经过验收的表示，不把每一步神经激活广播上链。

路由需要实际预测置信度、合法动作、负载和成本。新增 Cell 的价值应通过禁用/替换/打乱、固定图与学习图、同参数/同激活预算集中模型对照确定；不能按 Cell 数直接计容量或净收益。共享权重的实例增多也不等于独立可训练自由度增加。

### 5.2 数值稳定、切换和完整状态

绝对比较矩阵在统一加权范数下收缩时，消息误差可作几何包围。接近临界增加记忆长度，也增加恢复轮数和精度成本。单独谱半径小于一仍可能有很大的非正规瞬态；多个各自稳定的图任意切换仍可能不稳定。

结构变化需显式状态映射、共同物理单位、完整延迟历史及在途消息策略。原精确两矩阵例最短稳定停留为 5，范数充分界为 8。不能把充分界写成必要条件，也不能把当前状态迁移当成完整历史迁移。精确事实 MEM 可采用保持不变量，不必强制所有模块严格遗忘。

主线 Temporal 投影证明进一步说明：相同模型、时间常数、实际时间步和完整 Q61 状态下，坐标分裂与更新交换；Q24 readout 不能代替完整状态。子 Cell 已取整的误差均值直接平均可能失真，正确维数加权仍可差一个 Q24 LSB。活动比例能由完整 activation 重算；一般 prediction error 还需原 receipt 的 prediction 或未取整误差和。原五组 V8 见证 14/14 只属于有限参考检查，没有 Rust/HIA aggregator 资格。

来源：[Circuit 原推导](R2/circuit_criticality/CIRCUIT_MEMORY_COMMUNICATION_ZH.md)、[主线投影与信号证明](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a9685740129f2033fb1d9d8764977e6da1605fc0/research/cell_system_review_20261231/projection_signal_review/PROJECTION_SIGNAL_THEORY_ZH.md)。

### 5.3 通信优化的实际结果与全成本

同一 5,249 行上，快速 codec 的三档完整流为 349,534 / 310,183 / 308,322 B，相比 raw 579,100 B 节省 39.641858% / 46.437058% / 46.758418%，15,747 次动作全部保持。编码加接收 CPU 为 0.472109 / 0.451176 / 0.505035 秒。

独立 Fraction 审计还花费 2.229540 / 2.705056 / 2.814561 秒；全路径 CPU 为 2.701649 / 3.156232 / 3.319596 秒，不能宣布端到端已更快。新旧身份元数据长度不同也已计入完整流。真实网络、并发队列、能耗和端到端质量尚未测量。

见 [原始完整 RESULT](R2/feature_message_codec_fast/RESULTS.json)及[方法](R2/feature_message_codec_fast/METHOD_ZH.md)。新完整 59 文件远端归档仍需恢复；没有根据摘要重造缺失流。

### 5.4 可直接求解的资源受限Circuit与组织形成

将状态i下执行Cell动作a后的一次完整活动描述为固定联合条件律的下一状态Pᵢₐⱼ、物理持有时间tᵢₐ>0、奖励rᵢₐ和资源cᵢₐ。在共同返回/单常返条件下，定义每单位物理时间的占用流xᵢₐ≥0，直接解有限线性规划：

\[
\max_x\sum_{i,a}r_{ia}x_{ia},\quad
\sum_a x_{ja}=\sum_{i,a}P_{iaj}x_{ia},\quad
\sum_{i,a}t_{ia}x_{ia}=1,\quad
\sum_{i,a}c^k_{ia}x_{ia}\le b_k.
\]

恢复策略π(a|i)=xᵢₐ/Σ_bxᵢ_b。最优基本可行解的正动作数不超过正状态数加活动资源约束数，故明确目标与资源约束可以产生稀疏分工。充分状态、真实成本和条件律仍须来源保证，不能仅由Cell数量推定。

精确有理主LP、独立闭式参考、稳定输入合同和单次受限外层已经完成。冻结源blob`92881b190a0df4019cbd135802f9f3b702c7e9ff`，一次执行**31案例/403检查全部通过**；20数值案例先完成主记录，再导入独立参考；11合同观察保留原Refusal/受控异常。20主正常返回中含2个最终编码资源拒绝和1个不可行结论，它们不是获准采用的候选。

两状态四动作，预算b=0、1/10、1/5、1/4、1/3、5/13、1/2，对应最优物理收益率8/5、44/25、48/25、2、44/21、28/13、28/13。跨预算提高不当作同预算训练收益。双资源案47/25与四个正动作达到两状态加两活动约束的支持界。

最终权重须重算：b=1/5最优策略的largest-remainder编码，分母8成本6/29而拒绝，分母16成本22/113通过，分母2^32仍超上限**1/153391689145**而严格拒绝。高精度不能代替最终资源门；这不是现有ProbabilityQ32原生资格。

Poisson残差对每个固定策略给出真实/名义差界：奖励误差、|名义收益率|乘时间误差、转移TV误差乘偏置span之和，除以实际时间下界。候选和baseline必须同时计误差，资源另有上界。冻结合成真值案改进下界3026/12625，实际合成改进596904/1869005，资源上界494/2525<1/5；未知自然条件律不能借用已知合成真值。

固定N次决策的保证针对“期望奖励总量/期望持续时间总量”，含端点偏置，不是期望随机比值或固定wall-clock收益。N=1/8分别为78/41、28866433935/15053048371，长期48/25，端点残差一致。一次编辑/验证费仍需单独计入实际部署窗口。

新增Cell只有在旧列不变且允许新列零流量时，才可用旧可行解补零证明最优值不降。四个完整周期案：基础2、有用分支5/2、无效分支2、全部旧新动作增加10时长后3/10。细胞数与负载增加不会自动保证收益单调。

实际主工作16,456 attempted/16,451 completed，参考2,423/2,423，74次basis、175次线性系统；driver wall409,216,087ns，整个子进程533,669,610ns。外层RUSAGE_CHILDREN CPU差user0.297255s、system0.039886s，RSS高水位17,024KiB；CPU20/25秒、AS512MiB、FSIZE4MiB未触发。模型/训练/HIA/用户/链/生产采用均0。见[完整理论](R2/circuit_occupancy_edit_candidate003/THEORY_ZH.md)、[原始执行](R2/circuit_occupancy_edit_execution001/ACTUAL_READOUT_ZH.md)。

### 5.5 未知轨迹与实际量化策略：完整有限控制已执行

固定 epoch、充分状态、可预测选择和完整联合量测下，按行、坐标及访问次数分配可求和失误预算，可以获得同时置信事件，随后评价事后选择的实际编码策略、Poisson 偏置和资源。候选与基线都必须计入误差；未访问的活动支持保留 UNKNOWN。复制样本、缺失失败、筛选成功日志或隐含漂移不能获得这一资格。

Direct005 唯一原执行在 04:13:54 UTC 启动，外部原终态 exit0；23 主控制、5 精确概率参考、4 闭式率参考及87事件完整保存。7 个实际评价、28 core metrics、56 solves；3 个 UNKNOWN 没有继续评价，18 个异常拒绝保留。有限精确首越界动态规划保存 1,408 行，不使用随机抽样估算失败概率。

正向例改善下界 \(23/32>1/2\)，资源上界 \(41/256<1/4\)。候选与基线双侧误差的反例下界为 \(-9/32\)。实际量化后资源 \(1/2>1/3\) 被拒绝；独立资源偏置项使上界 \(169/256>5/8\) 的例子也拒绝。未访问动作只能在候选和基线占用均为零时从所评价支持中排除。

原 entry wall 2.847803177 秒，user2.499829秒、system0.128746秒、RSS46,868KiB；CPU20/25秒、AS512MiB、FSIZE16MiB、wall30秒。主工作121,095、参考1,198,324，验证费用明显不能忽略。完整92原文件9,055,223B打包为333,843B ZIP，SHA256 `ad76c3b9537ccf3752ea80240286483cce4902e748baf1fa3d2a1e35324c48a2`；独立853项只读检查与外部原终态另存。

这一结果把已有轨迹推导推进到了真实有限运行，仍未证明自然用户日志满足假设。见 [原件 ZIP](R2/V15/confidence/Trajectory_Confidence_Direct005_Original001_Raw.zip)、[全源](R2/V15/confidence/SOURCE_BUNDLE.json)、[独审](R2/V15/confidence/POSTRUN_REVIEW.json)、[外部终态](R2/V15/confidence/EXTERNAL_TERMINAL_ADDENDUM.json)。



## 6. HIA 的作用与实际开发顺序

HIA 的价值在于确定的机器码后端、ABI、数值布局、带界算子、消息 codec、状态版本和 patch/verify/rollback。它能减少框架开销并提供可检查的执行语义；数据覆盖、全局信用、校准和泛化依然是独立问题。

已冻结 HMCELL3 materializer002 把原 V2 提案写为精确 Q12 字节，再走原 decoder 和完整逆 patch。后续 profile001 补上原 V3 的可表示性缺口：Q32 delta.raw 必须是 \(2^{20}\) 的整数倍，依原三次 toward-zero 乘法顺序、实际全层范数与 i16 字范围验收；失败不事后舍入。四个新 profile 方法和五个继承 materializer 方法都尚未执行。

48 B 合成模型的已静审预计读出分别为原 \((11436032,-1146880)\)、half \((11429826,-1147392)\)、full \((11424644,-1152000)\)。这些是源码/手工算术核对，不是本轮实际 Rust 结果。non-grid clamp 负控只覆盖预检；half-grid 负控才声明经过原 V3→V2→materializer，覆盖勘误单独保留。

新 HIA midpoint decoder 的 51 文件原包已恢复。第一轴模块 58/59 个操作、三块、一函数；其他轴中间值可需 64/66 bit，不能借第一轴推全档成功。该候选的新 admit、compile、native 次数均为零。短暂检出的独立 Hepta 编译器 `83f8b04d` 与安装 profile 身份不同；没有清空选择器或伪装成原 MCP 资格。

最新a884的HIA桥R2保留明确失败：固定4959d900源、145,824B ELF，服务一次调用与两次compile emission；第一参考在10,000,001步触发10,000,000上限，外层exit1/19.354855492秒。正常完成参考0、候选未开始、native admit/owned/执行0，明确OWNERCLOSED回执缺失。现有受限unsigned64标量profile也不直接支持任意精度有理LP；每个新算子仍须自己的refinement、ABI和实际调用资格。

见 [Q12 全源](R2/memory_profile_001/FULL_SOURCE_REVIEW.json)、[主审](R2/memory_profile_001/ROOT_REVIEW.json)、[独立审阅](R2/memory_profile_001/INDEPENDENT_REVIEW_ZH.md)、[覆盖澄清](R2/memory_profile_001/COVERAGE_CLARIFICATION.json)。


新 HIA 2维联合读出算子使用15个i64输入、8个i64输出，固定 \(A=G+\kappa\Lambda\)、\(\kappa=1\) 或 \(Z\)，精确adjugate和有界整数舍入；完整Gram PSD、先验SPD、最终Q网格、目标改善及ABI都须独立复核。原编译器commit4959的实际root tree为fdff72；历史manifest的source_tree=4959是所请求tree-ish，不是实际tree对象，澄清已保留。

335源文件共5,080,659B已有固定清单。早期build001因缺ABI资源失败；补齐原4资源后的build002生成17,560B object，随后独立link001成功生成30,232B shared object，SHA256 c9384cdb0e5b0902d8e0907273e81057ec70a867c1786a248ebcfa84d01698b6。链接成功仍是VM/native科学0。x230新的完整源恢复与本机build/link计划在进行，不沿用另一host的link产物身份。44数值与8ABI案例、独立有理参考和执行外层已冻结；新实际调用尚未开始。见[源与资格计划](R2/V15/hia/QUALIFICATION001_SOURCE_BUNDLE.json)。

## 7. Useful work、规模效应与 foundation model

### 7.1 useful work 应以什么为对象

候选文件、模型 forward、训练步数、收到 ACK、通过数值一致性都可以是真实工作，但可支付的 useful work 还要回答：谁需要这个结果、相对于哪个固定基线改善、是否在独立任务上成立、全部验证/传输/保管/恢复成本是多少、后继用户是否真的使用。

奖励依据应绑定固定任务和评价尺度、独立未曝光结果、当前候选身份、实际消费与可恢复结算。等价重基、正仿射改目标、重复确定求解、增加 uniformization 虚步都不能被当成同任务新增质量。协议完成度和模型收益应分别记账。

链适合记录版本、工作资格、保管承诺和结算事实；完整张量、每步轨迹和高频训练流不宜直接进入全节点状态。多运营商的权重保管、发现、按需加载、授权/撤销与消费闭环仍需实际跨独立运营商验证，同机冷进程不等价。

### 7.2 用户数增加为何不自动形成更强模型

规模增加同时带来有效样本、重复、偏差、未知结果和冲突目标。不同教师的 tokenizer、表征、工具状态和错误模式不同；轨迹拼接本身没有统一潜在空间。没有覆盖的条件能力也无法仅由已有可见轨迹恢复。

可取的中间目标是：一个共享输入/输出合同下、可组合且保留知识的稀疏专家系统，在教师关闭后仍完成独立新任务。若只按路由继续调用外部教师，得到的是外部服务编排；若要形成自己的 foundation model，还需学习统一表示、稳定组合接口、长期保持与新任务泛化。

评估必须包括同预算集中学生、固定专家图、学习图、删边/替换、直接编辑/BP/混合路线、教师关闭以及时间外测试。增加实例后平均分上升还要检查最差来源、遗忘、尾延迟和全部费用。

仓内自然任务已经有具体反例：HCSN 视频预测某面板优于 copy-last，但 MLP 更准更快；HCSN/EWMA 的 TRAIN 受限编辑成功后，在 high-hazard 等未来面板未通过原保护门。保留这些失败才能判断下一步应修表示、校准还是优化，不应继续把局部解析算子正确当成端到端能力已证明。

### 7.3 RSI 的对象还包括改进器

系统若自动改模型 \(\theta\)，还没有自动证明递归改进。需要版本化改进器 \(\phi\)，在同父代、同信息和同总成本下比较新 \(\phi\) 产生的后代在未来任务上的贡献，并保留旧能力和失败恢复。当前人类/外部 Agent 写代码、运行小面板和推送，不是系统自己已经完成该闭环。

最新主线另有条件接受规则：新鲜、独立、完整任务单位、固定样本数/父代/目标/候选数K和有界效用下，按α/[t(t+1)K]分配失误预算并用Hoeffding界；失败消耗预算、缺失用最坏界而非零。46项算术/输入控制通过，子进程exit0、内层0.237658184秒、外层0.432715430秒；它未验证真实独立性，也不支持原方案外的任选停止。效用有界且每代要求固定正提升时，可接受代数有限，不能由此证明无限RSI。见[a884原RSI审读](R2/latest_a884/AUDIT_ZH.md)。

### 7.4 渐增 Cell 与真实 checkpoint 编辑：已冻结的下一阶段

**Walsh 渐增 Cell。** 在已知采样律的完整正交基、\(|Y|\le M\)、Cell出生 \(b_k=\lceil k^p\rceil,\ p>1\) 及仅启用 \(b_k\le N/2\) 的条件下，系数由出生后的样本直接取平均。实际平方风险分解为未激活尾能量加每个系数误差平方；期望风险满足
\[
\mathbb E\|\widehat f_N-f\|_2^2
\le \sum_{k>d_N}\theta_k^2+2M^2d_N/N\longrightarrow0.
\]
正交性消掉对输入积分的交叉项，不要求不同 Cell 的系数估计独立。这是均方一致性与概率收敛，不是任意样本路径单调改进或一般自然表征的无条件涌现。

有限256点方案固定四个seed、三个checkpoint、四个分片，全部原行先持久化再学习；每个checkpoint的主系数先持久化再做其参考，参考按checkpoint交错。28文件外层与原14文件均已独审；本截点执行0。出生、统计合并与系数拟合确实是学习，不用“没有调用外部模型”掩盖这些运算。见[理论与原源](R2/V15/walsh/ORIGINAL_SOURCE_BUNDLE.json)、[持久化外层](R2/V15/walsh/DIRECT_SOURCE_BUNDLE.json)、[独审](R2/V15/walsh/OUTER_REVIEW_ZH.md)。

**原 HMM checkpoint 的参数编辑。** 已读取真实 numeric/regime actor 与两个2682B NPZ。原12个假设由四个hazard Q16值和三个发射值组成。拟用固定二状态模型 \(X_t=S_tE_t\)、\(S_t=S_{t-1}F_t\)，记 \(a=2p-1\)、\(b=1-2h\)，可见矩满足
\[
c_1=a^2b,\quad c_2=a^2b^2,\quad
h=(1-c_2/c_1)/2,\quad p=(1+\sqrt{c_1^2/c_2})/2.
\]
不重叠观察三元组中的两个乘积消去潜状态，跨块只依赖互不相交的独立翻转/发射量；故可以对每个家族1,344块给有限同时矩界。奇异与不可行矩显式拒绝，置信 UNKNOWN 不妨碍保存研究点候选，也不会授予采用资格。

直接方法与手写反向传播比较同一个二参数箱、同一训练观察、同一原actor和最终Q16/F32参数。前者拟合两矩，后者优化观测NLL，不能称二者在同目标上达到同一最优值。BP固定32轮、每轮最多12次投影回溯，固定梯度控制先过门，不能看test再扩预算。原12块将共同绑参，先验/readout/reset保持；这是明确的结构子族编辑，不是完整bank可识别性或任意神经权重反演。

两个模块已独立静审，当前0数据生成、0拟合、0原actor forward。每家族置信失误预算1/20；两个家族并集直接只给失误≤1/10，不能宣称整个panel95%覆盖。最终量化的有限路径TV界并不等于条件posterior误差界。见[完整推导](R2/V15/hmm/THEORY_ZH.md)、[矩实现](R2/V15/hmm/moment_fit.py)、[BP对照](R2/V15/hmm/bp_baseline.py)、[模块独审](R2/V15/hmm/MODULES_REVIEW_ZH.md)。

**有向无环电路。** 已补正严格 margin 条件的量词：\(m>2\eta\) 是固定误差包络下的充分条件；零margin允许任意小扰动改赢家；\(0<m\le2\eta\) 只表示该包络不足以统一保证。等号可以只是并列、结果依赖tie规则，不能声称任意小扰动都失败。完整修订和原一字节换行身份差别保留在[修订包](R2/V15/dag/REVISION002_BUNDLE.json)。


## 8. 已发布内容与当前工程状态

研究 [PR #8911](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8911) 保留并行 R3 和 HIA 分支。V14证据提交 `c90ef69931a6c90bfee6e5b04dcae18005edea3b` 的191文件、6,446,190B全文回读一致；元数据子提交为 `0ae8bd2e2f453309ffccf9b68507caaeb2c8fbee`。V15以当前head为父、expected_sha、force=false前进；实际发布身份由独立回执记录，本文不预填尚未返回的commit。

CI [PR #8906](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8906) 的源为 `24acfd2b4d5aba567ace74085db6c0a9ea0e8181`。run53077636158的source-head实际成功（03:28:27—04:05:33 UTC），完整日志1,137,426B；base-merge明确失败。其固定事件B=a884、S=24ac；固定GITHUB_SHA=56ecd7的第一父为2cc7，并非B，第二父为S。2cc7是B后10提交，平台tree98ba与事件对merge-tree4aae也不同。原helper读取的就是固定GITHUB_SHA；不能误称为运行中读取了移动ref。原拒绝正确，旧失败保留。

新 event-pair-v1 显式区分两个对象：实际受测C必须是冻结(B,S)的规范合并tree与有序父；平台G只可来自B本身或已证明后代的第一父，并独立复核自己的tree。legacy严格合同保持；最终current-base==B、native尾部和required完整字节保持。新合同改变了平台对象资格，不能称完全无语义变化。五路径差异已两方全文/受影响函数静审，当前0 AST、0测试、0新CI执行。旧事件的当前base已前进，仍必须失败。见[完整候选](R2/V15/ci/EVENT_PAIR_CANDIDATE.json)、[独审](R2/V15/ci/INDEPENDENT_REVIEW.json)。

组合003在P4的Bazel实际成功520.634秒，CLI成功1416.682744秒，binary1,445,668,904B；48源和两锁前后未变。两次项目测试外层均在编译监控阶段失败，新Rust方法通过数0。第二次第19次du观测超20秒，实际23.55秒；pause guard未能保证全部TID/PGID属于所声明子组。原finally恢复暂停进程后停编译，清理只读确认原cgroup消失、匹配进程空、源码锁不变。没有继续无界重试。manager管理的独立unit冻结/解冻探针已冻源，尚0启动；不能靠cgroup文件可写假装已有委派权。

Chain C32合法源为 `0fea373f5c66b154f1e7977231d20d06a69913e9`，父720d318、tree2e03…、12路径。原source44/44耗131.527秒、boundary242/242耗174.496秒，fmt/graph通过，总314.6458秒，源前后不变。早期715源“850/851路径”失败保留。metadata原请求 `chain-c32-v31-real-metadata-child001-ed6d-20270101-v1` 返回MCP32603且无jobid，接受与执行未知；只读看不到产物不能证明未启动，未换key重派，远端发布仍未闭合。16-worker/4秒压力门继续HOLD_NO_GO。

本地executor当前再次offline，明确502，新的本地调用未进入命令派发。x230确实健康并完成上述联合读出唯一新执行；其解释器、源、计划和资源均单独绑定。不能把其他主机可用当原UNKNOWN任务已经失败，也不会以此重派未知科学请求。

Library续进包v7已经保存：1,503成员、53,152,562B，SHA256 `2a4cb98a9b842aa53ebbab450e2f73d61ce327954899e247196da2dae57e512a`。本截点之后新增原件先在Git以完整blob和研究分支保存；新Library版本仍须真实本地文件上传和回执，不预先宣称已保存。

## 9. 剩余blocker与具体闭合条件

| 对象 | 当前推进 | 尚须取得的证据 |
| --- | --- | --- |
| 实际输入/轨迹 | cohort/callback、有效输入、历史侧车有候选；组合Bazel/CLI通过，项目测试监控失败 | 原输入owner绑定实际消费、延迟目标、缺失/撤销/并发完整性 |
| 可写参数/原选择 | materializer/profile与原选择已有静审；Memory004真实772通过 | V3→实际参数bytes→选择/配装→后继消费的完整新资格 |
| 真实评分依赖 | objective字节→神经trace已测；effective输入/AB/评分有候选 | 新logits改变原决策数值，保护门保持；独立未来任务净收益 |
| 同run迁移 | 原handoff和新接线候选 | 实际drain/fence/状态迁移/route/恢复，无重复动作 |
| 原物理编辑 | 四状态6组与原再生网格19案例已执行 | 实际参数/观测律/全成本，HIA原生与owner采用 |
| NDU | 新56方法和旧有限模型结果 | 真实future producer、配对条件律、完整目标与owner动作 |
| Circuit组织 | 占用流31案例；未知轨迹23控制；联合读出18组已执行，Walsh一致性已证明 | 自然充分状态/观察律、真实图同预算收益/保持/异步历史 |
| HIA | 新2D算子build/link完成；VM/native0；原生桥失败保留 | 新算子的admit/refinement/native/ABI/实际调用与全成本 |
| Chain | C32合法source44/44与boundary242/242；metadata原请求UNKNOWN | 原metadata终态及合法发布；原16-worker/4秒确认与费用 |
| 多运营商/支付 | 局部接口与结算事实 | 独立保管、发现、加载、授权/撤销、消费/结算 |
| foundation/RSI | 局部无BP求解、条件接受规则与工程接口 | 统一表示、教师关闭、跨来源未来保持、改进器多代净收益 |

已闭合的是固定问题的数学和功能执行项。一般BP替代、自然端到端收益、生产链闭环与foundation目标仍开放，不能由有限通过数代替。

## 10. 原件与阅读入口

V15新增： [联合读出](R2/V15/joint/POSTRUN_READOUT_ZH.md)、[未知轨迹原件](R2/V15/confidence/Trajectory_Confidence_Direct005_Original001_Raw.zip)、[HMM理论与源](R2/V15/hmm/THEORY_ZH.md)、[Walsh源与协议](R2/V15/walsh/DIRECT_SOURCE_BUNDLE.json)、[新CI候选](R2/V15/ci/EVENT_PAIR_CANDIDATE.json)、[发布前文件清单](R2/V15/PUBLICATION_MANIFEST.json)。

- [当前机器状态](R2/CURRENT_STATUS.json)：当前固定来源、实际执行和开放项。
- [Markov 原执行](R2/markov_rank_one_candidate001/ACTUAL_READOUT_ZH.md)：7 组与原始 RESULT、协议、源、前后独审。
- [内部算子原执行](R2/operator_rank_one_edit/ACTUAL_READOUT_ZH.md)：9 组与修订/元数据更正。
- [a884完整清单](R2/latest_a884/MANIFEST.json)与[审读](R2/latest_a884/AUDIT_ZH.md)：44,500文件及47固定原件阅读范围；a968/1ca/03保留。
- [占用流原执行](R2/circuit_occupancy_edit_execution001/ACTUAL_READOUT_ZH.md)：31案例403检查、编码拒绝与完整费用。
- [原物理reset优化](R2/physical_reset_grid_execution001/ACTUAL_READOUT_ZH.md)：19案例、独立区间参考。
- [Memory实际资格](R2/memory004_actual/QUALIFICATION_ZH.md)：原772与最终源精确关系。
- [HCSN 增量审计](R2/latest_a968/MAIN_A968_HCSN_AUDIT_ZH.md)：先验、额度、效用、模型 profile 及既有结果。
- [生命周期审计](R2/memory_lifecycle/LIFECYCLE_REVIEW_ZH.md)：原 owner、CURRENT、handoff 与下一任务接点。
- [物理 reset 推导](R2/physical_reset_bridge/RESET_PARAMETER_BRIDGE_ZH.md)：从原物理参数到有限秩一差。
- [并行 R3 报告](R3/AUDIT_REPORT_ZH.md)：原并发成果与 Chain 诊断。

Library 已分别保存：
[Hepta_Main_a968_Complete_Inventory_20261231.zip](https://chatgpt.com/library?file_id=libfile_fde3_f-ba98018f67b48191be839afd3557ac0d_8da960a3c0b48191a74898256d846263&account_id=personal)；
[Hepta_Markov_Rank_One_Original_20261231.zip](https://chatgpt.com/library?file_id=libfile_fde3_f-6ec988c5d5d88191b786588e5a1c657d_8da960a3c0b48191a74898256d846263&account_id=personal)；
[Hepta_Operator_Rank_One_Original_20261231.zip](https://chatgpt.com/library?file_id=libfile_fde3_f-3e1437e477508191b15f8351997bb032_8da960a3c0b48191a74898256d846263&account_id=personal)；
[Hepta_Circuit_Criticality_Original_20261231.zip](https://chatgpt.com/library?file_id=libfile_fde3_f-7f377af4e8b8819191a4aaeaa88b9a59_8da960a3c0b48191a74898256d846263&account_id=personal)；
[Hepta_HIA_Midpoint_Decoder_Candidate_20261231_Recovered.zip](https://chatgpt.com/library?file_id=libfile_fde3_f-7d1e0a142ee08191bb8df4911d876b01_8da960a3c0b48191a74898256d846263&account_id=personal)。

本报告继续随实际推导、源审、实验终态和提交更新；原科学只在各自唯一执行身份下计数。

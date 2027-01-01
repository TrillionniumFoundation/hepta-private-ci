# Hepta 去中心化轨迹学习、权重编辑与 Neural Circuit 审计

R2当前研究报告V14 · 2026-12-31（America/New_York；状态截点2027-01-01 03:05:58 UTC）  
最新完整清单：hepta-private-ci `a884f135ec66e39cb191aa7ca4790d348af0cab0`，根tree `d37076842e5c1b5d1f2634cc5b244554e26c2041`；Trillionnium-Chain main `660e56ddb933c9a30740599d86ea932d07dc6f5e`。候选与实际执行分别绑定其自己的完整版本。

## 1. 当前判断与实际新增成果

**可实施的路线是：授权可见轨迹 → 可识别的局部学习问题 → 受保护的参数编辑 → 原owner采用 → 后继任务消费 → 独立任务收益 → 多运营商保管与结算。当前多个数学求解与工程测试环节已有实际结果；整条生产学习链、同预算自然任务增益和教师关闭后的foundation model仍未闭合。**

本轮把“Cell如何形成组织”推进到有限已知模型上的资源受限占用流优化：直接解出哪些Cell/动作获得多少物理时间流量、如何满足成本上限，以及哪些新增分支提高最优值。这个精确问题可以不用网络BP求解。一般表示学习、未知环境辨识和全局能力获得仍是另外的学习问题。

| 对象 | 实际结果 | 资格范围 |
| --- | --- | --- |
| 最新固定源码范围 | Hepta 44,500 blobs、7,415含root的tree路径、0对象身份不匹配；Chain main重新核对 | 全路径/对象完整；关键源码与执行分层审读，不声称全仓逐行语义证明 |
| Memory004原项目门 | **772通过、0失败、6跳过、30测试二进制**；PR #8923已推送 | 固定2448基线的真实Rust测试；默认关闭；测试后fix/fmt与最终20源差异另记 |
| Chain C32计量接口 | **18项新增与24项既有回归分别通过**；fmt/clippy原门通过 | 固定7源功能资格；v31合法发布封装继续推进；原压力HOLD保持 |
| 直接仿射编辑8组 | **8/8组、203断言**，原GitHub job一次执行且完整恢复 | 有限仿射、量化、保护与局部非线性控制；与rank-one九组分别计数 |
| 内部rank-one编辑 | 9/9组、330断言，原一次执行 | 固定仿射电路、共享输出与原始参数惩罚反例 |
| Markov平稳编辑 | 7/7组、2,109断言、39,201语义步骤，原一次执行 | 固定2/3状态随机核及固定正持有时间 |
| R19四状态reset | 6/6组、533断言，原一次执行 | 原物理reset有限投影；中间参数不能用端点仿射混合替代 |
| 原物理reset网格优化 | **19案例、107检查；9交付、10预设拒绝；13参考、5,389网格行** | 原连续过程再生公式上的有限可表示参数优化，严格区间与完整成本 |
| Cell电路占用流 | **31固定案例、403检查全部通过**；20独立数值案例、11合同观察 | 有限已知SMDP、稀疏路由、最终编码、误差与增长反例；一次执行 |
| 主线新证据 | NDU六组普通测试合计**56通过**；RSI接受算术46检查通过 | 固定假设下的功能与算术，不等于真实Agent改善或无限RSI |
| HIA原生桥R2 | 原外层exit1；首参考在10,000,001步触发10,000,000上限 | 原生admit/执行0，保留失败与未闭合owner终态 |
| CI修复 | PR #8906正常合并a884并推至`24acfd2b` | 原required检查未放宽；新architecture两资格job仍queued |

本次续进实际始于**2026-12-31 08:33:04纽约时间（13:33:04 UTC）**。本截点约13小时33分，尚未达到20小时。没有创建按小时续研任务，没有将等待或重复实验计作新研究。数学、源码、实验和集成仍在并行推进，未宣布全部blocker闭合。

前版完整保留于[固定V13](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7bc1be176aef78f6f68e6413bfa798006fac752c/research/decentralized_cell_learning_20261231_ed6d/Hepta_Decentralized_Learning_Audit_20261231_ZH.md)。旧失败、候选和执行身份继续保留；当前报告更新旧状态，不把复制旧结果计作新实验。

## 2. 双仓最新进展：清单、源码、实际执行分开

### 2.1 Hepta最新完整范围

a884共有**51,914个非root条目：44,500个blob、7,414个子tree、0gitlink**。逻辑文件总字节1,082,859,020B，按路径累计；7,415个含root的tree路径对应6,695个唯一tree，身份重建不匹配0。全部路径可核查，不意味着十亿字节源码已逐行完成语义审计。

完整JSONL为10,371,096B，SHA256 `4455cc3ccb801c887967344f5958be9eeda4570350190aaab2d66b7019b99868`；gzip为1,903,171B，SHA256 `6bca449f60cb62205879a393347e6ad200b10613f6590c6b95c7b1f73736bcb8`。相对上一完整03a87690 cut，958个blob路径变化，13次新增tree读取均未截断；83个提交的compare只返回300项，未用它冒充完整差异。

增量绝大多数是研究原件。唯一生产源变化为`compaction_checkpoint_host.rs`两处等价`PoisonError::into_inner`方法引用。47个固定原件的语义阅读范围另列。见[清单](R2/latest_a884/MANIFEST.json)、[审计](R2/latest_a884/AUDIT_ZH.md)、[阅读索引](R2/latest_a884/SOURCE_INDEX.json)、[完整增量](R2/latest_a884/DELTA_FROM_03.json)。1ca、03、a884的重建输入和旧清单均保留。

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

合法发布还须v31源提交及两份metadata直接子提交。新12路径封装包含既测7源与checker/boundary/inventory；源应用原job一度UNKNOWN，未换key重派。合法封装、18+24功能结果、原压力门分别记账。见[C32功能资格](R2/chain_c32_actual/FUNCTIONAL_QUALIFICATION_ZH.md)与[原件身份](R2/chain_c32_actual/ORIGINAL_ARCHIVE_READBACK.json)。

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

**已测消费者仍读取objective_function字节、输出神经trace，默认关闭；尚未证明原Intuition评分依赖新logits。** 后续Native来源侧车、effectiveRequest传递、历史连接、输入A/B和原参数选择入口已形成组合003。48源完成实际隔离冻结/preflight，cargo metadata成功且锁变化另记；Bazel首次原门已启动。本截点新Rust通过0，不能继承Memory004的772。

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

未知条件律的完整轨迹推导001现已写完并冻结：固定epoch、充分状态、可预测选择和完整联合量测下，用每行/坐标/访问次数的可求和失误预算获得同时覆盖，再对事后选择的实际编码策略、Poisson偏置与资源计算界。未访问动作保持UNKNOWN，复制样本、筛选成功日志、隐含漂移不能获得资格。根已全文审阅13节并保存复核范围，当前数值实现尚未执行；不能提前赋予31案例自然数据学习资格。

## 6. HIA 的作用与实际开发顺序

HIA 的价值在于确定的机器码后端、ABI、数值布局、带界算子、消息 codec、状态版本和 patch/verify/rollback。它能减少框架开销并提供可检查的执行语义；数据覆盖、全局信用、校准和泛化依然是独立问题。

已冻结 HMCELL3 materializer002 把原 V2 提案写为精确 Q12 字节，再走原 decoder 和完整逆 patch。后续 profile001 补上原 V3 的可表示性缺口：Q32 delta.raw 必须是 \(2^{20}\) 的整数倍，依原三次 toward-zero 乘法顺序、实际全层范数与 i16 字范围验收；失败不事后舍入。四个新 profile 方法和五个继承 materializer 方法都尚未执行。

48 B 合成模型的已静审预计读出分别为原 \((11436032,-1146880)\)、half \((11429826,-1147392)\)、full \((11424644,-1152000)\)。这些是源码/手工算术核对，不是本轮实际 Rust 结果。non-grid clamp 负控只覆盖预检；half-grid 负控才声明经过原 V3→V2→materializer，覆盖勘误单独保留。

新 HIA midpoint decoder 的 51 文件原包已恢复。第一轴模块 58/59 个操作、三块、一函数；其他轴中间值可需 64/66 bit，不能借第一轴推全档成功。该候选的新 admit、compile、native 次数均为零。短暂检出的独立 Hepta 编译器 `83f8b04d` 与安装 profile 身份不同；没有清空选择器或伪装成原 MCP 资格。

最新a884的HIA桥R2保留明确失败：固定4959d900源、145,824B ELF，服务一次调用与两次compile emission；第一参考在10,000,001步触发10,000,000上限，外层exit1/19.354855492秒。正常完成参考0、候选未开始、native admit/owned/执行0，明确OWNERCLOSED回执缺失。现有受限unsigned64标量profile也不直接支持任意精度有理LP；每个新算子仍须自己的refinement、ABI和实际调用资格。

见 [Q12 全源](R2/memory_profile_001/FULL_SOURCE_REVIEW.json)、[主审](R2/memory_profile_001/ROOT_REVIEW.json)、[独立审阅](R2/memory_profile_001/INDEPENDENT_REVIEW_ZH.md)、[覆盖澄清](R2/memory_profile_001/COVERAGE_CLARIFICATION.json)。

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

## 8. 已发布内容与当前工程状态

研究[PR #8911](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8911)保留并行R3及历史；V13提交`7bc1be176aef78f6f68e6413bfa798006fac752c`的48文件、1,626,833B全文回读一致。V14继续用当前head作父、expected_sha、force=false发布，不重写/删除HIA分支。Memory004单独推至[PR #8923](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8923)，与研究报告资格分开。

CI [PR #8906](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8906)正常合并a884，得双父提交`e78bc9286e9ec85af6fecbd244b76af6ab698ec7`、普通merge tree`937393f088573073a123b3923f9edac98859dc9a`；单独子提交`24acfd2b4d5aba567ace74085db6c0a9ea0e8181`更新唯一变化的codespell受审源身份。19个原CI修复路径保持；145个受审文件中144份未变，扩展NDU正文全文重读，固定codespell2.4.3仍只标作者URL的bu，从147行移到397行，原552项发现与原full-scan job保留。

旧run`53056637561`的base-merge因事件base与实际merge父身份不符而拒绝，保护门未放宽。新run`53077636158`的base-merge/source-head两job在本截点仍queued。required的always()和完整拒绝检查保持，不将取消/跳过变成功。见[正常合并与源复核](R2/ci_a884/PUBLICATION_RECEIPT.json)。

本地执行器已恢复，Mac/x230/P4/ROG按真实返回分别记账。组合003在P4执行Bazel原门，随后CLI及两项目默认测试，不借旧772；Chain v31封装独立推进。未知原任务保留原身份，不换key重派。

Library续进包**v6已保存**：862成员、35,697,146B，SHA256 `a2a48ce35fb107724ca4e9f28d8cc31b8548b7222bbe1f64ba327ccf0928fef9`，含V13和物理reset完整参考。V14新增占用流、additive8、Memory772原件、C32、a884清单的保存状态由后续回执记录，不预先宣称尚未完成的新Library版本。

## 9. 剩余blocker与具体闭合条件

| 对象 | 当前推进 | 尚须取得的证据 |
| --- | --- | --- |
| 实际输入/轨迹 | cohort/callback、有效输入、历史侧车已有候选；48源组合执行原门 | 原输入owner绑定实际消费、延迟目标、缺失/撤销/并发完整性 |
| 可写参数/原选择 | materializer/profile与原选择已有静审；Memory004真实772通过 | V3→实际参数bytes→选择/配装→后继消费的完整新资格 |
| 真实评分依赖 | objective字节→神经trace已测；effective输入/AB/评分有候选 | 新logits改变原决策数值，保护门保持；独立未来任务净收益 |
| 同run迁移 | 原handoff和新接线候选 | 实际drain/fence/状态迁移/route/恢复，无重复动作 |
| 原物理编辑 | 四状态6组与原再生网格19案例已执行 | 实际参数/观测律/全成本，HIA原生与owner采用 |
| NDU | 新56方法和旧有限模型结果 | 真实future producer、配对条件律、完整目标与owner动作 |
| Circuit组织 | 占用流31案例403检查，支持界与新增列条件已证明 | 未知核有效误差，真实图同预算收益/保持/异步历史 |
| HIA | 机器码后端/受限profile；原生桥失败原件保留 | 新算子的admit/refinement/native/ABI/实际调用与全成本 |
| Chain | C32固定源18新增+24既有通过，v31发布封装推进 | 合法源/metadata与完整门；原16-worker/4秒确认及费用 |
| 多运营商/支付 | 局部接口与结算事实 | 独立保管、发现、加载、授权/撤销、消费/结算 |
| foundation/RSI | 局部无BP求解、条件接受规则与工程接口 | 统一表示、教师关闭、跨来源未来保持、改进器多代净收益 |

已闭合的是固定问题的数学和功能执行项。一般BP替代、自然端到端收益、生产链闭环与foundation目标仍开放，不能由有限通过数代替。

## 10. 原件与阅读入口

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

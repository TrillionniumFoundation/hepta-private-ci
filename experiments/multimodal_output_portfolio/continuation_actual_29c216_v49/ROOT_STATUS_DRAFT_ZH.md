# V49 候选状态稿：三臂保存读回已通过，其余严格值与推理接线继续分层验收

**本轮最实质的新增结果是：三臂 reader 的共同表示错误经最小 R2 修正后，三个实际读回都已 PASS，原 HOLD／HOLD／ACCEPT 判定保持不变。** 严格值 reader 的两次失败则仍保留为失败，R3 正在另版准备。owner 已通过 12 个测试，不能据此预填其余原门。FULL94 缓存后继和新的 retained GC route 只有源安装及各自明确的准备结果，尚不宣称完成科学资格或取得质量增益。

本稿供根选择、审阅和发布，基于 HEAD `07802c9fff0632356543b4101828cde55922b71a`。各状态只对应所链接原件的观察截面，不是实时查询。本稿编制只整理既有本地字节、JSON、SHA、ZIP 元数据；没有启动 H、模型、native、数学核或 reader，也没有写 Git ref。新终态原件由根另行追加。[证据索引](EVIDENCE_INDEX.json)

## 1. 完成范围一览

| 工作 | 已有实际证据 | 仍未由此闭合 |
|---|---|---|
| 三臂原 TRIAL 与 R2 独立 reader | 原生产者完成；三份 R2 receipt passed，分别核 2521 个保存 typed 图，原决策不变 | 真实实数递归值误差界、heldout 泛化、全局最优、外部模型采用 |
| Jpriority literal mapper R2 | 与该臂完整 reader 同一遍成功；保存 literal 与来源映射 descriptor | 三个真实保存角上的严格区间计算 |
| strict136 reader R1／R2 | 两次 failed/exit 1；分别定位 receipt 编码和来源快照 schema 关系 | 原 Q192 数学的完整独立保存关系验收；R3 actual |
| agentd R4 owner | 12/12 PASS，328 skipped；完整 stderr 已取回并核全 SHA | 其余原门、总任务收尾与部署 |
| FULL94 缓存后继 | 79 payload／80 ZIP／31 AST 安装 PASS，607 个父源前后同字 | 缓存资格、加速幅度、完整 FULL94 科学及质量收益 |
| ce498 三角核 | 源安装 PASS，既有核与证明不变 | 真正三个角的计算结果与区间分解 |
| retained GC route | 67 成员／51 AST 安装 PASS；当前解释器与 NumPy 元数据观察完成 | route 实际资格、随机源熵验证、新生成收益 |

以上 actual、源码审阅和待完成项目分别登记，不以一个层次的 PASS 代替另一层。[R2 独立源审](shared_W/reader_R2/peer/REVIEW_ZH.md)；[实际与来源总索引](EVIDENCE_INDEX.json)

## 2. 三臂 reader：保留原失败，修正一个精确边界

### 2.1 三个 R1 失败均为真实完整终态

| 臂 | R1 job | 原终态 | receipt elapsed |
|---|---|---|---:|
| equal | `1a2be807708-49c7-cdfb` | exit 1、full、durable、非 timeout | 1478.660636 s |
| Jpriority | `1a2be8085d7-49c7-cdfe` | exit 1、full、durable、非 timeout | 1439.121417 s |
| NDU-only | `1a2be80b060-49c7-ce06` | exit 1、full、durable、非 timeout | 1430.532658 s |

三者都在 `trial_generation.verify` 的 `Complete one-release accounting` 拒绝。原 typed request 的 `observation_identities` 是 tuple，原 RESULT.json 将同一 tuple 保存为 JSON array；旧 reader 用普通 `==` 比较两种表示。真实 entry 1787、原 node/CAS 字节与堆栈已保存，因此诊断并非只凭错误文字推测。[equal 原件](shared_W/reader_R1_failure/EQUAL_FAILURE_SMALL.original.json)；[Jpriority 原件](shared_W/reader_R1_failure/JPRIORITY_FAILURE_SMALL.original.json)；[NDU-only 原件](shared_W/reader_R1_failure/NDU_ONLY_FAILURE_SMALL.original.json)；[原边界元数据核查](shared_W/reader_R2/peer/ACTUAL_BOUNDARY_METADATA.json)

R2 仅在这条公开 JSON 与完整 typed 请求的关联上使用已有 `same()`；所有字段、标量类型和有限浮点词仍须完整匹配。它没有整体放宽 typed 图内的顺序或 alias 门。18 个 hard 返回、72 个 payload、39 个 native callback、费用位置及三臂规则均未改变。[一行语义差分](shared_W/reader_R2/source_review/metadata/R2_trial_generation.py.patch)；[修正说明](shared_W/reader_R2/source_review/CORRECTION_ZH.md)

旧 ec4ca mapper 的安装曾 exit 124，mapper 本身未执行。R2 安装器去掉了对每个文件反复同步全部未变祖先的工作，仍同步新目录及直接父目录、每个新文件及直接父目录，并完整读回字节；120 秒绝对安装截止未延长。旧失败目录和原科学档没有被覆盖。[旧安装终态](shared_W/literal_mapper_R1_install_failure/STATUS.original.json)；[安装器差分](shared_W/reader_R2/source_review/metadata/R2_INSTALL_SOURCE.py.patch)

### 2.2 R2 三次实际读回已成功

reader R2 MF 为 `7814e2c5df3098640f800a9348801d100315fff84a9b1fb440bddd355b6d0c57`；mapper R2 MF 为 `12282343b27b5ea82a622f341b949f09470aaca1062de6ae707476be33c4ef01`。两套源分别实际安装 86／114 成员。独立源审后，在新 namespace 运行如下三个入口：[安装原返回](shared_W/R2_actual/INSTALL_RESULTS.original.json)

| 入口 | job | receipt elapsed | 远端完整读回档 descriptor |
|---|---|---:|---:|
| equal reader R2 | `1a2bea0a87c-49c7-d3a1` | 691.785354 s | 14,905,924 B／2569 成员 |
| NDU-only reader R2 | `1a2bea0e895-49c7-d3af` | 666.968487 s | 14,902,725 B／2569 成员 |
| Jpriority reader + literal R2 | `1a2bea073fd-49c7-d39d` | 685.700098 s | 15,158,817 B／2576 成员 |

三份已完整取回的小型 receipt 都是 `passed=true`、`error=null`、`closing_errors=[]`、`new_scientific_calls=0`，三个 RESULT 均核 2521 个 logical captures；保存链包含原 18 bundles／72 payloads／18 hard 返回、原 39 callbacks／10 native commands／8 contexts。这里的数字是对原生产者调用账和完整保存关系的核验，不是重新执行这些调用。[equal 完整小原件](shared_W/R2_actual/EQUAL_ACTUAL_SMALL.original.json)；[NDU-only 完整小原件](shared_W/R2_actual/NDU_ONLY_ACTUAL_SMALL.original.json)；[Jpriority+literal 完整小原件](shared_W/R2_actual/JPRIORITY_ACTUAL_SMALL.original.json)

读回后的原决策仍是 equal HOLD、Jpriority HOLD、NDU-only `ACCEPT_IMPLEMENTED_WORD_ENDPOINT`。原四质量要求不同：前两臂要求四 H 都不低于固定基线，第三臂只要求实际实现 J 严格上升并完整报告 H。各 RESULT 继续明确 `exact_real_recursive_utility_improvement_certified=false`、`external_adoption=false`；读回 PASS 不增加这些主张。[equal RESULT](shared_W/R2_actual/EQUAL_decoded/RESULT.json)；[Jpriority RESULT](shared_W/R2_actual/JPRIORITY_decoded/RESULT.json)；[NDU-only RESULT](shared_W/R2_actual/NDU_ONLY_decoded/RESULT.json)

本稿持有的是完整原 normal 和上述小型文件。三份完整读回 ZIP 的远端路径、全 SHA、字节数、成员数已由 receipt 给出，但尚不把这些 descriptor 写成本地已下载并逐成员核验的 ZIP。根继续独立核远端全档及 manifest；本稿未增加科学重算。[远端档 descriptor 与取得范围](REMOTE_ONLY_ARCHIVE_DESCRIPTORS.json)

## 3. 严格值：原数学生产与独立保存关系验收分开

原联合 82bccd 生产者已经完成单一 58b6 endpoint 的严格值计算，数学档为 1024 成员／20,106,016 B。reader 的固定任务是核 136 ACK、156 个 selected inert 图、1561 个保存 primitive 关系及六个最终区间来源；它不独立重做全部 288027 个算术操作，不重做 128 项内部级数累计或 cubic 的 194 步求根。因此 reader 失败不反写原数学生产者状态；独立关系未闭合时，也不能声称这些关系已经全部通过。[固定范围](strict_values/reader_v2/HANDOFF.json)

### 3.1 R1：原文件与 stdout 采用不同 JSON 编码

R1 job `1a2be946851-49c7-d175` 在 `point.original_receipt_complete_normal` failed / exit 1。旧 point 源把 receipt 写成两空格缩进 JSON，却用默认 JSON 分隔符打印 stdout：前者 645 B，后者 597 B，完整 JSON 对象相同。R1 错误地要求原字节完全相等。R2 分别重建并匹配原源码规定的两种完整编码，仍保留各自原字、EOF／SHA、成功状态、零 stderr 和 archive descriptor 门，不接受任意近似序列化。[R1 原件](strict_values/reader_v1/actual/ACTUAL_FAILURE_SMALL.original.json)；[编码修正与原 SHA](strict_values/reader_v2/source_review/REVISION_ZH.md)

### 3.2 R2：前后来源快照本来不是同一个 schema

R2 job `1a2be9e6f33-49c7-d342` 在 `point.original_success_and_retention_close` failed / exit 1。原 58b6 的 `SOURCE_BEFORE` 包含 bootstrap 的 hard-GC／继承源明细，`SOURCE_AFTER` 则是执行后 own/provider 快照；整对象 `before == after` 并非它们的原来源合同。[R2 原件](strict_values/reader_v2/actual/ACTUAL_FAILURE_SMALL.original.json)

作者另立 R3，按原 MF 与实际快照逐项核 own 源、完整 hard-GC 源图及嵌套 MF、实际 provider 全图，以及 17 个算法和 2 个边界 pin。现有诊断 JSON 的全部通过仅指标准库元数据关系，未调用新 reader、GraphView 或数学核。R3 尚未作为本稿的冻结候选源收录；完整源、独审和实际结果仍须另行交接。[来源 schema 诊断](strict_values/R3_diagnosis_only/SOURCE_SCHEMA_JOIN_METADATA.json)；[后续元数据边界](strict_values/R3_diagnosis_only/SUBSEQUENT_METADATA_BOUNDARIES.json)

## 4. owner 与缓存：分别记录局部完成

### 4.1 owner 的 12/12 通过是已取得的具体进展

R4 `03_owner_behavior` 原命令返回 exit 0，nextest run `79e7a9f6-f366-45c2-8803-71b39dc6882a` 显示 **12 passed、328 skipped**。其覆盖取消、超时、重复 frontier 发布、已提交输出保留、权限变化以及真实 abstention 与普通拒绝的区别。日志显示测试阶段 7.016 秒，前置 test-profile build 54m46s；两者不能混称为测试算法本身的 CPU 用时。[原命令结果](agentd/owner_actual/AGENTD_LOGS_09.original.json)

完整 stderr 为 941,821 B，SHA `079544042993c02463ad09b143ce8367513d4f05babf741adc9bd8c03f56dcea`。根已完成 15 个 version-pinned 分块和全 SHA 读回，本稿提供可逆 gzip 并核解压原字；构建 warning 同样保留。总 job `1a2be68a4bc-49c7-cac8` 在所收末次状态仍 running，因此不能由 owner 单项推断其余原门、总收尾或部署通过。[完整 stderr gzip](agentd/owner_actual/OWNER_STDERR_FULL.original.txt.gz)；[压缩映射](OWNER_STDERR_TRANSPORT.json)；[总任务观察](agentd/owner_actual/AGENTD_R4_STATUS_09.original.json)

### 4.2 缓存已安装，尚无资格或加速结论

缓存后继 MF `0e249b93265bfbdf8b6ad4b4d9d9086aee8c4be29052b8a3cb408507ebf52cd7` 的安装 job `1a2bea3b0c9-49c7-d436` 已 exit 0/full/durable。79 payload、80 ZIP、31 AST 全核，607 个父源前后同字，`candidate_calls=0`。[实际安装日志](full94/cache_actual_install/CACHE_LOGS_09.original.json)

新实现每次 readback 仍先完整核当次 CAS 压缩字、解压长度／SHA／EOF，再允许复用已成功核验的不可变结构报告和词哈希；它没有跳过每次 seal 或最终读回。成功矩阵仍为 73 Store、111 次 readback。129 MiB 只覆盖声明缓存对象的 charge，不是整个 Python 进程 RSS 上界。独立源审未发现确定阻断，缓存实际资格和性能结果仍待根执行。[缓存独审](full94/cache_peer/REVIEW_ZH.md)；[完整契约](full94/cache_source_review/READBACK_CACHE_CONTRACT.md)

原 FULL94 job `1a2be577d33-49c7-c7f3` 在所收观察仍运行，原源和预算没有被新缓存替换。旧 B timeout 也不因缓存安装而重标成功；wall、CPU、I/O 和竞争的来源不能只凭一帧堆栈分摊。[原 FULL94 状态](full94/old_running/STATUS.original.json)

## 5. 新 retained GC route：把机器律接到真实保存行的有限功能入口

新包 MF `bd06ce9fafd8fcf38278bd1856c80abf31f1ec6d61288dfe41f2fce0352fcfcd` 使用一个实际 58b6 的 row0／unit02，读取 21 个固定原图，建立不可变 saved-view；它不构造假的 live `ActiveStep`、不反序列化失活 tape、不声称拥有旧 native handle。固定 caller words 依次走 Stop、V−、V+ 三条路径，路径只用于功能接线，不用来证明系统随机源的熵或抽样性能。[证明与限定](gc_route/source_review/PROOF_AND_SCOPE_ZH.md)

这次源准备严格沿用已冻结 sampler。固定 4 个 log-law 准备包括 5-action law 与三份 94-class 文本律，总计 287 个 exp 区间、574 个 exp 点返回、4 个 log 区间、8 个 log 点、4 次 ln2；另有一份 q/p event law、8 次 draw、128 B caller words。完整预定 sampler journal 为 608 条记录；原 packet admit 与四 decode 后，三个实际 compose 各保留 13 调用，总 Recorder 44 调用，加手工完整 snapshot 后为 100 个 typed capture、12 个输出 payload。以上仍是源级固定矩阵，不是提前填入的实际计数。[资源与保全合同](gc_route/source_review/RESOURCE_AND_RETENTION_ZH.md)

源安装 job `1a2bea9b88a-49c7-d53c` 已 PASS，完整 67 成员、51 AST、`candidate_executions=0`；环境观察 job `1a2beaa9337-49c7-d55b` 也已 PASS，记录当前选用的 Python binary 与 NumPy 路径／版本。环境观察不要求已合法变化的历史 wheel cache 元数据恢复原样，也不放弃实际 binary/source 的身份记录。根的 review 仍明确 route 尚未启动、独立 peer 及最终资源准入待完成。[两项实际小返回](gc_route/actual_preparation/ENVIRONMENT_AND_INSTALL.original.json)；[根源审范围](gc_route/actual_preparation/ROOT_SOURCE_REVIEW.json)

这里解决的是“有限机器 categorical law 怎样消费同一个真实保存状态并输出一致格式”的接口缺口。它没有让先前离线枚举的四候选或八 child 变成未计算；原行的生成、公共准备、actor 与规范费用全保留，不作事后退款。尚须另外闭合新的在线生成轨迹、动作／事件／时间 law、预算更新与 RNG 来源；仅 sample 一个 soft_policy 并不足以实现整套 NDU 动态推理。[执行与缺口](gc_route/source_review/EXECUTION_ZH.md)

## 6. 方法上的实质结论与下一道可检验关系

### 6.1 条件伴随、实际端点、严格实数值是三个不同命题

本轮共享 W 的五列反向把 hard terminal 原词固定，只对同点连续状态、routing、偏好和已声明费用路径传播。这能定义明确的**条件 proposal 导数**，不能当成重新生成、量化、argmax 和 hard codec 后整个目标的导数。即便条件方向的 J 与四 H 线性斜率满足指定符号，完整新端点的 H 仍可能下降；实际三臂数据已经要求认真区分这两条路径，而不能把偏差直接归因于 F32 舍入或未证曲率。

原实际决策因此依靠完整新图端点而不是梯度符号。equal 的 H_A 下降 1 ulp，Jpriority 的 H_I 下降，所以各按四 H 规则 HOLD；NDU-only 的 H_A 也下降，但其预先登记规则只要求 J 严格上升并报告全部 H，故仍按原规则 ACCEPT。三份 R2 RESULT 已复核这些保存词及所选 W，不改变规则，也没有外部采用模型。[equal 决策](shared_W/R2_actual/EQUAL_decoded/RESULT.json)；[Jpriority 决策](shared_W/R2_actual/JPRIORITY_decoded/RESULT.json)；[NDU-only 决策](shared_W/R2_actual/NDU_ONLY_decoded/RESULT.json)

这证明“最大化当前 J”并不自动蕴含“四个质量指标逐项不下降”，并不单独反证 NDU 框架。如果外部效用和费用确实表达用户偏好，质量下降可能是该目标允许的取舍；只有用户目标要求保住这些下限时，四 H 门才是额外规范约束。固定的两行开发输入也不能给出新 holdout 泛化或神经参数的全局最优结论。

### 6.2 三角归因有明确数学出口，真实三个角尚待计算

令 s 收集同一有限递归图中除 terminal 内容外的保存参数，包括 routing/event law、偏好、状态和原费用；令 q 表示 terminal 的硬回报保存表。在**同一预先声明的实数函数 V** 下，三角恒等式是：

$$V(s_1,q_1)-V(s_0,q_0)=[V(s_1,q_0)-V(s_0,q_0)]+[V(s_1,q_1)-V(s_1,q_0)].$$

第一个差分量化保存表上其他项变化的贡献，第二个量化同一新表条件下 terminal 内容变化的贡献。中间角 `V(s1,q0)` 只是归因用的 hybrid 保存表，不宣称存在一个可部署策略或真实模型会产生它。若再比较原 F64 实现差分，必须单列“原机器标量减去同语义 word-real 差分”的算术参照差，不得把 raw-log J、normalized J、不同 a 系数词或不同费用位置混为同一目标。[已发布 ce498 原定义](../continuation_actual_29c216_v48/shared_W/gap_diagnosis/source_review/DIAGNOSIS_ZH.md)

若三个角的严格包络为 I00、I10、I11，则 `I10−I00`、`I11−I10` 和 `I11−I00` 分别给出上述两项与总差的有效包络；区间差可能保守，不能把共享角的相关性凭空消去。某项下端严格为正才足以判定正贡献，上端严格为负才足以判定负贡献，跨零时应报告未分辨。尚未计算时不预填“小误差”或任何一项符号。

ce498 核仅完成安装，Jpriority 的 R2 mapper 已成功产出 actual literal／来源映射的 descriptor；真实源表输入完整绑定、三个角计算与独立读回仍须根接续完成。mapper 成功不等于三角严格数学成功。[核安装观察](shared_W/gap_pending_install/GAP_INSTALL_STATUS_09.original.json)；[实际 mapper 返回](shared_W/R2_actual/JPRIORITY_decoded/RESULT.json)

### 6.3 下一方法应补缺失路径，不改旧阴性规则

输出 law 路线的价值是把离散硬输出的回报影响放进明确条件概率导数，而不是对 argmax 或 codec 伪造 pathwise 导数。其递归 CE 权重是风险倾斜后的链式权重，不能直接替成普通线性期望的 REINFORCE 权重；共享 bias 在多叶上也可能抵消。完整 94 支持避免 top2 截断漏掉类别，但不保证非零梯度或正增益。目标无关支持、固定输出族中的 payoff 结构性不变、当前 C0 准入域的单调门、完整费用及实际枚举记录仍须同时满足。

这一方向与 retained-route 的职责互补：前者改变可训练离散 law 的回报路径，后者落实有限机器 law 的实际抽样接口。二者还不能替代“由可见信息形成充分状态、在真实控制动力学与预算约束下执行策略”的条件。原 Merton 式同时配置需要控制真实联合漂移／扩散和算力预算；有限行动彩票、离线枚举表或一次 94bias／shared-W 更新都不是该连续控制问题的全局解。

因此下一次有意义的结论应由具体来源支撑：对固定已声明目标取得完整实际端点比较，或在同一 word-real 语义下取得严格区间分离；再报告额外质量约束是否满足、在线路径与训练 law 是否一致。不得在看到结果后改变旧三臂阈值、步长、支持或费用，也不为等待这些结果追加未预定训练矩阵。

## 7. 发布与原件取得范围

`CANDIDATE_FILES.json` 为每个候选给出仓内相对路径、现存本地来源路径、字节数、SHA256 和 Git blob SHA，供根选择并分批发布。对 V48 完整 87-blob 子树以及本候选内部相同对象作字节去重；这不是“全仓从未发布”的不存在断言。旧 source ZIP／已发 HIA peer／sampler 资格不重复制造新版，旧路径可直接引用。[候选索引](CANDIDATE_FILES.json)；[排除清单](EXCLUDED_DUPLICATES.json)

五份失败 reader ZIP 以及三份新成功 reader ZIP 均保留远端完整 descriptor。本稿仅将已在本地完整取得的原小文件封套、decoded 字节、source ZIP、MF、peer 和文稿列入候选；没有把远端 descriptor 当作本地已下载 ZIP。owner stderr 则确实已经完整取回，以 gzip 原字可逆保存。[取得范围](REMOTE_ONLY_ARCHIVE_DESCRIPTORS.json)

尚未冻结的 strict R3 和缓存 qualification 草稿不进入可执行候选。新 GC route 的源与实际安装分栏，未运行资格继续留空。根可以基于这些确定原件发布 V49，不必等所有后续任务结束；任何后来终态均应以新的原件和明确增量追加。

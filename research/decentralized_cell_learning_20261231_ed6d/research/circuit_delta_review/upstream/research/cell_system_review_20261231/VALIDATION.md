# 验证状态与证据范围

日期：2026-12-31。审计基线为 `8e5869608ec18e94b997001865ef5b191c901176`；上游增量复核至 `96fa08b6bd2cb48c859cb8828147f84a59b0f1bc`，共57个提交。功能发布头及R4冻结版本为 `babf43ee70f29270bc89db8b8c0dc7796c5d0bf3`；验证材料另已发布于 `742f2bcdcb176b895cf02c870610d81dc964bd99`。

**已确认的是固定源码回归、有限数学/算术检查和发布字节核对。** 最终hepta-neuron回归为410/410、0 skipped；形态比较系统在Colab实测15项通过。19-op和26-op的本地算术审查分别覆盖17112和21087个输入，尚未取得新的HIA原生资格。R4冷消费修复已发布；正式评价的**原唯一Colab execute已提交，等待终态**，尚无最终实际调用数或科学结论。

本文整理已有日志与回执，不重跑工具或实验。各行按固定输入、环境和资格边界分别记账，不相加为总通过数。架构判断见[CELL_SYSTEM_REVIEW_ZH.md](CELL_SYSTEM_REVIEW_ZH.md)。

## 1. 统一验证表

| 对象 | 实际状态 | 已有证据 | 不能据此推出 |
|---|---|---|---|
| Rust第一阶段：typed只读readback | Mac原生Rust回归完成 | 394/394；0 skipped；exit 0 | 全workspace或真实Agentd组合通过 |
| Rust第二阶段：split-genesis readback | Mac原生Rust回归完成 | 397/397；0 skipped；exit 0 | 完整分裂部署与外部effect闭环 |
| Rust最终集成 | Mac原生Rust回归完成 | **410/410；0 skipped；exit 0** | Agentd消费者、全部下游或RSI已闭合 |
| 最终13个Rust文件 | 测试前后及发布字节一致 | a9b8126读回等于410回归源码 | 任意新树自动继承资格 |
| 形态Fraction检查器V2 | Colab CPU执行并回收 | **15项；0失败/错误；exit 0** | 实际Agentd队列或线上迁移已认证 |
| 19-op向上仿射Core | 本地解释器/Fraction对照完成 | **17112输入；0差异** | native admission或机器码执行 |
| 19-op原HIA身份 | **UNKNOWN** | core/objective/cost无确认终态；workload文本被契约拒绝 | 启动成功或原生资格确定通过/失败 |
| 26-op正部半径Core | 独立本地规格/解释器检查完成 | **21087输入；0差异**；另1024组合/4类变异 | 全输入等价、native或Agentd资格 |
| 26-op源码与输入 | 发布并读回 | 2b01ef0/014bd3；10文件一致 | 已运行512输入的原生workload |
| R4两份独立静审 | 科学与执行审查完成 | 原8个blob、20依赖、字段及统计/成本契约 | 注册种子已评价 |
| R4冷输入身份修复 | 发布并读回 | 六个人工边界用例6/6；babf43ee两改动文件一致 | 完整R4科学checker已实跑 |
| 并发上游state projection | 原Colab唯一执行完成 | 12例/36检查点均过原误差门；原产物已收集释放 | 廉价通用在线界、瞬时J或训练资格 |
| 并发上游R5稀疏读出 | 旧TRAIN保存数据算术核对完成 | 384决策/354约束保持；6/7系数 | 新seed收益、全网速度或删去bank状态 |
| 并发上游ideal HX field | 证明/协议source-only | 0科学/金融/interval/cloud执行；numerical_admission=false | 全域数值资格已通过 |
| R4正式评价 | **已提交唯一execute，待终态** | 唯一运行固定babf43ee；字段/协议不变 | 252034预期调用已发生或总体非劣 |

## 2. Rust回归的实际范围

三次测试均以 `just test --offline -p codex-hepta-neuron` 为目标。实际环境为Mac，最终记录为 `aarch64-apple-darwin`、rustc 1.96.0。工作区投影保留hepta-neuron、hepta-infer-core、hepta-types的精确源码；测试目标是hepta-neuron全crate，不是三个crate全部测试或整个仓库。

| 递进版本 | 通过/运行/跳过 | nextest时间 | 原始记录 |
|---|---:|---:|---|
| 第一阶段 | 394/394/0 | 33.545秒 | [PHASE1_TEST.json](rust_readback_validation/PHASE1_TEST.json) |
| 第二阶段 | 397/397/0 | 35.773秒 | [PHASE2_TEST.json](rust_readback_validation/PHASE2_TEST.json) |
| 最终集成 | 410/410/0 | 36.207秒 | [FINAL_INTEGRATION_TEST.json](rust_readback_validation/FINAL_INTEGRATION_TEST.json) |

时间是对应nextest记录，不是端到端产品延迟。394、397和410是递进回归，不能相加为1201个不同测试。最终410才是本次最终源码的已知回归。

投影只调整workspace成员、无关patch表和十个引用未选包的nextest override；已保留profile的timeout/retry/group字节相同。完整投影差异留存，不能称全workspace通过。依据：[PROJECTION_VERIFICATION.json](rust_readback_validation/PROJECTION_VERIFICATION.json)、[WORKSPACE_PROJECTION.diff](rust_readback_validation/WORKSPACE_PROJECTION.diff)、[NEXTEST_PROJECTION.json](rust_readback_validation/NEXTEST_PROJECTION.json)。

两份保存lockfile另做独立身份核查：投影27个package的name/version/source/checksum全部与原1525包lockfile一致，没有依赖版本漂移；这不等于Agentd完整依赖已解析或构建。见[LOCKFILE_COMPARISON.json](rust_readback_validation/LOCKFILE_COMPARISON.json)。第二阶段just fix/just fmt分别57.623/10.303秒，第三阶段31.766/2.739秒，全部exit 0。旧测试文件仍有type_complexity及cloned_ref_to_slice_refs两项warning。最终字段更名及格式化发生在410项回归之前，公开lint/fmt日志保留在同目录。

最终测试相当于 `cd0a961152013bdd93da42261c04750ce4fcb0ea` 的三个目标crate加本轮修改。记录中的工作目录Git HEAD仍是8e586，精确源码覆盖身份由upstream证明与摘要给出；不能忽略覆盖，也不能称整个cd0a工作区执行过。

最终13个文件测试前后SHA相等；提交 `a9b8126b09d74db2e1088917d577de129f082508` 全部从GitHub读回，与测试源码逐字节一致。证据：[FINAL_SOURCE_MANIFEST.json](FINAL_SOURCE_MANIFEST.json)、[FINAL_SOURCE_INDEPENDENT_CHECK.json](FINAL_SOURCE_INDEPENDENT_CHECK.json)、[UPSTREAM_CD0A_PROOF.json](rust_readback_validation/UPSTREAM_CD0A_PROOF.json)、[PUBLISHED_SOURCE_READBACK.json](PUBLISHED_SOURCE_READBACK.json)。

真实文件测试覆盖typed/role/mixed readback、Q61低位、pending/receipt、双reader排writer、无效witness、未确认/torn尾、显式TemporalV2 split-genesis恢复与拒绝。Sparse历史eligibility支持Sparse、role-Sparse和mixed-Sparse，保留来源与帧锚点；Temporal和ProgramCell拒绝。历史Cell operation经后续commit/pending读取、冷重开、数值digest冒充frame anchor及witness漂移也有覆盖。

`checkpoint_monotonic_micros`是Cell tick输入时钟，不是外部action dispatch/commit或feedback可用时间。外部归因需独立action-owner回执与对应关系。没有执行全workspace、Agentd消费者或其他下游；来源API不自动接通真实outcome、独立credit、candidate payload、后继采用和cold next-use。见[TYPED_LEARNING_BRIDGE_DESIGN.md](TYPED_LEARNING_BRIDGE_DESIGN.md)。

## 3. 形态比较系统：Colab已执行

冻结V2单文件源码SHA256为 `f587733d50efd88c8816fc3dda48abeb6d56945c3a43be668cb7229576e5109d`，11915字节。真实Colab CPU结果为15项测试、0失败、0错误、exit 0；测试时间0.034215664秒、包装总时间0.160297884秒；Python 3.13.18、Linux 6.6 x86_64。

RESULT.json原始21988字节，SHA256为 `430b5723aba6687f3e67de3e0b3aa3e7dfcec55138247acd7c78441d2afb82a4`。预期产物已全部收集，missing为空，cloud execution stopped=true，release=confirmed/released。这是600秒/1GiB工作文件/32MiB产物契约内的短时资格运行，预算不是实际耗时。见[PUBLIC_RECEIPT.json](cloud_morphology/PUBLIC_RECEIPT.json)、[RESULT.json](cloud_morphology/RESULT.json)及同目录stdout/stderr。

原V1因适配器额外塞入同脚本路径参数而在argparse阶段失败，数学检查未开始；失败、源码身份和释放状态均保留。V2只容许剔除一个相同脚本路径参数，仍拒绝未知flag。V2曾有一次plan因容量冲突未启动，后续只读对账后才以同一V2请求执行；plan不算数学运行。

资格只覆盖声明的双轨比较/误差包络和有限消息记录。完整history、在途消息与epoch/fence切面是假设；面板不认证真实Agentd满足这些假设，agentd_qualified=false。精确MEM的identity/gain=1需单独记忆不变量。跨半径正部两例见[ROOT_BOUNDARY_REVIEW.json](ROOT_BOUNDARY_REVIEW.json)，不并入冻结Colab runner的15项身份。理论见[MORPHOLOGY_THEORY_ZH.md](MORPHOLOGY_THEORY_ZH.md)。

## 4. HIA算术：本地检查与原生资格

### 19-op向上仿射

四字ABI `(A,x,q,b)`计算 `ceil(A*x/65536)+b`。Core先限制输入，再验证caller商的乘积和余数。最大输出73014444015<2^37，但可能超出下一次u32输入域。

独立u64解释器核对17112个样例，0差异。规格函数复用生成器的Fraction参考，执行语义独立；不能表述为两份独立规格或全输入证明。见[HIA_AFFINE_INDEPENDENT_REVIEW.json](HIA_AFFINE_INDEPENDENT_REVIEW.json)、[independent_hia_affine_review.py](independent_hia_affine_review.py)。

原x230 core/objective/cost三个请求保留UNKNOWN及原身份重观察回执，没有确认终态。workload的70668 UTF-8文本字符超过公布65536限制，被接口契约拒绝，未发出可用workload artifact。原记录明确core_admission=false、emitted_native=false、native_cases_executed=0、adopted=false。SSH可达或发现某开发bundle不能证明任务成功启动。只沿原身份观察，不用替代身份抹去UNKNOWN。依据：[HIA_MIGRATION_ATTEMPT.json](HIA_MIGRATION_ATTEMPT.json)。

### 26-op正部半径切换

六字u64 ABI `(A,H,z,b,S,side)`计算 `[ceil(A*H/65536)+b-S]_+`。输入域A≤2^20，H/b/S≤2^40−1，z≤2^44−1，side∈{0,1}；商和次序见证都由Core检查。只使用原19-op的六类算子。最大输出18691697672175<2^45；超过下一段40位输入域时须拒绝或另证不变量，不能截断后继续。

本地独立Fraction规格与u64解释器检查21087个不同输入：4576返回、16511陷阱，0差异。另有1024个两次调用组合、四类guard/舍入变异检出及512条冻结workload输入。这些集合目的不同，不相加成native执行数。见[HIA_RADIUS_SWITCH_INDEPENDENT_REVIEW.json](HIA_RADIUS_SWITCH_INDEPENDENT_REVIEW.json)。

两次调用处理段内衰减及迁移后的新半径。量化系数α=A/65536、χ=C/65536对应p=αχ、d=[αS_old+b−S_next]_+；纯向上整数舍入的附加量η=αε_phase+ε_migration<α+1≤17。系数量化的保守差额另计。S若向上量化，须采用新的整数参考半径且保持S≥R/(1−q)，不能称其包围相对原最小实数S的超额误差。该算术界不提供实际T的gain、R/B/D/q来源或队列完整性。

这里H、M、b、S、η以共同整数单位u计，物理舍入预算为uη<17u。若R保留物理单位，半径条件是uS≥R/(1−q)；只有R也已除以u时才写S≥R/(1−q)。η不是无量纲收缩系数。

材料发布于2b01ef0/014bd3，后者10文件读回一致，见[PUBLISHED_HIA_RADIUS_READBACK.json](PUBLISHED_HIA_RADIUS_READBACK.json)。native_admitted=false、native_executed=false、agentd_qualified=false、universal_equivalence_proved=false保持。详见[HIA_RADIUS_SWITCH_THEORY_ZH.md](HIA_RADIUS_SWITCH_THEORY_ZH.md)。

两个Core均保留四项要求：core admission、behavior equivalence、encoding check、independent lowering refinement。历史固定gain CMOV标量资格、完整TemporalV2 borrowed-buffer资格和本轮Core属于不同对象，不相互替代。

## 5. R4：修复已发布，原唯一执行等待终态

### 静审和发布

原R4快照4316505、复核快照014bd3的科学静审核对8个Git blob、20依赖、2606字节字段包、四个2×48 F32数组、六场景literal、seed段、原bank源码片段及统计/成本契约。没有执行科学函数或生成注册观测。证据：[R4_INDEPENDENT_SCIENCE_REVIEW_ZH.md](R4_INDEPENDENT_SCIENCE_REVIEW_ZH.md)、[R4_SCIENCE_STATIC_REVIEW.json](R4_SCIENCE_STATIC_REVIEW.json)。

执行/身份静审发现冷回执摘要未与实际COLD_INPUTS.npy和EPISODES首行绑定。四行补丁要求F64LE、(64,32)形状及三方完整字节哈希一致。六个字面数组边界用例中，仅不变输入被接受；改回执、改输入、同时改输入及回执、改形状、改dtype均被拒绝。6/6是构造身份谓词检查，没有运行注册样本或完整科学checker。见[R4_EXECUTION_REVIEW_ZH.md](posterior_r4_review/R4_EXECUTION_REVIEW_ZH.md)、[CONSTRUCTED_COUNTEREXAMPLES.json](posterior_r4_review/CONSTRUCTED_COUNTEREXAMPLES.json)。

补丁及新SOURCE_ONLY_CHECK发布于 `babf43ee70f29270bc89db8b8c0dc7796c5d0bf3`。两个实际改动文件从GitHub读回均匹配审查字节；verify SHA256为 `876c9ca95d48d581cc8aff34fe289ab2b4509b72446d96049899d8151d0404bc`。原protocol、字段、任务、seed、阈值、baseline和预算不变。见[PUBLISHED_READBACK.json](posterior_r4_review/PUBLISHED_READBACK.json)。原staging MANIFEST的merged=false保留历史，原八blob科学静审JSON不改成补丁后的资格。

### 唯一正式运行状态

截至2026-12-31T10:03:40Z附近的执行观察，**原唯一R4 execute已提交到Colab，等待终态**。首次账户plan明确拒绝且未创建请求，后续同一任务在另一空闲账户准入；正式源码固定babf43ee。没有实际完成episode数、core数、gate结果、终态产物或释放回执；未观测值不能填入计划值。

| 成本项目 | 完整成功路径预期 | 当前实际 |
|---|---:|---|
| 独立pair / episode | 768 / 1536 | 待终态，尚无最终结果 |
| 主观测 | 122880 | 无实际计数 |
| 正常核心step | 248832 | 无实际计数 |
| 清除消融核心step | 3072 | 无实际计数 |
| cold核心step | 130 | 无实际计数 |
| 总核心step | **252034** | **预期，非已执行数** |
| float bank update含cold | 122944 | 无实际计数 |
| float hypothesis update含cold | 1475328 | 无实际计数 |
| checker exact-reference event / hypothesis | 122880 / 1474560 | 无实际计数 |

主程序与cold共享240秒，checker最多120秒、科学合计360秒；外部监督契约420秒，外层profile600秒。420秒是派发方责任，不是wrapper内部另有watchdog。1 CPU、应用进程地址空间总额1GiB、产物32MiB；须用全新输出/工作目录，上传字节绑定冻结commit。未知状态只观察原身份。

### 科学与失败边界

六类任务已作为设计背景，本轮只验证新seed。每场景128个完整镜像pair，bootstrap为描述性。逐项95% Hoeffding半径0.24008069783，12主比较同时半径0.31058880835。

finite gate为两个static场景各至少+5个百分点，其他四场景各不少于−2个百分点，按每candidate/场景单独检查。**通过finite gate不等于population noninferiority或deployment adoption。** 两候选、全部预定baseline及失败场景均保留；不事后选更强候选、改比较对象或重抽样。冻结模型为NumPy backend，成功执行也不自动成为HIA native或Agentd资格。

core/bank子计时嵌在完整观察时间内，不能重复相加。共享运行不能推出HCSN/EWMA各自的独立吞吐优势；oracle及独审精确后验也需计入全成本。

一般Python异常可通过finally保存当前计数；SIGTERM/SIGKILL可能绕过finally，最新ledger和gzip尾部不一定完整。wrapper记录last_persisted_ledger和counts_finalized=false，不能将它们写成失败时完整调用总数。stdout/stderr、已落盘逐例和原身份应保留。机械exit 0不等于科学gate通过，须分别报告checker、finite gate和数值稳定性。

## 6. 下一阶段仍需的证据

| 尚待闭合项 | 当前具备 | 还需要 |
|---|---|---|
| 原生算术资格 | 19/26-op契约、输入、本地参考检查 | 原身份终态、四项原生claim、冻结真实workload执行 |
| 普通任务学习闭环 | owner历史提取、已有Agentd producer/adapter框架 | 真实outcome与action时钟对应、typed evidence、候选payload、独立评估、原owner采用及cold next-use |
| 真实变维迁移 | 分段包络证明、有限反例和云检查 | 实际T/gain、完整history、在途消息、epoch/fence及重启记录 |
| 新种子任务收益 | R4冻结并修补身份检查 | 唯一实际运行、完整结果/失败证据，再按原门槛判定 |
| RSI | 版本/谱系/采用基础及可检验协议 | 改进器自身因果贡献、多代独立未来任务、同信息同全成本比较 |

canonical DEVELOPMENT原定只读memory retrieval ranking→真实outcome→delayed correction是首个闭环切片。它复用既有ownership和稳定organ port；局部数值、回归或发布验证不替代端到端验收。原始完整回执/日志的公开投影与私有原件清单分别保留身份，发布文本不包含账号、会话或机器私有路径。

## 7. 并发上游的新成果：分别保留来源和范围

以下进展来自上游至96fa08b的新增提交，已读取固定结果/状态文本，不是本轮重新派发的实验，也不改变本轮Rust、形态Colab或R4身份。

**固定状态投影。** 六组共享模型、12个初态/网格例、36检查点在原Colab唯一运行中全过事前粗格0.02/细格0.01门。粗格最大严格界0.008339318258066528，细格0.005239891348347053；科学87.316726802秒、外包装98.530105185秒；原请求已COLLECTED并release confirmed。全部36点使用总节点缺陷与真实参考表，廉价分项界0.08–0.8263没有任何点单独过门。它只认证指定参数、初态和网格下累计事件期望的包围，未认证瞬时J、梯度、持续耦合、一般初态或无oracle的廉价在线界。完整参考表是实际成本的重要部分，不能只报F64前向耗时。见[RESULTS_ZH.md](../../tools/hcsn/state_projection_20261230_r3/RESULTS_ZH.md)和[发布回执](../../tools/hcsn/state_projection_20261230_r3/results/PUBLISH_RECEIPT.json)。

**R5稀疏读出。** 对旧TRAIN384条已保存h/q，HCSN6项24字节、EWMA7项28字节保持全部384决策与354约束；0新数据、0LP、0核心、0过滤调用。原字段、RMS度量成本和完整bank保留；这是代数编译，不是新训练或全网内存/延迟按比例降低。未做速度基准和HIA原生执行，R4面板不变。见[R5 README_ZH.md](../../tools/hcsn/posterior_sparse_head_20261230_r5/README_ZH.md)。

**ideal HX field。** 新证明/协议固定声明域和参数，STATUS仍为source freeze：scientific_executions=financial_evaluations=interval_builds=cloud_jobs=0，numerical_admission=false。状态投影的已过面板不能替代该对象的全域数值资格。见[STATUS.json](../../tools/hcsn/financial_feedback_field_20261230_r4/STATUS.json)和[THEOREM_ZH.md](../../tools/hcsn/financial_feedback_field_20261230_r4/THEOREM_ZH.md)。

## Agentd历史来源接线的进一步定位

[PHASE4_AGENTD_OWNER_BINDING_ZH.md](PHASE4_AGENTD_OWNER_BINDING_ZH.md)与[25源索引](PHASE4_SOURCE_INDEX.json)把下一次实现缩到三条真实依赖：原Cell commit与Decision/action的耐久关系；同一个LedgerWriter的owner-native V2 admission；实际Artifact/CURRENT重新核验后接CellSparseHistory resolver。整个journal的当前shared head不能代替原动作commit frame。这里是构造链审计，尚无新Phase4生产实现。

# 共享 W 两份 V5 身份适配与 NDU-only 第三臂预登记：独立源码审阅

## 1. 结论和边界

**两份 V5 适配：ADMIT_CONDITIONAL_SOURCE_ONLY。NDU-only 文稿：ADMIT_PREREGISTRATION_ONLY。** 本次所列完整差分及接线范围未发现确定阻断，不要求改动冻结原件。两个旧臂的数学、费用、一步长度、资源和质量下限均未修改。此结论不表示同点、十 R、投影更新或新硬端点已运行，也不替代真实原件、资源与同 key 历史的最终准入。

作者在本次审阅期间另外交来 NDU-only 可执行包 MF 718f80d7…；**该包不在本报告范围**，须独立审阅四个实际变化模块与其完整闭包。本报告只批准此前 49f4099f… 预登记的定义与比较范围。

所有操作限于源码静读、标准库 AST、原字哈希、ZIP namespace/CRC/EOF/成员身份、JSON 字段和 AST 结构比较。候选导入、proxy、Gram、QP、F32 更新、模型、目标、native、FD、H、Git ref 写入全部为 0。

## 2. 固定输入

| 对象 | MF SHA256 | 本次完整身份范围 |
|---|---|---|
| equal-five V1R3 | a7194ebcdbe354a1b076f443dea225c02ed4a3976e8bd548aa6d06b2b6eeca95 | 589 payload + MF；590 ZIP 成员 |
| J-priority V1R1 | dff3f347be276bca6bb3dd129a7e708d2403bae7c57d631d2bd2521ba3906d66 | 639 payload + MF；640 ZIP 成员 |
| NDU-only 预登记 | 49f4099f021096480a2a75b66db37a0a6a5fd93e141a775c203e64de7e904a7f | 1 文稿 + MF + HANDOFF 的原 ZIP |
| equal-five 父版 | 334e3bde1326d3943d03fbef432062ac596a80763f3e4e5deff4e95c3cb1e116 | 包内完整原 MF；所有变化原字另存 |
| J-priority 父版 | 2dc1bb5a17f4c006f82b60d6e7507db721c8fff866d0c58ffb920b3f63bc83f5 | 包内完整原 MF；所有变化原字另存 |

两个新源码 ZIP 分别为 4,293,997 B / b395549a6408010f1fe59f4058153f1520096c6606089218909d53e41b8cda86 和 4,496,347 B / 8b56af2d20eb537d7a3f8d12c1739f23b063441b97dda491e40106f03e03f2a6。精确每件身份、完整已核 ZIP inventory 与本次实际元数据检查结果保存在 metadata/ 与 METADATA_RESULT.json，不只依赖作者的汇总布尔值。

本次独立实际元数据程序正常退出，**7,606 个身份、结构或字段关系通过**；265 与 292 个 Python 文件只做 AST。该计数包含重复继承文件在两个包中的独立身份核验，不能当作科学断言或不同算法数量。

## 3. 完整差分结果

equal-five 父版 570 payload 中 561 件逐字不变、9 件变化，另增 19 件；12 个 active Python 中仅 sw_contract.py 变化。J-priority 父版 619 payload 中 612 件逐字不变、7 件变化，另增 20 件；15 个 active Python 中也仅 sw_contract.py 变化。

对两个 sw_contract.py 分别删除 KEY 和 PROVIDER_SOURCE 两个常量赋值后，旧、新 AST 完全相同。新 KEY 各自进入独立 root/project/trial namespace；provider 改为 V5 MF 08d556f631d689cfe848875113219d45bd98290c4d4d29dea8ea05c7f3c4607a。其余运行源码、方向规则、列顺序、STEP=1/16、预算及 trial_counts 都是原字。

本次还全文读了 PARENT_TO_V5.patch、V5_ADAPTATION、HANDOFF、改动后的协议和 ROOT_USAGE、四份实际模板及 metadata 变更，核对了所有原 before 文件与父 MF。未删除任何父 payload。新增记录保留旧源身份、旧 V4 准备来源、V5 provider 原 MF/ZIP/peer；J-priority 另保留既有纯词资格的实际小原件，未把它变为新臂训练资格。

四份模板逐叶比较只允许已观察到的字符串身份变化；资源对象、布尔值、整数和 null 准入空位保持不变。project 的 Python 仍指向真实 V4 准备好的 venv。trial executable、source SHA、完整 binding、root_review 等空位仍必须由根依据实际原件填入。模板不是一份已经获得实际来源准入的可直接发起请求。

## 4. V5 执行源与 V4 环境分层正确

执行 provider 是 V5 08d556…；准备环境来源仍是 V4 026960b99e20e2b119a199a05901fd688774eaf6765454339e42415f5801c145，旧准备 binding 为 1,787 B / 384ca5b2517d9a290f1840133ded59aa521ad4e66d7a74761f046cb2cb922bbb。二者没有被写成同一来源。

两包内完整 V5 provider ZIP/MF 均独立全成员核验。19 个实际算法/边界门（7 个投影算法、9 个 encoder helper、NDU_BOUNDARY_SOURCE_PINS、ep_environment、ep_entry）与 same_point 内各自冻结 reference 逐字相等。这是逐件代码身份事实，不是只比较 reference MF 字符串。

两包继承的 same_point 504 payload + MF 共 505 件，均保持 58b6b8de988f271dcb033c8bfeff6691a044492d196bde5658170118dcf19353 完整原字。其 configure 接收当前 provider MF，随后检查完整当前源与固定 19 件代码门；没有把历史 projection_reference MF 硬套成实际 V5 whole MF。

沿 sw_sources.configure → eg_sources.configure → ep_bootstrap，当前 provider 身份确实进入运行模块加载与来源准入。sw_environment.cached_environment 调用 V5 preparation admission，仍要求原 V4 preparation 完整 normal/receipt/archive/inventory，再核当前环境、Python 和模块文件。它没有把 V4 旧失败 F 改标成功。原来 V5 对环境 metadata 的规范表示修复属于 provider 已独立审阅版本，本次未重写该算法。

## 5. 同点、十 R 和新端点仍是具体准入条件

本次重读了 sw_admission、sw_baseline、sw_cached、sw_sources、sw_environment 以及 inherited eg_sources/eg_replay_sum。它们要求实际同点 run_identity、共享 W 原字、同一列的两行 R 原件及当前 provider 来源。

eg_replay_sum 消费完整当前 R journal/gradient reference，核 row、seed、weight、packet 和来源；两行梯度相加，不额外除以 2。这属于源级接线核查，未执行梯度求和。

sw_cached 保留原 F 的 hidden/mask/weight 及票据约束；更换实际 W 后必须执行八次新的 Linear 与八次 pool，保存新的投影返回和新票据。它不把旧 F 返回重标为新 W 的投影。复用固定 tower 不等于整个生成器或 encoder 反向已经获得全域证明。

trial 仍要求一个完整新 N2，两行、16 个实际 child、256 ticks、18 bundles/72 payload、8 native LINEARIZE、0 native VJP，以及既定 seal/readback→旧曝光目标导出→硬评分顺序。此计数只作为不变源码合同保留，本次没有调用或重验这些实际科学函数。

同 key 历史对账是根提供的明确准入事实；global_first_run_assertion 保持 null。源码 peer 没有另加“全局 inventory 完整才能声明全球首次运行”的门，也不会把 inventory 超时或 UNKNOWN 当作 absence。真实启动仍须核原 key 是否已有实际作业，不能改 key 消除未知历史。

## 6. 两个旧臂的接受门没有放松

两包 sw_accept.py 逐字不变：把五个有限 F64 返回词解释为精确有理数，比较 trial−baseline 的词差；J 必须严格正，四个 H 必须逐项非负。质量基准是固定初始同点，因本合同恰好只有一次 proposal，不是随接受结果移动的 floor。

这是**已实现端点返回词的比较**。代码明确不提供 underlying real value 或 whole IEEE error bound，不以 Armijo 或条件梯度替代完整新端点验收。原 J 是 runtime raw-log NDU，四 H 是 normalized gross 质量 CE；不能把数字终点严格消费者的 normalized J 或真实连续目标界混用。

J-priority 的 proxy、精确 Gram 与 QP仍只选择条件伴随方向；实际 F32 位移还必须经过原五个 F64 列的精确点积门。共享 W 更新会改变生成端点、状态、routing 与状态依赖 ψ，旧“固定硬 terminal 条件伴随”不因此自动变成硬 codec 的全导数。该限制已保留在原 proposal 与两份新说明中。

既有纯词资格 11 requests / 7 returns / 4 rejects / 18 checks 只涉及原字核；本次包新增的来源记录可以继续引用那一次实际，不授权重复相同 key，不扩成 639 件整个 candidate 或更新成功。

## 7. NDU-only 第三臂预登记的数学与公平性

预登记只更改新臂的方向/验收定义：使用 J 列同字 dyadic20 proxy、固定 1/16、同一实际 F64 运算顺序与 F32 cast；原五列、十个真实 R 仍全部保全，四 H 只作诊断。它不更改 equal-five 或 J-priority 的原四质量门。

设 g 是非零有限 F64 J 列的精确实数解释，k=ceil(log2(max|g_i|))，p_i 是 ties-even 的 g_i·2^(20−k) 整数舍入。每项 p_i 与 g_i 同号或为零，且最大幅度项在缩放后不小于 2^19，所以至少一项非零。因此精确 proxy 方向 d=p/2^20 满足 g·d>0。这一手推只涉及既定 proxy 定义。

实际 W_trial−W_before 经过 F64 运算和 F32 量化，不能用上述 d 的结论代替。预登记因此保留精确原词 g_J·实际位移>0、实际词变化以及完整新 J 严格上升三层门。非有限、零方向、无词变化或未改善均 HOLD，不能据结果缩步或追加候选。

此第三臂是有意义的 J-only 方法诊断，但通过它只表示其自己的 J 词门通过。它允许某个 H 下降，不能据此宣称满足原四质量下限的交付规格，也不能把旧臂本来应拒绝的结果追认成旧臂成功。报告需同时列每臂自身接受门、共同 J/四 H before/after、实际费用、调用数和源身份。

三臂共享的十 R 是已发生的来源成本，应单列而不是冒称第三臂免费或再次执行十 R。新臂真实缓存投影与完整新图的费用也应原口径计入。只有已曝光开发 02/03，不能称 untouched holdout 或自然泛化。固定偏好权重不意味着状态依赖 ψ 的实际数值固定。

本次未运行 proxy、求和、F32 cast 或任一数值例。上述说明是手工公式核对。新可执行包应再核实际方向只取 J、H 不影响 proposal/接受、selected_W 与新决策一致、所有原始五列及负结果保全；这些实现义务不由本预登记批准代替。

## 8. 资源与运行状态

project 保持 work/close/absolute/normal = 2400/600/3000/3300 s，CPU 2700/3000，AS 16 GiB；trial = 3600/900/4500/4800 s，CPU 4200/4500，AS 3 GiB。原完整 evidence/raw/archive/free-disk = 24/23/25/64 GiB。所有值通过源码 AST 或原模板值比较，未调用 resources()。

19 个新/20 个新来源 payload 增加的是源码/来源资料，不增加 trial 科学矩阵。实际机器可用资源、全部前置原件、输入 binding 与 source_review 原字必须由根在启动前核验。本次没有容量实测或计时性能结论。

根后来报告 V5 两 F 和各自 CONTROL 准入真实完成；那是独立实际证据。此包的 actual_execution 仍为 null，报告不追写作者冻结源。该较新事实应以独立实际追加原件交接，不与本次源码适配通过混为一件事。

## 9. 完整阅读清单与可复核产物

本次完整语义阅读：两 HANDOFF、两 PARENT_TO_V5 全 patch、两 V5_ADAPTATION、变更后的 PROTOCOL/ROOT_USAGE/四模板、sw_contract、sw_accept，以及 reviewed_sources 内的 sw_sources、sw_environment、sw_admission、sw_baseline、sw_cached、sw_proposal、eg_sources、eg_replay_sum；J-priority 另完整读 word_direction。预登记文稿/HANDOFF/MF 全读。

全部其他 payload 做完整字节与归档身份核验；同一旧源码的既有 full peer 范围继续由原报告约束，**未把 1,228 个 payload 身份核验等同本次每行语义重审**。本报告的全部已读文件路径及 SHA 可在保全副本和 metadata/INPUT_IDENTITIES.json 复核。

metadata/verify_source_metadata.py 是本次唯一实际元数据程序；不导入候选。METADATA_RESULT.json、ARCHIVE_INVENTORY、INPUT_IDENTITIES、原 tool outcome、父/新 MF、before/after 和已读源码构成可回读包。冻结 source、旧 peer、旧实际、Git ref 均未修改。


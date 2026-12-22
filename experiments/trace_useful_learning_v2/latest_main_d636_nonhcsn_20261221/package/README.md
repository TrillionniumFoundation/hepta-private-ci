# d636 非 HCSN 研究增量：固定来源审计与实际执行边界

本审计固定到 hepta-private-ci 的 **d636347fce6be76881ec890a65a1e9b12fea583e**。这一批增量提供了新的有限控制器审计、合成算子资格和来源核验；**没有提供新的大模型训练、机器人 rollout 或 Hepta 权重训练收益证据**。最重要的更新是：固定 C 的 305 世界工作已完成，不能继续记为仅部分完成；但原研究门仍未通过，双律逐根通过为 **232/305**，且 **66 个根在原固定控制族内达到 own-law 最优均值上界后仍低于较强基线**。ALTER 的新材料是合成程序实跑及公开记录复算，AgentMimic 是固定源码镜像。详见下列固定来源和本轮检查范围。

本轮未执行任何所审计研究源码，未新建 Actor、LP、DP、拟合、模型前向或世界；只读文件、验证身份、核对保存表的轴和标量。本报告不把 0b80 分支的既有实验记为本轮重跑，也不替代 /root/joint_review 负责的 HCSN 目录审阅。

## 1. 全范围与读取深度

完整 research tree 为 **aeec7fd06c19bf3d1ba8f0978c0a37374f85486b**，API 清单 3,013 项、未截断。dc6→d636 的 359 条差异实际是 **356 added、3 changed**。排除一级目录名含 HCSN 的 18 条后，本轮范围是 **341 条：340 added、1 changed，11 个一级目录**。所有 after 项逐一与完整树核对。root 提供的生产 codex tree 仍为 **72e4b67887554cc41f7750496b1edd9687cde22c**；本轮没有重新审计整棵生产源码或其他仓库。

| 非 HCSN 一级目录（共同日期后缀省略） | added / changed | 本批实际证据性质 |
|---|---:|---|
| hepta-pocket4-catchup-a-metadata | 25 / 0 | 唯一元数据探针失败与原终态 |
| hepta-pocket4-config-projection-b0 | 18 / 0 | 配置白名单投影部分完成、原事件失败 |
| hepta-pocket4-configlink-metadata | 19 / 0 | 固定链接/文件元数据读取成功 |
| hepta-pocket4-configrefs-metadata | 24 / 0 | 引用集合确认后 symlink 拒绝 |
| wsp_alter_replication | 55 / 0 | 官方 toy 实跑、公开记录核验及条件 bootstrap |
| wsp_fixed_c_terminal_305_controller | 96 / 0 | 305 世界完成审计、保存标量复核、两组合成资格 |
| wsp_global_mixture_risk | 11 / 0 | 数学、源码、冻结协议和请求；本快照无新结果 |
| wsp_head147_precision_repair | 8 / 0 | 有限字修复设计和源码；本快照无新结果 |
| wsp_head147_safe_projection | 47 / 0 | 32 合成投影资格与四个不可行提案 |
| wsp_latest_control_source_audit | 36 / 0 | 综述及 AgentMimic 33 文件镜像 |
| wsp_root_aware_three_arm | 1 / 1 | 向量长度修订及回归测试源码 |

全量目录身份和路径分类保存在 [INVENTORY.json](INVENTORY.json)、[SCOPE_CLASSIFICATION.json](SCOPE_CLASSIFICATION.json)。分类是文件路径清点，不能拿“执行回执类”文件数当实验数。

本轮实际取回并验证 **215 个增量路径及 1 个修改前原件，211 个不同 Git blob，共 1,750,698 字节**。每份原字同时核长度、Git blob 身份和 SHA256。完整语义阅读为 **41 个不同 blob**，另对 **9 个结果/表格 blob** 做明确字段阅读或保存值一致性核对；其余取回文件保留为身份镜像。不是“341 文件全部逐行审计”。[VERIFIED_ALL_SOURCES.json](VERIFIED_ALL_SOURCES.json) 与 [READ_COVERAGE.json](READ_COVERAGE.json) 区分这两层。

## 2. 固定 C：工作已完成，门仍然拒绝

[固定 C 原报告](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d636347fce6be76881ec890a65a1e9b12fea583e/research/wsp_fixed_c_terminal_305_controller_20261221_0b80/rog_audit_migration_v6/final_results/Hepta_FixedC_305_Completed_Results_20261221_ZH.md)和 RESULT_SUMMARY 记录：20 个构造批次形成 305 个 OPTIMAL 候选，完成 1,044 个固定 η 子问题；20 个审计批次完成，其中 a00 的 16 世界复用原正式 Colab 终态，a01–a19 的 289 世界在独立审批后的 ROG 本地封套执行。原 a01 allocation_absent、初次本地 driver 在科学 child 之前失败、后续 UNKNOWN start 与同 job 终态恢复链均保留，不能删除后只写“首次全过”。

本轮独立读取完整 305 行分类、66 行固定族失败、12 行独立律尾风险失败和 20 行成本记录，核对连续世界索引、唯一 case_id、原分组、η 总和、保存差值恒等式及终态字段。结果与提交的摘要相同：

| 检查对象 | own / learned law | independent law |
|---|---:|---:|
| 逐根门通过 | 239 | 235 |
| 均值失败并集 | 66 | 63 |
| 尾风险失败并集 | 0 | 12 |
| 同时均值/风险失败 | 0 | 5 |
| own 零质量而审计正质量的世界 | 0 | 0 |

两律通过交集为 **232**，至少一律失败为 73。历史分组仍为 177/64/64，分别有 138/50/44 根双律通过；另一个 split 轴是 old 1、train 16、validation 16、IID 136、OOD 136，不能将两个轴混在一起。[本轮保存值检查](CURRENT_AUDIT_CHECKS.json)

该控制器保持原 C 的收集路径、停止时刻和提交方向，只在原终点 cell 选择按概率保留提交或 STOP。其参数容量是终点控制表，并非 E6 的 196 参数头。原完整证书审计给出 fixed-family 最优上界，新增标量复核只读取保存的 primal/dual 和完整 η 支持，没有重新解 LP。我们当前只核保存表之间的一致性与 66 个负 margin 的等式，**没有取回全部证书并独立重证最优性**。

因此，66 根的结论应精确表述为：在原 C 路径、原方向、原 cell 轴、原风险预算、零额外控制价格固定的族内，原已核最优上界仍低于 max(E6_mean,R3_mean)。更精细的同族概率或位数不能修复这个上界缺口。它不能推出所有神经网络更新、所有收集策略或未来 Neural Circuit 都无解。

IID/OOD 两组、两律、两基线的八个保存均值增量均为正；原门拒绝来自逐根要求。相对原 C，108 世界降低风险同时损失均值，其余 197 世界不变。independent law 12 个尾风险失败中 7 个没有均值退化。独立律仍来自已曝光的固定 305 世界，历史 confirmation 名称不等于本轮新盲测。

原审计记录的工作量为 610 次完整历史前向枚举、1,220 次固定策略支付审计、1,044 次保存 η 证书检查；新增 Actor、Bellman max-DP、新世界为 0。构造 source CPU 合计约 10.3381 秒，审计 source CPU 约 4.7696 秒，测量区间不同。原聚合仍有 17 个可选跨世界统计触及分母位数上限；不能把 unavailable 统计补零，也不能把逐世界 CVaR 平均冒充 pooled CVaR。

## 3. ALTER：能支持局部解析编辑，不能支持全流程替代 BP

[ALTER 原报告](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d636347fce6be76881ec890a65a1e9b12fea583e/research/wsp_alter_replication_20261221_0b80/Hepta_ALTER_Replication_20261221_0b80_ZH.md)绑定官方代码 770e482888011db216801645a3971f4627831254。当前镜像的 24 个上游文件、328,616 字节已全部对其 SOURCE_PINS_COMPLETE 再核 Git blob/SHA256。我们全文读取了官方 README、程序说明、两个执行驱动和原 toy/终态结果。

实际执行分为三层：

1. 官方 minimal_ridge 和四项 program tests 实跑；低秩结果与稠密最优解的合成差约 6.27e-13，正规方程残差约 2.53e-14。
2. 25 个公开 checkpoint、15,000 条原 episode 记录的身份和计数核验；保存结果还记录 15,000 动作首块、15,000 积分状态及 9,282 strict 行。
3. 对这些已发布记录做 10,000 次配对 cluster bootstrap，14 表行、两成功口径、84 个点估计核对。

后两层均明确 **0 新模型前向、0 新 simulator rollout、0 新梯度步**。本轮审计没有再次下载 79,139,517 字节原始数据，不能将读取该 RESULT 写成我们独立重算了 15,000 个 episode。

公开 checkpoint 的标准 new 成功率，原记录复算为 LoRA 72.6667%、ALTER-N 74.8333%、ALTER-R 71.6667%、四个 Agent 会话均值 54.3333%。相对各自约定 LoRA 起点，N 的差约 +2.1667 个百分点，描述性 95% 区间跨零；四会话均值差约 −19.3333，区间为负。不能只选最佳会话代替会话总体，也不能将这些条件区间当训练 seed、新任务或新 Agent 会话的不确定性。

方法的前提很明确：先做普通梯度 LoRA，再利用新/保护输入二阶矩解析修复。对固定表示、固定正则和相应局部二次目标，解析更新可保持秩上界并减少保护代价；它没有免除原基础模型和 LoRA 的训练成本。原官方 README 还明确统计矩需重新采集、模型与渲染有复现条件。toy 的约 1.17 CPU 秒、记录审计约 1.80 秒、bootstrap 约 4.02 秒均不能作为 3.8B 机器人模型全流程优于 BP 的时间比较。

## 4. AgentMimic：源码真实，当前材料没有本地模型复现

[本批控制策略源码报告](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d636347fce6be76881ec890a65a1e9b12fea583e/research/wsp_latest_control_source_audit_20261221_0b80/Hepta_Latest_Control_WSP_Source_Audit_20261221_0b80_ZH.md)记录 AgentMimic 的 b2baf96a0524dbcc39cce464fffa33aabe3d5c28。33 文件、119,458 字节的 Git blob/SHA256 与 MIT LICENSE 已在本轮全部匹配；这证明镜像身份，不证明其模型执行。

实际读取的 build_h2_policy、h2_release、fits 和 assets 显示：发布构建需要 SONIC encoder/decoder 与两种机器人资产，依次进行坐标、hip/ankle 映射、lean、增益与时间缩放；拟合代码包含随机 SiLU 特征、受约束正规方程和线性最小二乘。免 BP 的特定编辑仍包含拟合与采样成本，外部控制增益也参与干预。

本批报告明确没有下载或执行这些模型资产，其 README 的获取命令也没有把原论文使用的可变模型/机器人版本固定下来。因此可以保留“有结构的局部修复方案”这一方法启发，不能加入 Hepta 的实测收益或基础模型融合证据。其他 WISP、AstraForge 等论文数字在该报告中属于作者结果/资料综述；本轮没有重新取得并验证全部外部论文，不把它们升级为我们的实验。

## 5. 三类数值资格必须分别报告

### 5.1 147 参数投影：功能资格通过，四个提案不可行

[投影原报告](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d636347fce6be76881ec890a65a1e9b12fea583e/research/wsp_head147_safe_projection_20261221_0b80/Hepta_Head147_Projection_Qualification_20261221_0b80_ZH.md)和保存摘要给出 32 个小维合成问题、3,069 个独立枚举活动子集、45 个精确 KKT 见证、4 个坏见证正确拒绝。32 个浮点提案都接近精确最优，但只有 **28 个精确可行**；另 4 个最小 slack 为负，包括约 4.14e-25 的违规。所有失败均保留。

这支持“实际参数字需要精确资格门”，不支持“32 个可部署新策略”。模型前向、checkpoint 读取、梯度步均为 0。1.275 CPU 秒是小维合成求解与检查成本，不是实际 147 维、大量约束的时间保证。

后续 precision_repair 的 8 条增量仅有数学、源码、协议、静审和请求。在固定 d636 树中没有与该新事件绑定的 RESULT/完成回执。本轮读取的实现使用固定 α 轴，并从真实 196 个 binary64 参数字恢复差值，保护 49 个 Belief 字；其“回到父参数”后备不能算新增能力。现在应记为已准备的实现，不能记修复资格 PASS 或 Hepta 新权重通过。

### 5.2 Dyadic / robust：合成门包含正确拒绝

同属 fixed-C 目录的 dyadic 14 夹具结果为 8 个 QUALIFIED_DYADIC、4 个 GRID_INFEASIBLE、2 个 REFERENCE_REJECTED，14 个预期结果均匹配。robust-law 保存 1,795 次 tail-fill 与独立 hinge 表达相等，涵盖 243 下界对照、81 STOP 对、225 TV 对、243 舍入对及 7 个混合 law。两项状态都明确 PASS_SYNTHETIC_ONLY，实际 305 候选读取/修改、模型、Actor、DP、LP、HIA 原生调用为 0。[原资格报告](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d636347fce6be76881ec890a65a1e9b12fea583e/research/wsp_fixed_c_terminal_305_controller_20261221_0b80/dyadic_robust_qualification/README.zh.md)

它们说明有限随机字、误差余量和混合尾风险需要独立合同。随机源的条件独立假设、真实 law 覆盖、生产成本与 NDU 资格尚未由这些夹具证明。dyadic 原外层请求未另存，tool wall 与内部 wall 也不同；原报告已明确保留，不能补写成不存在的完整原始请求或统一总时间。

### 5.3 Pooled mixture：冻结算法尚无本批执行结论

global_mixture 的数学用 Q=2^128 定向量化构造均值/CVaR 上下包络，避免把巨大公共分母硬截断。当前 11 条增量包括源码、冻结协议、审阅修订和 H_EXECUTION_REQUEST；没有新 RESULT/权威终态。协议计划读已保存 PMF，禁止新 Actor/DP/LP，并不使计划自动成为完成事实。[数学与范围](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d636347fce6be76881ec890a65a1e9b12fea583e/research/wsp_global_mixture_risk_20261221_0b80/MATHEMATICS_ZH.md)

## 6. Pocket4：三次拒绝、一次元数据成功，没有训练恢复

| 独立事件 | 原 job | 保存终态 | 已观察范围 |
|---|---|---|---|
| catchup A | 1a29bf9a45b-d253-7b95 | exit 1，CONFIG_FILE_COUNT_LIMIT | 一次 systemctl；MainPID 0、auto-restart、ExecMainStatus 6；配置正文 0 |
| configrefs | 1a29c0b7367-d253-7ce6 | exit 1，SYMLINK_REFUSED | 8 个当前引用与种子相同；首个 fragment 为链接；目标/正文未读 |
| configlink | 1a29c27df81-d253-7e98 | exit 0 | 固定 8 引用元数据、146 字节链接本体；正文 0 |
| config projection B0 | 1a29c378573-d253-7f75 | exit 1，LITERAL_SYNTAX_UNSUPPORTED | 8 正文共 2,650 字节；7 份白名单投影完成，主 fragment 的 %h 被严格子集拒绝 |

这些是不同观察时刻和预先冻结的独立事件。configlink 的成功不能回填前两次失败；B0 的 %h 拒绝也不等于 systemd 实际配置无效。没有确定具体 catchup INVALID 分支，没有恢复默认 collector，没有新增训练或交易样本，没有生产状态修改。各报告还引用他方独立 WATCH226，故“本事件新样本为零”不能扩写为“全项目没有 future 证据”。本轮不重新审计或使用那 226 行标签。[A](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d636347fce6be76881ec890a65a1e9b12fea583e/research/hepta-pocket4-catchup-a-metadata-20261221-0b80-r1/README.zh.md) · [B0](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d636347fce6be76881ec890a65a1e9b12fea583e/research/hepta-pocket4-config-projection-b0-20261221-0b80-r1/README.zh.md)

四个目录的报告有纽约 12 月 21/22 日不同原始时间，文件名统一批次后缀不代表同一次观测。未独立核实的 cgroup 请求上限不能写成实测隔离效果。

## 7. root-aware 修订的准确范围

唯一 changed 的非 HCSN 文件是 root_aware_edit/evaluate.py，修改前 blob 03a7712e99faa54b454832b8d3c62415f04fb7ec，修改后 2b19012e42f8787312eb435ec956a97d037fa0b3。新增校验要求实际状态数为正的非布尔整数、world 长度相同，且候选/基线 value 向量长度均等于完整状态数，再允许 zip 比较，避免尾部回归被短向量截掉。

新增测试文件写有 14 个测试方法，包括真实小型 residual gate / exact helper 的两状态夹具；原 177 世界/76,984 状态完整门保持，合法小夹具仍应以“complete evaluation”拒绝整场研究资格。本轮只全文审源码并核 [修订差分](ROOT_AWARE_EVALUATOR_CHANGE.patch)，没有运行测试，也不从这两个非 HCSN 增量条目推导新模型成绩。其他审阅线路若有绑定该修订的运行证据，应单独引用。

## 8. 两个影响独立复现的工件缺口

| 依赖 | 固定 Git 树中的状态 | 实际影响 |
|---|---|---|
| ALTER record_audit_result/COMPACT_RECORDS.jsonl.gz | 不在完整 d636 research tree | bootstrap_records_once.py 明确按 SHA 读取它，仓库目录本身不足以直接重建保存区间 |
| fixed-C 完整 305 重建包、AGGREGATE_RESULT、SAVED_SCALAR_RESULT | 新完整包在 Git 外；本目录只发布可读源、投影表、协议与回执 | 当前 Git 信息可核保存摘要/逐根分类，但不能据此宣称独立重验所有输入、候选及完整 LP/PMF 证书 |

ALTER 所缺 gzip 的报告 SHA 为 **86bd7396506e6d22b3da6c6551b506a5fdb5d2505a52926d1246a9fdc10f5487**。原报告称完整交付包含该投影；本审计只确认它不在这个固定 Git 树，未断言所有外部交付包也不存在。

fixed-C 原报告明确将 **12,318,004 字节、861 逻辑文件/656 对象**的完整包保存在 Git 外，SHA 为 **17aa64b3f81b454387a77355cd9d6771c4fa4557273d7f2cab074a062a4a241b**；RESULT_SUMMARY 给出 ROG 私有路径。其原 aggregate SHA 为 e218675191339e20c990476a74c2396ba7a0c69fc182dcc729d5a223c6f4e6ad，scalar review SHA 为 5ec6101fc106ff6c023a927b5c8250d73deb4aca0d2a8d95a14df336a3c2872b。本轮未访问该外部包、不修改原档案或 Library 状态。旧 v2/v3 ZIP 出现在树中，不等价于这份新完成包。[固定树存在性检查](FIXED_TREE_REFERENCED_ASSET_PRESENCE.json)

## 9. 对原目标的实质更新

已有证据更支持在冻结表示或有明确结构的模块中采用可审核的解析更新，并用完整行为、费用、量化字和来源有效性约束接受。它还没有证明 BP 可以整体被替代，或用户越多就必然形成同时吸收所有大模型长处的新 foundation model。局部平方误差、合成求解器 PASS、旧记录置信区间和生产 Useful Work 是不同的待证明命题。

接下来的具体方法要求已经清楚：固定 C 的 66 个根需改变原控制族，而非继续增加同族精度；147 投影需先对真实参数字及实际 dot/argmax 语义闭合资格，再评价未用于选择的数据；AgentMimic 需先固定模型/机器人资产；ALTER 需补齐记录依赖，公平计入原学习、矩采集、LLM、模型前向、编辑及失败选择成本。HIA 可以承担明确算子和参数事务，当前这些非 HCSN 增量没有给出新的原生 HIA→真实模型权重桥接执行证明。

以上不要求重放已结束事件，更不授权从旧 confirmation 标签继续选参。本轮工程链的 C3/C4/C5 正确性与未来 C6 并发资格由各自封存源和正常门槛承担；不能用本批源审计替代那些测试，也不能用工程门通过替代独立效用。

## 10. 本审计的证据与发布状态

[CURRENT_AUDIT_CHECKS.json](CURRENT_AUDIT_CHECKS.json) 所对应 main job **1a29c8e156d-d253-87e6** 实际 succeeded / exit 0、无超时/取消、日志完整。该作业只做文件身份和保存标量/分类一致性，没有 import 或执行被审计研究。

两棵已知 Git objects 仓库均用 GIT_NO_LAZY_FETCH=1 只读检查，不触发隐式网络；缺少的内容通过 GitHub fetch_blob 按固定 SHA 取得。RETRIEVAL_BATCH_01–05 保存原工具内容，所有镜像均重新验证。215 个路径以外的 126 个增量项仅保留清单/分类，不能从其文件名宣称完成细读。

原 root 树查询的 job id 未能在限定 1a29c6/1a29c7 的 240 份 request.json 中定位；真实 schema 不存 idempotency_key。按 root 指示停止扩大查找。完整固定 API 清单及其哈希保留，该定位限制不改写为 API 查询失败，也不触发树查询重跑。

本报告生成时已落 main 独立审计目录，尚未由本代理发布。Git 推送与外层独立核验由 root 集中处理；原科学文件、当前生产代码和已经封存的 C3/C4/C5 包均未改动。

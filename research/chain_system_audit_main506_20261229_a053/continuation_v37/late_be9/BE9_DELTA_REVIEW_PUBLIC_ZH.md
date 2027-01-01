# Hepta 03a → be9：发布时固定增量审阅

## 1. 结论与固定范围

本次固定审阅 `TrillionniumFoundation/hepta-private-ci` 从 `03a87690ba42eeaea82d5db907806a641bb57f43` 到 `be9a15d0eafdefbe952a3938a3118dbcd52361a9` 的增量。**56 个提交、649 个变更路径中，647 个新增、2 个修改、0 个删除；全部位于 research。** codex-rs、tools、.github、AGENTS 和原工程入口的 Git 对象保持不变。本次没有新增普通生产接线，也没有新增 typed V1R1 的编译或运行资格。

新增研究材料包含一项保留失败、两类保存的有限通过记录，以及两套尚待实际执行的研究源码。应分别记账：

| 主题 | 本增量实际提供的证据 | 完成度边界 |
|---|---|---|
| 固定 Bellman HIA 桥 R2 | 原作者保存的失败摘要：reference 首例 10,000,001 步触发 10,000,000 上限，outer 1、native 0 | 编译和编码一致性不能记作原生数值通过；费用与关闭回执缺口保留 |
| 多代 RSI 采用判据 | 三份 Python 参考源码、条件证明、保存的 46 项合成算术检查 stdout 与 child 0 | 没有真实 Agent 评价、HIA 或采用；真实单位身份、统一错误预算和 Owner 持久化未接入 |
| robust9 / bridge11 / I/S12 / 原三遍 P*8 | 四套共 40 个原方法的真实日志、终态、来源和完整 ZIP 字节 | 有限数值与接口资格；没有自然联合律校准、真实新策略调度或模型训练 |
| H36 P256 固定续行家族 V2 | 源码、数学/容量条件、独审及七方法源码 | SOURCE_ONLY；七方法和真实 Owner 家族调用没有新增实际记录 |
| 矩形 TV 两遍完整 P* | 源码、静态逻辑预约界、九方法及一次运行准备合同 | SOURCE_ONLY / preparation；没有本两遍实现的实际九方法结果或速度收益 |

当前 CI 观察不能记作整仓通过。postmerge-ci 和 blocking-ci 均为 completed/cancelled；required job 为 cancelled。原 23 / 2 / 1 项资格记录在两端保持同一 Git blob，仍只支持各自固定来源与平台。typed V1R1 的 Rust 执行数保持 **0**。

固定比较入口：[03a…be9](https://github.com/TrillionniumFoundation/hepta-private-ci/compare/03a87690ba42eeaea82d5db907806a641bb57f43...be9a15d0eafdefbe952a3938a3118dbcd52361a9)。

## 2. 完整性：消除 compare 300 文件上限

GitHub compare 只返回 300 条文件记录，不能据此判定完整增量。本次保留该原响应，并从根树逐层展开所有改变子树。13 份树响应均为 truncated=false：

- 两端根树均 56 项，唯一改变项为 research。
- 两端 research 根均 229 项，改变的子目录只有 cell_system_review_20261231 和 ndu_portfolio_continuation_20261229。
- 对两个 cell 子树及 NDU 中四个改变目录使用完整递归树。重新计算叶差异后，与 649 路径清单完全一致。
- compare 的 56 个提交元数据完整保留；首个为 `57a18477555f9479b32fd0eb1790f26ef8d31386`，其后为 55 个研究发布提交，末个为固定 be9。

| 对象 | 03a | be9 / 判定 |
|---|---|---|
| 根 tree | 721c3de07044ea2050731af1022f9112c8e86b28 | 7623eacb4c03f51de235f49f3ab65189e5d3dc6f |
| research tree | a765eafbbfc8e6dbd03f99548097ef204d8805fc | 7c302eaa0f344dd6a0ada7eb3292314e0e2803c8 |
| codex-rs tree | 5956334cf26dff12bd5ae6147c7516e28838b8f0 | 相同 |
| tools tree | fc4af3564dae00da38f481a8d9d06bfca247a7aa | 相同 |
| .github tree | 78c8be57b84e391d5530d267f87b303db63dfe07 | 相同 |
| AGENTS.md blob | faa57cc0db48123e1011f1eb47692cd3bbbcfc3a | 相同 |
| justfile blob | a215a76cf407ace9715bca39c20497014e7dd4dc | 相同 |

### 2.1 正文获取与读取口径

全部 649 个变更路径均已按固定 be9 取回完整 UTF-8 正文，逻辑总量 **13,115,214 字节**，对应 **354 个唯一 Git blob、10,602,999 字节**。所有正文逐一核对字节数、Git blob 和 SHA256；没有缺失文件，四个超过 1 MiB 的 JSON 源包也完整取得。另保存两份 03a 修改前正文及五份未变化的 C1 资格记录。

本地以 Git blob 去重存放并为路径建立硬链接，完整正文不因去重而缩减。机械复核执行了 1,330 项身份/记录一致性检查，全部通过；这些检查没有导入任何候选或重跑任何数学、模型、Rust 测试。

**完整取回和机械核对不等于 649 个文件逐行语义审计。** 本次语义阅读重点为：两份修改文件的完整新旧 hunk；新增 RSI 三源、证明、静审和三份执行记录；四份 R2 文档；四套 NDU 的原始日志、终态、汇总、来源/归档映射；H36 当前状态和 V2 接口/容量条件；两遍 P* 当前状态、方法/接口与准备接受合同。大量继承源码、旧证明、运输脚本和完整 source-packet 容器仅做全文保管与身份核对，未以本次名义重新接受全部数学和工程实现。

两次合并显示过长的工具输出发生了显示截断，完整正文此前已保存；所需语义段落分开读回。没有将截断显示当作全量语义读取。

## 3. 研究主题与文件类型

| 目录组（均在 research） | 路径数 | 逻辑字节 | 本次主要内容 |
|---|---:|---:|---|
| cell_system_review_20261231 | 15 | 147,798 | RSI 条件门及保存结果、HIA R2 失败/预算接口、README/VALIDATION 追加 |
| h36_p256_fixed_family_v1 | 105 | 2,612,317 | 固定成功续行家族、源码与继承依赖、容量勘误和独审 |
| ordinary_robust_bridge_is_pstar_actual_v1 | 384 | 5,364,617 | 四套原普通测试的完整来源、执行/归档记录 |
| publication_closures_v1 | 2 | 5,806 | 两份研究发布收据 |
| rectangular_tv_two_pass_v1 | 143 | 4,984,676 | 两遍求值源码、原依赖、普通测试准备包 |
| 合计 | 649 | 13,115,214 | 647 新增、2 修改 |

按文件扩展名，285 个 Python、226 个 JSON、85 个 Markdown、38 个 patch、4 个 diff、8 个日志、2 个 txt、1 个 JavaScript。该分类是材料格式分类；Python 中包含研究候选、继承数值库、测试、监督器和运输脚本，不能把 285 个路径都记为新增生产功能。

两个修改文件仅在末尾追加本次 RSI/HIA 小节。README 为 30,019 → 30,560 字节；VALIDATION 为 75,384 → 76,414 字节，新增正文共 1,571 字节。完整新旧差分另存 `MODIFIED_README_VALIDATION_03A_TO_BE9.diff`，旧历史未作为本次新增成果重计。

## 4. RSI 条件门：数学参考已有，真实采用链仍开放

[理论与接口](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/be9a15d0eafdefbe952a3938a3118dbcd52361a9/research/cell_system_review_20261231/rsi_acceptance_r0/RSI_ACCEPTANCE_SEQUENCE_THEORY_ZH.md)明确要求候选、比较基线、n、K、阈值和成本归一化在本轮确认数据出现前冻结。每轮每条比较分配 α/[t(t+1)K]，在条件独立的新完整评价单位上使用单侧有界差结论。未决单位保留合法区间下界，没有删去、补零或当作新恢复样本。拒绝、失败和中断轮次也应占用原轮次身份。

[reference.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/be9a15d0eafdefbe952a3938a3118dbcd52361a9/research/cell_system_review_20261231/rsi_acceptance_r0/reference.py)使用精确 Fraction 的 log 上包围；先要求 gap>0，再比较 n·gap² 与 2·log_upper，输出始终包含 authorizes_adoption=false。它只判定一条比较，未检验所有 K 条约束都满足；字符串唯一性仅能发现重复标签，不能认证真实 episode、操作因果身份或独立性。

保存的 [INTENT / TERMINAL / stdout](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/be9a15d0eafdefbe952a3938a3118dbcd52361a9/research/cell_system_review_20261231/rsi_acceptance_r0/execution_r0)内部一致：三份源码 SHA 与当前保存字节相同，stdout SHA 与 TERMINAL 相同，46 个具名检查不重复，child_exit_code=0、accepted=true。内部时间 0.23765818399988348 秒；runner 记录 0.432715430000826 秒。

本增量目录没有 stderr.txt 原文件，也没有原外层工具响应。空 stderr 的 SHA 来自 TERMINAL 声明；文档中的 outer0 应归为原作者报告，不能写成此增量已独立收齐外层原回执。这一证据缺口不会把已保存 stdout 的 46 条结果变成失败，但限制了“完整原执行保管”的范围。

主要剩余前件：

- 原 Owner 持久绑定候选、基线、完整单位身份、统一 α、轮次与失败轮次占额；恢复同一操作不能增加样本数。
- 新确认数据相对候选选择的条件独立性；已看 holdout 不能被错误预算重新赋予独立性。
- 固定 n 的门没有实现任意提前停止；需要沿用其固定样本合同。
- 成本范围和合法未决区间须来自真实执行预算。函数不能认证 caller 提供的成本界。
- 参数虽有 t/K/n/log 入口限制，分数分母、累加和交叉乘积仍是任意精度参考；没有完整有限位宽或原生 ABI 资格。
- 普通任务收益提升与改进器本身的递归提升是不同评价对象；本次 Agent 任务、HIA 和采用均为 0。

## 5. HIA R2：明确保留的 reference 预算失败

[PUBLIC_RESULT_R2.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/be9a15d0eafdefbe952a3938a3118dbcd52361a9/research/cell_system_review_20261231/finite_native_bridge/PUBLIC_RESULT_R2.json)固定来源为另一仓库 Hepta 的 `4959d90065628ef211531e7272e74d4f980d11b3`。记录 service 实例 1、compiler emissions 2、reference process 1、首 case 1；在 10,000,001 步触发每例 10,000,000 步上限。正常 reference case 为 0，candidate reference 未进入，native admission/owned native/total native 均为 0。

该记录的 outer exit 1、timed_out=false，reference 确认终止；19.354855491999842 秒为失败 wrapper 时间。145,824 字节的 ELF 身份一致只支持编译/编码原件一致性。Owner 未获取；service/journal 在该 pre-owner 异常上的显式关闭回执缺口，以及 external_costs_complete=false / full_search_cost_complete=false，均保持原状。

[预算接口复核](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/be9a15d0eafdefbe952a3938a3118dbcd52361a9/research/cell_system_review_20261231/finite_native_bridge/REFERENCE_STEP_BUDGET_API_REVIEW_ZH.md)及 source index 指向固定 service、runner、buffer、catalog 和 contract。报告说明 foreign-buffer 分支固定 10M，context/schema 没有可供当前调用修改的 steps 字段。此处只核对新增材料及其范围，没有重新获取和审计整个另一仓库安装闭包，也没有重跑失败任务。

本增量提供失败的公开投影及原私有 ZIP/103 个原件核验摘要，并未把该私有 ZIP 本体加入这 649 个路径。有关 104 成员全归档的描述属于所保存作者证据；本次直接重建并逐成员核验的是下一节四套 NDU 归档。

## 6. 四套 NDU：原 40 方法及完整保管可以确认

[四套 README](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/be9a15d0eafdefbe952a3938a3118dbcd52361a9/research/ndu_portfolio_continuation_20261229/ordinary_robust_bridge_is_pstar_actual_v1/README_ZH.md)和 [ROOT_ACTUAL_ACCEPTANCE_V1.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/be9a15d0eafdefbe952a3938a3118dbcd52361a9/research/ndu_portfolio_continuation_20261229/ordinary_robust_bridge_is_pstar_actual_v1/ROOT_ACTUAL_ACCEPTANCE_V1.json)对应以下原记录。本次只读对照全部原方法名、原 stderr、SOURCE_BEFORE/AFTER、RUN source pins、outer 工具终态，并从四份保存 stdout 中解码原 ZIP，核对全部 325 个成员与仓库展开正文逐字一致。包括 285 个源码位置和 40 个 actual/manifest 位置；源文件因继承关系重复出现，不能当成 285 个独立新增功能。

| 原套件 | 具名方法通过 | 源文件 | ZIP 成员 | ZIP 字节 | unittest 原时间 | 监督器科学段原时间 |
|---|---:|---:|---:|---:|---:|---:|
| robust9 | 9 | 45 | 55 | 132,772 | 0.483 s | 0.694656465 s |
| bridge11 | 11 | 79 | 89 | 248,245 | 0.737 s | 1.048085625 s |
| I/S12 | 12 | 61 | 71 | 228,375 | 0.060 s | 0.235738719 s |
| 原三遍 P*8 | 8 | 100 | 110 | 339,285 | 1.038 s | 1.287756154 s |

四份外层原回执均明确 exit 0；监督记录为科学进程 exit 0、子孙回收、完整静止和成功 cleanup。来源前后完全一致。原末态中的 archive_pending=true 是封存前历史状态；后继 carrier/completion 记录保存完成，原末态没有被改写。

这些通过的含义分别是矩形下界、下界与 Gap 组合、I/S 标量 F32 内容质量/证据接口，以及原三遍完整 P* 的有限普通用例。I/S12 没有真实 owner/outbox/model/training 调用。P*8 仍是原三遍版本，不能把它移作新两遍实现的资格；原 156,118,384 最坏预约超过 100M 的讨论也没有被有限用例通过消除。

细 API 计数仍明确标为 source_planned_call_counts，call_trace_instrumentation_added=false；未动态测量的计数不能升级为实际吞吐数据。四套时间采用不同测试内容和计时范围，不能据其相互比较得出算法加速。aggregate_memory_bound=null、host_physical_cost=null，不能把单进程 AS 限额说成整棵进程树或全主机成本保证。

自然联合律校准、完整四模态语义生产、真实 I/S READY Owner 后继新策略调度、物理全成本、基础模型训练和 HIA P256 执行仍未由这四套结果建立。

## 7. 两项 SOURCE_ONLY 增量

### 7.1 H36 P256 固定续行家族

[当前状态](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/be9a15d0eafdefbe952a3938a3118dbcd52361a9/research/ndu_portfolio_continuation_20261229/h36_p256_fixed_family_v1/source_v2/README_CURRENT_STATUS_ZH.md)与 [V2 接口/容量说明](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/be9a15d0eafdefbe952a3938a3118dbcd52361a9/research/ndu_portfolio_continuation_20261229/h36_p256_fixed_family_v1/source_v2/INTERFACE_CAPACITY_AND_ORDINARY_V2_ZH.md)限定在固定成功续行家族，按真实剩余槽组合 horizon=1 原数值核。它要求原 OfflineContentController、JointOwner、同一 Work 和已验证质量记录；保留 DENY_ALL。已有 Work 的消耗和 deadline 不能重置，Python 同名副本的类身份也不能自动转换。

V2 明确保留并纠正 V1 的文字错误：work_after 没有独立 65,536 字节执行门，只有完整 evidence 的原硬门；文中的 80 KiB 是固定成功路线的静态后界。该更正没有新增实际七方法结果，也没有修改原预算。成功原件容量不等于 Python RSS、SQLite 体积或 Owner 存储准入。

真实 I/S READY Owner 的 family 调用、后继 selection dispatch、完整自然律和全主机费用仍开放；固定家族条件界不是完整反馈策略最优性的资格。

### 7.2 矩形 TV 两遍完整 P*

[方法与 API](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/be9a15d0eafdefbe952a3938a3118dbcd52361a9/research/ndu_portfolio_continuation_20261229/rectangular_tv_two_pass_v1/source_v1/METHOD_AND_API_V1_ZH.md)在同一调用中只求一次叶集合，形成矩形下界，再完整重估选定 P* 的值和梯度并调用原 Gap。原三遍实现的名义 P0 支持平面可能更优，因此新单模型目标没有承诺旧双模型 min Gap 不退化。

78,814,264 是文档所列的保守逻辑预约界，原 100M 硬帽保持；这既不是物理时间，也不是 CPU、RAM、所有合法输入必成功或自然校准证明。已经消费的 Work 仍须继承。paid 但零权重的坐标、失败前缀和晚取消 provisional 都保留在合同中。

[准备接受记录](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/be9a15d0eafdefbe952a3938a3118dbcd52361a9/research/ndu_portfolio_continuation_20261229/rectangular_tv_two_pass_v1/ordinary_preparation_v1/ROOT_PREPARATION_ACCEPTANCE_V1.json)只接受固定九方法的一次准备；该增量没有两遍实现的实际结果。不能以相邻旧 P*8 的通过替代这项执行。

## 8. 对 typed V1R1 和原 23 / 2 / 1 的影响

03a→be9 的 codex-rs 整树相同，因此本增量对既有 shared-writer / historical query / typed-sink 补丁 **没有新增生产源码冲突**。这不等于所选 f011 七文件 + efb 五文件组合已经成为当前 main，也不等于新 typed 修改自动获得旧资格。

五份原 C1 记录的 Git blob 在两端逐件相同：

| 原记录 | Git blob | 保留解释 |
|---|---|---|
| c1_retrieval_actual_r1/PUBLIC_RESULT.json | 0ca703d48c5288708ff0dbe54d501f951e5cd9b8 | 23 个指定用例通过，444 未选中；五文件格式变更和两 Ledger current_read overlay 仍属受测树 |
| c1_retrieval_actual_r1/TESTED_SOURCE_MANIFEST.json | d37e8f4119ee74e2cd5a840b1b04d599773dacb2 | 完整受测 12 文件身份保留；lint 后续 preflight 失败没有改写 |
| c1_cli_recovery_r1/PUBLIC_CLI_RECOVERY_R1.json | 5f55ea4ace6bf88550fa1b20665ac7b89bab3a35 | 两个指定 macOS CLI 用例；原收集 wrapper 1 与后继只读 JUnit 恢复并列 |
| c1_cli_recovery_r1/POST_RUN_RECONCILIATION_PUBLIC_R1.json | f5d5047034e88273c4668e31da19ee57a0132a13 | 同一次运行的原件恢复，0 重跑 |
| c1_socket_actual_r3/RESULT.json | e2a341a4005b84ce65d219192055b5e22b328128 | 独立 1 例通过；不改旧 12 例 11/1、也不资格全部 main |

这三批测试不能相加成当前 main 整仓或 typed V1R1 通过。typed V1R1 的 live-owner mismatch 补强、getter、intent/outcome、完整错误/receipt 保存仍是另一个冻结 SOURCE_ONLY 交付；本补记没有执行它。

## 9. 固定 CI 观察

原 run/job JSON 绑定 be9，保留观察时状态，不通过刷新追逐后继 main：

| Run / job | ID | 观察 |
|---|---:|---|
| postmerge-ci，push | 53075428915 | completed / cancelled |
| blocking-ci，push | 53075428936 | completed / cancelled |
| CI required | 164357258839 | completed / cancelled |
| Push on main，dynamic | 53075424195 | queued / null |
| CLA Assistant，issue_comment | 53076663647 | completed / skipped |

postmerge 39 个 job 中 38 cancelled、1 queued；blocking 13 个中 6 cancelled、7 skipped。run 已 cancelled 与一个子 job 仍 queued 是原快照状态，不能擅自补成全部结束。此观察没有整仓 CI 成功证据，也没有触发新 CI。

可直接查看 [blocking run](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/53075428936)、[postmerge run](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/53075428915)。

## 10. 交付与剩余条件

可公开交付为本报告、649 路径 CSV、逐件 bytes/SHA/Git blob 来源索引、研究组分类及新旧 hunk。私有本地保管目录另包含全部正文、API 原件、四套完整编码 ZIP、对账脚本及结果。部分上游完整记录含原宿主/归档位置，公开补记应只采用无凭据、无私有宿主路径的索引和本报告，不把私包直接平铺发布。

本次只运行本地标准库文件/JSON/ZIP 的机械核对；候选、参考、Rust、Owner、Provider、新科学测试与远端执行均为 0。Git、Page、Library 写入均为 0。没有重复任何未知任务、原 HIA 失败任务或被拒绝动作。

这一固定增量补记与 03a 的既有冻结审计并列保留。它增加了准确的研究状态和原结果保管证据；普通 typed ACK 接线、真实评价与成本、Owner 采用、整仓工程门仍须在原身份和资格条件下继续闭合，不能由研究发布数量推导完成率。

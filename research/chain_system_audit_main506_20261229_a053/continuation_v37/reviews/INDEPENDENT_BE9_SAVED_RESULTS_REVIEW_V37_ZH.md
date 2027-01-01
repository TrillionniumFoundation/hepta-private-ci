# V37 后续 be9：四套普通测试与原 R2 的独立保存结果审阅

**结论：接受“9 + 11 + 12 + 8 = 40 项冻结普通测试方法已通过”这一有限新增证据；B08、B09、B26、B29 整项关闭数仍为 0。**

审阅者 `/root/latest_f1_scope`，会话日期 2026-12-29，America/New_York。来源固定为 Hepta `be9a15d0eafdefbe952a3938a3118dbcd52361a9` 的根已取得原件；本次没有访问 mutable main，没有运行或导入任何目标/参考。本次是保存记录与来源边界复核，不是新的四套执行、全部来源重审或全仓库语义审计。

## 1. 四套实际通过究竟是什么

四份 RUN、TERMINAL、SUPERVISION 和完整 unittest stderr 的方法名、顺序、数量互相一致。四套各有一次记录的提交，prior=0、maximum=1、automatic_retries=0。TERMINAL 的嵌套 supervision 与独立 SUPERVISION 全对象相等；科学退出为 0、未超时、failure/error=null、cleanup.complete/complete_tree_quiescent/subreaper_readback=true，保留的 all_reaped 退出为 0。ROOT acceptance 与 completed ledger 另记录各自权威外层退出 0。[E01–E03，E05–E20]

| 原套件 | 已保存通过方法 | RUN 内 source pin 位置 | unittest 用时 | 监督用时 | 权威外层最终 chunk / exit |
|---|---:|---:|---:|---:|---|
| robust9 | 9 | 45 | 0.483 s | 0.694656465 s | fb1393 / 0 |
| bridge11 | 11 | 79 | 0.737 s | 1.048085625 s | 75f20f / 0 |
| I/S12 | 12 | 61 | 0.060 s | 0.235738719 s | 596591 / 0 |
| 原三遍 P*8 | 8 | 100 | 1.038 s | 1.287756154 s | a2dd4d / 0 |

40 是 unittest **方法通过数**，包含检查预期拒绝、预算耗尽和失败前缀的用例，不是 40 次全部正常返回的业务调用。RUN 内详细 API、inverse、Gap、leaf 等数字仍标为 `source_planned_call_counts`；四套 `call_trace_instrumentation_added=false`。不能把计划计数当成新动态计数，或把这四个不同套件、两种计时边界拼成新旧算法速度比较。[E05–E20]

各套能够支持的范围如下：

- **robust9：** 矩形下界的冻结普通用例，包括全部行、名义零质量、共享节点/非等深、原 caller scope、预算和最终 provisional 保留。
- **bridge11：** 矩形下界与原 Gap 的冻结组合用例，包括 paid-zero 坐标、稀疏付费面、类型/标签拒绝、共享预算和晚失败原结果保留。
- **I/S12：** 标量 F32 内容质量与规范证据接口，包括精确聚合/舍入、mask/形状/范围、非有限 padding、原错误和共享 work。该准备记录明确其导入范围不含 Torch/capture/owner/model；记录没有建立真实 outbox 抓取、新 H36 生产器、在线策略 dispatch、模型或训练结果。此处也没有重新检查其全部依赖的代码正文。[F02，E13–E16]
- **P*8：** 原完整模型三遍实现的冻结普通用例，保留完整重估、两组模型结果、不同选择标准以及失败前缀。其源计划仍是 work=100000000、inverse reservation=200000；有限八例通过不证明保守全域界 156118384 能放入 100M，也不提供两遍路线或所有准入输入的运行资格。[F03，E17–E20]

ROOT acceptance 记录 325 个归档成员、285 个源码位置和 40 个 actual/manifest 位置，并声称取得 30 个唯一 actual Git 对象、通过 80 项保管检查。本次直接全文读取的是其中四套各 4 个关键 actual 文件及相关接受记录，**没有另取全部 40 个 actual/manifest、四个原 ZIP/stdout carrier 或重新读回 Library**。因此 325/40/30/80 的完整保管闭合属于所读取的上游 ROOT 接受记录，不冒充本独审重复完成。四份历史 TERMINAL 的 `archive_pending=true` 保留；后继完成记录及 ROOT 接受记录描述后续保存，不能反写历史终态。[E01–E03]

## 2. 与 f1 / 03a 原“0 执行”观察的关系

保留的 f1 robust9、I/S12、P*8 preparation 接受记录明确是准备/actual0。它们的 preparation/source/source-acceptance 身份与新 RUN/ROOT acceptance 对应；bridge11 的 preparation 身份也与原 P* preparation 的父准备记录一致。另将六份已保存 f1 方法/计划/接受正文的长度与 SHA256 对照新 RUN source map，均相同。这支持“后来执行原冻结套件”的解释，不支持抹掉原准备状态。[F01–F03，I01–I06]

当前冻结 V37 front 的第 127 行“I/S 十二项实际0”、第 129 行“原八项测试仍0”，以及 B08/B29 旧 evidence，应继续作为 **截至 f1/03a 的观察** 保留。若新增摘要声明覆盖 be9，应另加后来四套各一次、共40方法/外层0的新观察；不能把现在的已知结果仍描述成当前全局0，也不能将本独审的0新调用改成执行40项。[A01，A02]

还应把 **原三遍 P*8 与新两遍 P*9** 分开。be9 新 two-pass README 报告已有源码接受，独立 preparation 记录为原9方法准备，review tests=0，明确不声称 actual pass。因此 f1 旧“薄层未实现”是旧截止观察；在 be9 摘要应说“已有源码接受/独立9方法准备，尚无本批实际通过”，而不能把 P*8 的通过借给它。本次只读两遍状态文档与 preparation，未重新审阅那套实现正文，不能独立认证它的证明或复杂度。其 78,814,264 仍为逻辑预约界，不是物理时间/费用或全输入成功保证，也不保证旧双模型最小 Gap 能力不退化。[E21–E22]

H36 I/S P256 fixed-family V2 的状态文档也区分了源码与运行：只读 DENY_ALL，固定成功续行家族的条件上下界；原7方法仍待独立准备与实际记录。I/S12 不能给这七项、真实 READY owner/new-policy dispatch 或 HIA P256 转授通过。[E23]

**建议可直接追加的窄口径：**

> 截至 f1/03a，I/S12 和原三遍 P*8 的冻结材料只有准备记录。后续 be9 已保存 robust9、bridge11、I/S12、原三遍 P*8 各一次普通执行，9+11+12+8=40 个方法通过，四个权威外层退出均0；这是后来取得的执行证据，本次审阅没有重跑。新两遍 P*9 仍只具源码接受与独立准备，H36 fixed-family7仍未具实际资格；自然校准、真实模型质量、普通请求全成本及 HIA native 执行门未由这批结果关闭。

## 3. finite native bridge 原 R2 仍失败

PUBLIC_RESULT_R2.json 明确 `status=failed_reference_steps_budget_no_native_execution`、`qualification_passed=false`。原 job `1a2cef85a16-13a23-6215` 的 outer state=failed、exit=1，输出完整且持久，timed_out=false、automatic_retry=false；reexecution_during_reconciliation=0。reference 的 steps=10000001 超过 max_steps=10000000，outcome=budget_exceeded、normal_cases_completed=0；一次报告完成不等于一次正常业务成功。[E04]

**“HIA actual0”必须精确到 native 执行。** 该原件同时记载 HIA_service_instances=1、encoding_reemissions=1、hia_emit_requests=1、total_compiler_emissions=2；native_admission_calls=0、owned_native_calls=0、total_native_calls=0，owner.acquired=false。可以说“无 native admission/owned/native 实际执行”，不能说没有服务或编码活动。reference.termination_confirmed=true 也不能替代 `service_journal_closure_explicitly_receipted=false`；未取得 owner 的 closure_receipt_applicable=false 不是一个可虚构的服务闭合收据。[E04]

external_costs_complete=false、full_search_cost_complete=false、failed_attempts_retained=true 继续保留。源码/编译/编码和归档一致性证据不能把这个原失败升级为 native 或 RSI 成功。本次没有打开原1,260,921 B/104成员 ZIP，其数量及103项manifest核验仅来自 PUBLIC_RESULT。[E04]

## 4. 原四项整门判断

| ID | 原能力及关闭条件 | 本批新增所能支持 | 整项结论 |
|---|---|---|---|
| B08 | 实际学习质量增益；预冻结 heldout、retention 和实际用途门通过 | 有限内容质量/证据接口通过 | **未关闭**：没有新自然 heldout/retention/用途净增益，旧质量失败保留 |
| B09 | 四臂反事实与 NDU 数值语义；接入普通下一请求并形成业务净收益 | 矩形 lower/Gap/P* 的有限实现与组合用例通过 | **未关闭**：真实 law/utility、权限、普通请求采用及净收益未由本批建立 |
| B26 | 完整有效计算成本；可中断求解、可验证复用及普通请求全成本实测 | 部分拒绝/失败前缀与已有监督时长记录 | **未关闭**：动态细计数未新增，host_physical_cost/aggregate_memory_bound=null，普通全成本未实测 |
| B29 | 去中心化持续 RSI；多轮持续改善、退化恢复、独立运营及资源可扩展性 | 更完整的有限方法回归证据 | **未关闭**：没有本批多轮自然净改善/独立运营/可扩展性证据，R2失败与旧质量门仍在 |

以上关闭条件直接取自冻结 V37 的原四行，未缩窄验收门。本批可以关闭“原四套冻结普通方法是否实际运行并通过”的窄义务，不得据此宣布整项 blocker、全部 blocker、Chain readiness 或全仓审计通过。[A02，E01–E04]

## 5. 精确读取范围与复核边界

- be9 已落39关键原件中，本次全文读取23份、合计 126,059 B；没有声称读完39份，更没有读完649变化路径。
- 四 RUN 的285个 source pin 元数据行全部读取；未重新读取285份对应源码正文。六份保留 f1 文档正文只做身份对照，另外三份 f1 preparation 全文重读。
- V37 CSV 全表解析但本次仅完整语义重读 B08/B09/B26/B29 四行；主报告只读取范围JSON所列匹配行。
- MATERIALIZATION 的39记录结构解析，核对选定23原件的 bytes/SHA256；FIXED_DELTA_STATS 全读，其649路径是父任务固定差异统计，不是本子任务独立全树遍历。
- 保存记录一致性程序只解析 JSON/CSV/log、比较名字与身份；没有导入、解释或执行 RUN.argv、候选、参考、测试源码或科学方法。四套上游新执行计为4，本审阅新科学/模型/Rust/Provider/Owner/H/Git/Page/Library写入均0。未改 V37、原件或任何候选。

完整路径、固定 ref、记录的 Git blob、实际 bytes/SHA256、读取行/字节范围、285个来源位置、旧准备链接和原四门对照，见 `INDEPENDENT_BE9_REVIEW_SCOPE_V37.json`。

## 6. 关键原件身份

下表 E 编号均相对于来源根 `latest_be9_publication_delta_review/sources/`；完整绝对路径和全部23项身份在范围JSON。

| 编号 / 路径后缀 | 字节数 | SHA256 |
|---|---:|---|
| E01 / README_ZH.md | 1,517 | `e612c71a171e63f8b966584f17735cfaa0d866dc1e99556b70376c53ea7bc58e` |
| E02 / ROOT_ACTUAL_ACCEPTANCE_V1.json | 16,404 | `e134aa1c4e5a6d876031078d4fa764e460f3fc1df72c66062c657991ae89575c` |
| E03 / execution/COMPLETED_LEDGER_V1.json | 1,733 | `c944086b7b64124a0776a720af7a8c1006fcabf7a25b1d95a4dc26c062872489` |
| E04 / finite_native_bridge/PUBLIC_RESULT_R2.json | 2,599 | `190b7f1e526748f891d4fae7c3bd892f43d5332375be47855d935597342a88fc` |
| E08 / robust9/originals/actual/unittest.stderr.log | 1,272 | `7004dee1a7491e4d656898d69562ec8204e8b0beb811ae1d141259ced5c1a307` |
| E12 / bridge11/originals/actual/unittest.stderr.log | 1,725 | `83bf94eda008505f1282487c1d5926edf0b9d45011130cea866e1dbf3da41ef1` |
| E16 / is12/originals/actual/unittest.stderr.log | 1,745 | `9ab9abe9827bc190bb73c8f283e84cb3bfa65157ee688ae0e7a6e6d323d9247e` |
| E20 / pstar8/originals/actual/unittest.stderr.log | 1,214 | `004c9e4bbf031bc08e41dd4927675a1c187ad56dc7f422f3d0919cf6d3c71e6a` |
| E21 / rectangular_tv_two_pass_v1/source_v1/README_CURRENT_STATUS_ZH.md | 729 | `727a8fff60fe9c28b34d3d3643de2c343ce4cebd345401138a2db029fae8efe8` |
| E22 / rectangular_tv_two_pass_v1/ordinary_preparation_v1/ROOT_PREPARATION_ACCEPTANCE_V1.json | 3,795 | `7c8c70af2747ae43e81392b32b0dc9d98a61ecdb73a1c900baf3f0f60785d249` |
| E23 / h36_p256_fixed_family_v1/source_v2/README_CURRENT_STATUS_ZH.md | 814 | `6a9bfff7e3e09e445a91e0966b77a751aac0ec6e10643e7ffba61957f7497450` |

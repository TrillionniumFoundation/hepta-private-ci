# Main 60366 → 7719608：完整增量只读审阅

## 结论与覆盖

固定比较 `60366fd8c451991e185c54c8b2bdc4eb9c125439` → `7719608ac61ad748381e56485fe8544000b9e02e`，最后树为 `156dc2e149e159868ad6a9ce5469c2db87d85fe5`。三个提交的父链连续，142 个变化路径均在 `research/cell_system_review_20261227/`；没有生产 Rust、主工作流、NDU kernel、当前四模态实验或 HIA ABI 的直接修改。已发布研究分支的新 head `3527681e…` 与本次 main 固定增量是不同对象，本审未修改任何 ref/index。

142 个正文完整取得，139 个唯一 Git blob 共 3,532,012 字节，逐一核 Git blob 身份和 SHA256。包括 11 Python、18 文稿、6 patch、2 workflow、74 JSON、16 日志/文本、12 tar.gz、1 结果 JSON gzip、2 图。12 个归档共 266 个普通成员，全部核 gzip CRC/EOF、tar header/完整成员及尾部。字节覆盖不等于所有历史成员重新做数值证明；逐项语义范围在 `SEMANTIC_COVERAGE.json`，另读内部源码在 `EMBEDDED_SOURCE_READ_LIST.json`。

所审范围未发现阻止这些研究原件发布的新确定问题。V4、V5 和 readiness 尚无标准 Rust 执行通过记录；CI 的已知多 JUnit 保全缺口仍在；H 的三个 UNKNOWN 未解决。此结论不授权生产激活或重放未知请求。

本审没有运行被审 Python/checker、Rust/native、训练/评分、CI 或 H。只运行自己编写的保存字节/结构核对程序：T8 4,214 项和最终元数据 1,230 项分别通过；两者有重叠，不能相加冒称科学试验数。

## 1. 三个提交的实际内容

| 提交 | 新增内容 | 仍未证明 |
|---|---|---|
| `45e73287911be25fc8e1f72aa9bbe87410b9f690` | T8 唯一冻结有限模型试验、完整结果、保存数据独立复核 | 新任务族泛化、完整 native 梯度、Agentd adoption、RSI |
| `da77a48081114befb518ce4b39d357934a46c98e` | V4 共同预算候选、real-lock 回归源、readiness、CI 准备、H 恢复 | 标准 Rust 门、普通请求学习闭环、H 全面恢复 |
| `7719608ac61ad748381e56485fe8544000b9e02e` | V5 post-start/pre-attach cleanup 与 final-binding 静审 | 生产已应用、post-attach 一般回滚、真实 provider 已注册 |

未刷新后续 main/CI/H 状态。DELIVERY_MANIFEST 的 433 行中，本次 141 个非自引用变化正文逐条相符；其余 292 行是未变化历史索引，本次未重新抓取。

## 2. T8：真实成本改善与更便宜的固定对照

### 原件与实测

科学冻结于 `60366fd8…`，source lock SHA256 `04d99f3b5edf6d5a0b599ecf179c6f3e8fd0d358bb8b84e0d1c540d3a8f3deb2`。主归档 702,173 B/51 成员，SHA256 `374b297519cb46ce18eda6474d6b2b8708759132511eca3b01ef54b0936fd5f7`；独立复核完整归档 518,144 B/37 成员，SHA256 `deb706da7012449744fcc42e54fac11fdd7b6120b9cfd6d924a7ce3b4133d50b`。ELF 只核原字，没有运行。

唯一试验固定 24 个已知人工族、3 臂，共 72 fits；每 fit 12 个训练观测，事后每族 32 assessment 观测，种子和三点 jitter support 预固定。1,340 个候选产生 2,680 次真实 Q32 标量 native 更新、5,360 条 intent/return。它们不是 native forward/VJP：目标、梯度和 guard 在 Python 中。

| 臂 | 候选 | Native 调用 | 接受/拒绝 | 完整 fit CPU 秒 | 完整 fit wall 秒 |
|---|---:|---:|---:|---:|---:|
| 原 backtracking | 875 | 1,750 | 203/672 | 21.825731018 | 65.53521315499938 |
| 在线 guard | 265 | 530 | 203/62 | 7.173112916999993 | 23.468311175000053 |
| 固定 monotone gate | 200 | 400 | 176/24 | 5.023135563000006 | 16.756364632999976 |

24/24 Q32 终点、全部接受状态序列及 guard 数值候选前缀逐字相同；省略 baseline 尾部没有接受。guard 比 backtracking 少 1,220 次调用，完整 fit CPU 少约 67.13%、wall 少约 64.19%。范围包含证明、guard、日志与持久化，不能把省调用数当实测时间。

固定门控仍更便宜：guard 多 130 次 native，CPU 多约 42.80%、wall 多约 40.06%，assessment 均值收益仅多约 `7.662e-10`。该负面比较完整保留。baseline/guard 同终点、同 assessment 是行为保持，不是质量提升。三个臂接受/拒绝和所有 families 均未筛除。

### 实际 guard 的数学与接线

完整读 T8 rules/curvature/session/runner/bounded/preflight/builder、METHOD/PROTOCOL，以及当前独立 checker 和 64,269 B 的 T7 保存数值依赖。原两臂直接调用冻结 T7 fit；guard 在原 diagnostics/proposal/native 前增加检查，算法臂仍为原 backtracking，报告标签分开。

充分条件是在固定 Q32 盒上 `U'' ≤ −μ < 0`，Armijo 系数 `1/4`，并严格满足 `(9/16) max(|G_lower|,|G_upper|)^2/(2μ) < 1e−12`。等号继续；无法证明正 μ 继续原算法；非法类型/非有限值/持久化错误中止。每个不同 world 均须有正曲率下界，才按原 12 观测重数取向下均值；same-state cache 绑定 Q32 与导数端点精确词。

这是已知两状态、绑定单标量策略、10 层模型。不能直接推出 400 状态、当前 native C0 或通用神经网络的同类收缩/停止结果。

源码先保全 72 fits、成本、proof/guard 日志和 native receipt，再写 PREASSESSMENT_BARRIER，之后生成 assessment。全部 barrier hash 已核。它证明冻结控制流与保存原件相符，不等于独立数据保管；同 catalog 新种子仍不是新任务族。

### 本审与原数值复核的区别

本审自己核了整档、JSON/JSONL、72 fit 映射、5,360 event 配对、1,340 曲线、24 路径/前缀词、barrier 和保存成本四则。未重算科学目标/梯度/Q32 oracle/区间 AD。原独立 checker 实际记录为 `passed_saved_numerics_with_explicit_lifecycle_gaps`，254,373 assertions、197,419 independent assertions、57,700 strict integer fields、0 anomalies；这些是原记录，不是本审新增执行。

科学 child CPU 34.77769 秒、wall 106.989271739 秒；outer children CPU 36.228744 已含 launcher+science，不能再加 child。加 outer supervisor 1.239959028 和 packaging 0.185753913 得已记前缀 CPU 37.654456941，active wall 107.793331956 秒；人的 review 间隔 46.369452 秒另列。末尾 receipt/publish/collection 未伪记为零。原独立 checker child CPU 19.188832、wall 29.070066522 是另项费用。

## 3. V4/V5：复用已有候选，保持未执行状态

V4 combined 17 源完整身份与相关全源已读；补丁 SHA256 `e324ecbbbcdaa1f858e8b51f4fbd0e60a731394cef589da0d01b4f2afb71c7e0`。`intelligence_invocation_budget.rs` 保留原 monotonic 起点、wall 截止和唯一 OwnedSemaphorePermit，跨 provider/owner/freshness。provider 返回总预算 T 后只收紧原起点 deadline，不重新计时；µs→ms 向下取整，溢出/过期拒绝。

spawn_blocking 工作自己持有 permit，即使调用方 timeout/drop，真实工作未结束仍占槽。这限制残留并发，不是强杀阻塞计算。T 未知前只能受原签名输入/Objective 期限约束；同步 runs.lock 也没有硬实时保证。real-lock 测试使用真实 coordinator、签名输入、policy receipt，但模型/keys/utility 仍为资格夹具。

V5 七源和完整 patch 已读，补丁 26,856 B/SHA256 `f2361dc43d55860468092afbfe2bd09052292850a72630fb8832382182c17681`；实际基线是 `9f1ae428… + 3bbfb27e… + V4 combined`，不是已应用于当前生产 main。

`lane_b_admission_cleanup.rs` 只关掉本次新建、仍与原 receipt 完全匹配的 Admitted run；同 coordinator guard 下的后续预算/时钟/attach 错误，走原 cancel 转换得到 Cancelled/tombstone。不删除历史，不清掉幂等返回的旧 run。八个新增回归源尚未执行。

原错误和 cleanup 错误都保留。product/runner 的 AdmissionCleanupFailed 保留 boxed 原错误；AgentdState 的 cleanup 自身失败分支则把原错误类型/文本放入 Protocol 字符串，不是完整保留 typed AgentdError variant。committed policy receipt 后续处理仍执行，但这不是成功 attach 后任意错误的通用事务回滚。

final_binding_readonly 完整检查 selected candidate、唯一 propensity、product/learning receipt、deny-all 和 run/context 绑定；所读私有构造路径未见新增确定替换入口，但没有 V6 或 post-attach 全事务证明。返回 receipt 可能是被并发 cancellation 超越的历史快照，不是后续派发权限。

对本轮的实际影响：可复用这套 V4/V5 精确候选和待执行门，不必重造同一 cleanup；它不改变 N7 CPU lock、四模态 owner、paidstate/selectedmask 或 HIA ABI。标准 Rust 门与真实 owner 接入仍待完成。

## 4. Readiness 和普通学习仍未闭合

四文件 readiness patch SHA256 `876d4ccf19d7d18a42bb5dd7b457096c364c1d90ab91418e40e74216ad38eba2`。新 helper/回归全文读，既有大文件按完整 diff、实际调用和 owner 条检查。它令 plasticity_admission_ready 复用原完整 automation predicate，覆盖关键 store、撤销、ports、global admission、fleet/lifecycle fences，没有另造较松的门。

两类 proposal 仍走原 AgentdState、named producer、bounded channel 和长期 owner；资格源要求实际 queue 后拒绝并核五份持久文件不变。该门仅是 dequeue 时的一次完整 readiness 检查，不保证 proposal 事务与并发撤销的原子性；调用方 now 的时钟合同仍未闭合。

ordinary_learning_slice 两完整文稿和设计 JSON 将 first patch 明记 `planned_not_written`。选择 worker-host 上层的同一 Agentd/同一 DurableLedger writer 是已有设计；实际 Task outcome → 独立 conserved credit → owner dataset → Parameters/Model codec → adoption/rejection → 冷 next-use 仍有 OW/DW/CR/SG/CD/TM/EX/NX 缺口。不能把 Policy ranker payload 重新贴标签当 Parameters/Model，也不能用另一个 ledger writer 伪造共同 frontier。

历史 Credit 查询方案不是重新授权旧任务：需要已提交 Decision/evidence/predecessor 和原 WAL 位置的精确事实；旧 deadline 过期不删除历史，也不放宽新写入。本审只读其源码方案，没有构造新权限或调用。

## 5. CI：一个明确的已知证据保全缺口

CI 归档 64 成员完整核验；prepare-only 的 17 源与原 3bb 完全一致，522 个 protected-input before/after 身份全等。保存的八个 Python 控制测试已通过；0 Rust 执行、0 JUnit，9 个未来 mandatory tests 与原 6 个 ignored 分开。

workflow V1 的 runner.temp 在 job env 位置不合法；第一 run `52124552075` 是 jobs=0 的 failure。V2 只把两个路径移到 RUNNER_TEMP/GITHUB_ENV；保存的第二 run `52124931418` 最后观察为 queued。本审没有查当前状态，不能称最新仍排队或已成功。

已知缺口仍在 `.github/scripts/hepta_cell_invocation_222d.py` 的 Gate.capture_junit（源行 244 起）：逐项 copy 后立即 parse；第一个 XML 损坏会抛出并停止复制后面的 XML。finally 收集也调用同一函数，因此后续真实 JUnit 原件可能没有完整保全。它拒绝成功，未见因此错误 PASS，但不满足“先完整保留所有报告再解析”。ADMISSION_PROGRESS 已承认这一点；本次 142 项没有最终修正，八案也不覆盖“首个 malformed、其余仍可读”的组合。

所以标准 Rust 门仍待实际执行，不能从合成 JUnit、prepare 或 patch applicability 推成旧 35 个失败已经修复。归档内继承 3bb 源做了完整身份与相关调用链核对；没有将所有旧 unchanged Rust 正文计作本次全文语义审阅。

## 6. H 恢复仅闭合旧 C8 的终态和流

原 job `1a2b7afeaf5-d253-3df2e` 的 status/read 同一身份，failed/exit1、complete/durable、terminal publication confirmed；stdout 3,739 B、stderr 0。text/hex/offset/next-offset/eof 与 normal log_bytes 全相符，stdout SHA256 `efc5cc4f185cdcb7e381cafca9460456586816fd378c23d6e0529c14cd896be8`。外层 exit1 和内部 just test exit100 并不矛盾。

旧 archive/JUnit 正文仍未回收，不能据 normal 流独立确认全部 331 个测试结果。inventory cursor=128 被拒绝，随后页请求 InternalError，未取得 end/null，不能据此认为未知 key 不存在。三个 UNKNOWN 保持：wrapper-presence、T8-freeze-transfer、T8-independent-read-math-core。一次 wrapper binary_write outcome 同样 UNKNOWN：写前 FileNotFound 不证明写后失败，后续 file_info/health 错误没有解决它。

这些记录不改变根当前暂停 H、只读对账的决定，不支持自动重发未知请求、换 key 或认定资源 ready。

## 7. 证据入口和限制

独立目录为 `/workspace/scratch/29c21622cfa1/repo_audit_main_60366_7719608_v1`。根的已暂存工作区内容未改。可从下列小件复核：

- FETCH_RESULT：139 blob/142 正文，COMPARE.parsed.original 是根 compare 完整副本。
- ARCHIVE_READ.complete：12 整档、266 成员；原失败/旧源均保留。
- T8_SAVED_STRUCTURE_REVIEW：4,214 个保存数据结构/字节/配对/成本检查。
- SAVED_METADATA_REVIEW：1,230 个身份/74 JSON 严格解析/链/manifest/候选/normal 检查。
- SEMANTIC_COVERAGE 与 EMBEDDED_SOURCE_READ_LIST：逐项阅读类别和内部源码身份。
- REVIEW.json、INDEX、HANDOFF：结论、限制及最终输出身份。

canonical 与解包原件全部保留，可不经新 Git/H 读取复查。发布可引用 main 固定提交中的既有正文；不把本审未重执行的源码门写为实际通过。给出的缺口是有限源码/原件结论，不声称完成全生产仓库、所有历史分支或未知运行的审计。

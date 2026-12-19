# Affine-yz 有界条件步：whole-NDU 正常工程门 V1

## 固定源与真实旧证据

1. 唯一产品 source 为 `4e336548538f5fce0751622efe953872c9a4bad2`，tree 为 `37daa4a5fb3482e775fcee68203fe7c41572302b`；BASE 与 HISTORY_BASE 均为实际直接父 `85399b21ad734277bd969a55d9e6491fc4c35b84`。工程 event 由 ROOT 另发真实研究分支 push，attempt 1。
2. whole `codex-hepta-ndu` 无测试过滤。完整保留旧 26 个必需叶，追加 11 个 affine 叶，共 37 个；实际 whole case 数、运行时限可行性与新门结果均未知。
3. 旧正常 run 50494218687 的原 JUnit blob `92f9c148a1bb6ac659180e8e7a8cd9ac0cb9ccdb` 为 31,557 B，实际列 165 个 testcase，failure/error/skipped 元素各 0；旧 26 个叶各唯一。这里只确认该 XML 范围，未由它推断 XML 外 skip 或新源通过。
4. 新 source 已包含 ROOT 单独提交的两份 conditional CI 后像；其完整当前针更新为 e9d12973… / ada57309…。旧 165 的测试字节不覆盖这两份后像或本轮 affine，不能从 165+11 预填新实际结果。
5. 准备只读正常 Git，进行完整字节、JSON、文本、树与来源检查；无 AST、候选 import、编译、测试、模型、H、tree/commit/ref 或自动派发。

## 精确生产与归档分区

6. 正常 BASE→SOURCE compare 为 ahead=1，完整 19 路径。6 条 .rs 精确分为下面 3 个生产源与同名 3 个 candidate 归档副本，二集合无交集。
7. 唯一 fix/fmt 写许可为：
   - `codex-rs/hepta-ndu/src/affine_yz_step_shadow.rs`
   - `codex-rs/hepta-ndu/src/affine_yz_step_shadow_tests.rs`
   - `codex-rs/hepta-ndu/src/lib.rs`
8. 3 个归档路径固定在 `experiments/multimodal_output_portfolio/control/continuation_20261217/affine_yz_step_shadow_v1/candidate/`，完整路径与 blob 在 ARCHIVED_RUST/RUN 中逐项列出。正常 Git 原字核同生产源，但不是可写源或第四个产品模块。
9. helper 仍核完整19路径、全部6个 Rust blob及祖先距离；不会仅按 codex-rs 前缀隐藏另外3条。原历史核命令保留在同一共享窗口，两个基线本轮相同。
10. source checkout 仍仅完整 `.cargo / codex-rs / docs / scripts`，根文件按原 cone 规则存在。每次 before_test/after_test/after_fix/after_fmt/final 快照新增检查：3个归档路径均不存在且不是 symlink；违反即失败，receipt 不把此状态视为合格。
11. 真实 formatter `scripts/format.py` blob `4daa7e471c5ccb8b80ec8c7ebc47ddd187e1afbb` 的 changed_paths 只保留当前 is_file 输入（或被删格式配置），因此稀疏未物化归档 .rs 不会传给 rustfmt。不是发明新的显式文件参数。
12. `just fmt --base 85399b21ad734277bd969a55d9e6491fc4c35b84` 使用上述实际父；Rust scoped command 的 skip_children=true 保持。运行前已有 fix 范围检查，故所有实际 Rust 输入均在3路径许可内。
13. 旧source6a6e→本source的正常compare另存为来源证据：ahead=9，API返回300路径，达到默认返回边界，不能称旧区间全路径已闭合。当前真正准入的parent→source完整19路径不受此限制；旧区间其它crate/归档均不因此取得写权限，也不作为formatter base。

## 源码、依赖与工程身份

14. RUN 74个唯一源针合计1,100,535 B：旧72中69保持、更新lib及2个conditional后像、添加2个affine模块。全部74按当前固定ref正常完整取回并独算SHA256/Git blob。
15. 当前NDU src/bin树完整58个Rust均在表中。另16项为真实Cargo/lock/workspace/工具配置、规则、just和formatter/nextest脚本。依赖完整workspace checkout不被此显式快照表替代；门另收完整来源树。
16. 11个正常树对象共456条entries均独立重建Git tree hash，无截断；74路径/size/mode/blob逐项闭合。这是身份与覆盖清点，不是重新全文语义审完所有依赖。
17. 根规则faa57…正常取回；codex-rs、hepta-ndu、src三级AGENTS均正常NOT_FOUND。新helper/WF/RUN路径亦在固定source正常NOT_FOUND，未来只由ROOT新增工程事件。
18. 58个NDU Rust的外部进程入口词法检查仅4处 process::id，实际Cargo只依赖hepta-contracts/hepta-types，原just接线不变；本门不增加业务codex CLI预构建。此结论限当前crate与所列入口词，不声称全仓不存在其它运行依赖。
19. helper/WF原工具版本、动作commit、短私有/tmp、单构建/单测试线程及执行覆盖拒绝门原字不变；旧helper15个辅助函数全文原字同。snapshot仅新增精确归档缺席门与对应事实字段。
20. RUN包含旧26和新11全部真实定义路径/当前blob，37个末级函数定义均唯一。实际JUnit仍按唯一末级名匹配，保留原完整name/classname；不是设置nextest筛选器。

## 正常门、失败与后处理

21. 来源/工具/真实tree与diff通过、工作树干净且无预存JUnit后，执行 `just test --locked -p codex-hepta-ndu`。
22. 测试后必须完整工作树/74针未变，再解析完整原JUnit；37必需叶failure/error/skipped或重复均拒绝。whole成功仍依赖原just/nextest实际exit，不把required计数代替整个crate。
23. 再执行 `just fix -p codex-hepta-ndu`，完整dirty/untracked必须仅在3许可路径，且DENY_ALL/grants_any/cfg保护行不变；其后才执行第12项fmt。
24. fix、fmt均必须实际exit0，并在各阶段/final再次核写许可、完整原字/patch和归档缺席。不删除失败、不降低测试或生产准入。
25. finally始终尝试保全完整JUnit与失败原件；8MiB只限制成功解析路径，不用该界裁剪失败JUnit。process-group cleanup未知时拒绝后续命令，状态不填零。
26. 全局git diff/status与untracked参与每次快照，覆盖变动、新建与删除，不只看原74名单。final完整观察成功才可能gate_passed=true。
27. `postprocessed_content_tested=false`固定。非空fix/fmt patch必须独立审阅，必要时另作测试；不把修改前pass赋给后像。
28. 工程日志、每命令JSON、完整JUnit、5阶段原件、source/engineering原件、receipt、manifest与平台outcomes正常always上传；artifact不覆盖旧结果。

## 原预算逐项保持

29. job45min、gate36min、工具链setup5min、平台元数据1min，全部原值。source与engineering fetch-depth均64；固定父距离1，未增加fetch预算。
30. shared命令2040s；test1200/fix600/fmt120/普通命令30s；每次命令admission仍取共享剩余减5s与自身上限的较小值。
31. 原group cleanup2s、final capture90s保持；2040+90=2130<2160s outer gate。拷贝/哈希/发布/调度也消耗外层窗口，不保证成功，也不静默扩总时限。
32. 快照160路径/单件8MiB/单快照64MiB、JUnit成功解析8MiB、观察free disk≥8GiB、单构建/单测试线程全不变，无新增CPU/RSS硬限额声明。
33. 74原源加5份未变快照的源基数为6,603,210 B；不等于完整artifact上限。后处理体积、原日志/receipt/manifest/平台附件均另计，接收前必须按实际ZIP展开量准备，不能自动套旧16MiB总界。
34. 所有命令与额外归档缺席检查共享原时间预算，没有增加编译次数、重试、测试筛选或可接受失败。

## 交付与实际结论边界

35. EXACT_DELTA保存旧9f99/helper、a154/workflow、b248/RUN到本版的22处/8组/18顶层字段正反重建，保持真实JSON键序；仅文本与数据检查。
36. SOURCE_BINDING保存正常commit/parent、本次完整19路径compare及旧区间有限API记录、11树/74原字身份、归档/规则404、37定义、CLI来源范围及旧165XML身份；不是模型或Rust执行。
37. STATIC_CHECKS保留一次reviewer的structuredClone不可用负记录：发生在RUN构造前，改为第二次JSON解析后重放成功，未改候选语义或执行候选。
38. ROOT唯一tree/commit/ref和正常workflow触发者；已有CI的source/event/attempt不改。本包尚无新event、实际case数、耗时、峰值、patch或pass。
39. 此门验证已提交有限affine-yz条件步及whole-NDU回归；不会把有限联合噪声算子、外向数值界或声明费用事实升级成通用连续BSDE、真实owner授权或四模态产品端到端效果。

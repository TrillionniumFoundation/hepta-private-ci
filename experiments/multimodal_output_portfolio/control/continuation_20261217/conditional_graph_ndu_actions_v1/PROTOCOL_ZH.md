# 菜单边界与条件递归算子：合并 whole-NDU 正常工程门 V1

## 固定范围
1. 唯一产品 source 为 `6a6e9c0d5569af86f5b7842150af0e639d0d0be0`，tree 为 `e2cf765eabc74b729d04d6237c49f58df36fb4f4`；工程 push event 是另一个真实 SHA，必须来自原研究分支的 push、attempt 1。
2. 只运行完整 `codex-hepta-ndu`，不设置 fixture filter；保留菜单门的全部 19 个必要叶，再加入条件算子 7 个，合计 26 个。实际 whole-crate case 数保持未知。
3. 菜单 e281 独立门及其 peer 是静态历史，不派发、不借作本 source 的通过结果；旧实际 CI、失败与后处理原件不改写。
4. 新 helper/WF/RUN 是正常原框架的精确文本增量；不修改任何 Rust、测试源、justfile、nextest 配置、工具版本或生产权限。
5. 本次准备只做原文/JSON/哈希/树检查；没有 AST、import、编译、测试、H、tree/commit/ref 或工作流触发。

## 两个基线各自做什么
6. 格式化基线 `BASE=94cbc4dc385117568aa7c613319955f79719b5c9` 是本 source 的实际直接父提交：正常 compare ahead=1，13 条完整变更路径，其中 3 条 Rust 是 conditional core、conditional tests、lib。
7. 历史核验基线 `HISTORY_BASE=218d0d500b3f8aac28a0495dbfd792be188e4ef4` 保留菜单来源：ahead=4，62 条完整变更路径、10 条 Rust。
8. 这 10 条 Rust 严格分为 5 条本门 NDU 写入许可与 5 条其它 crate 的已提交历史事实。两集合交集为空，并集精确；后五条不因此得到写入许可。
9. helper 在测试前独立核两个 ancestor/distance、完整 NUL diff、路径集合以及全部 10 条历史 Rust 的当前 Git blob；4 条新增历史 Git 命令共享原 2040 秒窗口。
10. 正常 `scripts/format.py` 的原 blob 为 `4daa7e471c5ccb8b80ec8c7ebc47ddd187e1afbb`，只支持 --all/--base/--check，没有显式文件列表接口。
11. 该脚本的 changed_paths 实际收集 base 到当前工作树的变更以及未跟踪路径；scoped Rust 命令用 skip_children=true，不因 lib 模块声明展开其它文件。
12. 因此本门执行真实 `just fmt --base 94cbc4dc385117568aa7c613319955f79719b5c9`；它选 3 条 conditional 基线变更及已经通过 scoped-fix 门的本地变化。
13. 若 fix 改了菜单两文件，二者也进入正常格式化；若未改，whole test 仍覆盖二者，但不声称本次 formatter 重新格式化了它们。
14. 不执行 `just fmt --base 218d0d500b3f8aac28a0495dbfd792be188e4ef4`，不发明格式化参数，不允许格式化上述其它 crate 的 5 条历史源。

## 固定源码闭包与许可
15. RUN 中 72 个唯一源针合计 1,071,136 B：在旧 70 针中保留 69 个原 tuple、更新 lib、添加 2 个 conditional 模块。
16. NDU 的完整 56 条 Rust 均在实际 src/bin 两树枚举并逐文件正常固定-ref 读回；另外保留 Cargo、workspace、just、formatter、工具与原规则等输入。
17. 已独立重建 5 个真实树对象共 284 entries，并核无截断；这些是身份/清点证据，不冒称重新完成全部源的逐行语义审计。
18. 允许 fix/fmt 写入的五条路径严格如下，删除/新增其它文件或 protected lines 变化均拒绝：
   - `codex-rs/hepta-ndu/src/conditional_operator_shadow.rs`
   - `codex-rs/hepta-ndu/src/conditional_operator_shadow_tests.rs`
   - `codex-rs/hepta-ndu/src/lib.rs`
   - `codex-rs/hepta-ndu/src/sngr_graph_shadow.rs`
   - `codex-rs/hepta-ndu/src/sngr_graph_shadow_tests.rs`

19. helper 每阶段读取完整 git diff/status 与未跟踪路径，并取 pins 与全部变更路径的并集；不是只看最初 72 个文件就声称全工作树无变。
20. 当前固定源的完整 56 条 NDU Rust 做了外部进程入口词法检索，只有 process::id 四处；结合实际 Cargo/just 接线，此门没有新增业务 codex CLI 预构建阶段。此检索不是关于整个仓库不存在外部依赖的断言。
21. 产品源码与依赖不因门修改；原 160-path 单快照容量、每件 8 MiB、完整单快照 64 MiB 保持。

## 正常执行顺序与真实判断
22. 准入核工具/来源/实际 source tree、工程文件真实 blob、原 workspace、完整差分和干净工作树，然后拒绝预存 JUnit。
23. `just test --locked -p codex-hepta-ndu`，完整 crate；失败立即保持原错误，后续 fix/fmt 不虚填 started/success。
24. 测试后完整快照必须与固定源相同且工作树干净；再保全和解析原 JUnit。
25. 26 个必要叶用原规则匹配唯一 testcase 末级名字；原完整 name/classname/attributes 保留，不能以另一个重复叶冒充。必要叶 failure/error/skipped 均拒绝。
26. 整个 crate 的成功依赖真实 just/nextest exit；不会把 26 个必要叶当 whole scope，也不会把 XML 外的 configuration skip 虚构为已执行或零跳过。
27. `just fix -p codex-hepta-ndu` 后必须确认所有 dirty 路径只在五条许可内、没有 untracked、DENY_ALL/grants_any/cfg 行保持。
28. scoped-fix 检查通过后才调用第 12 项正常 fmt；格式化后再次核同一许可与 protected lines。
29. fix 和 fmt 均须真实 exit 0。允许收集非零退出的完整日志，但不把允许保存失败误称允许跳过该门。
30. final snapshot 与完整 JUnit 保全完成才可能 gate_passed=true；仍固定 postprocessed_content_tested=false。非空后处理 patch 必须另外审阅，不能套用修改前测试。

## 时间、空间、失败生命周期
31. job 45 min、gate step 36 min、toolchain setup 5 min、workflow metadata 1 min，全部保持原预算；job 总时限覆盖 setup/retention/upload，阶段上限不另相加为保证。
32. helper 正常命令共用 2040 s deadline；test 1200 s、fix 600 s、fmt 120 s、普通 Git/工具命令至多 30 s，实际每次取共享剩余时间减 5 s 与该命令上限的较小值。
33. 自有 process group 清理至多 2 s，TERM/KILL 及 group_absent 原门不改；清理未确认则拒绝后续命令。不会将未知进程状态当零费用或已结束。
34. final capture 原 90 s 独立观察窗口保持；2040+90=2130 s，小于 gate 的 2160 s。文件拷贝/发布及调度仍消耗外层窗口，不保证时限内成功，超时按真实平台结果保留。
35. 新的历史核验命令和完整源读不获得额外时间；无新增 CPU/RSS 硬配额声明，原单编译/单测试并行和短 /tmp 目录规则保持。
36. 72 原源加五份均未变的快照是 6,426,816 B；这是源文件基数，不是完整 artifact 总量，也不保证后处理后仍同字节。
37. 五份快照各自守 160/8MiB/64MiB 门；日志、完整 JUnit、receipt、manifest、工程原件与 outer workflow 原件另计，不能把整个归档假定在旧 16 MiB 接收器界内。
38. 8 MiB JUnit 限制只用于成功路径解析；finally 原完整 JUnit copy/hash 不因失败体超过该成功解析限而裁剪。
39. receipt 含真实命令、退出/timeout/cleanup、测试源前后、fix/fmt 状态、final patch 和使用量；publication 前采样不得称包含后续归档开销。
40. always retention/upload 保留原 stdout/stderr、完整 JUnit、来源/五阶段原件、full patch、失败和平台 outcomes；不覆盖旧 artifact，不删除负结果，不自动重放。
41. 任何当前实际 total case、命令耗时、RSS、后处理 patch、最终归档字节、gate 结论均保持 null/未知，直到正常运行原件到达。

## 复核与派发边界
42. EXACT_DELTA.json 提供旧菜单门到本 helper/WF 的唯一替换与 RUN 字段变更；所有正向与逆向必须逐字恢复，16 个辅助函数正文原字不变。
43. SOURCE_BINDING.json 保存正常 Git 实际 commit、两份比较索引、5 树对象、72 源完整身份/读回范围与必要叶定义绑定；原 compare JSON 另保全文。
44. STATIC_CHECKS.json 是本次纯文本/数据核对，不冒称运行 Python/Rust、测试新 fixture 或验证工程时限。
45. 新 workflow 仅在研究分支 RUN_ACTIONS.json 的正常新 push 触发；ROOT 唯一发布，attempt=1 门不改。
46. 本 gate 验证有限菜单边界与三种有界 conditional shadow profile 的实际 Rust 实现；不会把 shadow API 或固定熵 CE 升格为通用生产 BSDE、训练效果或 owner 授权。

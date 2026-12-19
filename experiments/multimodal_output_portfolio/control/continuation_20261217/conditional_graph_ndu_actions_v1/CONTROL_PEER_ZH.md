# 合并条件算子与菜单边界 whole-NDU 门：独立静态审阅

## 结论与身份

本次冻结包在下述审阅范围内未见静态阻断，可交 ROOT 按正常新 push 事件流程处理；该结论没有产生编译、测试、工作流运行或运行成功事实。旧菜单单独门仍是未派发历史，不另启事件。
审阅包：`f4bed6b2f23acb1f7c302c634017c957d460f466`。产品 source：`6a6e9c0d5569af86f5b7842150af0e639d0d0be0`；tree：`e2cf765eabc74b729d04d6237c49f58df36fb4f4`。
最终 helper：`9f99d29940395224e2d6dd4ce6b3af348c76cdd9`（412 行／30,335 B）；workflow：`a154cd34c808cae05ea297dad371f1435e93bfd4`（114 行／4,751 B）。
RUN：`b248fe405c18052e767f52f89da66708664a00f2`；协议：`945621dc454fffb81a56d51eeebf431dc2422afa`（65 行）；精确增量：`a299c9d16e170dd4f51fc3445bac7439f75af3a0`。
来源账：`de540a74e078ab29e7991d9add0bc78f43e43afb`；资源：`37789b50ca385a53ba6e4c6e289b0680fb51f61a`。完整十件作者原件均取回并独算 bytes／SHA-256／Git blob。

## 真实覆盖与精确继承

全文读 helper、workflow、协议、RUN 全字段及增量；逐字正反重放 19 个 helper 唯一替换、8 个 workflow 替换组、17 个 RUN 字段，恢复旧门三份原件。16 个辅助函数的完整原字、字节数和双摘要保持相同。
本轮实际正常固定 ref 重取 12 份文件：五条允许后处理的 NDU 源、NDU Cargo、justfile、formatter、四份额外必要测试源；全部与 RUN 身份相同。并核 26 个必要叶在各实际绑定源中的唯一函数定义。
其余旧 tuple 采用既有菜单门全文身份审阅与本次实际树／比较闭包继承，没有冒称本轮又逐行语义读完全部 56 条 Rust 或重新取得全部 72 文件。
产品语义沿用已封菜单 peer `508791647bf99d5e568d92272dad7e044dc3d9d8` 与条件算子 peer `e098e11786d714f0689fc88d952f436c12ccf688`；本轮门审不能替代这五源的实际编译与回归。
独立正常 Git commit 确认 source 的唯一父为 `94cbc4dc385117568aa7c613319955f79719b5c9`。五个完整树共 284 entries 按 Git 二进制 framing 重算 SHA，并核父子链、未截断与 NDU 祖先无新增 AGENTS。
72 个唯一针合计 1,071,136 B：旧 70 针中 69 原 tuple 相同、lib 更新、两个 conditional 模块新增；src/bin 两树的完整 56 条 NDU Rust 全部在针表内。该身份广度不等于全仓语义审计。

## 两基线、正常 formatter 与写入边界

FORMAT_BASE `94cbc4dc385117568aa7c613319955f79719b5c9` 的独立正常 compare 为 ahead 1／behind 0／13 路径／3 Rust。HISTORY_BASE `218d0d500b3f8aac28a0495dbfd792be188e4ef4` 为 ahead 4／behind 0／62 路径／10 Rust；路径集合分别与 RUN 完全相同。
后十条严格分为五条 NDU 写许可及五条其它 crate 的已提交历史身份；集合不交、并集精确。历史五源在测试前用当前 Git tree 核 blob，不因此获得后处理许可。
实际 justfile `a215a76cf407ace9715bca39c20497014e7dd4dc` 与 formatter `4daa7e471c5ccb8b80ec8c7ebc47ddd187e1afbb` 已完整读取。formatter 没有文件列表参数；正常 --base 选择基线到当前工作树差异及未跟踪文件，单文件 Rust 用 skip_children=true。
因此新 gate 的 `just fmt --base 94cbc4dc385117568aa7c613319955f79719b5c9` 有实际实现依据：直接父选择 conditional 三源；若 scoped fix 修改菜单两源，它们随本地差异加入。未变菜单文件没有被声称本次重新格式化。
fix 后先保完整 snapshot，再核 dirty 仅在五条 NDU 许可、没有 untracked 且 DENY_ALL／grants_any／cfg 行原样；通过后才调用 fmt，并在 fmt 与 final 再核同一边界。不存在先对历史五条其它 crate 格式化、之后才拒绝的顺序。
这是正常 formatter 的现有 --base 语义；没有改参数接口、覆盖生产源、修改 nextest、发明 CLI 预构建，或把 HISTORY_BASE 当格式化基线。

## 测试、失败和后处理事实

执行意图是完整 `just test --locked -p codex-hepta-ndu`，没有 fixture filter。旧 19 个 required 原序保留，再加条件算子 7 个；26 个叶不等于 whole-crate 总 case 数。
测试前拒绝预存 JUnit，测试后要求完整工作树与所有针原字保持；whole 成功来自真实 just/nextest exit。必要叶沿原规则按唯一末级名匹配，并保原 name／classname／attributes；failure／error／skipped 均拒绝。
NDU Cargo 没有新增业务 CLI 依赖；此判断结合已封同源 NDU 入口范围和现有 just 接线，不作全仓不存在任何子进程的断言。
测试失败不会虚填 fix/fmt 已启动；fix/fmt 非零允许保存日志但最终 gate 失败。timeout、group_absent 未确认与原错误保留；unsafe group 后拒绝后续命令。
所有阶段保完整 diff/status、dirty 与 untracked，并对 pins 与全部变化路径的并集做快照。最终 patch 非空仍需独立审阅；postprocessed_content_tested 始终 false，不能套用修改前通过的测试。
8 MiB 是成功 JUnit 解析门；finally 的完整失败 XML copy/hash 不作该硬截断。外层 always retention/upload 保留负结果，原 attempt=1／独立新工程 SHA／不覆盖旧 artifact 的规则不变。

## 资源与条件限度

45 分钟 job、36 分钟 gate；共享命令 2,040 s，test 1,200／fix 600／fmt 120／短命令 30／cleanup 2／final capture 90 秒保持。新增四次历史 Git 命令共享原窗口，不获得额外预算。
2040+90=2130 小于 2160 秒外层，但文件复制、发布与调度也消耗外层时间；这不是必能完成的证明。准入用剩余共享时间减 5 秒，超时必须按真实结果保留。
160 路径／单件 8 MiB／单快照 64 MiB 不变。72 原源加五份未变快照为 6,426,816 B；日志、JUnit、metadata、后处理变化与其它归档数据另计，不能把该数当最终 ZIP 总上界。
构建／测试并行均保持 1；没有新增物理内存或聚合 CPU 硬配额声明。publication 前 usage 采样不涵盖后续归档开销。
实际测试总数、执行耗时、RSS、后处理 patch、完整 artifact 字节与本 source 的工程结果仍未知。静态审阅不把 conditional shadow API 升格为一般生产 BSDE、训练效果或 owner 权限。

## 独立核记录

208 项文本／JSON／身份检查均通过，原件 `e63e75294eb75cc73b4949b08c68a9bbd9baae1b`，SHA-256 `ce0f9363585572802c5b0c729e18040cc77bc29b64c3c3be6821a041700fc6c3`。检查包含真实 12 文件、正常两 compare、五树重哈希、26 定义与上述正反重放。
首次纯文本函数切片器误把嵌套 def 当顶层而报 definition；记录保留，随后按原字长度及双摘要匹配全部 16 函数闭合。它不是候选执行或候选语法失败。
本次没有 AST、import、Python/Rust 候选执行、测试、H 操作、tree/commit/ref 修改或工作流派发。ROOT 独占正常发布与实际原件验收。

# NDU scalarization 独立工程门静态审阅

结论：PASS_STATIC_WITH_ACTUAL_EXECUTION_REQUIRED。本范围未发现阻断；真实编译、整包测试、fix/fmt 和收件尚未执行。
本审仅 Git 原件读取、文本差分、JSON、长度及 SHA256 运算；0 AST/import、候选运行、H、tree/commit/ref 或触发。

## 1. 精确对象

| 对象 | Git blob | 已读范围 |
|---|---|---|
| helper | e75848173a82f1e192028e927f0c948e00ac5d1c | 全文357行、25233 B |
| workflow | fe6b89843da5accab201db73a9360adbb91c31d9 | 全文114行、4656 B |
| RUN | 80b92d2a20601fa1a1c9fcd7e667bc793f1017e7 | 全字段、70输入及2工程针 |
| 协议 | 0eb83df3264736887e335d43ac6de1ae71ba1c9d | 全文65行 |
| 精确差分 | 5c4c428c9f65e59fa9c63fee5e20c980a36aa624 | 全文、双向重放 |
| source binding | a4cfbf777714596e856b1fa074438a8808fa8939 | 全70身份记录，与RUN逐项相等 |

helper SHA256=27f01c34610c8823d5f6279640d4d2996a5dd0abdedf079197e1afc39938a904。
workflow SHA256=494dca5b2e16401206cf4bd1b564ca04d919f2122afce34706e4ca270dcb0bbe。
source=f3b3d4af1a654c05d3f1f90d94bd9f602e016aed，tree=930924be291180f99b3cc2df3ae3ad77affcb952；
base=497f712bc1a73819bac4778a173991b1163459ce，合同要求实际 ancestry 距离1，不能用工程事件 SHA 代替 source。
本审未另执行 Git ancestry/tree 命令；固定门在真实 checkout 上核这些条件，ROOT 仍负责实际发布绑定。

## 2. 独立身份与差分

实际按70个 immutable blob 重新取回全部原字节，分别独算长度/SHA256，全部等于RUN；总量1045617 B、路径唯一。
其中54份 NDU src 共532514 B；完整传输/身份核对不等于54份全语义审计。
两个 engineering_sources 的路径、Git针、字节数及 SHA 与已读 helper/workflow 完全匹配。
重新取原 helper039cdbde1174cbe6b87f0d8a8ab0936a8042dfd9 和 workflow934d84f25b273080d1e73588a737073c14b99517。
23项 helper、10项 workflow 替换均逐项核 occurrence，并正向得到候选、反向逐字恢复原件。
16个生命周期/快照/原JUnit函数按文本块独立比较均逐字不变，不把作者的 true 字段代替本次比较。
新短/tmp块只新增独占 mkdtemp、同UID/私有权限/长度门及 TMPDIR/TMP/TEMP 绑定，没有清理未知目录。

## 3. 实际包与外部工具范围

已实读三份相关 Cargo、研究 lib 全文及五个 bin 的入口/路径声明；又对全部54源作外部进程调用与 include/env 宏检索。
未发现 Command、spawn、cargo_bin、assert_cmd 或 CARGO_BIN_EXE 依赖；进程相关命中仅 std::process::id() 用于临时路径。
NDU正常依赖为contracts/types，开发依赖为ed25519-dalek/pretty_assertions/tempfile；contracts自身dev cargo-bin不等于本包需要预构建codex。
modality bin 的两个 #[path] 明确接入原 module/protocol；不能因研究lib未导出它们而漏判编译范围。
未见为本门额外构建codex业务CLI的源码依据；仍需要普通Rust/linker/Cargo/just/nextest工具链，实际新依赖失败须原样保留。
本结论不冒充所有传递依赖全语义审计或已编译结果。

## 4. 测试、资源与生命周期

helper实际命令为 just test --locked -p codex-hepta-ndu → just fix -p codex-hepta-ndu → just fmt --base BASE。
已按原justfile/run-nextest/nextest配置核原命令接线：whole crate、local profile、--no-fail-fast 和原 retries=1 保持。
两新增测试须在完整原JUnit中各有唯一leaf、无failure/error/skipped；whole command exit0与测试后source不变均另需成立。
不把24个输入组合当24个JUnit，也不把必要两项当全部测试；完整实际case数留给真实原件。
test/fix/fmt 单命令1200/600/120秒，同一2040秒command剩余减5；short30、cleanup2、final capture90。
workflow job45分钟/step36分钟，没有套用cache重型90分钟合同，也不保证冷编译可在1200秒内完成。
哈希/快照/出版并非全部受2040秒硬时钟；外层取消/磁盘失败仍可能使最终回执缺失，协议准确保留此限制。
每命令独占进程组，timeout或正常返回后均TERM/KILL/观察；组未确认消失则不继续命令。
线程变量1不是物理CPU/RSS quota；8GiB只是准入时观察，不是磁盘预留。self/reaped-child成本与RSS各自保留，不加峰值。

## 5. 源范围、失败和非主张

真实NUL diff须恰含五Rust owner，并拒绝遗漏formatter owner；全部固定针与实际HEAD树项逐字对应。
tests后须全原source clean/针未变；fix/fmt仅五Rust可变，DENY_ALL/grants_any/cfg原行必须保持。
所有原退出码、日志、source before/after/final、完整JUnit及binary patch保留；后处理后的内容未测试标记恒false。
gate_passed 需要全部阶段及最终捕获成功，不由单个JUnit或caller声明打开；production_authority恒false。
工程事件与source分离，新独立concurrency、cancel-in-progress=false；无自动重发旧门或关闭历史失败。
静态审阅不授予运行成功、生产权限、canonical NDU新收益或神经训练进展。ROOT唯一触发后方可作真实验收。

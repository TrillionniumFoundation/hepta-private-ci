# F60-01：按实际 UTF-8 正文扣除 AGENTS.md 字节预算

## 状态与范围

本包是固定 9b849ab60cb26677831b3fcac409317093e9585e（树 87bc796d1993c52fb13ebd1a45edd7b0cc446af2）上的普通功能修复候选。只改变 read_agents_md 的正文截断与扣账，并接入独立私有测试模块。尚未执行 Rust、formatter、Clippy 或测试；ROOT 唯一负责工作树、实际原门和发布。F61 的错误传播设计不在此补丁中。

原生产源为 codex-rs/core/src/agents_md.rs，Git 1cbbc5bfcf1f4d0af5a26661a16cce85e6bc7609；原测试父模块为 agents_md_tests.rs，Git c4c77ff2a504e960ee016a40d138aceaddd4bb34。两原文完整保留在 original/。全部已有测试正文逐字保留，只在父模块末尾追加三行私有模块声明。新增 agents_md_byte_budget_tests.rs 在固定树中不存在。

## 问题与最小变更

原 read_agents_md 的 154–190 行先把原始 Vec 截到剩余字节数，再进行 String::from_utf8_lossy，并按 data.len() 扣账。这两个数量不能互换：原始无效字节经有损解码产生 U+FFFD，后者占三个 UTF-8 字节；原本有效的多字节字符也可能因先切原始 Vec 而变成替换字符。因此原函数可以返回超过正文 cap 的字符串。上层 load_project_instructions 103–106 行虽按 entry.contents.len() 扣账，却无法收回已经加入的超额条目。

新流程在同一函数内完成：

1. 沿用原 fs.read_file 与 NotFound/其他错误分支。
2. 对收到的原文做同一种有损解码，使用 into_owned，避免对已有 owned Cow 再复制。
3. 若正文 UTF-8 长度超过 remaining，从 remaining 向前找到字符边界，并截取该完整前缀。
4. 对非空白正文扣实际 text.len()，再按原 provenance 加入条目。

remaining 改为与 max_total、String::len 相同的 usize；不改变公开 API、配置或阈值。仍使用原 saturating_sub，正常不变量下不发生饱和。

## 字节不变量

解码结果是有效 Rust 字符串。只有 text.len() > remaining 时进入截断，因此最初 end 在 0..text.len() 内。索引 0 总是字符边界，循环不会在 0 减一；找到的 end 不超过 remaining。截断后长度不超过当前预算，且不会留下部分 UTF-8 字符。普通 UTF-8 字符最多四字节，边界回退至多三字节；这不限制整份解码工作量。

设本次调用起始预算为 B，已加入正文长度之和为 S。最初 remaining=B；每次只加入长度 l≤remaining 的条目，再扣同一个 l，因此始终 S+remaining=B。没有加入的空白正文沿用旧规则，不扣账。外层按同一 entry.contents.len() 跨环境继续扣账，因此所有贡献环境的项目正文总长度不超过配置值。

若 cap 落在第一个字符内部，本文件可以没有可保留正文；不会人为插入 U+FFFD。后续文档仍可使用未消费预算，这与按实际加入内容扣账相容。真实无效输入仍使用标准有损替换，只是在替换字符本身放不进预算时停止于前一个完整字符。

## 保留的消费者合同与明确边界

原顺序、项目根查找、fallback 文件名、信任资格、sandbox、路径与环境 provenance、错误传播、空白过滤、零预算早返回均保持。load_project_instructions、LoadedAgentsMd::text/contextual_user_fragment 和 AgentsMdManager 无修改。

单环境的 host/project 分隔 AGENTS_MD_SEPARATOR、project/project 的两个换行，以及多环境标签都保持。这些结构字符、host instructions、替换提醒和消息包装不属于本项 project contents cap；本包不把它扩成整个 prompt 或 token 上限。完整实际链与源针见原封存 F60_CALLER_BYTES_ZH.md（b07a31622661a7b67d9b9e817b8891e2697014b9）：会话启动/每 step refresh → LoadedAgentsMd → world-state 差分 → ContextualUserFragment → conversation history。

I/O 仍是现有整文件 read_file。本次先完整有损解码，再限制输出正文；相较旧逻辑只解码 raw 前缀，可能对大文件增加解码工作与临时内存。这个最小修复只保证输出正文预算，不声称 I/O/RSS 上限。若另需流式或有界文件读取，应按真实 ExecutorFileSystem 接口单独设计；本包没有顺带修改读取权限、大小阈值或网络行为。

## 回归源码

新增私有模块共 164 行，5 个 tokio 测试函数、12 个正常编码/临时文件场景：

- 有效三字节字符落在 cap 内、跨 cap、恰好完整及第一个字符放不下：5 场景，断言完整 Option<LoadedAgentsMd> 与来源。
- 单个无效原始字节的 U+FFFD 扩张：4 场景，覆盖 replacement 放不下、恰好放下与后续 ASCII。
- 同一个项目层级的两份文档：root 解码后四字节、总 cap 五，后续文档保留一个字节；另核 host 文本及原分隔。
- 两个环境共享总 cap：主环境的替换字符占三字节，副环境只保留一个字节；核完整来源对象和原环境标签文本。
- 零 cap 保留 host instructions、没有项目条目。原 zero_byte_limit_disables_docs 无 host 场景亦逐字保留。

这五个函数走已有 make_config、load_agents_md 和 load_project_instructions，使用临时本地文件。没有新增公共测试 API，没有修改旧断言，没有执行模型、科学任务、外部网络或故障/利用复现。源码存在不等于回归已通过。

## 指令、构建与依赖

固定全树中三个目标的适用祖先指令只有根 AGENTS.md（faa57cc0db48123e1011f1eb47692cd3bbbcfc3a），已完整阅读。它要求专用 *_tests.rs、避免继续扩大大模块、使用 just fmt/just test 和 scoped fix。为此原 1738 行测试父模块仅增加模块接线，新测试放在独立兄弟文件。生产变更 11 行新增、10 行删除；连同测试本包总计 178 行新增、10 行删除，远低于原复杂修改规模上限。

Cargo 的 core/src/lib.rs 经既有 agents_md 测试模块包含新 child；没有新增依赖。core/BUILD.bazel 已用 compile_data glob，defs.bzl 331 行的 src/**/*.rs 纳入新文件，393 行的 unit-test 目标复用该库。因此不需要新增 Bazel 源路径或 Cargo/lock 修改。没有声称实际 Bazel 构建已完成。

原 justfile 88–93 行将 just test 参数交给 scripts/run-nextest.py；后者 223 行保留 cargo nextest run --no-fail-fast，并原样传递 --test-threads=4。GATE.json 列出 ROOT 应正常运行的 formatter、scoped fix/Clippy、完整 codex-core 和 core 变更的完整 workspace 门；不使用直接 cargo test，不增加 deadline/retry，不跳过缺失二进制用例。ROOT 需沿其已建立的原生依赖准备合同验证七个测试构件当前真实存在，不能以本包静态引用代替运行环境。

## 证据边界

TEXT_VERIFICATION.json 只记录 276 项文本/patch 正反重建校验；它不是 Rust 编译或测试。完整源与合同采用 normal Git create/full-fetch 保存；未写本地工作树或移动 ref，local_exact=false。PREPARATION_HISTORY.json 保留一次 JavaScript 文本构造的解析失败（未执行任何源码）；READSET 同时保留最初 AGENTS 显示截断的零信用及之后完整补读。旧 B60/B61 包没有被覆盖。本修复包不增加全仓审计路径计数。


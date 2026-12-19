# Terminal-table V2：固定源双 crate 工程门

状态：SOURCE_CANDIDATE_ONLY。此文件、helper、workflow 和 RUN 仅静态准备；没有执行 Python/AST、Rust 编译、测试、fix、fmt、H 或 ref 写入。ROOT 独占唯一事件发布。
新门不修改旧 numeric、observed-owner 或 cache RUN，不取消、重发或继承它们的结果。

## 1. 三个不同身份

测试源为已实际发布 commit 8c4bc467385f24206fce64d2c05f9e4b4758f16b，tree 14ce29df470d5c07352d0cdb875ffe1744d0fd5b。
format base 为 2bc2d45fb1d138c76a51160e2e8d8b911242f66b；正常 compare 确认 ahead14/behind0，base 为 merge base。
将来的工程事件 HEAD 是 ROOT 推送本 gate 的实际 Git SHA；helper 必须核它等于 GITHUB_SHA、不同于测试源。
不把旧 source2bc 的64项成功、fc6733 的独立门或 private V2 的静态 peer 转写成该新源通过。

完整 base→source compare 的 files 返回300项，不能当完整清单。
另以连续5段 compare 覆盖同14祖先：23/60/165/55/28项，每段<300；共同并集318路径，其中26 Rust，其他 formatter owner 为零。
这些路径是分段变更并集；最终运行仍必须对完整 source 树执行原始 NUL diff，并精确核26个 Rust集合和全部 formatter owner，不能以 API 并集替代现场检查。

## 2. 完整真实 workspace 与明确的64针

source checkout 使用完整 .cargo、codex-rs、docs/modules、scripts，保留根 justfile/AGENTS、原 Cargo.toml/Cargo.lock 和原 workspace成员。
没有创建缩小的六crate workspace、移除旧测试、修改cfg或改 nextest profile。
继承已修正的 docs/modules/MODULES.json 编译输入与 hepta-fleet/src/module_catalog.rs；两个原件都在本次64针中。
64个选定原件合1,067,611B，本次从8c4bc固定ref完整取回、逐字算SHA；包含全部26变动Rust、真实owner fixture、资源/构建/格式脚本、两编译输入。
64针是显式关键身份表，不声称枚举所有Rust编译依赖；完整源码由固定commit、实际tree和递归 ls-tree 原件绑定。
全64原文、真实tree针、实际diff/状态均进入artifact，不能只保最终结论或hash摘要。

root AGENTS=faa57cc0db48123e1011f1eb47692cd3bbbcfc3a；11个本次适用祖先AGENTS路径在8c4bc正常API读取为404。
原 justfile 的 test *args、fix *args 可传两个 -p；原Unix test经 scripts/run-nextest.py，profile local，不直接调用 cargo test。
AGENTS要求 scoped just fix 与 just fmt，且二者之后不再重跑测试；本门遵守这一顺序。

## 3. 工具与原资源范围

runner ubuntu-24.04/x86_64；CPython3.12.16、just1.51.0、cargo-nextest0.9.143、Rust1.96.0及对应rustfmt/clippy。
checkout de0fac2e4500dabe0009e67214ff5f5447ce83dd；setup-python a309ff8b426b58ec0e2a45f0f869d46889d02405。
install-action 44c6d64aa62cd779e873306675c7a58e86d6d532；upload-artifact ea165f8d65b6e75b540449e92b4886f43607fa02。
使用普通官方安装动作；它们内部的网络/重试机制不属于“零重试”主张。固定source无LFS/submodule；fetch-depth64覆盖实际14祖先。
保留原45分钟job、36分钟gate step、2040秒命令准入/等待窗，test1200、fix600、fmt120、普通命令30、owned group cleanup2、finally capture90。
2040不是严格全进程wall；Python文件写入/最终发布与finally窗口另有时间。外层硬取消可能使最终JSON或artifact缺失，必须记录真实平台终态。
观察8GiB可用磁盘，不将其当预留；不声称物理内存、aggregate CPU/cgroup上限。
CARGO_HOME/target/tmp独立；build/test线程各1；RUSTC实际解析固定，拒继承覆盖，原release/feature/profile不改。
stage snapshot≤160路径、单文件≤8MiB、总≤64MiB；日志保全不以短尾代替原件。上限不保证实际构建能在窗口内完成。

## 4. 三阶段一次实际执行

1. just test --locked -p codex-hepta-bellman-operator -p codex-hepta-agentd --success-output immediate。
2. 测试成功且测试前后原源clean后，just fix -p codex-hepta-bellman-operator -p codex-hepta-agentd。
3. 保存fix原returncode/patch后，just fmt --base 2bc2d45fb1d138c76a51160e2e8d8b911242f66b。

fix非零也在组清理确认后保存实际改动并尝试fmt；最终成功要求fix/fmt都零。test失败不进入后处理。
每个命令保存argv/cwd/pid/pgid、实际returncode、超时、完整stdout/stderr、group_absent及清理错误；清理未证实则拒继续命令。
测试成功只绑定8c4bc原字；postprocessed_content_tested始终false。fix/fmt是之后的源码产物，须ROOT读真实patch后另行应用。
after_test/after_fix/after_fmt/final保原前像、实际后像、binary full-index patch和NUL状态。
仅允许两crate src/*.rs出现tracked变更；untracked、范围外改动、源HEAD变化或遗漏的formatter owner都失败并保留原件。

## 5. 真实JUnit与必要叶

JUnit固定在 source/codex-rs/target/nextest/local/junit.xml，不随CARGO_TARGET_DIR移到work/target。
必须在test前不存在；原XML完整保存，所有报告case不得failure/error/skipped；保留真实name/classname及各binary观察计数。
Bellman68是源差分导出的验收期望，不是本门已观察结果；Agentd总数由实际XML读取，未预填。
14个既有Bellman必要叶继续逐一唯一匹配，包含原loaded distinct-process、真实owner pairing/修正、controlled/observed成功失败进度和numeric两叶。
Agentd新增明确要求下列3个case真实出现且非skip：
- native_original_sink_to_bound_training_publication_load_and_current_use；
- reported_process_budget_counts_old_peak_and_rejects_missing_or_regressed_observation；
- status_parser_refuses_ambiguous_units_identity_overflow_and_missing_fields。
两个memory叶是语义/解析负例；原native fixture现在实际调用observed-fit、process-memory与private table prepare/publish/retry helpers。
这些helpers不是额外#[test]计数；不把一个fixture扩展虚报成多项已运行测试。
原nextest重试策略保持；成功case不证明所有先前尝试都成功。完整原日志/XML保留，all_attempts_success_claimed=false。

沿原numeric提取仅保留同一test日志中6条原始JSON与精确位置、原input字节SHA；不重跑独立区间、不改变生产None，也不继承旧6条结果为本次结果。
正常观测的whole-process高水位不等于本次fit exclusive peak；V2授权语义、旧working_bytes缺测拒绝与DENY_ALL保持原源码。

## 6. 触发、收件与真实限制

唯一push触发路径是 terminal_table_update_actions_v1/RUN_ACTIONS.json，新workflow与新concurrency组；cancel-in-progress=false，GITHUB_RUN_ATTEMPT必须1。
工程树还逐字校helper/workflow/RUN；source树逐字校64针。不存在可被误派发的placeholder source。
artifact包含gate原文、64原件、全命令日志、完整JUnit、6numeric行及位置、各阶段文件/patch/receipt/manifest和workflow/setup原件，排除build缓存。
gate_passed只表示该固定原source测试和随后限定范围fix/fmt流程通过；不表示后处理字节又经过测试、B1全目标已闭合、自然收益或生产部署许可。
最终验收需ROOT读取原archive、成员CRC/SHA、真实命令/测试和完整后处理差分；平台success或候选static peer单独均不够。
任何失败保原件、不扩大预算、不删测试、不借用别的source结果。ROOT决定是否实际发布这一单次新门；本候选没有替ROOT触发。

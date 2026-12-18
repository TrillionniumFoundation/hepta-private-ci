# Owner terminal joint：独立源码工程门

状态：候选静态准备；尚未运行 helper、AST、导入、Rust、测试、fix 或 fmt。
只由 ROOT 选择一次正常 push 触发；本候选不改 refs、不调用 H，也不重新提交旧 E873 的 RUN。

## 身份与真实仓库

- 待测源码：bc450909458a68e53d38d0dfb5d0023eb1411456；tree 0e642cf1ad8d380185fccc7bc4794b7ee0ece056。
- 格式化基线：e8732f21ade84a250128a8cf9a8cb3cf168d1da7；实际 API 祖先距离 19。
- 工程事件：将来发布本候选的 github.sha；与待测源码分离，运行时核对两个 checkout 的真实 HEAD。
- 沿用 .github/workflows/ndu-joint-crate-engineering.yml 路径，唯一新触发文件为本目录 RUN_ACTIONS.json。
- workflow 只观察 research/ndu-controlled-generation-20261213 的 push；helper 要求 run_attempt=1。
- 独立 concurrency group、不取消既有任务；旧 joint_crate_actions_v1/RUN_ACTIONS.json 与旧 run 原样保留。
- 原 helper dbdee7b12fda83dd70fabfb3a97f2afad64d2a8d、workflow 88478407e540589d95d50b15fcfbce2551a61d88 已全文重读。
- 两个正常 checkout fetch-depth=64；源码保留完整 .cargo、codex-rs、scripts 及根文件，原 Cargo.toml/Cargo.lock 不改。
- 不生成六 crate 子 workspace，不替换 dependencies、features、测试配置或 metadata wrapper。
- RUN 的 28 pins 是旧 24 个中替换 lib，加入 owner_terminal、两新模块和 loaded_tests；五源已按 bc4509 实际读取并核对原字节。
- Cargo.lock 原 Git/bytes 不变，补入旧真实 E873 receipt 的 SHA256；运行时仍须对本次原件重新核验。
- 其它旧 pin 沿原身份保留；运行时逐件核 bytes/Git blob/声明 SHA，并保存全 workspace NUL tree 与完整 base..HEAD NUL diff。
- API compare 列出 19 个提交、176 文件，其中 Rust 差分仅四个 owner 文件与 loaded_tests；实际运行须通过完整本地 NUL diff/formatter owner 门。

## 仓内命令与顺序

1. 在原 codex-rs 运行 just test --locked -p codex-hepta-bellman-operator。
2. 测试成功、source 字节未变且四个新 owner 测试与原 loaded 回归测试出现在原 JUnit 后，运行 just fix -p codex-hepta-bellman-operator。
3. 运行 just fmt --base e8732f21ade84a250128a8cf9a8cb3cf168d1da7。
4. fix/fmt 之后不重新测试。测试只归属原 bc4509 字节；后处理内容明确 postprocessed_content_tested=false。

原 justfile a215a76c 已全文读取：test 调用仓内 run-nextest.py，fix 是 cargo clippy --fix --tests --allow-dirty，fmt 调用 scripts/format.py。
原 formatter 4daa7e47 的 changed_paths/rust_file_command 已核；按真实 base 与本地 edits 选文件，保留 manifest/edition，skip_children=true。
nextest 0.9.143 读取原 local profile（继承 default、retries=1）；不把仓内重试改写成单次测试尝试。
JUnit 从 source/codex-rs/target/nextest/local/junit.xml 保存全文，记录原路径；不按 CARGO_TARGET_DIR 推断。
测试前拒绝已有同路径 XML。五个指定 fixture 名称须各出现一次，不能 failure/error/skipped；成功重试的额外原 XML 仍保留。
测试失败或超时，后续阶段保持 not_started；不伪造 returncode。
fix 非零但清理/修改范围正常时仍执行一次 fmt；最终 gate 失败，两个真实返回码均保留。
owned process group 未确认退出时停止后续命令；不得声称其产物为完整成功结果。

## 工具与资源

| 项目 | 固定值或真实限制 |
|---|---|
| runner / Python | ubuntu-24.04，Linux x86_64；CPython 3.12.16、python3 -I -B、禁止 optimize |
| Rust | 1.96.0，显式 RUSTUP_TOOLCHAIN/RUSTC，同 toolchain 安装 rustfmt 和 clippy |
| just / nextest | 1.51.0 / 0.9.143，实际版本输出进入原日志 |
| checkout / setup-python | de0fac2e4500dabe0009e67214ff5f5447ce83dd / a309ff8b426b58ec0e2a45f0f869d46889d02405 |
| install / upload action | 44c6d64aa62cd779e873306675c7a58e86d6d532 / ea165f8d65b6e75b540449e92b4886f43607fa02 |
| command 时间 | 从 helper 起算准入/等待 deadline 2040秒；test≤1200、fix≤600、fmt≤120、短命令≤30 |
| 清理与取证 | 每个组 TERM/KILL 清理≤2秒；最终只读取证另90秒命令窗口，不增加科学计算 |
| 外层 | helper step≤36分钟、Rust 安装≤5分钟、job≤45分钟；实际外层超时以平台终态为准 |
| 并行与空间 | CARGO_BUILD_JOBS/NEXTEST_TEST_THREADS/RUST_TEST_THREADS=1；开始观察 free disk≥8GiB，非预留 |
| 隔离 | 独立 Cargo home/target/tmp，不使用旧 build artifacts |
| 快照域 | 每阶段≤160文件、每文件≤8MiB、合计≤64MiB；JUnit解析≤8MiB，超界不判通过 |

上述 env 并非物理 CPU quota，未设置 cgroup 或物理内存硬上限。
command deadline 约束子命令准入/等待，文件快照/哈希/发布不是严格 whole-time 上界；外层 job 负责最终终止。
self/reaped-child CPU 与各自 peak RSS 在发布前记录，RSS 不相加，不称全过程 cgroup 峰值。
正常工具安装的内部下载行为不冒称零重试；实际 runner image、Git/clippy/rustfmt 版本另由平台/原日志记录。

## 真实修复原件与验收

每个进程记录 argv/cwd/start/实际 timeout/returncode/timeout/组清理结果，以及完整 stdout/stderr 字节身份。
before_test、after_test、after_fix、after_fmt、final 各保存原 source 与当前文件 SHA/Git blob、NUL status、full-index binary patch。
未预列但实际改动的 tracked 文件从 HEAD 取原字节再保留新字节；deleted 文件保留 before 与 after=null。
fix/fmt 仅允许本 crate src 下 Rust 变化；其它范围、untracked 或不完整快照失败，但已有 patch 不丢弃。
dirty 本身不判失败；成功门允许真实修复补丁，须由 ROOT 读取后按真实新身份单独发布。
gate_passed 只表示原 source 测试、fix/fmt 与回收均通过；不表示后处理内容已测试或 NDU/自然收益已通过。
上传原28pins、工程helper/workflow/RUN、三阶段日志、JUnit、阶段文件/patch、receipt及manifest；不上传Cargo/build/tmp。
外层setup日志、workflow steps/context另保存SHA，不混入helper内层计时或manifest范围。
setup/admission/发布失败或 OS 强杀可能只有已有前缀；always上传与平台日志不能保证完整child report。
本helper没有模型、teacher、RNG、旧TT/Natural36或新科学调用，production_authority始终false。

## AGENTS 与静态边界

适用根 AGENTS.md faa57cc0db48123e1011f1eb47692cd3bbbcfc3a 的 scoped just test → required fix → fmt、不后测要求。
ec5d6f 上实际检查的 codex-rs、crate、src、.github/workflows 及 experiments/multimodal_output_portfolio/control/continuation 各祖先 AGENTS 均实际返回404；bc4509 的 API 差分未见 AGENTS 变更。
原crate dev-dependencies仅ed25519-dalek；未为pretty_assertions扩大依赖，保留标准assert_eq并记录此范围。
本新门实际运行与原件验收仍待 ROOT；旧 E873 run 50272875469 已实际 failure：55 tests 中 54 pass、1 个旧 loaded 回归失败，fmt 未开始，源码 clean。
旧 E873 新 joint 两组六加六测试真实通过，但不覆盖新 owner 模块；loaded_tests 修复使用 create-only 文件传递已断言的 child 结果，不再依赖 libtest stdout 行首。
旧 E873 ZIP 97 members 无 XML。本次两处收集路径修复不能追溯生成旧 XML；旧日志、失败及原 candidate 审查/勘误均保留。
原 ec5d6f 候选未触发；它的 helper 2d11eefa、RUN f0f152ac 只作历史，不能替代此固定 source 的实际验收。

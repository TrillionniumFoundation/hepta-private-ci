# F49 scoped tests：V4 私有 target 接线静态审阅与候选

## 结论

已完整静态读取原 launcher 28ba45bb59adfb80b2d12bd8146507254fa4e92a（3775 B）及 V4 native builder 74d2a985dc35e4f0876a7c3682978724c26e963d（8070 B），并读取固定 9b849 的根 AGENTS、justfile、shell adapter、nextest wrapper 与基线配置。

本包提供独立新 launcher 的完整源码及可逆差分。改动限定为 V4 结果、私有 target、实际终态绑定和新输出身份；原测试选择与准入不放宽。**实际 V4 RESULT、该作业原始 terminal、原 scoped stdin/environment 的完整身份尚未交给本作者，不能写成已验收或可派发。** INPUT.template.json 显式 execution_binding_complete=false；候选源码在这个状态下立即拒绝。

本包是 T 对现有两源的静态阅读及新候选的作者自查，不称自己对新候选作 independent peer。ROOT 审核、绑定与唯一实际运行。本作者没有 H、编译、测试、Python import/AST/compile、工作树或 Git ref 操作。

## 1. 原启动器的真实链

原脚本先从 stdin 读取具体 spec，固定工作树 HEAD=9b849ab60cb26677831b3fcac409317093e9585e，核 Git porcelain 完整路径集合，再逐一核 spec.pins 的完整文件字节和 SHA。原 pin 函数还保留 regular file、实际 nlink 及读前/后 dev/ino/size/mtime/ctime/nlink 一致检查。

随后逐项检查原生 executable、V8 环境配对、bwrap resource、MODULE.bazel.lock、native build RESULT 与原始 terminal。它要求 build normal=true、exit=0、source_pins 与当前 spec 完全相等，七 artifact 的名称/bytes/SHA 一致。终态须 exit0、output_complete/output_durable 真，cancelled/timed_out 假。

这些门全部通过后才独占创建 ADMISSION 目录，再 exec：

    /home/qian-qi/.cargo/bin/just test -p codex-state -p codex-goal-extension -p codex-agent-extension --test-threads=2

原源码把 native job 硬编码为旧 1a298977dc9-d253-3762，输出为 f49_original_scoped_tests_v1。只改 stdin 的 RESULT 路径并不能完成 V4 接线：旧 job guard 仍会拒绝；若 CARGO_TARGET_DIR 或已存在 CARGO_BIN_EXE 指向共享旧产物，后续 Cargo/fixture 也可能使用错误的位置。

## 2. V4 builder 实际提供的合同

V4 builder 使用同一个 repo，输出目录是 sibling f49_native_dependency_build_v4。它先要求：

- CARGO_TARGET_DIR 精确为 sibling f49_native_target_v1，且 builder 开始前该 target 不存在。
- 足够的预先声明磁盘空间、前一正常 terminal 原字节、固定 HEAD、MODULE lock、完整 source status/pins。
- 原 V8 两路径与环境一致，CODEX_SKIP_BWRAP_BUILD 不存在。
- 六个 build 请求共七个 bins；每个真实 Cargo 返回成功，JSON artifact 属于预定 manifest/bin 且位于私有 target。
- 如果已有 CARGO_BIN_EXE 名字或下划线 alias，必须与生成 artifact 位置一致。
- bwrap 的原 build-script cfg 必须包含 bwrap_available；resource 从实际 bwrap artifact 原字复制并核 SHA。
- 最后再次核 source gate 与之前一致。

normal RESULT 的 schema 是 f49-native-dependency-build-result-v4，包含七 artifacts、完整 source_pins、V8 pair，以及 bwrap_resource.destination。这建立了后继 launcher 可以绑定的实际字段，**不代替对实际 RESULT 和真实 job terminal 的接收**。本作者只读 builder 源，不执行六个 build，也未读取尚未提供的 V4 RESULT。

V4 源中 target 名称在 Cargo JSON 遍历时用于 target 元数据；其后的实际目录检查使用 CARGO_TARGET_DIR，未看到因这个局部重用导致后续路径类型错误。本包不改 builder。

## 3. 候选的最小变化

源为 run_f49_scoped_tests_v4_private.py，4734 B。相对原 46 行到新 54 行，两个完整 unified hunks、12 加/4 删；九个精确文本替换可以正反重建全文。

| 改动 | 目的 |
|---|---|
| execution_binding_complete 必须为 true；27 source rows、7 artifact rows | 阻止待绑定模板被误派发，并保留既定完整菜单 |
| 要求 CARGO_TARGET_DIR 等于 f49_native_target_v1 且目录存在 | 使用 V4 已建的私有 target，不触碰或回退共享 target |
| 七 artifact 和 bwrap resource 路径位于该 target | 防止只更新 RESULT 名称、实际仍绑定旧位置的普通接线错误 |
| 已存在 CARGO_BIN_EXE 名字/alias 与对应 V4 artifact 相等 | 与 builder 的既有位置合同一致；不要求添加原本不存在的 alias |
| RESULT 路径固定到 f49_native_dependency_build_v4/RESULT.json，要求 v4 schema | 不接受旧 v1 结果作为新 target 完成依据 |
| job ID 来自独立冻结的 concrete spec，仍核真实 terminal 全部原完成标记 | 不猜 V4 job ID，不降低完整/持久/退出门 |
| 输出独占创建 f49_original_scoped_tests_v4_private_target_v1 | 不复用旧输出或抹去失败；ADMISSION 记录实际 job 和 target |

其余原门及完整 just argv 保持原字。没有添加 cargo test、--all-features、--ignore、过滤单例、放宽 deadline/retry、清理 target、改权限或修改工作树的动作。原 nlink 机制保留，不能把未知 nlink 全填一。

新 helper 名称没有覆盖：pin/check 两函数仍为函数，新增 target 是固定路径，name 只作环境 alias 的循环变量。未引入 __future__。这属于文本自查，不是 Python 编译/执行成功。

## 4. just/nextest 接线核对

固定 HEAD 的根 justfile a215a76cf407ace9715bca39c20497014e7dd4dc 全文明确 working-directory=codex-rs；Unix test recipe 将相同参数交给 scripts/run-nextest.py，设 NEXTEST_PROFILE=local 及原 RUST_MIN_STACK。脚本不是 codex-rs/justfile；该错误路径的普通 Git 404 保留，随后完整取得根 justfile。

scripts/just-shell.py bb2db6ebc4312a301ee39d2793fde16289d046d8 的 Unix 分支保留参数并 exec sh。scripts/run-nextest.py 1ed63abe84267b320cbfb0123a70aac5507f4595 继承环境，不写 CARGO_TARGET_DIR。它根据原参数选择普通或 scoped metadata 路径，最终均执行 cargo nextest run --no-fail-fast；本候选不改此逻辑或过滤表达式。

基线 codex-rs/.config/nextest.toml b4d157a15341bce7a32d6a1eb7003787d3ede138 的 local 继承 default，default 为 30 秒 period、terminate-after=2、retries=1，另有已有特定 overrides。**这只是固定基线的阅读事实，不把它强行覆盖到 ROOT 现有 27 文件 postimage。** 若原 approved spec 包含已有配置改动，必须保留那个具体 postimage；不能为了本接线回退配置或更改任何 skip/timeout/retry。

环境中 CARGO_BUILD_JOBS、RUSTFLAGS、features、toolchain、V8 配对、NEXTEST/user config 等均应保持原 approved request。本包只规定 target 相关位置重绑定，不自行挑新的并行度或外层资源上限。

## 5. 具体绑定步骤与尚缺原件

ROOT 后续须正常接收并绑定：

1. V4 RESULT 的真实 bytes/SHA/Git 和其 source_pins 完整 27 行。
2. 同一实际 V4 job 原 terminal 的完整原字节、path、job_id 及身份。仍须正常 exit0、完整持久输出、未取消/未超时。
3. 七实际 artifact 的名称、真实路径、完整 bytes/SHA；使用 RESULT 原记录，不能仅把旧路径中的 target 字符串替换。
4. 实际 bwrap_resource.destination，V8 配对、MODULE lock 和当前 nlink 观察。
5. 原 scoped stdin/environment/外层 carrier 原件或 ROOT 的完整保留记录，确认除 target 位置外没有改变 Cargo/test 设置。
6. 新输出目录尚不存在。不能删除旧目录或把存在但不完整的目录视为可重用。

用这些实际字段生成独立 concrete INPUT/PROCESS，完整核原 27 路径/7 artifacts 后才将 execution_binding_complete 设 true。模板中 null 是未提供原件，不能改成猜测值或旧 job 的针。

source 的 artifact 集合比较仍保留原 name/bytes/SHA 判据；精确路径来自新 concrete INPUT，额外核其私有 target 位置及已有 alias。RESULT 与 terminal 的对应关系依赖 ROOT 正常接收同一实际作业的原件，不由单独的 job 字符串推断。

PROCESS.template 的 outer limits 保留 null，因为本作者未取得原 scoped request。它明确要求继承原限制，既不声称预算通过，也不设置新放宽值。原测试命令已经具体可审；这不是另写一个替代 gate。

## 6. 失败与验收边界

全部准入检查在创建新的 ADMISSION 之前，未绑定或身份不符会正常非零退出，不启动 just。通过后 os.execv 将进程交给原测试路径；launcher 不另写伪造的 test-success RESULT，最终成绩由原测试工具及 ROOT 的实际终态/日志给出。

私有 target 减少误用此前共享目录的接线问题，但不证明未来编译/测试必过，也不把旧 timeout/OOM/失败改成通过。若实际 nlink、artifact 缺失或配置不同，保留原失败再查原因，不删除原 gate。

本包仅正常不可变 Git 存储；未声称本地或远端新目录已经创建，未应用到 ROOT 工作树。ROOT 是唯一实际调度者。

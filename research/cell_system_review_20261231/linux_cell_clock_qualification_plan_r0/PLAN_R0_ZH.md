# Linux clock4 R1：限定 host 资格方案 R0（未激活）

## 1. 当前结论与边界

本稿为独立的 Linux host 资格计划。执行授权字段为 false，触发提交、原 run、运行环境和实际工具身份尚未绑定；不能据此启动 Rust、HIA、测试或工作流。原 ACT preparation run 53298011884 属另一固定任务，本稿不改变它。

拟测试的是四个 clock4 R1 源文件，在 Linux x86_64 GNU 上为 codex-hepta-infer-worker-host 显式打开 linux-cell-clock。七个选定 lib 测试中五个检查解析、整数转换和字段拒绝，两个读取真实 Linux 时钟域；这两个测试必须实际运行且成功，不能替换为 fixture、ignored 或 skip。普通 host lib 构建另作一项，不执行 Agentd、业务 worker、journal、owner、setns/unshare 或时钟写入。候选不申请采用权限。

这次准备已进行两次普通 Python 静态数据审计，仅读保存的 TOML/lock；Rust、构建脚本、HIA 编译、VM、应用 native、模型与样本调用均为 0。以下依赖计数不能冒称实际 Cargo metadata 或编译成功。

## 2. 精确生产父像与候选

生产父提交固定为 dcf5832b31b24b0d8463a5d5b29901f5515d0f44，根 tree 847949d1b1242a374ba4ef707adc2629b7770a42，codex-rs tree ba2c908a3895ad835326007b50756eba099f0f2f。其完整 codex tree 已读取，13,562 项且 truncated=false。

R1 capsule Git e566d91ab176200a6ed8cc41e392ddd6d75be729，47,983 B，SHA256 30d178007fd1896077dccf64419e4bb125700e0200b5b1eceacfa10db1cd5648。四个候选唯一路径与完整原文均保持不变：

| 路径（均在 codex-rs/hepta-infer-worker-host/） | 候选 Git blob | 字节 |
| --- | --- | ---: |
| Cargo.toml | c120f19a36e53201417d4562791e0e7bc532341c | 3039 |
| src/lib.rs | fa14571552ae961ee0f8d24316096096189a8743 | 12157 |
| src/linux_cell_clock.rs | 86b27c13633440e06e1ee7f92b0e098eb25c979b | 10273 |
| src/linux_cell_clock_tests.rs | 8a98c59a7fe4ea28cc47697399c96d0eb4efec2c | 3812 |

两个被修改的父文件已经从 dcf5832b 全文读取，分别为 Cargo.toml 的 5ab68056ee52cf8ad7f6e2e872c21c9e7e3a1737 和 lib.rs 的 29c0815257c00086f0da8e5a119cf3b018e73034，逐字等于 capsule 保留的旧父像。两个新增路径还须在实际隔离 checkout 中按树核验不存在；不得凭覆盖写入掩盖并发内容。最终实际触发父提交另行冻结，生产源仍明确指向此 dcf5832b，而不是把 trigger HEAD 当作源身份。任何重基必须产生新的 before/after 与完整差分。

## 3. 完整依赖审查的已知结果与剩余准入

原 201 份 workspace/path Cargo manifest 的纯 TOML fixed-point 上近似得到：152 个本地 crate、169 个外部直接包名，1750 条含本地/外部的 manifest 边，未缺本地 manifest。root dev-dependency 计入，其它库的 dev-dependency 不计；target 与 build feature context 合并，Linux target 条件已显式求值，因此这是保守源分析，不能替代 Cargo resolver。

固定 Cargo.lock 为 423,057 B / 4eb8cbb2839eca79d043e7d7b283115122a491fb25f1d13fbff915a2ff9b3b39，Git 8b4a493939cae750a871bc6e6b0ba7f5216b3a1b。全部 1534 个锁包中，从 169 个包名的所有锁版本出发、保留所有 target/feature 的锁边，得到 1091 包与 3809 边的上近似；没有名含 v8、deno 或 hia-native 的可达包。这一算法故意不把版本/target 上近似当精确解析。

上述 200 份其它 manifest、两个 host 父件、锁、AGENTS、rust-toolchain 和 justfile 均从新 dcf5832b 再次全文读回且与原审计输入一致，故旧静态结果可以通过逐字输入等价关联到新生产父像。又核对完整 codex tree，额外读取了 24 份 manifest：其中包括实际 patch 的第三方原件和三个不参与本目标的 fuzz 包。全部 225 份树内 Cargo.toml 的来源有明确清单；旧 201 计数仍保留其原范围，不能偷偷改成 225 的已执行 fixed-point 结果。

源码层 HIA 细节必须分开：
- codex-utils-hia-native 的 optional dependency 在该 root feature 闭包中没有启用；host 的 hia-native、gaussian-pairwise-worker 均不选择。
- 九个可达普通 crate 的 build.rs 会编译/引用 hia/cargo_build.rs（apply-patch、codex-api、codex-client、execpolicy、utils/cli、utils/output-truncation、utils/stream-parser、utils/string、utils/template）。共享 link_native 第一条控制流在 CARGO_FEATURE_HIA_NATIVE 不存在时返回，发生在读取 HIA 产物或选择 B3 之前。共享 helper 精确 Git 3dd73ee702936c4ef8802aaf782bfd034b20940a，18,654 B。不能说“没有 HIA 字样”或“这些 build.rs 不会编译”；本计划证明的是该 feature-off 路径不进入 HIA 产物消费。
- 实际构建环境禁止继承伪造的 CARGO_FEATURE_*、CODEX_HIA_NATIVE_LIB_DIR、CODEX_HIA_TOOLCHAIN_JSON 和 feature 注入 RUSTFLAGS。Cargo 自身给 build-script 设置的真实特性必须由完整输出与解析图关联。
- code-mode-protocol 的 build.rs 使用锁定 protoc-bin-vendored/tonic 生成 Rust，因此仍有普通构建期子进程。已读默认/patch build scripts，没有另一个 V8 取件分支；该结论不是任意依赖源码的安全证明。
- 普通默认 lib 构建额外打开 host default→Agentd default→production-cognitive-write；这是空依赖的 feature 列表，仍须实际解析核对。这不授予运行该 owner 的权限。

正式准入必须在编译前保存实际 Rust 1.96.0 的 cargo tree 两份图（clock 与普通默认 lib）和 cargo metadata 原 JSON。metadata --no-deps 仅用于 nextest 原包装器，不能用于声称依赖闭包已审。实际选定图中出现 HIA native 特性、codex-utils-hia-native、V8/deno 包、未冻结 git source/revision 或锁变动时，停止于编译前保全；不自动补 B3、安装 V8 或改 feature。目标图可以比静态上近似更小；任何额外路径必须有原 source/lock 解释并经主审，不按名字静默忽略。

## 4. 仓库规定与工具绑定

已读父提交 AGENTS.md（Git faa57cc0db48123e1011f1eb47692cd3bbbcfc3a）：使用 just fmt、scoped just fix、just test；Cargo.toml 改动即实际执行 bazel-lock-update/check。本任务没有新 dependency，也不能省略 Bazel 锁门。新增文件由已有 BUILD.bazel 的 Rust glob 收入，文件本身没有 include_bytes!/include_str! 新 data 项；现有 Bazel crate_features 仍为空。本计划的 Bazel 项只验证锁更新/一致性，不声称 Bazel 已编译或测试 linux-cell-clock。

拟复用 ACT 已固定的工具取得入口：Rust 1.96.0（clippy/rustfmt/rust-src）、just 1.58.0、nextest 0.9.143、Bazel 9.2.0 和仓库 dotslash buildifier。不能以这些版本字符串代替实际 ELF/脚本 hash。新的运行会独立保存 resolved path/bytes/SHA、版本、kernel/target、环境、proc/ns 支持与完整工具安装输出，且不得改机器默认 Rust。Cargo 解析/编译在隔离 CARGO_HOME/TARGET_DIR 下进行；网络只在有界获取步骤开放，后续 --locked --offline。Bazel lock 使用原仓库 wrapper 与显式缓存目录，禁止借用未绑定 credential/remote key；无 key 时原 wrapper 已有 local 模式。

## 5. 顺序与精确测试

完整顺序先准备再测试，不在 fix/fmt 之前运行七例：
1. create-only 隔离 checkout，完整源清单、父像/新增路径、四候选逐字覆盖；记录所有前像。
2. 新实际环境/工具、Linux /proc namespace 路径与读权限、空间、Cargo 解析图准入。任何缺支持都是失败，不能把两真实测试 skip。
3. scoped just fix，保留真实 stdout/stderr、源/锁变化。随后 just fmt --base <生产父>，实际 bazel-lock-update、just fmt --check --base <生产父>、bazel-lock-check。
4. 冻结实际末态完整 source inventory、四候选和全部 Cargo/MODULE 锁差分。仅四指定路径与明确锁文件可变；其他变动保全并拒绝。不声称格式前原字节已经通过。语义变动或依赖闭包变动必须停下来给主审；普通格式变化也须在最终报告逐字公开。
5. 普通默认 host lib 构建一次（无 clock、无 HIA feature）；再 clock-feature scoped clippy；nextest list 一次。list 本身会实际编译，不能列为 compile=0。
6. list 精确核七个全名/同一 lib binary；只用 just test 原入口一次，--retries 0、--test-threads 1、--success-output immediate、--failure-output immediate。其它已存测试被 filter 排除，不称执行或新通过。七个选中例必须没有 ignored/skip/retry。
7. 完整测试 ELF、普通库实际 rlib/rmeta、build scripts/编译输出摘要、全源 before/after、JUnit/list、原进程层状态与工具链身份一起封闭。完成后不再 fmt/fix 或重跑测试。
8. 原单次的保存件 reader 只读核对原授权/原 run/原 job、终态、七测试、源码/锁、全产物 SHA/CRC，并对完整 buffer/metadata 作相应结构校验；不调用新测试。

精确名单见 EXPECTED_TESTS_R0.json；成功计数只能为 7=5纯字段+2真实 OS。fixture、观测时钟调用数未单独 instrument，不根据代码路径推成实测 syscall 次数。七例成功不证明全 host lib、旧 49/19、业务 clock source 或跨 task owner 已集成。

## 6. 时钟语义与受控环境前提

ClockId::Boottime 按纳秒→微秒整数截断；只接受正且可表示的 u64，允许同一微秒重复，不伪造严格递增。64B domain 绑定 boot UUID、namespace dev/ino、monotonic 与 boottime offsets 的完整7字段；每个实际 sample 持锁并在读时钟前后观察 domain。真实测试不写时钟、不调用 setns/unshare，也不依赖 VM 模拟时钟。

相同 before/after domain 并不排除宿主特权者在中间 A→B→A；资格依赖明确的受控 host 前提：被观察线程在一次操作内不发生特权 namespace/offset 重配置。这不能升级成对敌对宿主的真实性证明。观测串也不是 owner authority，observe_matching 只核对应字段。当前新clock没有业务采用写入。

## 7. 拟定资源与完整原件

此处是待主审的 clock 独立限额，不能沿用或改写 ACT：
- GitHub Ubuntu 24.04 x86_64；整体 job 240 min，service 7200 s，worker 7185 s，controller 7250 s。cgroup 12 GiB、CPUQuota 200%、TasksMax 4096；Rust jobs=2，nextest threads=1。
- 运行前真实空闲至少60 GiB；运行中保留至少8 GiB；working source 4 GiB、target 48 GiB、Cargo cache6 GiB、Bazel cache4 GiB，均独立计量。
- 每次原测试 ELF 最大1 GiB。全部被选生产产物 raw+manifest≤2 GiB；产物 ZIP≤2 GiB+16 MiB；全部 evidence≤3 GiB+16 MiB。这是一份新候选预算，不是假设压缩率。旧 ACT 256/512 MiB不能用于接收本 ELF；旧 478 MB worker只说明旧上限不足风险，不能预言本次大小。
- 每个 stdout/stderr≤32 MiB、合计≤256 MiB；git tree清单显式16 MiB，默认控制响应4 MiB不全局放宽；完整source inventory最多32 MiB（新范围显式声明）。
- 有界流式保管，先原文件完整哈希/身份和fsync，再封闭archive全成员；禁止截断ELF、仅收摘要或按压缩率把超限原件算合格。失败也保留已完成原件，受原剩余时间/空间约束。
- 末尾保管预留240 s；每阶段 cap取原阶段上限与全局剩余量较小者。未知仅调和原 key/run，0自动retry。

阶段 wall 候选上限：环境/图各300 s，scoped fix2400 s，fmt600 s，Bazel update900 s、check300 s，普通 lib1800 s，clippy1800 s，nextest list1800 s，七test600 s，saved-reader180 s。阶段总和不构成额外时间授权，全部受全局门限制。全部失败、timeout、partial/oversize 情况按实际原件报告。

## 8. 监督复用与最终激活前剩余件

复用 ACT retained_service 的 original InvocationID/ExecMainPID + held cgroup + original pidfd，复用 held_commands 的 WNOWAIT/完整原组扫描/最后reap；失败清理使用共享E，成功接受谓词不放宽。A/B/C/D修订保留：完整 source tree16MiB、已闭合custody而非ZIP.exists、SIGALRM/SIGXCPU解除阻塞、保存后wall门。clock只新增数据绑定/phase graph/测试与产物 reader，不写第三套控制器。最终复制时将逐函数比对字节并列出必要限额/路径参数差，不先声称整份控制已 byte-identical。

尚待交付并由主审闭合：精确控制源全文、待激活workflow与manifest、实际下载工具pin/readonly probe、所有 stage argv 的原工具 help 核对、实际 runtime/trigger parent/run唯一身份、source tree父像最终比对、archive reader机械检查。当前 BINDING_DRAFT 的 execution_enabled=false、trigger/run/environment=null；它必须在任何安装、compile、test之前拒绝。不能靠把这个布尔值翻成 true 来绕过缺失字段。

本稿完成的只是可复核源审与方案；尚无 clock Rust/测试/生产采用成功。
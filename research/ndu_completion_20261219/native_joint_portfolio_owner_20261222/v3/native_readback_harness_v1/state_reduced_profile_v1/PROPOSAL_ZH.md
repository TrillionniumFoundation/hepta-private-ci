# state-id 构建：缩小 dev 产物的固定候选（revision 02）
## 1. 实际失败与本轮范围
原请求 H1a2a5e2b4ac-d253-1779e 已 exit1、完整持久、terminal confirmed、273/0 双 EOF；不会重放。
RESULT 18365B，SHA 5f8c45ba52f69b64e23c311674a2a459467004644b448d993d07deadbfca3819。
Cargo 在 215.39932331210002 秒收到 SIGTERM，原 stop_reason 为 SAMPLED_STORAGE_STOP；整阶段 217.22506131208502 秒。
最后完成样本是 6445828436 bytes、68701 files、13627 directories；这是原失败前采样，不是终止后目录清单。
原产物树、490 行 stderr、所有命令与 RESULT 保留。原 RESULT 没有 native_after、locks_after 或可准入 binary。
本稿只冻结 profile、来源捕获模块和后继控制接线条件。没有运行该模块、Cargo metadata、编译、Native、旧测试或新全树诊断。

## 2. 最小候选
固定三个实际子进程环境值：
- CARGO_PROFILE_DEV_DEBUG=0
- CARGO_PROFILE_DEV_INCREMENTAL=false
- CARGO_INCREMENTAL=0
仍调用 cargo build --locked --offline --manifest-path <原字节的外部 state Cargo.toml> --bin hepta-native-state-id-readback-reference -j 2。
不增加 --release、--features、--no-default-features、--config，也不修改任何依赖或 Native 源。
debug 控制调试信息，和 debug-assertions 是不同设置；本候选不把关闭调试信息写成关闭断言。
关闭 incremental 不保留增量缓存。非增量构建的默认 codegen-units 也可能随之变化，不能宣称所有底层编译选项与旧运行相同。
这是减少磁盘产物的合理候选，不是保证能在 6 GiB 内完成的上界证明。真实费用与是否通过仍由一次后续授权运行判定。

## 3. 为什么没有采用 feature 剪裁
实际 hepta-agentd/Cargo.toml 的 default 只包含 production-cognitive-write，该 feature 定义为空数组。
app-server、app-server-client、protocol、network 等大量依赖是普通非 optional 依赖。
joint_portfolio 模块及其公开再导出在 lib.rs 中无对应 feature 条件。
因此，仅在外部依赖声明添加 default-features=false 无法据此证明删除这些依赖，还会改变 Host 产品 feature 配置。
保持原 feature 集合是本候选的明确决定。直接 include!/复制 joint_portfolio 实现不能冒充原 crate 的实际公开构造器。

## 4. 旧 profile 的事实与未知
已核外部 state Cargo.toml（5282B/a5a0b57f…）有自己的 workspace，且无 profile 段。
Native workspace 有 dev.debug=limited 和自定义 dev-small，但 Cargo 官方文档说明依赖 workspace 的 profile 不成为外部根 workspace 的 profile。
旧实际命令仅保留已设置的环境 overrides，没有记录全部继承的 CARGO_PROFILE_* 或祖先配置文件。
所以不能把旧实际 debug=full、incremental=true 或 codegen-units=256 当作已观测事实；它们至多是没有其它覆盖时的文档默认。
core 的旧二进制与 6 个实际通过案例保持原身份，新 state profile 不能沿用它们证明新二进制字值或浮点误差。

## 5. 全部实际 profile 环境与来源如何保留
新模块 capture 读取调用方提供的实际 parent_environment，记录全部 CARGO_PROFILE_*、CARGO_INCREMENTAL、RUSTFLAGS、CARGO_ENCODED_RUSTFLAGS、CARGO_BUILD_RUSTFLAGS 与 CARGO_TARGET_*_RUSTFLAGS，再施加固定三项。
RUSTFLAGS 与 CARGO_ENCODED_RUSTFLAGS 沿用已发表 v6 helper 的显式空值覆盖，必须核对 base_overrides 确是这两个固定空值；原继承值仍完整私有记录，不悄悄抹掉历史。
其余未冻结的相关环境键一律拒绝；公共投影只公开固定空值和键名，不暴露原继承内容。
每个实际有效键标明来自固定 PROFILE.json、已发表 v6 helper 的显式空值、base overrides 或继承进程环境。无法反推 shell/启动文件的上游来源时明确 unknown。
必须在物理 Cargo 启动前保存完整私有 snapshot，包含父环境、effective overrides、argv、cwd、Cargo home、每个配置候选的身份、profile 表及异常。
公共投影只公开固定三值、键名和文件身份，不泄露未知继承字符串或其它配置内容。
实际 bp.command 应消费同一份 effective_overrides；紧邻启动及结束时核对父 profile 环境未变，命令记录与 snapshot 一致。
从实际 cwd 到 / 的各级 .cargo/config 与 .cargo/config.toml，以及实际 CARGO_HOME 的两个配置名，都在固定候选集合里逐个核读。
两种名称均保留；本最小准入对任何非空 profile 表、未冻结相关环境、[build] 或 [target] 的 rustflags、[env] 对上述全部相关键的注入或 include 一律拒绝，而非猜测合并结果。
即使配置中的 rustflags 为空也留为未冻结来源并拒绝；不把三个 profile 值单独当作所有实际编译 flags 已确定。
include 的递归闭包在本稿未实现，因此出现它时来源不完整、不得启动 Cargo。
这既不重建旧环境，也不声称 profile 模块是完整 Cargo 配置解释器。
配置限 64 候选、单件 65536 bytes、总 1 MiB；环境限 256 键/65536 bytes；超限留拒绝事实。全部费用纳入原阶段截止时间。
未来控制器还须对根 manifest、配置集合及环境做启动前后读回；共享祖先文件没有原子全局快照保证，变化必须拒绝。
本次仅 AST/字节审阅；并未获取未来运行的实际 snapshot，也未宣称上述拒绝分支已实测。

## 6. 新工作目录与旧失败产物
旧 v6 execution_v1 的最后完成样本已经超过 6 GiB；在原根另建 target 不能绕开原 Guard 的全根计数。
旧失败产物不删除、不清理、不续建。因此需要独立新执行根，而非对旧目录换一个 key 继续。
建议根为 ndu-native-state-reduced-profile-282018167c22-v1/execution_v1；该目录目前不应创建。
只复制原已 pin 的 2511 个 cache archive/index/Git 源文件（411184266 bytes）、47 份已冻结 harness 原件及两份已准入外部锁。
不复制原 registry/src、Git checkouts、core_target 或失败 state_id_target；后续 Cargo 可在新根依据固定离线 archive 展开。
两份实际 metadata 锁与旧 core 实际读回仍作为只读前提引用；它们不变成新执行目录的已运行 metadata。
原 cache 复制函数可按显式 root 复用；新控制器必须将 prerequisite_result_root 与 writable_work_root 分开，不能误读新根不存在的旧 RESULT。
物化阶段只做有界字节复制/身份验证，不执行 Cargo；新构建自行以 --locked --offline 核验已准入锁。
这些接线尚未实现为可执行控制器，本稿不给可启动的新 REQUEST，也不创建 AUTH。

## 7. 预算作用域
新 build 仍是 H900s、4GiB、CPU200；程序890s、Cargo885s、-j2，原 command/stage 最终 deadline 门均保留。
新根仍使用采样 6GiB 停止、8GiB 终态准入、88000 files/50000 directories；不是硬磁盘 quota，也不保证任一依赖构建能完成。
若允许新物化阶段，其预算拟复用原 H90s/程序80s/512MiB/CPU100。
旧失败约6.45GB和其它历史根继续占磁盘；它们不能从总资源账本消失。
这里的 6/8GiB 是每个新独占工作根的原约束，不是全部历史根合计上界。若要求历史+新运行合计也不超过8GiB，当前证据不能证明可行，不能以新根名称掩盖这一点。
本稿不请求增加任何单次 RAM/CPU/时间/新根容量上限，也不声称累计磁盘占用未增加。

## 8. 后继实际准入还缺哪些接线
先实现、独审和发布独立控制器，绑定本 PROFILE、全部源 SHA、cache pin、旧三 metadata 实际 H/RESULT 与 core6 实际 H/RESULT。
物化成功必须有真实 H0、三终态、双 EOF、完整 RESULT 与 source/lock/profile 来源记录，才能创建新 build AUTH。
新 build 成功必须保留真实 binary 身份、全命令、前后 Native/locks/profile 读回和最终 deadline；未知或失败停链，原 key 不重放。
新 seal 与六案例 readback 仍分别需要父级准入；旧 Rust tests 永不被此 profile 自动放行。
通过范围仍是 state/action ID 与真实 Host 构造器互操作。full joint graph 求值、Native 数值误差、selector 全局最优和真实 backend 均另计。

## 9. 来源
项目事实见 SOURCE_BINDINGS.json，分别绑定原实际失败、外部 Cargo.toml、原 Native Cargo.toml/agentd 源与旧控制器。
Cargo 的根 workspace profile、debug/incremental 语义及覆盖规则核于官方 Profiles 页面；配置发现与 include/环境来源核于官方 Configuration 页面。
- https://doc.rust-lang.org/cargo/reference/profiles.html
- https://doc.rust-lang.org/cargo/reference/config.html
官方网页为当前文档；未据它反填旧 Cargo 的实际 flags。工具链仍固定现有 1.96.0 字节。

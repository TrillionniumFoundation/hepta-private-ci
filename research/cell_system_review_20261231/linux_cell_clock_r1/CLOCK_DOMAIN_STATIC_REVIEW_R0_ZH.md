# Linux Cell clock R0：限定独立源码审阅

## 结论与执行范围

完整审阅四份候选源码、两份父源码及两份精确接线差异；逐份恢复原 SHA256，并将六份原字节创建为 Git blob、全文读回相等。所审代码没有被修改。本次没有运行 Rust、七个候选测试、时钟候选、worker、HIA 或 native。

在明确的受控 host 前提下，未发现本次窄范围内必须修改的类型、API 或时钟采样算法错误。仍有一项明确仓库源码规则缺项：新测试没有导入 `pretty_assertions::assert_eq`。新的 `rustix/time` feature 还须经过原 AGENTS 要求的 Bazel lock 更新/核对门。父代理已接收这两项，本报告不提前声称修订或资格通过。

原始身份以 `ORIGINAL_SIX_SOURCE_RECOVERY_INDEX_R0.json` 为准；父提交为 `f9357e12607725ac29e957b7dc683a20b9009025`。本报告只覆盖原 R0 字节，不覆盖后续 pretty_assertions 或合同修订。

## 1. 实际 Rust 接口

固定工作区锁中，本调用方实际使用 rustix 1.1.6，registry checksum 为 `e5e76742e5294153d4dde1207dbec5bdd81eef6fabdc0d2118babadabfd858aa`。工作区的 1.1.4 版本声明是兼容要求，不能据此将实际依赖写成 1.1.4；锁中另一个 0.38.44 版本也不应混入本调用方的接口判断。

已直接核对 rustix v1.1.6 的 `ClockId::Boottime`、返回 `Timespec` 的 `clock_gettime`、接受 `AsFd` 的 `fstatfs` 以及 `PROC_SUPER_MAGIC` 类型；它们与候选调用相符。原 `CellGaussianHostClockV1` 要求 `Send + Sync`，方法返回 `Result<u64, CellExecutionError>`。候选保存 `File`、普通值域和 `Mutex<Option<u64>>`，没有新增 unsafe。原错误类型支持测试使用的错误转换与比较。以上是静态类型/API 审阅，实际 Rust 类型检查仍未运行。

精确主来源：
- 工作区锁及调用方原接口：上述固定生产提交的 `codex-rs/Cargo.lock`、`hepta-neuron/src/cell_gaussian_worker_port.rs`、`cell_types.rs`、`cell_journal.rs`。
- rustix 固定标签：https://github.com/bytecodealliance/rustix/tree/v1.1.6/src/time 和 https://github.com/bytecodealliance/rustix/tree/v1.1.6/src/fs 。

## 2. 域观察与 Linux 的 children namespace 差别

Linux 的 `proc_timens_show_offsets` 读取 `time_ns_for_children`。候选要求当前线程的 `ns/time` 与 `ns/time_for_children` 的 nsfs 设备/inode 相等，因此不会把尚未进入的 unshare 子命名空间偏移误认为当前 CLOCK_BOOTTIME 的偏移。当前成员已进入的 time namespace 的 offsets 被冻结。候选读完偏移后再次检查两种 namespace 身份。

这项判断依据已全文读取的固定内核源，而非在缺失该 proc 入口的本地环境中模拟成功：
https://android.googlesource.com/kernel/common.git/+/4664fb427c8fd0080f40109f5e2b2090a6fb0c84/kernel/time/namespace.c

持有原 namespace 文件描述符有助于保持被观察对象的生命周期；域检查还覆盖 boot ID、namespace 设备/inode 与 monotonic/boottime 两组 offsets。普通文件被 procfs/nsfs 类型检查拒绝。读取有 64/4096 字节上限，proc 普通文件的末级符号链接被 O_NOFOLLOW 拒绝；namespace 链接则是代码明确接受且随后核 nsfs 的内核入口。

## 3. 受控 host 前提，不能从两次相等推出任意无重入

`sample_micros` 在同一 mutex 内执行域前检查、原 CLOCK_BOOTTIME 采样、域后检查以及本实例最后时间比较。它拒绝可见域变化和时间倒退，允许相等微秒，不通过加一制造严格进度。

但前后域均为 A，并不能单独证明采样时从未短暂处于 B。合同必须明确：受控 host 不在同一采样线程通过信号处理器、FFI 或其他可重入路线完成 A→B→A namespace 变更。内核对 time namespace setns 的 single-threaded 条件限制了普通并发切换；这不是任意 host 代码的不可变性证明。候选本身不调用 setns/unshare，也不为越权变更提供接口。

多个观察器在同一未变 boot/time 域上可比较 CLOCK_BOOTTIME 数值；它们各自的 mutex 只保证各实例采样顺序，不能赋予业务 owner 许可或全局提交排序。

## 4. 字节与整数边界

HPTACB01 恰为 64 字节：8 字节 magic、16 字节 boot ID、两个 u64 namespace 字、monotonic i64/u32、boottime i64/u32。所有整数都显式以大端序编码。建议合同明确端序，避免将这份域记录与其他小端数值 ABI 混用。

时间换算先检查纳秒范围，再以 checked_mul/checked_add 转成 u64 微秒，保留向下取整语义。负秒、非法纳秒、溢出以及小于一微秒导致的零值均拒绝；两个真实时间样本落在同一微秒时返回同一数值。offset parser 保留负秒，拒绝重复标签、缺项、额外字段、非法纳秒和非 ASCII；boot parser 要求完整小写 UUID 与末尾换行，并拒绝全零身份。

`observe_matching` 的相等只说明当前 OS 元数据相等；调用方仍须从原已确认 owner 历史取得 expected。公开 64 字节记录不是 credential，不能补造旧 HPTAGC01 从未保存的历史时钟域。

## 5. 兼容、规则与实际测试边界

新模块仅在 Linux 且显式 `linux-cell-clock` feature 下导出；默认 profile 和原 worker 执行入口未改。已有 rustix 依赖仍通过新增 feature 开启 time；这仍是需要按原 AGENTS 执行 Bazel lock 更新及检查的依赖特性变化，不能用“没有新增 crate”代替该门。

七个 authored 测试包括字段/整数/文件系统拒绝，以及两个真实 Linux proc 时钟观察用例。所有七个在本次独审中均未执行。父代理保存的本地观察明确找不到所需 time namespace proc 入口；这既不是测试成功，也不能外推 GitHub runner 的可用性。后续资格必须记录实际运行平台和实际拒绝，不能加入隐式 fallback。

本次未改变候选、未修改 ref、未构建、未 dispatch、未发行迁移或 clock 使用授权。源码静审不等同运行、Bazel lock、恢复兼容或生产 owner 资格。

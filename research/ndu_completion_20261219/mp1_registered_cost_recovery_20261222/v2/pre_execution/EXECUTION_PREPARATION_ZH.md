# MP1 格式化 V2 与规定测试入口准备

## 已实际完成

固定仓库来源为 `c889e6e589ab25d141fd4c576f531226dda140ab`；原 V1 目录及其 manifest `2bf1c8cd…` 保持原字节。
本次只执行标准库元数据读取、创建隔离副本、Rust 格式化和文本/身份校验；没有 Cargo 编译、nextest、模型或 HIA 任务。

ROG 工具发现作业 `1a2a2efd156-d253-130c9` 实际 succeeded/0；stdout 13,733 B、stderr 0，双 EOF、complete/durable/terminal confirmed。
格式化作业 `1a2a2f0fcf5-d253-130e2` 实际 succeeded/0；stdout 253 B、stderr 0，双 EOF、complete/durable/terminal confirmed。
内部六次 rustfmt 和一次 --check 各返回 0，完整各子命令 stdout/stderr 已收回；配置上下文与 formatter 前后身份相同。
稳定 Rust 1.96.0 自带 rustfmt 1.9.0 对 `imports_granularity=Item` 发出原配置预期的 unstable-feature 警告；没有切换 nightly 或隐去警告。
直接 formatter 参数等同固定 `scripts/format.py::rust_file_command` 的 Rust 文件参数，且显式使用同一 2024 edition；这是 root 授权的隔离格式化，不声称执行过 `just fmt` 全仓入口。

## 实际工具与目录

| 工具 | 实际路径/版本 | SHA256 |
|---|---|---|
| rustfmt | /home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/bin/rustfmt；1.9.0-stable | 342c3d56e8958da0b108108a39e37ceac64ebdd42e6eefafa237d219e5b7eb0c |
| rustc | 同 toolchain/bin/rustc；1.96.0 | ba4b837efb6612dfa8d941c5a72b8a50d1d03a0f36216743b173949aa8d9eb75 |
| cargo | 同 toolchain/bin/cargo；1.96.0 | f30f9fd1b1d0b8fd10dc33219eb4cd4bec3543f40e434ac71f5a03fd0359063f |
| just | /home/qian-qi/.cargo/bin/just；1.58.0 | 5d485f1a76988050b71bcf9a3b285e41ad4fcecf7a0fb630892eb8135d1e1e04 |
| Python | /usr/bin/python3→/usr/bin/python3.14；3.14.4 | 52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41 |

ROG 新格式化树为 `/home/qian-qi/.cache/ndu-mp1-cost-recovery-282018167c22-v2/source`。
该树只含十二个格式化输入/上下文文件，**不是可运行完整 crate 的 checkout**；没有替代 Digest32 或伪造 Cargo 依赖。
其 `formatting/` 保存每命令原始输出、BEFORE、RESULT；根目录 FORMAT_MANIFEST 为完整原件索引。
同一 owned 根下预留 `test_checkout` 和 `target_v2` 为后续完整源/隔离构建目录；二者目前未建立。
发现时 /home/qian-qi/.cache 可用 311,024,103,424 B，是当时快照，不是未来资源保证。

## AGENTS、真实 recipe 与测试作用域

已全文读取固定根 AGENTS、justfile、scripts/just-shell.py、scripts/run-nextest.py、scripts/format.py，以及 Rust/nextest/Cargo 配置。
AGENTS 要求 `just test -p <crate>`，禁止用直接 `cargo test` 替代。根 justfile 设 cwd=`codex-rs`、`RUST_MIN_STACK=8388608`、`NEXTEST_PROFILE=local`。
Unix 测试真实调用链为：just → Python just-shell.py → sh -cu → Python run-nextest.py → cargo nextest run --no-fail-fast。
对于本包无图过滤器的 -p 请求，包装器先运行 cargo metadata --no-deps --format-version=1，并把结果传给 nextest；无法使用该优化时会保留完整 metadata 路径。
它没有删除依赖、targets 或 features；不能把“metadata 无 deps”解释成“测试编译不带 deps”。

固定包实际有 lib、五个自动 bin（含 ndu-modality-portfolio）和三个 integration 源 target。MP1 原六例加新增十一例位于该 binary；`just test -p codex-hepta-ndu` 还覆盖该包的其余测试。
未实际编译/枚举测试，不能给完整包 observed 测试总数。lib 的 doctest=false，nextest 亦不构成 doc-test 验证。
原 local profile 继承 default 的 retries=1、slow-timeout=30 s×2。一次真实 just 请求内的配置重试必须保留，不改成首例失败即退出，也不隐去失败后重试。
根未来实际执行应保存 nextest 的逐尝试记录、exit、junit 以及外层 H terminal/双流；超时或缺依赖不能写成测试通过。

## 当前确定缺项与范围

在实际 PATH 搜索、/home/qian-qi/.cargo/bin、/usr/bin、/usr/local/bin 均未发现 cargo-nextest；没有扫描其他用户目录，不外推为整台机器绝无该二进制。
仅 .cargo/{registry/cache,registry/src,git} 目录存在已被观察；尚未核每个测试依赖是否缓存，未声称离线构建可行。
没有完整隔离 checkout。常见的三个已声明候选仓库根不在该位置，不据此声称 ROG 没有其他仓库。
本轮没有安装、下载 crates/toolchain、运行 cargo metadata、写 Git refs/index 或触碰其他工作树。

固定 Cargo.lock 为 419,921 B，SHA256 `71937635d074a715049bac1a4bbbfd042423414f91c2652e0d758849739dd756`。
标准库静态解析得到 codex-hepta-ndu 的保守 lock 依赖闭包 189 项：181 registry、1 Git、7 无 source 字段。
该表含 lock 中的跨 target/dev/optional 依赖，不冒称已解析的 Linux 构建图；无 source 的 getrandom 等本地 patch 也须随原完整树保留。
记录及 checksum 在 `preparation/CARGO_LOCK_CONSERVATIVE_CLOSURE.json`，原完整 Cargo.lock 同时保存。

## 根发布后的精确执行准备

TEST_REQUEST_DRAFT.json 保持规定 just test recipe；仅追加包装器明确传递的 --locked --offline，禁止本次测试静默更新 lock 或联网补依赖。
该请求现为 **不可提交的 draft**：必须先发布六个最终 Rust 文件，核实际 publication/tree/字节；提供完整隔离源树；发现或经另行批准准备 pinned cargo-nextest；确认原依赖可用、实际 user nextest 配置/环境与 toolchain 身份，并复核空间/负载。
完整源必须来自固定发布树，保留全部 workspace manifests、本地 patch、原 contracts/types/真实 Digest32；不能用只有十二文件的格式化树运行。
如依赖仍缺失，保存真实缺项后由根决定明确准备步骤；不自动更换 runner、不将 --offline 失败改称代码失败或通过。
建议请求外层 1800 s、8 GiB、200% CPU、nice10；这是供根审阅的新测试资源方案，尚未使用。CARGO_TARGET_DIR 只能为新的 owned target_v2。
精确源码与环境具备后根再提交唯一请求；结果未知观察原 job，不换 key 重跑。

## 格式/编码和小批次

六候选最多 358 行；STAGE_A 为 375 实质增删行，STAGE_B 为 480，顺序精确重建最终六文件，均小于 500。
A 先放运行逻辑/TSV调用点，B 再接测试声明/文件；未声称任一中间版已编译。
Config.q_index 是 u32；session/version/cost 是 u64；count/max_refinements 是 u16。Committed plan.len() 为 usize，但原构造门先限制≤2后写单个 u8，未做原生 usize 字节序列化。
这次格式器的成功不提供跨架构执行、真实 backend、持久化/反回滚或四模态生成结论。

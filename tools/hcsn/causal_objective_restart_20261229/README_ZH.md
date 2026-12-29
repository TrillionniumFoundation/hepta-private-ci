# ObjectiveStart 同代宿主重建与认证重试

固定 `TrillionniumFoundation/hepta-private-ci@f564ad396e3142fa306b6a40305c6c24b33f539d` 的 robust 分支。实验复现了**重新提交原签请求后恢复一次交接**。没有原件时，重建的宿主保留已有记录并等待。测试没有恢复七个所有者的全部输入，没有启动运行，也没有赋予生产权限。

## 结果

Linux，Rust 与 Cargo 1.96.0，离线锁定依赖。首次执行同一过滤器的 4 项测试全部通过，395 项未运行。其中 3 项是现有测试，1 项为新增测试。随后单独调用 Cargo 运行新增测试 3 次，每次使用新的临时夹具，全部通过。首次调用耗时 90.01 秒，包含复用本地构建缓存后的编译和 11.97 秒测试。单项复跑调用分别耗时 3.32、3.31、4.07 秒。这些重复用于检查稳定性，不能作为独立场景计数。

| 阶段 | Rust 断言直接核对的结果 |
|---|---|
| 首次请求 | 经本地控制套接字、真实测试签名和 AuthBus 校验。记录落盘，提供方只收到一次交接，原件等于从该请求解码的对象，权限为 `DENY_ALL`。观察提供方按上游约定返回 `NOT_READY`，运行状态为空。 |
| 释放宿主 | 取消控制服务并等待退出，原 `AgentdState`、`ObjectiveRuntimeHost`、输入观察者和提供方的弱引用都无法升级，旧套接字已移除。 |
| 重建与协调 | 重开原有认知存储、信任及回放检查点、同一日志。新状态的准入代次匹配、规范交接已配置，认证与任务时限都未过期。`reconcile` 返回成功，观察和运行均为空，提供方收到 0 次交接。 |
| 两项反例 | 改变请求中的运行体摘要并保留旧签名，得到签名错误。使用夹具同一测试密钥正确签署上述变体，得到同序号已消费错误。这也验证了重建后回放边界有效。两次操作后仍无观察、无运行、无交接。 |
| 原件重试 | 发送最初签过名的完整请求，新提供方恰好收到一次交接，处置为 `IdempotentReplay`。只允许处置变化和校验时间不回退，记录、原件、配置、其余上下文和发布对象逐字段相等。观察记录及链摘要匹配，`DENY_ALL` 和 `NOT_READY` 保持，运行状态为空。 |

在重建协调后、两次变体请求后及精确重试后，逐字节比较 `objective-run-start-v1/journal.bin` 与首次交接结束时非空的日志，均相等。未发布签名请求、临时身份材料、认证检查点、日志或本机路径。

## 覆盖范围

所有源路径相对于 `codex-rs/hepta-agentd/src/`。原有 `objective_canonical_input_tests.rs` 第 159 行起的同进程重试仍使用旧宿主。补丁只在其末尾追加 192 行，复用第 48 行的观察提供方、`objective_input_tests.rs` 第 121、175、209 行的造例、签署和绑定助手。绑定助手两次均写入相同的测试配置字节，然后打开同一日志。生产模块、Cargo 清单和锁文件均未改动。

`objective_runtime.rs` 第 85 行起重开日志并重建序号，112 行起的协调流程在需要规范交接时等待原件。157 行起重新验证整个请求，588 行起检查已消费的序号与原认证记录，618 行起校验记录是否仍符合当前信任。`state.rs` 第 629、649 行的准入代次与组合检查排除了宿主尚未就绪的情形。该用例未在运行时插桩统计各内部条件分支。

这里的重建发生在**同一个 Rust 测试进程、相同的临时注册信息与代次**。复用上游开发夹具的注册表句柄、测试密钥、信任文件、回放检查点和同一目录。签名请求及对照值由测试调用者保留，重建助手不接收它们。没有模拟断电、进程异常终止、跨代切换、超时后恢复、真实服务或用户流量。对于只剩摘要、客户端原件遗失或过期的情形，本结果未提供恢复方案。仍须由有权持有原件的一方合法交付，且满足其他所有者的就绪及授权条件。

## 复核

`TEST.json` 含命令参数、工具版本、四次标准输出和摘要。编译诊断含本机路径，仅留 SHA-256。编译有上游未使用项警告。`verify.py` 通过固定文件摘要、补丁形态、过滤器和回执检查一致性，不运行 Rust。传 `--tree` 时另核对整棵 `codex-rs`、模块清单和变更前后测试文件。该检查不能替代重新执行测试，也不提供独立签名背书。

| 对象 | Git 标识 |
|---|---|
| 原始 `codex-rs` 树，10,633 个文件 | `ab87d5f02570dba8c1ce3901ff7e3648a93699dc` |
| 测试副本的 `codex-rs` 树，10,633 个文件 | `e839e9ec93434fce26f6dbddacd36e6d195d34c8` |
| 树外编译输入 `docs/modules/MODULES.json` | `e4a5965a06b0af917130bd929158e714684a91bc` |
| 原测试文件 | `a9de4e281dfc070a5648287fa3f348484b629791` |
| 追加后的测试文件 | `dd05e5858f1a52cd8e91394599edfcd9a6fe8a3f` |

实测两个目录均通过整树校验，补丁正向、反向 `git apply --check --whitespace=error-all` 均通过。另在临时副本把弱引用断言取反或把首次单项回执改为失败，分别触发 `test body` 和 `output` 拒绝。

在有已审阅的固定源码、完整离线依赖缓存和 Rust 1.96.0 的 Linux 环境，可从证据包目录复现。将 `REPLICA` 指向独立、干净、可写的 robust 仓库副本根目录，保留符号链接和文件模式，构建输出置于副本外。只对该副本应用测试补丁。

```bash
set -eu
: "${REPLICA:?set REPLICA to an isolated, clean robust copy}"
EVIDENCE="$(pwd)"
sha256sum -c SHA256SUMS
python3 -I -B verify.py --tree "$REPLICA"
cd "$REPLICA"
git apply --check --whitespace=error-all "$EVIDENCE/restart.patch"
git apply --whitespace=error-all "$EVIDENCE/restart.patch"
python3 -I -B "$EVIDENCE/verify.py" --tree "$REPLICA"
export CARGO_NET_OFFLINE=true CARGO_INCREMENTAL=0 CARGO_BUILD_JOBS=4
export CARGO_PROFILE_TEST_DEBUG=0 CARGO_PROFILE_DEV_DEBUG=0
export CARGO_TARGET_DIR="$(mktemp -d)"
export RUSTUP_TOOLCHAIN=1.96.0
cd codex-rs
cargo test --offline --locked -p codex-hepta-agentd --lib canonical_objective_handoff_ -- --test-threads=1
for run in 1 2 3; do
  cargo test --offline --locked -p codex-hepta-agentd --lib authbus_dispatch::tests::objective_input_tests::canonical_input::canonical_objective_handoff_reopened_host_waits_for_exact_signed_retry -- --exact --test-threads=1
done
```

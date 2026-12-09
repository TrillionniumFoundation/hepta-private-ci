# 原生 fixture 短根补充：两份新设置与十文件组合

基底为 `7b19b2269f57776d464d0f5364dd601a2765ba2b`。独立 worktree 保留既有 `211dee7384275f10d68d3e6bd084ce20dde3a17a` 的八文件 fixture 修复原字节，只对另外两份测试设置作补充。没有修改主工作树、已冻结八文件候选、任何 CellSplit 候选、生产逻辑或历史证据。

本子任务只完成静态读取、源码修改及补丁重建；没有远端调用、Rust 构建/测试、格式化或新的性能实验。主线程报告的本轮 49 包首轮 `3582 run / 3574 pass / 8 fail / 28 skip` 仍保留，不能由此文件改判。其原 JUnit 由主线程另行保存。

## 交付与精确身份

| 文件 | 范围 | SHA-256 |
| --- | --- | --- |
| `incremental-two-fixtures.patch` | matrixd control 测试 + Supervisor daemon product fixture；4,501 B | `149ad91552e707e1dad9ac69ac79f1a3c16f99b7dbbdec8382039483fbab8195` |
| `source.patch` | 基于 7b19 的完整十文件；37,491 B | `baee3b9d599be4556c623ca54f2b1a4173908caab53e2bbf0c9e170e6e3a03c3` |
| 先前八文件 patch | 固定 donor 的既有修复；32,990 B | `58faf3362a9adfb0259c231a5f6a0969a7d91b51a7ba042ac7688eb7e72deb15` |

完整十文件 patch 等于先前八文件 patch 加本次两文件 delta。两种应用路线均在新临时目录从 7b19 的实际 Git blob 重建，十份结果 SHA 完全相同。`SOURCE_PROVENANCE.json` 记录每个基底/候选 blob、字节数和来源；八个旧文件仍是现成修复，本次新增只涉及：

- `codex-rs/hepta-matrixd/src/control.rs` 的 `#[cfg(test)]` 模块内，`health_tracks_real_task_state_and_owner_uds_serves_exact_identity` 的临时根设置及实际 socket 长度检查。
- `codex-rs/hepta-supervisor/tests/daemon_product.rs` 的临时根设置及实际 Supervisor socket 长度检查。

## Unavailable 能怎样从 /tmp 写入失败产生

以下行号固定对应 **未修改的 7b19**，不是把新运行的根因作唯一判定：

1. `hepta-matrixd/src/control.rs:878–886` 先在 `/tmp` 创建 `hmx-control-*` fixture，然后调用 `state(&temp, fake).await?`。此时尚未调用 `MatrixdControlServer::bind`。
2. 同文件 `:672–678` 的 `state` 立即调用 `MatrixDurableStore::open`。`layout`（`:632–638`）将目录映射到 `<temp>/fleet/agents/<agent-id>/matrix`；并未把 SQLite 文件放到普通进程的独立 `TMPDIR`。
3. `hepta-matrix-store/src/store.rs:117–147` 进入 `open_root`，先 `create_private_directory`，再打开 `matrix_1.sqlite3` 和运行真实 migrations。
4. 同文件 `:4233–4246` 的 `unavailable(_error)` 将任意传入错误丢弃细节，返回 `MatrixDurableError::Unavailable`。目录创建、canonicalize、权限设置错误都经过这个映射；如果这些操作返回 OS 122，调用者得到的就是裸 `Unavailable`。
5. SQLite pool 打开错误同样经过 `map_err(unavailable)`；migration 的任何错误直接返回同一枚举；metadata insert 与后续验证也可返回它。`state/src/sqlite.rs:299–311` 仍配置真实 WAL、FULL 同步、创建数据库、外键与既有 busy timeout，没有被本补丁改动。SQLite 在不可写/受配额限制的根上失败，也会沿这条链归并为 `Unavailable`。

该测试后面的 Health 方法只读取 connection state（`control.rs:218`），UDS bind/run 的错误是 `MatrixdControlError`，没有新增读取或绕过 durable store 的路径。原来的裸 `Unavailable` 与 **bind 前 durable-store 初始化失败**相符，源码也能明确解释为什么 `/tmp` 的文件系统错误会失去原 errno。

但原错误类型已经丢弃底层细节，不能据此区分 mkdir、SQLite connect、migration 或 metadata 操作，更不能单独证明本次唯一根因就是 quota。主线程的新短根原生运行将验证候选实际效果；本子任务没有执行另一个镜像 SQLite 实现来替代原 store。

## 目录选择和行为保持

两处沿用 `HEPTA_TEST_SOCKET_TMPDIR`：显式值必须是绝对路径；缺失时保留原 `/tmp` 选择。路径先 canonicalize 并确认实际是目录，再由原 `tempfile::Builder::tempdir_in` 创建真实 fixture；不存在、错误类型或无法创建时直接失败，不回退、不跳过。

matrixd 的原测试包含 Windows peer-identity 拒绝分支，因此只要求**显式 override** 在平台意义上为绝对路径；原默认 `/tmp` 先由平台 canonicalize。这样没有用 Unix 的绝对路径假设提前废弃原 Windows 分支。Supervisor 文件本来就是 `#![cfg(unix)]`。两处检查实际传给 listener 的规范化 socket 路径长度小于 104，保留终止符空间。

静态逐字对照确认：

- matrixd 的整个生产前缀（直到 `#[cfg(test)] mod tests`）不变，SHA `4d3afc4d00e0bdae4619b63de318058d6776540248d150c4e5a7d8f864784824`。
- matrixd 从 `let cancel = CancellationToken::new();` 至文件末尾完全不变：原 bind、真实 UDS request/response、Windows 拒绝、Degraded→Ready→Fenced 断言、取消和 join 均保留。
- daemon test 从 `let workspace = root.join("workspace");` 至文件末尾完全不变：实际 `hepta-supervisord` 二进制、单实例、0600 检查、错误 frame、超长 frame、杀死/重启、epoch 改变、roster、SIGTERM、所有 deadline 和 cleanup 均保留。
- 原 Nextest 配置与先前八文件候选一致；本次没有新增 timeout、retry、ignore 或并发配置，也没有新增镜像实现测试。

这份十文件补丁不构建缺失的 `codex` executable，也不把缺少 CLI 改成成功。对应 worker-host 原失败需要主线程从同一源码构建真实 `codex-cli` 并保留源身份。本候选不包含 CellSplit 修改，后续组合运行必须另记实际全部输入。

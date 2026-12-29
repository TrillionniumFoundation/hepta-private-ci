# ObjectiveStart 跨进程冷启动与精确重试

在 Linux 上对 `TrillionniumFoundation/hepta-private-ci@f564ad396e3142fa306b6a40305c6c24b33f539d` 的 robust 版本做了 3 轮受控回归。每轮分别启动两个独立 Rust 测试宿主，**旧宿主进程退出，新宿主没有原件时等待，收到原签请求后只恢复一次提供方交接**。三轮均通过，未启动运行，未授予权限。

这项增量直接基于干净的 robust 副本。只在 `codex-rs/hepta-agentd/src/objective_canonical_input_tests.rs` 末尾追加 348 行 Linux 测试。与同进程实验可分别应用。两项测试函数均标为 `ignore`，复查时由隔离启动器显式选择控制测试，控制测试自行选择宿主测试。未修改生产代码、日志规则、签名校验、准入、权限或依赖声明。

## 观察与边界

| 时点 | 直接观察 |
|---|---|
| 客户端准备 | 使用上游开发夹具新建一套临时注册、信任、认知存储和检查点。父进程通过原有 `request` 保留测试请求，构造两个对照。释放配置用的 `AgentdState`，弱引用不可升级，目标日志尚不存在。 |
| 第一宿主 | 当前测试二进制启动新进程，重开登记表、认知存储与 AuthBus。控制接口收到已签请求，观察者与提供方均见该记录，首次交接一次，处置非重放。权限为 `DENY_ALL`，提供方按原约定返回 `NOT_READY`，运行状态为空。 |
| 退出屏障 | 父进程等待第一子进程成功退出、检查套接字已消失、保存非空日志对照，随后创建第二进程。每次比对父进程所见 PID 与宿主自身 PID，两宿主的 PID 必须不同。 |
| 第二宿主启动 | 从同一临时目录重开登记表、存储、检查点和已有日志。`admitted_generation` 为 2，规范交接已配置，原签名仍在有效期。启动协调成功，提供方和观察者均为空，运行状态为空，日志逐字节相同。 |
| 变体请求 | 父进程先提交修改了运行体摘要但保留旧签名的请求，得到签名错误。再提交夹具对改动重新签名的同序号请求，得到该序号已消费错误。提供方仍收到 0 次交接，观察及运行均为空，日志逐字节相同。 |
| 精确重试 | 父进程通过正常控制接口再发送原先保留的同一请求对象。第二宿主只交接 1 次且处置为 `IdempotentReplay`。返回 `NOT_READY`，仍为 `DENY_ALL`，运行状态为空。第二宿主退出后日志仍逐字节相同。 |
| 清理 | Rust 显式关闭夹具并检查路径消失。Python 检查独立临时父目录为空，关闭后再次检查路径消失。三轮全部通过。 |

每个宿主独立核对提供方记录、观察记录、发布记录摘要、链摘要和测试配置，父进程核对签名体摘要与原始请求体一致。两宿主还比较一次本构建中 `Captured` 调试表示的摘要。仅在提供方已返回后，对复制件统一重放处置和当前时刻，并另行核对时刻未回退。调试表示只是同一构建内的交叉检查，不能充当规范序列化或认证凭据。日志使用原始字节直接比较。

三次调用耗时约 2.66、0.56、0.57 秒，共 6 次新宿主进程启动。编译另耗时 131.43 秒，使用已有离线构建缓存。重复用于检查稳定性，未扩大场景覆盖。这里的冷启动指服务宿主在全新的进程地址空间中重开同代状态。父测试客户端一直存活，保有原请求，操作系统可保留文件页缓存。未测试整机断电、宿主异常中断、签名过期、跨代切换或客户端丢失原件。未证明只靠日志可以恢复原件或其他所有者，也没有验证真实服务、用户请求或模型效用。

## 数据边界

仅使用公开测试助手和本轮临时材料。控制进程和两个宿主的运行环境均只显式传入临时 `HOME` 和 `TMPDIR`。宿主通过内存管道接收阶段、公开的夹具标识和测试验证公钥，未通过管道接收签名原件。原请求仅经既有 `AgentdClient` 的临时 Unix 控制套接字到达宿主，宿主开始接受请求前已完成协调和空交接断言。

原生 `hepta-learning-ledger/src/run_start.rs` 第 692 行会将测试签名包含在正常记录编码内。上游测试规则照常执行，临时材料仅置于已核对的 `/dev/shm` 私有 tmpfs 目录，关闭 core dump。未额外写入签名副本。证据包没有密钥、签名原文、日志正文、真实身份、宿主路径或 PID。路径清除检查无法证明内存物理擦除或机器交换区策略。

## 复核身份

| 对象 | Git 标识 |
|---|---|
| 干净 `codex-rs`，10,633 个文件 | `ab87d5f02570dba8c1ce3901ff7e3648a93699dc` |
| 追加测试后 `codex-rs`，10,633 个文件 | `290226af9684d634300bed580cadb8cd2edf9a22` |
| 树外编译输入 `docs/modules/MODULES.json` | `e4a5965a06b0af917130bd929158e714684a91bc` |
| 干净测试文件 | `a9de4e281dfc070a5648287fa3f348484b629791` |
| 追加测试后文件 | `ba57a3be17b74ab7665ad646406f719c9067e058` |

`verify.py` 可只读检查证据包、两棵源码树、模块清单和补丁。实测正反向 `git apply --check --whitespace=error-all` 均通过。临时副本中反转 PID 不等断言或将一次清除结果改为失败，分别触发 `test body` 和 `cleanup` 拒绝。`TEST.json` 只保留构建及运行摘要、核对过的状态和无敏感信息的固定标志。回执一致性检查不能代替重新执行。构建路径等差异可能改变本地生成的二进制散列。

## 离线重放

使用已审阅的 Linux 独立源码副本、完整离线依赖缓存、Rust/Cargo 1.96.0 和 Python 3.10 以上版本。从证据包目录启动 Bash，将 `REPLICA` 设为独立可写的干净 robust 副本，保持文件模式、符号链接和模块清单。构建目录须在副本外。命令只运行指定测试二进制。请先审阅补丁与启动器。

```bash
set -euo pipefail
: "${REPLICA:?set REPLICA to a separate clean robust copy}"
EVIDENCE="$(pwd)"
sha256sum -c SHA256SUMS
python3 -I -B verify.py --tree "$REPLICA"
cd "$REPLICA"
git apply --check --whitespace=error-all "$EVIDENCE/cold.patch"
git apply --whitespace=error-all "$EVIDENCE/cold.patch"
python3 -I -B "$EVIDENCE/verify.py" --tree "$REPLICA"
export CARGO_NET_OFFLINE=true CARGO_INCREMENTAL=0 CARGO_BUILD_JOBS=4
export CARGO_PROFILE_TEST_DEBUG=0 CARGO_PROFILE_DEV_DEBUG=0
export RUSTUP_TOOLCHAIN=1.96.0
export CARGO_TARGET_DIR="$(mktemp -d)"
cd codex-rs
cargo test --offline --locked -p codex-hepta-agentd --lib --no-run --message-format=json-render-diagnostics > "$CARGO_TARGET_DIR/build.jsonl"
BINARY="$(python3 -I -B -c '
import json, sys
items = [json.loads(line) for line in sys.stdin]
[path] = [r["executable"] for r in items if r["reason"] == "compiler-artifact"
          and r["target"]["name"] == "codex_hepta_agentd" and r.get("executable")
          and r["profile"]["test"]]
print(path)
' < "$CARGO_TARGET_DIR/build.jsonl")"
HASH="$(sha256sum "$BINARY" | cut -d " " -f 1)"
for run in 1 2 3; do
  python3 -I -B "$EVIDENCE/run.py" "$BINARY" --sha256 "$HASH"
done
```

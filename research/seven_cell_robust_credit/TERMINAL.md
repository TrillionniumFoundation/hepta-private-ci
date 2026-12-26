# 从现有终端创建 Agentd 学习通道

[配置入口](../../codex-rs/hepta-agentd/src/config.rs) · [终端所有者](../../codex-rs/hepta-agentd/src/shared_terminal_runtime.rs) · [运行时](../../codex-rs/hepta-agentd/src/runtime.rs) · [受控任务](../../codex-rs/hepta-agentd/tests/support/learning_fit.rs)

原受控测试须由调用者另外持有终端客户端和校验器，再手动拼出两端。现在可信宿主在 `with_shared_terminal_runtime` 完成之后、启动服务之前调用一次 `config.install_terminal_learning()?`，保留返回的驱动。该入口用原终端的发送端，在已有写入器锁内克隆其验证器，交给已有通道。没有写入器借用跨越等待点。新保存的一份发送端随引导结构交出所有者而释放。原运行时取出工作端，仍按原准入条件执行。旧注入接口和新入口共用重复安装检查。没有已绑定终端或再次安装时返回配置错误。

经此入口执行的五个场景为合格后使用、分布改变保留、先保留后采用、连续两代采用、等预算混合探针保留。测试宿主仍指定训练和评估条件。默认 CLI 没有被赋予自发训练、授予权限、选用后代或自行签发结果的能力。相关早期结果见[两代轨迹](SUCCESSIONS.md)。

## 回归记录

在隔离的 Linux 计算副本使用 Rust 1.96.0、nextest 0.9.111、离线锁定依赖、已备 V8 和同版本 CLI。最终测试前后，校验 `hepta-agentd` 内相对此次提交的全部 185 项文件集合和内容，无增删、无差异。其余依赖使用已备研究工作区，验证范围为该包。按仓库要求对改动文件执行 `just fmt` 与 `just fmt --check`。

| 运行条件 | 观察 | 日志 SHA-256 |
|---|---|---|
| 初次混合研究副本，缺少可执行文件 | 334 通过，16 失败，6 跳过 | `75dd37e1fc8063eda534f2f857d2cba99044a8a63db634c4d4dbebaea18ae20c` |
| 补建 CLI，仍有旧研究夹具，两个并发测试线程 | 347 通过含 3 次重试通过，额外报价测试缺输入，两项滚动升级超时，6 跳过 | `b9d2fb3ebf84b124c7a69fb3a36d52dedd12bfc449e8de1ab11552968249ba24` |
| 按跟踪清单重新装配，同一套超时规则，单测试线程 | 345 通过，含 7 项慢测试，6 跳过，测试段 693.140 秒 | `fd32a39fa85f495bc1f00414189cd3250d632afeea2c6feb5a7bd922245d0aba` |

早期计算目录有两个额外测试入口、三个额外支持文件、一个先前被自动格式工具改写的宿主文件。它们不属于本次 Git 修改。额外报价实验依赖本机目录服务端口，正式受权执行链的单独结果见[报价](QUOTE.md)。串行通过没有消除并发负载下的超时风险。

在准备好标准依赖的代码副本内，从 `codex-rs` 运行下列命令。CLI 路径应指向本次构建目录。

```bash
set -eu
cargo build -p codex-cli --bin codex --locked --offline
export HEPTA_COGNITIVE_TEST_CODEX_EXE="${CARGO_TARGET_DIR:-$PWD/target}/debug/codex"
NEXTEST_TEST_THREADS=1 just test -p codex-hepta-agentd --locked
```

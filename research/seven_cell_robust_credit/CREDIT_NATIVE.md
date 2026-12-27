# 账本与共享终端的原生核对

本页补充 [历史信用](CREDIT_HISTORY.md) 与 [队列](TERMINAL_CREDIT.md) 在断线时未完成的原生检查。[固定输入、树和日志清单](credit_native.json)与[核对程序](credit_native_check.py)按本次提交固定。后续训练功能属于另一候选。

两台主机都按 5cbf423f 取回相对 375a46bb 的 13 份 Rust 文件，每份的长度、Git 对象和内容摘要一致。在 ROG 独立副本按清单核对整个 codex-rs 树，索引和工作树没有差异。对账本和 Agentd 使用仓库的 just test、锁定离线依赖、signedcheck 配置、四个测试线程、零重试。两版相同的 11 个新增用例逐名通过，未计入额外次数。

| 版本 | 学习账本 | Agentd | 跳过 |
|---|---:|---:|---|
| 原提交源码，9c4dee43 | 140 通过 | 424 通过 | 1 和 13 |
| 相关文件整理后，343547d6 | 140 通过 | 424 通过 | 1 和 13 |

在另一检查副本执行限定两个包的 just fix、just fmt、Clippy 测试目标，成功退出。格式和自动修复触及八个文件，只取本次范围内的六个。Clippy 原日志有 134 行以 warning 开头，不能称零警告。六个文件的变化仅涉及换行、缩进或尾逗号。更新两个源码核对程序的输入摘要与写入方调用匹配，重新执行 Node 入口，两项均通过。主机测试覆盖持久账本、未确认见证、历史原意图、共享队列、丢失回复与同进程内重开。仍没有跨进程的完整决策、终态、信用、独立选择和消费链。

从本目录执行下列命令。核对提交取首次新增该清单的版本。私有机器可追加 --logs 以及本次七份日志与本地配置所在目录。仅以公开文件运行时不推断原生执行结果。

```bash
REV=$(git log -1 --diff-filter=A --format=%H -- credit_native.json)
python3 -B credit_native_check.py "$REV"
node credit_check.mjs
node terminal_credit_replay.mjs
```

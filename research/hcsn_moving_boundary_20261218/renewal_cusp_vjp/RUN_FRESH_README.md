# 保留既有证据的资格启动入口

后续运行使用 `run_fresh.py`。它先用 `mkdir(exist_ok=False)` 原子占用一个全新的输出目录；同名目录（包括空目录）、文件或符号链接已经存在时，返回退出码 `2`，不启动资格子进程，也不在旧路径里写入拒绝收据。

冻结的 `qualify.py` 保持原样。它原来的直接 CLI 仍可替换同名输出文件，因此不要用直接 CLI 复用已有结果路径。

## 使用

在仓库根目录、具备原资格依赖的 Python 环境中运行，例如：

```bash
PYTHONDONTWRITEBYTECODE=1 python -B research/hcsn_moving_boundary_20261218/renewal_cusp_vjp/run_fresh.py \
  --source-commit 99f0a760369c1c2ee6ff5f20cec59918e070008c \
  --output-dir research/hcsn_moving_boundary_20261218/renewal_cusp_vjp/results/run_next_unique
```

`--output-dir` 必须是本次专用的新路径；不要预先创建最后一级目录。`--source-commit` 记录所使用的已发布 40 位源 SHA；启动器还会将实际 `qualify.py` 哈希与 `frozen_sources.json` 核对，原资格脚本继续执行其完整的冻结源检查。启动器使用同一个 Python 解释器、`-B` 和单线程环境配置。

## 结果文件

| 文件 | 来源与含义 |
|---|---|
| `summary.json` | 原资格脚本实际生成的最终结果。 |
| `summary.partial.json` | 原资格脚本逐 stage 保存的部分结果；保留不删。 |
| `qualification.log` | 子进程的 stdout 与 stderr 合并日志。 |
| `launcher_started.json` | 新目录已占用、计划命令、源身份与启动时间。 |
| `launcher_receipt.json` | 子进程退出码或启动器异常、前后 qualifier 哈希、已存在输出文件的大小和 SHA-256。 |

启动器不生成或补造科学 summary/partial；若子进程尚未写出某文件，结束收据记录 `present=false`。`qualifier_launch_attempted` 表示尝试调用子进程，不单独证明子进程成功启动。不可捕获的进程终止可能留下启动收据、已写出的 partial/log 而没有结束收据；这些文件仍保留在唯一目录中。

正常完成时传播原资格脚本的退出码；启动器错误返回 `2`，收到键盘中断返回 `130`。这层包装仅解决意外复用结果路径的问题，不改变冻结数值实现或验收协议。

## 本次验证与源身份

仅使用标准库完成两项真实文件系统检查，并用 mock 禁止任何资格子进程：已有目录、已有文件均返回 `2`，`subprocess.run` 调用数均为 `0`，原内容保持不变。冻结源码与现有四个科学结果文件哈希也未变。完整收据见 [run_fresh_io_checks.json](run_fresh_io_checks.json)；本次科学资格运行次数为 `0`。

随后实际运行本文件的 `ruff check`。首轮返回 `1`，报告 `I001` 一项、`UP017` 两项、`BLE001` 一项；修改导入顺序、采用 `UTC` 别名，并为保留失败收据的宽异常捕获补充明确的 `noqa` 说明。第二轮仅剩导入后的空行 `I001`，由定向 fixer 修复。异常处理、目录保护与子进程行为均未改变。

最终门禁结果：

| 命令 | 结果 |
|---|---|
| 本文件 `ruff check --fix --select I001` | 退出 `0`，修复最后一项导入空行问题。 |
| 本文件 `ruff format` | 退出 `0`，`1 file left unchanged`。 |
| 本文件 `ruff check` | 退出 `0`，`All checks passed!`。 |
| 在 `codex-rs` 执行原虚拟环境的 `just fmt` | 退出 `0`，`No changed files need formatting. Use --all for a full repository check.` |

最初裸命令 `just fmt` 因当前 PATH 不含虚拟环境而返回 `127`；随后使用已存在的 `.venv-hcsn/bin/just` 成功执行，没有安装新工具。仓级 formatter 本次未选择需要格式化的文件，本启动器由上述定向 Ruff 检查覆盖。

原两项 I/O 收据保持逐字节不变；没有将其改写为新版本的重跑结果。当前解释器核实 `UTC is timezone.utc` 为真；将最终 AST 的 UTC 别名和导入顺序还原后，其 SHA-256 与已测原版 AST 完全相同：`fd4c6c874bb448e6e369a331798bae0bbe0f76ada57835244686fa13f0b87818`。这些修改没有引入新的行为风险，因此没有重跑 I/O 检查或科学面板。

- 两项 I/O 检查所用 `run_fresh.py` SHA-256：`324bf97eda558971a6e5f0090f10503c770b847fbe28cc5f2ef4192dfe0da31e`。
- Lint 后最终 `run_fresh.py` SHA-256：`1eb4f57aa1c78f9c6f43fd8f6107921cbbb861c3ccdb26202c835c7af7eac78e`。
- 未改写的 `run_fresh_io_checks.json` SHA-256：`f6d55a8b57df7371c5139c202433ed824d4157d958b07ff5cdc5de78f23353f5`。
- 原冻结 `qualify.py` SHA-256：`a2706b1169949fee7a2a21f15cb9c90b0889635c76399d9b472698a935dcf172`。

本启动器没有用于重跑已完成的 57-stage 科学资格；既有 `results/run_v1/` 原样保留。

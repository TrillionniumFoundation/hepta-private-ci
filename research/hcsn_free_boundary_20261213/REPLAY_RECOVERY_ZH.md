# R19 历史复现入口的隔离恢复

新增 [replay_recovery.py](replay_recovery.py) 解决三个历史入口的依赖断链。默认只检查；明确指定一个尚不存在、位于源仓库之外的目录，才恢复文件。它不运行原 campaign、数值审计、训练或原生编译，也不改变历史验收结果。

## 固定来源与恢复范围

[清单](replay_sources_manifest.json) 记录两组固定来源：

- 当前三个 R19 组件的 100 个文件来自 `e76b324a27d8fdb4a3aeddbf2794123c860c48d5`，已逐一对照该提交的 GitHub 文件 blob 和长度。
- 18 个依赖来自三个历史输入清单共同指定的 `b25601c9bae257ffb651c8f9354fc380d8333f38`。离线 [UTF-8 JSON 缓存](replay_sources.json) 保存原始文本字符串；解码后校验长度、SHA256、Git blob，并再次对照三份原始输入清单。恢复时不执行网络请求或 Git fetch。

| 组件 | 依赖闭包 | 需要保留的限制 |
|---|---|---|
| unknown-generator R19 | R18 的 campaign、fit、posterior、world，共 4 文件 | SOURCE_FREEZE 精确绑定原始字节；历史重复不增加独立样本 |
| continuous-task R19 | INPUT_IDENTITIES 的全部 10 个 R18 文件 | 不只需要 jump_solver/task；原 confirmation 和 followup 均为 `passed=false` |
| native-kernel R19 | R15 law、R12 cell/PROTOCOL、R11 kernel，共 4 文件 | 精确恢复原 Rust 字节；历史编译器单独报告就绪状态 |

main 的完整文件清单缺少其中 16 文件。另两个文件——R12 PROTOCOL 与 R11 kernel——各比固定版本少一个末尾换行，语义相同但 blob 不同；仅在隔离目录恢复固定字节，不修改 main。

unknown-generator 的 175 个原始档案通过原有三个 transport part 保存，不是证据丢失。工具验证全部 part、gzip、tar 及 97 个内容对象，再按清单恢复 175 路径；不使用 tar 的自动路径提取。原 `audit_reference.py` 会跳过尚未恢复的 archive，因此它的旧 `passed` 不能替代这里的档案覆盖检查；本修复不改旧审计逻辑。

## 使用

在三个 R19 组件已完整驻留的仓库根目录，默认只读检查：

```bash
python3 -B research/hcsn_free_boundary_20261213/replay_recovery.py
```

当前 main 的预期退出码是 **2**，状态 `RECOVERY_OR_COMPILER_REQUIRED`；JSON 同时说明可用的离线源码、完整运输档案和当前缺失/不匹配的依赖。若组件源文件缺失或改动，错误中附固定提交，需用 `--repository` 提供符合清单的源 checkout。这个参数指源 checkout，不是已恢复的目的目录。

显式恢复并做安全入口检查；下面的目的路径必须尚不存在：

```bash
python3 -B research/hcsn_free_boundary_20261213/replay_recovery.py \
  --destination /tmp/hepta-r19-replay-example-01 --check-cli
```

恢复写入 293 个输入文件，加一份 `RECOVERY_PREPARATION.json`。工具拒绝已有目的目录、仓库内目的目录、不匹配的源字节和链接输入。`--check-cli` 仅导入六个模块，并对四个具有 argparse 的入口执行 `--help`；不对无 argparse 的科学审计传入 `--help`。子进程使用 `-I -B`，确认模块来自隔离目录，避免生成字节码文件。

Native 的 `main.rs` 和 development 的 `executed_main.rs` 从已有 `.rs.txt` 恢复原字节。历史 `verify.py` 的绝对 rustc 路径保持原样；缺失时明确报告 `BLOCKED` / `adaptation=NOT_ATTEMPTED`。未自动寻找替代编译器、修改脚本或安装工具链。后续若要适配编译器，应另行记录适配源身份和工具链，不能冒称原执行身份。

恢复成功的退出码 **0** 只说明准备完成；`PREPARED_WITH_COMPILER_BLOCKER` 明确保留完整 native 重放的阻塞。没有 `--check-cli` 时，CLI 状态为 `NOT_RUN`。所有模式均标记 `scientific_execution=NOT_RUN`。运行历史实验还需按其原 REPRODUCE 协议准备新输出位置，并保留旧归档；本入口不自动进行这一步。

## 本轮有界核验

[验证回执](replay_recovery_receipt.json) 的 16 项准备检查全部通过，包含命令、退出码、耗时、标准输出身份及恢复后的完整状态：

- 100 个固定组件文件、18 个离线依赖、175 个档案文件均身份匹配；恢复后 7 个冻结/发布绑定全部匹配。
- 六模块导入及四个 `--help` 命令通过。恢复连同这些检查约 3.80 秒；这是准备耗时，不是模型训练或推理速度。
- 已有目的目录被拒绝且全部内容不变；仓库内目的目录、改过字节的源文件被拒绝，未写出目标目录。
- 102 个原组件及现存 R11/R12 文件逐字节不变；两份 continuous 历史负结果仍为 `false`。
- Python `3.12.16`、NumPy `2.3.5`、SciPy `1.17.0` 下完成准备与入口检查。历史记录的 Python patch 版本为 `3.12.14`，本轮没有宣称重建同一执行环境。
- 历史 rustc 路径缺失，完整 native 重放仍受阻；未执行原科学实验，未产生新的质量、泛化或训练成本结论。

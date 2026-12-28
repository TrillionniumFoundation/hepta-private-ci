# UCI 864 复现说明

已发布结果见[跨地点报告](SITE_ZH.md)。最低限度的记录检查只需按[扩展复核](REPRODUCE_MORE.md)执行 `extended_check.py`。该检查重建控制和参数折叠内核，核对训练表、账目、预测摘要和二阶矩下界，不重新运行任何原生历史训练。完整原件复核使用[独立检查程序](site_recheck.py)，它不会重新调用原始 A1 更新。输入档案为 [UCI 864 官方 ZIP](https://archive.ics.uci.edu/static/public/864/room+occupancy+estimation.zip)，摘要为 `a0db79ee96ea297c22458ac77a28fba20d41246e75d24b2655ca3ab624cc08fd`。

## 已测试的身份

[身份记录](site_pin.json)包含真实运行的 Linux ELF、Worker 示例、两份历史 A1 动态库、三个参考模块以及每份输入代码的 SHA-256。源快照为 10,561 个 `codex-rs` 文件，执行 `cargo build --locked -p codex-hepta-infer-worker-host --example site_reader` 与 `just test --locked -p codex-hepta-infer-worker-host --retries 0 --test-threads 2`，本次 Worker 197 项通过、0 跳过。随后保留原 ELF 并执行限定包的 `just fix` 与 `just fmt`，没有重跑该包测试。发布的 [site_reader.rs](../../codex-rs/hepta-infer-worker-host/examples/site_reader.rs) 源摘要为 `abf3da7df9bdee7f17967d9dc9fc5e5a65ca48dd5c474108fa4afe64fcb6e013`。两份源码剔除空白与闭合符前的尾逗号后相同。不能期望不同工作路径、编译器版本或格式化后的构建具有原 ELF 摘要。

## 从原始公开数据独立构建

需要 Linux x86-64、Rust 工作区锁定依赖、Python 3、NumPy、SciPy、已固定的 Hepta 工具链与 GNU ld。本次计算主机为 Python 3.14、NumPy 2.3.5、SciPy 1.16.3。使用新的空白输出路径。`TREE` 为本分支顶层，`OTHER` 为同一仓库提交 `3a6be922e44081db8c0c28a3970d43838e8f016e` 的检出，含 `research/cell_system_audit_20261223/learn_a1_reader555b_v1` 的源文件与分块归档。`HEPTA` 指向编译器提交 `62649f3b05e84ef1309837de52958ca6df8fb923`，`ZIP864` 指向原始 ZIP。以下命令在研究目录执行。

```sh
set -eu
T=$(mktemp -d)
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
export PYTHONDONTWRITEBYTECODE=1
(cd "$TREE/codex-rs" && cargo build --locked -p codex-hepta-infer-worker-host --example site_reader)
EXE="${CARGO_TARGET_DIR:-$TREE/codex-rs/target}/debug/examples/site_reader"
python3 -B build_more.py room "$HEPTA" "$T/room" > "$T/room.json"
python3 -B build_more.py fold "$HEPTA" "$T/fold" > "$T/fold.json"
python3 -B site_repeat.py export "$OTHER" "$T/abi"
python3 -B site_repeat.py repeat "$T/new" "$ZIP864" "$EXE" "$T/abi" "$T/room" "$T/fold"
python3 -B site_controls.py "$T/new/views" "$T/new" "$ZIP864"
python3 -B site_bound.py "$T/new/views" "$T/abi" "$ZIP864"
```

[复现程序](site_repeat.py)只在新目录为本次可执行文件生成自己的运行身份，原始报告不变。比较全部付费预测摘要、候选选择、完整 A1 调用输入输出摘要、冷读、成绩和折叠对照。完整训练会在新目录产生额外调用及原件，不能加入原试验分母。文件时长与新执行摘要另算。不同环境的浮点求解器可导致舍入后系数不同，遇到差异时应保持差异记录，不能替换原冻结结果。

另已用原冻结可执行文件在确定为空的新目录执行了完整[第二次复现](site_repeat.json)。实际 528 个原生调用的有序摘要、选择、十臂付费预测、C 预测与 2,802 个读出分数均匹配，重复运行不增加科学样本。

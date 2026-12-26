# 如何独立复算

只需公开模拟数据和指定源码，不访问用户设备，不需要 API 密钥。两仓都使用完整 Git 工作树。以下从 hepta-private-ci 本分支的仓库根运行，目录变量都取绝对路径。外部输入留在本机临时目录，避免提交权重、逐行面板、会话内容或标识。

| 变量 | 内容 |
| --- | --- |
| TAU | [模拟档案](https://github.com/sierra-research/tau2-bench/tree/9daa383b5fe51615248e320759c86a9e100ba5fa/data/tau2/results/final) 的 final 目录，文件名和摘要见 [inputs.json](inputs.json) |
| CHAIN | [Trillionnium-Chain 固定研究树](https://github.com/TrillionniumFoundation/Trillionnium-Chain/tree/b14c7bec6f36fa0cbbd248134f8f9319bfc27d2d) |
| HEPTA | HIA 复验才需要的 [Hepta 编译器源码](https://github.com/TrillionniumFoundation/Hepta/tree/f33d8da316de8fdf27b504371f1a5310997ff548)，此提交的干净工作树 |
| BOOT | HIA 复验才需要的 [Chain 原生引导器](https://github.com/TrillionniumFoundation/Trillionnium-Chain/tree/8089632b9307882fdade69e20d951bcdcf6d3d15/hia/tools) 所在仓库根，与 CHAIN 分开检出 |

## 原生回放

实验环境是 x86-64 Linux，Rust 1.95.0，Python 3.12.16，NumPy 2.3.5，SciPy 1.17.0，scikit-learn 1.8.0 和 threadpoolctl。NumPy 的矩阵库使用单线程。下列入口在独立 Cargo workspace 构建四个程序，主仓锁文件保持原样。若使用浅克隆，须补齐对应 Git 对象。

```bash
set -eu
src=research/cell_utility
work=$(mktemp -d)
export OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1
export CARGO_TARGET_DIR="$work/target"
export CELL_BIN="$CARGO_TARGET_DIR/release"
export TEMPORAL_BIN="$CELL_BIN/temporal"
cargo build --release --manifest-path "$src/native/Cargo.toml"
rustfmt --edition 2024 --config skip_children=true --check \
    "$src/native_route.rs" "$src/replay.rs" "$src/temporal.rs"
python3 -B "$src/reproduce.py" --chain "$CHAIN" --archive "$TAU" --build "$CELL_BIN" --growth
```

本次先用已有 rlib 编译入口，复查对应项目库源码后又以 [native/Cargo.toml](native/Cargo.toml) 独立重编四个二进制。旧缓存中的 serde 1.0.229 已撤回常规解析，独立复编沿用本机既有锁定的缓存，serde_json 为 1.0.149。实验锁文件摘要为 0737340352b28543570cdc1411dbc7023d25c6824f6fe9194c261ce2979c045b。未把该旧锁作为推荐版本写入仓库。上述新环境命令使用当前可解析依赖，未经全新联网解析复验，不能保证二进制逐字节相同。以实际数值、拒绝路径和回执核对行为。路由驱动引入主线文件时有未使用接口告警。神经网络小基线在两域 100 轮均报未收敛，保留原值。

[入口](reproduce.py)检查[事后材料清单](materials.json)，覆盖两仓 243 项文件摘要，包括相关数值库、实验代码和结果。清单用于检测工作树变化，不能替代事先登记、独立验证或对构建产物的认证。可用下列命令检查清单，避免重新生成后把修改误当作原结果。

```bash
python3 -B "$src/reproduce.py" --chain "$CHAIN" --inventory-only | cmp - "$src/materials.json"
```

脚本运行本目录全部单元测试，包括 Rust 集成负例。使用临时目录重新训练后，要求模型冻结摘要匹配，随后才执行回放。比对冻结记录、跨模型评估、Chain 回执、流式更新、八副本撤回、实体重叠、终态排序、观察冲突、有限闭环、时间状态、通信预算、树选择、原生路由和环形聚合。成本实测重新生成，计时字段及由其影响的计量回执不要求固定。传输包含 JSON 数字，耗时字段位数变化会改变几个字节。加 --growth 复算全部覆盖曲线。直接单独运行 unittest 时，缺 CELL_BIN 或 TEMPORAL_BIN 会跳过相应原生测试。

## HIA 数值核

[原核的固定版本](https://github.com/TrillionniumFoundation/Trillionnium-Chain/tree/f11f84e83efb62e46dd8e1b23fc58fb041af00ec)必须在 CHAIN 的 Git 对象库内。构建环境还使用 GNU ld 2.44。下列命令接续以上变量。

```bash
git -C "$CHAIN" cat-file -e 'f11f84e83efb62e46dd8e1b23fc58fb041af00ec^{commit}'
HIA_TOOLCHAIN_ROOT="$HEPTA" python3 -B "$BOOT/hia/tools/bootstrap.py" --output "$work/hia"
python3 -B "$src/reproduce.py" --chain "$CHAIN" --archive "$TAU" --build "$CELL_BIN" \
    --hepta "$HEPTA" --compiler "$work/hia/native-compiler" --growth
```

引导从 Python 种子开始。原生编译器摘要为 87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54。实际核使用固定原生后端，产物摘要为 8e56334c91bfc7d5ae16d144c2186611d19cd841b11c9b3c93dea993a10d5763。[HIA 比对](hia_check.py)独立执行完整读出残差与最后一个坐标出错的负对照。只比对数值、身份、拒绝状态和输出缓冲区，不把计时固定成验收条件。

## 其他对照

[小网络调参](TUNED.md)、[两层模型](HYBRID.md)、[固定读出编辑](EDIT.md)、[按任务配平](MATCHED.md)及[稀疏计算](CIRCUIT.md)含独立的输入和计时说明。计时实验需要分别运行，不包含在快速回放结果中。仓库快照扫描从两个仓库的共同父目录读取，命令为下列第一行，其中目录名分别应为 hepta-private-ci 和 Trillionnium-Chain。

```bash
python3 -B "$src/audit_trees.py" "$(dirname "$CHAIN")" | cmp - "$src/inventory.json"
python3 -B "$src/matched.py" "$TAU" > "$work/matched.json"
python3 -B "$src/circuit.py" | cmp - "$src/circuit_results.json"
for mode in edit_benchmark hybrid tuned; do
    git show HEAD:tools/hcsn/reflected_comparison_20261221/RAW_RESULTS.zip | \
        python3 -B "$src/$mode.py" - > "$work/$mode.json"
done
```

本目录的输入和结果为研究记录。任何模型上传、动作执行、真实用户数据收集、生产采纳或经济结算都不在复算路径内。

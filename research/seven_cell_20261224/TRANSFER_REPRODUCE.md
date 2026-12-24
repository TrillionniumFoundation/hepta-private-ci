# 两项迁移试验的复核

数据、变换和许可分别见 [Bike Sharing](TRANSFER112_ZH.md) 和 [Seoul Bike Sharing Demand](SEOUL_ZH.md)。原始 ZIP 来自 UCI [275](https://archive.ics.uci.edu/static/public/275/bike+sharing+dataset.zip) 和 [560](https://archive.ics.uci.edu/static/public/560/seoul+bike+sharing+demand.zip)，没有重新发布原档案。以下命令在本文目录执行。使用 Linux x86-64、Python、NumPy、SciPy 和固定 [Hepta 工具链](REPRODUCE.md)。HEPTA、TREE、OTHER 与 A1 的来历见 [SITE_REPRODUCE](SITE_REPRODUCE.md)。变量均使用绝对路径。

## 已发布记录

```sh
set -eu
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
export PYTHONDONTWRITEBYTECODE=1
python3 -B extended_check.py "$HEPTA"
```

该步骤包括重建 34 个核、检查冻结源、全体终态的发布摘要、逐对拒绝比较汇总、单头界的矩运算、七个固定分化预测和顺序检验、全部分配预算、首尔的模型重建与三次冷读，以及 384 字节计数器的原生重放。它不重新执行原始 56 份训练。首尔的完整分组输入和输出已按许可保存，275 的特征矩阵需要从原档案复建。

## 从数据重算未来分数和推导

```sh
T=$(mktemp -d)
R=$PWD
for g in niche leaf word allocation fold linear
do
    python3 -B build_more.py "$g" "$HEPTA" "$T/$g" > "$T/$g.json"
done
python3 -B site_repeat.py export "$OTHER" "$T/abi"
python3 -B seoul_data.py "$ZIP560" inputs | cmp - seoul_inputs.json
python3 -B seoul_data.py "$ZIP560" outcomes | cmp - seoul_outcomes.json
python3 -B bikes_data.py "$ZIP275" "$T/views" | cmp - bikes_views.json
python3 -B bikes_assess.py . ad500e14beaca5e253b80935d66761b3d9bbe2e472e9be7360a4c5b483e0dad8 "$ZIP275" | cmp - bikes_results.json
python3 -B bikes_counter.py "$T/views" "$T/fold" "$T/rejected.json" | cmp - bikes_fold.json
python3 -B bikes_counter.py "$T/rejected.json" | cmp - bikes_pairs.json
python3 -B bikes_bound.py "$T/views" "$T/abi" | cmp - bikes_bound.json
python3 -B niche_stream.py "$T/views" "$T/niche" "$T/leaf" | cmp - niche_freeze.json
python3 -B niche_assess.py "$T/niche" "$T/leaf" 340f37d4ce8b90b0b47d327bc7888b1cd24e07883b2c39169c7fe327aa8b06d3 | cmp - niche_results.json
python3 -B seoul_alloc.py "$T/niche" "$T/leaf" "$T/allocation" | cmp - seoul_freeze.json
python3 -B seoul_assess.py "$T/niche" "$T/leaf" "$T/allocation" 53d84be1f5b074b8d6ccf3409a6669a85aa1694ff56da03384e35a091f95d086 | cmp - seoul_results.json
python3 -B niche_word.py "$T/word" | cmp - word_verified.json
```

不同的 BVLS 版本可能选不同的事后切点。若矩和切点变化，先检查输入、版本与整数界，保留差异。首尔的预测表由 96 个键和全部未来键序列精确定义，并另行保存八个有序预测摘要。

## 另行重建 275 全部训练

测试时 Reader 示例源为 `a7d7c3b8f58b85a434a31d758b63feedf3b74aa95458ca04dd445bb686f2f9f1`。测试时 10,563 个编译输入摘要为 `6f126cdf4692e04548cc7f9568fdc45d48174d0bf8fe4b07dbe31d09f20829dc`。真实可执行文件摘要见 [bikes_frozen.json](bikes_frozen.json)。Worker 用 `just test --locked -p codex-hepta-infer-worker-host --retries 0 --test-threads 2`，197 项通过、0 跳过。随后执行限定包的 `just fix` 与 `just fmt`。保留原 ELF，格式化后未重测，提交示例源码摘要 `54062c5d5163a5f5364376e3de51b687166d2e88d796a8584ac29251f1c110c0`，该次差异为换行与尾逗号。原运行主机 Python 3.14、NumPy 2.3.5、SciPy 1.16.3，使用 HIPS Autograd 1.9.1 的原始 wheel 文件 WHEEL，摘要和 V4 五个模块见 [bikes_deps.json](bikes_deps.json)。

试验原件保存在执行机的独立研究目录，Git 仅含必要的结果、头、摘要和小型重放输入。以下用于新计算，保留各自的二进制身份；新运行不得替换原件。需有支持 CPU、内存计费的 cgroup v2 用户管理器。原运行由 heptaruntime 为每个单元实际建立限额，下面给出相同单元的顺序启动方式。按协议不重试已派发的训练。

```sh
(cd "$TREE/codex-rs" && cargo build --locked -p codex-hepta-infer-worker-host --example site_reader)
EXE="$TREE/codex-rs/target/debug/examples/site_reader"
V4="$OTHER/research/cell_system_audit_20261223/learn_a4_storage_b2_v4/SOURCE_B2_V4.tar.gz"
python3 -B bikes_deps.py "$V4" "$T/refs" | cmp - bikes_deps.json
mkdir "$T/new" "$T/units"
cp "$R"/*.py "$R"/*.json "$R"/TRANSFER112_PROTOCOL.md "$T/new/"
cd "$T/new"
python3 -B bikes_unit.py freeze "$EXE" > bikes_frozen.json
for i in $(seq 0 55)
do
    target=$(printf '%s/units/unit%02d' "$T" "$i")
    systemd-run --user --wait --collect --pipe --working-directory="$T/new" \
      -p CPUQuota=100% -p MemoryMax=2147483648 -p RuntimeMaxSec=1200 \
      /usr/bin/env OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1 \
      "$(command -v python3)" -B bikes_unit.py "$i" "$EXE" "$T/abi" "$T/refs" \
      "$WHEEL" "$T/views" "$target"
done
python3 -B bikes_transfer.py "$EXE" "$T/abi" "$T/refs" "$WHEEL" "$T/views" \
    "$T/units" "$T/linear" "$T/predictions"
LOCK=$(sha256sum "$T/predictions/bikes_transfer.json" | cut -d' ' -f1)
python3 -B bikes_shadow.py "$T/units" "$EXE" "$T/abi" "$T/views" \
    "$T/predictions" "$LOCK" "$T/shadow"
python3 -B bikes_assess.py "$T/predictions" "$LOCK" "$ZIP275" > "$T/score.json"
```

若设置了 CARGO_TARGET_DIR，请用其下的实际可执行文件。独立运行的时长、进程组计数、终态和摘要因身份而异。逐单元比较种子、候选、父版本、数值损失、选择和预测，再核对方法总计。不要把人工预运行或独立复算叠加到正式样本。

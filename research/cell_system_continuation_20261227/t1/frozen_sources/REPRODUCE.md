# 构建、数据和复核范围

[总报告](README.md) · [实验与上限](STUDIES.md) · [源版本和执行摘要](qualified.json) · [整体复算脚本与输入](SUITE.md)

## 1　环境与输入

Linux x86-64，SysV AMD64 标量 ABI，Python 3.12.16，NumPy 2.3.5，scikit-learn 1.8.0，GNU ld 2.44。标量 HIA 使用 [Hepta 62649f3](https://github.com/TrillionniumFoundation/Hepta/tree/62649f3b05e84ef1309837de52958ca6df8fb923) 的直接机器码后端生成对象，其后单独用系统链接器生成共享库。只在可信源码和已核对目标平台执行。构建报告未声称编译器自举、后端形式证明、整个语言安全性或生产运行资格。

[公共表格与时间序列镜像](https://github.com/jbrownlee/Datasets/tree/d20fcb6402ae34e653d4513b00f39257bb37ed7f)需要 14 个 CSV。前四个的逐文件摘要在 [labels.py](labels.py)，后十个按 [swap.py](swap.py) 顺序与 [swap_lock.json](swap_lock.json) 核对。后者每行依次为摘要、总行数、季节长度、边界、P0、P1、本站规则号和移入规则号。全部数据行可解析，没有丢弃。这里不重新发布原始数据。

在本分支仓库根目录运行。这里使用全新的临时工作区，输出路径必须事先不存在。`CARGO_TARGET_DIR` 若自行设过，按实际位置给出 CLI。

```sh
set -eu
repo=$(pwd)
lab="$repo/research/seven_cell_robust_credit"
work=$(mktemp -d)
git clone --filter=blob:none --no-checkout https://github.com/TrillionniumFoundation/Hepta.git "$work/Hepta"
git -C "$work/Hepta" sparse-checkout set hepta docs
git -C "$work/Hepta" checkout --detach 62649f3b05e84ef1309837de52958ca6df8fb923
git clone --filter=blob:none --no-checkout https://github.com/jbrownlee/Datasets.git "$work/Datasets"
git -C "$work/Datasets" checkout d20fcb6402ae34e653d4513b00f39257bb37ed7f -- \
  banknote_authentication.csv ionosphere.csv sonar.csv wheat-seeds.csv \
  monthly-airline-passengers.csv monthly-car-sales.csv monthly-mean-temp.csv \
  monthly-robberies.csv monthly-sunspots.csv monthly-writing-paper-sales.csv \
  monthly_champagne_sales.csv daily-min-temperatures.csv \
  daily-total-female-births.csv yearly-water-usage.csv
python3 -B "$lab/replay.py" "$work/Hepta" "$work/Datasets" "$work/first"
```

这一命令从四份 HIA 源文件构建共享库，复核 16 项 Python 测试、CPU 统计量、两轮策略和计分、时间核、留一来源交换、事后上限、三臂付费读取、七职责计算和 Rust 的输入。未传 `--population` 时，程序明确跳过 Rust 进程调用。更换链接器或构建版本可能改变二进制摘要，复核程序会停止。不要用新摘要覆盖旧实验锁。

第五份 HIA 模块单独在[连续资格迹与离散误差实验](ELIGIBILITY.md)中构建，使用另一组十份公开序列。其复算指令另跑 5 项回归测试并检查全部参数的连续导数、原界反例、两个修正界、A/B 选择、C 计分和事后上限。CUDA 按该页选项执行或明确跳过。

独立的[七项组合研究](FACTORIAL.md)复用首轮构建产物，用新四个来源跑 5 项机制测试及 1,088 个交付对照。[共享预算](SHARED.md)和[批量交付](BATCH.md)再分别构建 shared_credit、read_batch 与展开版本 read_special。时间实验调用与批量实验的两个导出版本需分开加载。

## 2　Rust 联合候选

原工作区的 [Rust 工具链](../../codex-rs/rust-toolchain.toml) 为 1.96.0，使用 just 和 cargo-nextest 0.9.154。需要完整的 Cargo 工作区、docs/modules、仓内工具及依赖要求的 V8 二进制和匹配的绑定。测试先构建真实 CLI，三个 native terminal capture 测例需要它。依赖下载和构建开销单独计量。

```sh
export CARGO_TARGET_DIR="$work/target"
export CARGO_BUILD_JOBS=8
export CARGO_PROFILE_DEV_DEBUG=0
export CARGO_PROFILE_TEST_DEBUG=0
export CARGO_INCREMENTAL=0
(
    cd "$repo/codex-rs"
    cargo build --locked -p codex-cli --bin codex -p codex-hepta-neuron --bin hepta-cell-population
    just test -p codex-hepta-neuron -p codex-hepta-learning-artifacts -p codex-hepta-agentd --locked
)
python3 -B "$lab/replay.py" "$work/Hepta" "$work/Datasets" "$work/complete" \
  --population "$CARGO_TARGET_DIR/debug/hepta-cell-population"
```

实测在两台 Linux 主机之间按摘要交接。CPU 侧生成 `bridge.py project` 的投影和廉价查询，ROG 侧执行 `population.py run`，再将 85,908 字节输出交回 CPU 侧，用 `bridge.py serve`、`paid.py provide`、`paid.py predict`、`paid.py score` 顺序核验。完整命令把这几步放在一台主机。随后使用 [联合候选](qualified.json) 的相同 Rust 可执行文件完成[单机带参数的完整复跑](combined.json)。进程段 131.572327 秒，24,644 次调用，2,879 个分组，256 项任务。16 项测试通过，步骤输出、订单、真实交付和预测摘要与先前交接相同。此处复用已构建的 CLI，未重新运行 Rust 测试套件。最早的 [handoff.json](handoff.json) 使用另一版本的 CLI，两版的输入和结果摘要相同，程序摘要有区别。复算脚本核对非计时的输出并打印实际程序摘要，复核原二进制身份时需另与 combined.json 对照。仅投影摘要、总体统计和程序入库。

### 运行记录

| 版本 | 范围和实际结果 |
|---|---|
| 主干 | Neuron 与 Learning Artifacts 512 通过、2 跳过。另有种群 CLI 4 项，以及主干记忆、行动和守护进程脚本各 50、7、15 项 |
| Agentd 学习交接 | 首次 324 通过、3 项因找不到 codex 失败。构建同版 CLI 后 327 通过、6 跳过。5 项学习所有者测试均通过 |
| 加入类型化时间核 | 三包 848 通过、8 跳过。包含 Rust 与 HIA 共用的 3,888 个边界值摘要 |
| 加入 MEM、分裂和统一回放 | Neuron 412 项通过。增加两项实际跨日志和写前验证测试后，先修复测试导入歧义。第一次失败用例修改了输入，触发更早的 OperationConflict。改为保留原输入但换入前一检查点，确认写前重算返回 InvalidInput、文件与见证未变、恢复后原提案仍待决 |
| 最终联合候选 | 31 个测试二进制，414 + 190 + 327 = 931 项通过，8 跳过，测试阶段 21.622 秒。范围限上述三个包。未运行完整工作区 CI 或生产发布 |

跳过项含由父测试显式调度的子进程入口、特定配置、本机性能测量和需要真实提供方的测试。不能把跳过计作通过。包测试在对应版本执行 `just fix -p` 和 `just fmt` 之前完成。首次格式化后只带回指定路径，未带回不相关文件。最终 86 份 Rust 变更文件在两台机器的格式化前后都重建摘要，最后两处差异为换行、缩进或尾逗号，见 [qualified.json](qualified.json)。保留上游较大枚举与未使用成员警告。未用格式化结果替换历史测试的二进制身份。

在有原始基线对象的仓库中，可按相对路径排序重算最终 Rust 源码集合的 SHA-256。原始测试固定在 2399047。后续 Agentd 变更另有独立的源码清单。

```sh
python3 -B - <<'PY'
import hashlib, json, pathlib, subprocess
from pathlib import Path
record = json.loads(Path("research/seven_cell_robust_credit/qualified.json").read_text())
target = "2399047e1810b88adcb018b7ec5642539c46a1c2"
paths = subprocess.check_output(
    ["git","diff","--name-only",record["base"],target,"--","codex-rs"],text=True).splitlines()
files = {p: subprocess.check_output(["git","show",target+":"+p]).decode() for p in paths}
raw = json.dumps(files, sort_keys=True).encode()
assert len(files) == record["validation"]["files"]
assert hashlib.sha256(raw).hexdigest() == record["validation"]["source_map_sha256"]
PY
```

[联合构建和加载](ARTIFACTS.md)从这里的 complete 目录取得查询、计数和 Rust 输出。九个研究模块另行一次性重建，两个独立进程加载，并执行四项文件与一致性检查。

## 3　HIA 时间核为何可以只用无符号 64 位指令

记 $H=8\cdot2^{24}$。接口使用带偏移量的 $x+H,y+H$，两个时间参数以微秒计。$1\le\tau\le86\,400\,000\,000$，$1\le\Delta t\le2^{64}-1$。Rust 的真实两次正时钟差至多 $2^{64}-2$。首步直接取驱动，后续只核对单个坐标的数值转移

$$
\operatorname{trunc}_0 \frac{\tau x+\Delta t\,y}{\tau+\Delta t}.
$$

[temporal_q24.hepta](temporal_q24.hepta) 以驱动 $y$ 为起点，修正幅度为 $\tau|x-y|/(\tau+\Delta t)$。把距离分成下整与上整两半，每个乘积不超过 $86\,400\,000\,000H<2^{64}$。若分母可表示，分别商余后以第一个余数和分母减第二个余数比较，避免直接把余数相加。若分母溢出，分母为 $M+s$，其中 $M=2^{64}-1$，$1\le s\le\tau$。设两个乘积为 $a\le b$。非零距离保证 $b\ge\tau$，所以 $M-b+s$ 可表示。总商只会是零或一，比较 $a$ 与 $M-b+s$ 即可判定和检测整除。最后按相对于偏移中点的方向修正非整除项，实现带符号向零取整。非法域返回 $M$。固定值原样保留。

[check_trace.py](check_trace.py) 用 Python 无界整数为每次结果独立计算期望值。224,644 个有效输入、8 个拒绝样例。其中 21,643 个输入的修正分子和分母同时超出 64 位。共享流另由实际 Rust `TemporalTraceConfigV1::step` 的 3,888 个结果逐坐标大端有符号编码后对摘要。结果见 [trace.json](trace.json)。这些检查限定在给定接口与本机编译物，未证明整个编译器对任意程序等价。

## 4　设备、锁定和审计复算

第一轮经 HeptaRuntime 的 Colab Tesla T4 执行 CUDA 距离排序和汇总，任务主体 4.863 秒。本地独立 CPU 路径 16.662 秒。两路径的 `counts.npy` 共 524,416 字节，文件摘要相同。版本、计时范围和硬件不同，不作吞吐加速比。GPU 程序为 [2b98268 的 panels.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2b98268c75e7a30382c63301f7a5e920356c4cdb/research/seven_cell_robust_credit/panels.py)，后续增加了可选分歧字段，默认 CPU 输出仍与原锁一致。运行实例已释放。Kaggle 接口尝试返回 HTTP 错误，无 Kaggle 结果。时间核与按需读取使用 CPU。私有路径、会话标识、原始日志和临时二进制不入库。

[coverage.py](coverage.py) 需要十个固定提交的树和指定范围的 blob 已经存在本地。它关闭缺失对象的自动抓取。全分支交集由 [coexist.py](coexist.py) 读取每行一个提交 ID、制表符、分支名的清单，所在仓库需有相应提交和树。初次全部树对象计数沿用上游 [inventory.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/68d5180bbc9602e38489528eb76b3cc565b6a800/research/seven_cell_20261224/inventory.py)。分支会变动，历史清单只公开摘要与统计。重新抓取会得到新的时间截面。

```sh
python3 -B "$lab/coverage.py" > "$work/coverage.json"
git for-each-ref --format='%(objectname)%09%(refname:strip=3)' refs/remotes/origin |
  awk '$2 != "HEAD"' > "$work/snapshot.tsv"
python3 -B "$lab/coexist.py" "$work/snapshot.tsv" > "$work/current.json"
```

先后顺序可从 Git 查看。[第一轮预案](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/fafc07d5e37d38c28c42971d1424e35d7b6cd8e8)、[第二轮预案](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/3df3f96555ca60e7a9b18d019001fca45b30fa43)、[第二轮锁定](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/5479f507338cc808dd8fbbccb15f56dafb755f16)、[付费读取预案](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/730f2921280cb59e012849de075d569d24519994)、[时间预案](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/c702a63d6c0ec806d135adfd1ad1c716bbfe3287)和[迁移锁定](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/aff74afbf635f9911899aac6d6a5b52807d5a5fe)。公开时间顺序不能提供独立托管或盲评资格。

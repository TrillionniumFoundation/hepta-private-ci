# 整体复算入口

[审计总览](README.md) · [分步骤构建与硬件限制](REPRODUCE.md) · [复算脚本](suite.py)

一条命令运行原始分类选择、时间规则交换、实际付费读取、HIA 到 Rust 再到 HIA、九模块重新构建与两次冷加载、资格迹、全组合评分和交付、共享预算、交叉分析、删一验证、两版批量核和全部 Python 测试。它不调用云调度器，不推送分支，不启用服务。只在受信 Linux x86-64 项目构建环境运行。

## 此次实跑

[整体复算记录](suite_run.json)包含 15 个步骤。全部完成，30 项 Python 测试通过。Rust 种群程序另起 24,644 次调用，在本次主机耗时 154.331959 秒，输出与旧记录一致。九份报告连同格式在内逐字节一致。两份已回收的 GPU 矩阵均通过核对。批量复测仍是展开版更快，现场打包中位数 189,195 纳秒，同轮 HIA 单行 500,315 纳秒，C 单行 60,962 纳秒。计时变化单独保留。

## 输入

以下从本分支项目根目录开始。先按[构建说明](REPRODUCE.md)的第 1、2 节取得固定 Hepta 检出、14 份 CSV、编译器、Python 依赖、GNU binutils、C 编译器和 Rust 种群 CLI。只运行整套命令时，可以略过分步命令里的两次 replay.py 调用。下方是除 14 份 CSV 外所需的 18 个文件，包含十个时间序列和八个分类来源。若已有同一提交的 Rdatasets 检出，直接复用。脚本只在本地读取这些输入，临时输出不需要加入 Git。

```sh
set -eu
lab="$repo/research/seven_cell_robust_credit"
rev=1dcc2bf5f955cc1224a3e1307256e1fe86b68dae
git clone --filter=blob:none --no-checkout https://github.com/vincentarelbundock/Rdatasets.git "$work/Rdatasets"
git -C "$work/Rdatasets" checkout "$rev" -- \
  csv/datasets/LakeHuron.csv csv/datasets/lynx.csv csv/datasets/Nile.csv \
  csv/datasets/UKgas.csv csv/datasets/USAccDeaths.csv csv/datasets/WWWusage.csv \
  csv/datasets/austres.csv csv/datasets/discoveries.csv csv/datasets/lh.csv csv/datasets/CO2.csv \
  csv/MASS/crabs.csv csv/MASS/fgl.csv csv/dslabs/olive.csv csv/palmerpenguins/penguins.csv \
  csv/DAAG/leafshape.csv csv/Stat2Data/Hawks.csv csv/openintro/cars04.csv csv/modeldata/bivariate_train.csv
root="$work/Rdatasets/csv"
cli="$CARGO_TARGET_DIR/debug/hepta-cell-population"
python3 -B "$lab/suite.py" "$work/Hepta" "$work/Datasets" "$root" "$cli" "$work/all"
```

输出目录必须是新路径，防止复用半完成的付费读取与选择记录。每步的输出和错误分开留存，任何检查失败会中止，不自动重复付费动作。仅当最后一项测试成功才写 done.json。检查摘要、模块名和状态版本。若重新编译 Rust 得到不同的 CLI 摘要，published_cli 字段为 false。它标识是否与公开记录的程序摘要相同。程序只公开源码与摘要，不分发该二进制。即使 CLI 版本不同，功能输出仍须通过完整比较。计时值不要求复现。

## GPU 与其他证据

默认在 CPU 重建首轮计数并与已回收的 T4 摘要核对。若已有本次实际回收的训练段矩阵，可给整体命令追加 `--derivatives` 和 `--optima` 对应的本地路径。脚本只在矩阵摘要与实际记录相符时才报告已核对。缺少两项时分别标明跳过。第三方可以按[资格迹](ELIGIBILITY.md)和[共享预算](SHARED.md)自行重建 CUDA 参照。新设备的浮点输出可能与历史字节不同，应按数值误差单独评价。没有重新申请 GPU 的复算不计为新 GPU 试验。

整体命令不重复执行 Cargo 测试、全分支抓取或证据量的事后分析。Rust 测试在联合源码构建阶段单独完成。若需要核对证据量，用整体输出目录再执行下面命令。源码交集复核另见[普通任务入口](HOST.md)。

```sh
python3 -B "$lab/evidence.py" "$root" "$work/all/complete" "$work/all/set/shared_credit.so" > "$work/evidence.json"
cmp "$work/evidence.json" "$lab/evidence.json"
```

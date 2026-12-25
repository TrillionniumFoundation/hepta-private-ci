# 复算与证据边界

[结论](README.md) · [定价、动力学和反解](THEORY.md) · [通信](SIGNAL.md) · [训练](TRAINING.md)

## 不重新训练即可核对数字

[批量复查程序](verify_research.py)会独立运行每项检查，汇总全部失败项并返回非零状态。只核查存档和合成输入，无需云端账户或原始媒体。在本仓根目录执行下列命令，首条只用标准库，第二条使用下面的数值环境和 C++17。省略 `--native` 可跳过对照内核的临时构建。

```bash
python3 tools/hcsn/hx_strip_20261224/verify_research.py --standard-library
python3 tools/hcsn/hx_strip_20261224/verify_research.py --native
```

以下命令从本仓根目录开始。汇总程序只依赖 Python 标准库。它检查任务、种子、留出人数、验证停止点、预测指纹、原生核与 FP32 分类一致性、顺序编辑与批量重算、因果前缀、量化传输及稀疏求解对照，然后打印正文的数值。汇总是对已保存观测的再计算。模型重建见后文。

```bash
cd tools/hcsn/hx_strip_20261224
python3 summarize.py
python3 review.py
python3 check_program.py
python3 check_holdout.py
python3 check_dictionary.py
python3 check_products.py
python3 check_quantized.py
python3 check_packets.py
python3 check_shd.py
python3 check_speech_write.py
```

以上十项只需 Python 标准库和仓内存档。首个汇总使用首批基线，`review.py` 同时核对更新的主树与跨分支清单。以下步骤另需本节的数值依赖。在本目录运行，不需要下载原始媒体或申请云资源。各 `check_*.py` 直接执行时须启用 Python 断言。云端结果的检查包括未格式化产物摘要、当时的任务源码摘要和训练记录交叉比较，不能替代重新训练。

```bash
export PYTHONPATH="$PWD:$PWD/..:${PYTHONPATH:-}"
python check_dynamics.py
python check_cuda.py
python check_adjoint.py
python check_mnist.py
python check_patch.py
python check_factor.py
python check_time.py
python check_smooth.py
python check_retrieval.py
python check_intensity.py
python check_chart.py
python check_transfer.py
python check_grow.py
python check_span.py
python check_prefix.py
python check_fashion.py
python check_flow.py --native
python check_writer.py
python orientation.py --review
python check_choice.py
python check_selection.py
python check_moment_editor.py
python check_retention.py
python check_precision.py
python check_incremental.py
python check_rehearsal.py
python check_quadratic.py
python check_kana.py
python check_layers.py
python check_auditory.py
python check_listener.py
python check_score_edit.py
python check_score_route.py
python check_carriers.py
python check_analog.py
python check_pilots.py
python check_views.py
python check_match.py
python check_single.py
python check_group_hia.py
python check_compact.py
```

| 重现实验 | 原理、命令与原始记录 |
|---|---|
| 跨帧定价、校正与整数账本 | [积分和复位](COHORT.md) · [训练、HIA](BALANCE.md) |
| 动态反解、共享写入与显式恢复 | [全局反解](INVERSE.md) · [低秩目标](PROGRAM.md) |
| 长轨迹、伴随和 256 种消息的两组全枚举 | [谱压缩](LONG.md) · [导数与终端读出](LONG_GRAD.md) |
| 配对视听、演员和台词隔离、核字典 | [特征提取](FUSION.md) · [追加样本](ADDITIONAL.md) · [量化与回退](DICTIONARY.md) |
| Colab 单文件任务 | [基本训练](CUDA.md) · [融合](ADJOINT.md) · [大划分](MNIST.md) · [空间结构和求解器](PATCH.md) · [时间层次](PYRAMID.md) · [连续可微表](SMOOTH.md) |
| 配对驱动写入两个塔 | [六选一检索](RETRIEVAL.md) · [三选一](INTENSITY.md) |
| 不同合约、可逆读出和恢复 | [五列表](CONTRACT.md) · [实际学习](CONTRACT_T4.md) · [反演](IDENTIFY.md) · [全网恢复](TRANSFER.md) |
| 仅给类别标签时的权重写入 | [有监督选择](GROW.md) · [共享子空间](SPAN.md) · [第一轮预算](PREFIX.md) · [迁移](FASHION.md) |
| 直接改写指定层 | [可调用接口、置换和留出选择](WRITER.md) |
| 窗口与反向 | [直接调用](FLOW.md) · [HIA 的实际训练路径](HIA_REVERSE.md) |
| 跨阶段写入 | [统计量](MOMENTS.md) · [同额存储](REHEARSAL.md) · [按类协方差](QUADRATIC.md) · [HIA 整数乘加](HIA_MOMENTS.md) |
| 微弱信号与合约梯度 | [差量递推及封装](PRECISION.md) |
| 字符迁移与压缩 | [Kuzushiji-MNIST](KANA.md) |
| 从观测写入每一层 | [教师训练、完整和最小观测](ALL_LAYERS.md) · [分段精度](SCALAR.md) |
| 语音脉冲输入 | [数据与基线](SHD.md) · [时钟](CLOCKS.md) · [直接写入](SPEECH_WRITE.md) · [权重与回放](LISTENER.md) |
| 同正则分数变换 | [判别头](SCORE_SPACE.md) · [HIA 逐行判断](HIA_SCORES.md) |
| 连续记忆、定标、终值量化 | [长序列恢复](DELAYED.md) |
| 跨模态预测与新评分头 | [条件均值](VIEWS.md) · [单条及成组匹配](MATCHING.md) · [HIA 训练矩](GROUP_HIA.md) |
| 新增和变动分支 | [差分重放](REFRESH.md) |

## 计算环境

本轮使用 Linux x86-64 CPU、Python 3.12.16、PyTorch 2.10.0+cpu、NumPy 2.3.5、SciPy 1.17.0、scikit-learn 1.8.0、mpmath 1.3.0、Git 和系统 C 工具链。独立任务和种子并发执行，每个进程单线程。已核对 [HeptaRuntime 的 Colab 和 Kaggle 接口](https://github.com/TrillionniumFoundation/hepta-runtime/blob/d47af0debb9c5dc3d07f334aa21ee8c9697b5f41/tools/cloud-compute/README.md)，后续经已配置的路由主机完成 [Colab T4 实验](CUDA.md)。其余标注为 CPU 的数据不变。未测能耗。

可学习合约和后续预算实验另在 HeptaRuntime 主机上使用 Python 3.14.4、PyTorch 2.10.0+cpu、NumPy 2.3.5、SciPy 1.16.3、scikit-learn 1.8.0、mpmath 1.3.0 完成生成与核验。视听实验使用 FFmpeg 7.1.6。T4 各页分别记录用于生成数据的软件与预热时间。`check_flow.py --native` 需要 C++17 编译器。只运行普通张量实现时去掉 `--native`。

以下命令均在本目录运行。外部数据放在临时目录，生成结果与仓内存档分离。主机已有等价环境时可跳过安装。

```bash
set -eu
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
export PYTHONDONTWRITEBYTECODE=1
export PYTHONPATH="$PWD:$PWD/..:${PYTHONPATH:-}"
work=$(mktemp -d)
out="$work/observations"
mkdir -p "$out"
python3.12 -m venv "$work/venv"
. "$work/venv/bin/activate"
python -m pip install --index-url https://download.pytorch.org/whl/cpu torch==2.10.0+cpu
python -m pip install numpy==2.3.5 scipy==1.17.0 scikit-learn==1.8.0 mpmath==1.3.0
python validate.py > "$out/gradients.json"
python phase.py > "$out/phase.json"
python indexed.py > "$out/indexed.json"
python renewal.py > "$out/renewal.json"
python ../boundary_channels_20261221/validate.py \
  --replay ../boundary_channels_20261221/OBSERVATIONS.json.gz \
  --output "$out/rust_replay.json"
```

## 数据及版本

- 笔迹使用[仓内协议](../fixed_upper_pilot_20261222/PROTOCOL.json)指向的两个完整归档成员，共 5,999/1,495 条轨迹。这里读取完整成员，原协议的 128/256 行选择不适用。开发集已曝光。
- 手写图像使用 `sklearn.datasets.load_digits`，按类别分层，随机状态 1224，1,347/450 张，每行作为一帧。
- [Free Spoken Digit Dataset](https://github.com/Jakobovski/free-spoken-digit-dataset/tree/26eb9aaf76e81b692f806f9140c2d2777410d7a1)使用六位说话人、3,000 个音频文件，按仓库 CC BY-SA 4.0 条款获取。按文件名排序，将文件名、零字节和各文件 SHA-256 的原始字节串联后再求 SHA-256。结果为 `a2e8a660492f28d9eed6270b290d26cbc5c81d6077ce87d3c0ad5adf4d4ee696`。主实验每位每类编号 0–4 评估，其余训练。8 kHz 单声道、25 ms 窗、10 ms 步长，26 个 Mel 频带，16 个倒谱系数，时间均分八段。说话人留出与顺序加入另见 [TRAINING.md](TRAINING.md)。
- [UCI HAR](https://archive.ics.uci.edu/dataset/240/human+activity+recognition+using+smartphones)使用官方人员分离，共 7,352/2,947 窗。六个轴来自总加速度和机身陀螺仪，128 帧按每 16 帧计算平均值和对数标准差。内部验证为训练者 1、3、5。另设保留 128 帧的冻结特征实验，直接用全体 7,352 个训练窗拟合岭读出，不使用验证早停。笔迹、图像和语音任务内部验证按训练部分的 15% 分层抽取，随机状态 1729。验证协议按内层拟合部分再次中心化和缩放。
- [Tiny Shakespeare](https://github.com/karpathy/char-rnn/tree/6f9487a6fe5b420b7ca9afb0d7c078e37c1d1b4e/data/tinyshakespeare)用原始字节。[Pride and Prejudice](https://www.gutenberg.org/ebooks/1342)在校验原始字节后截取正文。数据摘要见 `language.py` 和 `matched.py`。镜像若改变换行、页眉或正文，程序会拒绝与旧结果混用。文库内容未打包进本目录。

```bash
git clone --filter=blob:none --no-checkout \
  https://github.com/Jakobovski/free-spoken-digit-dataset.git "$work/fsdd"
git -C "$work/fsdd" checkout --detach 26eb9aaf76e81b692f806f9140c2d2777410d7a1
export FSDD="$work/fsdd"
curl -fLsS https://archive.ics.uci.edu/static/public/240/human+activity+recognition+using+smartphones.zip \
  -o "$work/har_outer.zip"
unzip -p "$work/har_outer.zip" 'UCI HAR Dataset.zip' > "$work/har.zip"
export HAR="$work/har.zip"
git clone --filter=blob:none --no-checkout https://github.com/karpathy/char-rnn.git "$work/char"
git -C "$work/char" checkout 6f9487a6fe5b420b7ca9afb0d7c078e37c1d1b4e -- data/tinyshakespeare/input.txt
export TINY="$work/char/data/tinyshakespeare/input.txt"
curl -fLsS https://www.gutenberg.org/cache/epub/1342/pg1342.txt -o "$work/pg1342.txt"
export AUSTEN="$work/pg1342.txt"
```

## 独立实验入口

```bash
for seed in 11 37 83 127 211
do
  for task in pen digits speech
  do
    python bench.py "$task" "$seed" >> "$out/classification.jsonl"
    python probe.py "$task" "$seed" >> "$out/probes.jsonl"
    python population.py "$task" "$seed" >> "$out/population.jsonl"
  done
  for task in pen digits speech har
  do
    python quality.py "$task" "$seed" >> "$out/stopping.jsonl"
  done
  for fold in 0 1 2 3 4 5
  do
    python adapt.py "$fold" "$seed" >> "$out/adaptation.jsonl"
    python moments.py "$fold" "$seed" >> "$out/retention.jsonl"
  done
  python language.py "$seed" >> "$out/characters.jsonl"
  python sensors.py "$seed" >> "$out/sensors.jsonl"
done
python stream.py > "$out/stream.json"
python observe.py > "$out/observe.json"
python language_write.py > "$out/language_write.json"
python tracking.py > "$out/tracking.json"
python factor.py > "$out/factor.json"
python factor.py --mm-steps 128 > "$out/mm.json"
python matched.py tiny > "$out/tiny.json"
python matched.py novel > "$out/novel.json"
python sparse.py > "$out/sparse.json"
```

`probe.py` 从头重建模型，用本目录的 `classification.jsonl` 校验原预测。`sparse.py` 对照已保存的 `tiny.json` 和 `novel.json`。上述早期记录不含原音频、模型二进制或可部署权重，所需模型按固定种子在内存重建。单独提供的 [SHD 监听器](LISTENER.md)包括实际权重。重新生成事件另需 h5py 3.16.0，权重文件回退实验另需 safetensors 0.8.0。重复运行追加写入前应使用新的输出目录。不同硬件和数学库可能影响末位、同分排序和耗时。

## HIA 路径

[固定版本的 Hepta](https://github.com/TrillionniumFoundation/Hepta/tree/62649f3b05e84ef1309837de52958ca6df8fb923) 必须以 Git 工作树形式可见，以核对宿主汇编器版本。`check_strip.py` 生成的原生目标文件由系统 C 工具链链接成共享库。`deployment.py` 和 `pair.py` 会检查目标文件摘要，再调用 [C 批处理桥](apply.c)及[双通道桥](pair.c)。原生对象的字节一致性依赖目标平台和固定后端。

```bash
git clone --filter=blob:none --no-checkout \
  https://github.com/TrillionniumFoundation/Hepta.git "$work/Hepta"
git -C "$work/Hepta" checkout --detach 62649f3b05e84ef1309837de52958ca6df8fb923
export PYTHONPATH="$work/Hepta:$PWD:$PWD/.."
python check_strip.py > "$out/operator.json"
python deployment.py > "$out/deployment.json"
python pair.py > "$out/pair.json"
cp summarize.py heads.txt inventory.json branch_sources.json "$out/"
python "$out/summarize.py"
```

最后一次汇总读取新算出的所有实验和原始仓库清单。仅复制汇总程序、分支头和两个清单，不覆盖仓内记录。

## 复查仓库覆盖

[本轮主树](r2_inventory.json)以 c85ff8b89 为准。[源码清单](r2_sources.json)只读取匹配路径下列明的源码和文档扩展名。首轮汇总保留当时的统计数字。以下命令依据分支 ID 有序增量复算本轮清单。只需要主树的文件、各分支的目录元数据及选中的源文件，不要重建撤下的历史原始归档。使用隔离的浅克隆，已具备相应对象时可省略 fetch。

```bash
python inventory.py --commits > "$work/current.ids"
git fetch --no-tags --depth=1 --filter=blob:none --stdin origin < "$work/current.ids"
git ls-tree --full-tree -rz c85ff8b89a7111f5deb37e0c42434ab78dac2026 \
  | python -c 'import sys
for record in sys.stdin.buffer.read().split(b"\0"):
    if record and record.split()[1] == b"blob":
        print(record.split()[2].decode())' | sort -u > "$work/base.ids"
python sources.py --current --manifest > "$work/relevant.ids"
sort -u "$work/base.ids" "$work/relevant.ids" | git fetch --no-tags --no-write-fetch-head --stdin origin
python inventory.py --current > "$out/r2_inventory.json"
python sources.py --current > "$out/r2_sources.json"
cmp "$out/r2_inventory.json" r2_inventory.json
cmp "$out/r2_sources.json" r2_sources.json
```

跨分支树按内容身份去重，固定主树按路径计数。若任一提交已不可得，相应快照无法从当前远端完整重放。另取独立的 Git 引用前缀后可用 `python inventory.py refs/remotes/audit` 和 `python sources.py refs/remotes/audit` 重新获取活跃分支统计，主树仍使用明确固定的基线。跨帧实验步骤见[补充复算](BALANCE.md)。

## 4,096 帧和标定试验

从本研究目录出发，写入新的临时目录。以下两段独立。每条命令生成的数据用于下一步。已有两条共同后续的生成方式见 [LONG_GRAD.md](LONG_GRAD.md)。不同系统的进程耗时会变，近奇异方向的伪逆可能在平局时有差异。

```bash
set -eu
src=$PWD
out=$(mktemp -d)
export PYTHONPATH="$src:$src/..:${PYTHONPATH:-}"
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
cp carriers.json messages.json messages_new.json "$out/"
(
cd "$out"
python "$src/carrier_paths.py" --workers 6 > traces.jsonl
python -c 'import json,sys
print(json.dumps([json.loads(s) for s in sys.stdin],separators=(",",":")))' \
  < traces.jsonl > carrier_data.json
python "$src/carrier_paths.py" --derivatives > carrier_deriv.json
python "$src/carrier_eval.py" > carrier_eval.json
for series in flip analog gain pilot; do
  case $series in
    analog) end=7 ;;
    pilot) end=6 ;;
    *) end=3 ;;
  esac
  seq 0 "$end" | xargs -P 4 -I '{}' python "$src/${series}_paths.py" '{}' .
  python "$src/${series}_eval.py" > "${series}_metrics.json"
done
for k in carriers analog pilots; do python "$src/check_$k.py"; done
)
```

## 视听特征、单条评分和 HIA 汇总

先按 [FUSION.md](FUSION.md)、[ADDITIONAL.md](ADDITIONAL.md)、[INTENSITY.md](INTENSITY.md) 准备本地 `AV_CACHE` 与固定版本的 `CREMA` 指针仓，在 `AV_CACHE` 中保留 `files` 与三个 npz。前置步骤包括参数化的音视频解码、清单校验及分组。仅做归档检查无须解码。若只重新生成 Python 模型，到 `single_score.py` 为止即可。HIA 对象生成依赖上文钉住的 Hepta 版本。下例用 `HEPTA_SOURCE` 指向其源码目录。需要能导入 `hepta.cli` 的 Python 环境。

```bash
set -eu
src=$PWD
out=$(mktemp -d)
export PYTHONPATH="$out:$src:$src/..:${HEPTA_SOURCE:-}:${PYTHONPATH:-}"
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
cp media.json followup.json intensity_data.json "$out/"
python smooth_package.py "$out/smooth_device.py"
python contract_package.py "$out/chart_device.py"
(
cd "$out"
python "$src/audit_tracks.py" > tracks.json
cmp tracks.json "$src/tracks.json"
for t in A V ATI VTI; do
  python "$src/cross_view.py" "$t" .
  python "$src/cross_view.py" "$t" . --extra
done
for t in A V AT VT ATI VTI; do
  python "$src/script_view.py" "$t" .
  python "$src/match_views.py" "$t" .
done
for t in A V; do python "$src/single_score.py" "$t" .; done
for k in views match single; do python "$src/check_$k.py"; done
for k in moment_pair bounded_pair; do
  python -c 'from hepta.cli import hia_main;raise SystemExit(hia_main())' \
    build "$src/$k.hepta" -o "$k.o"
done
for t in A V; do
  python "$src/group_fit.py" "$t" . --object moment_pair.o
  python "$src/plane_fit.py" "$t" . --old moment_pair.o --block bounded_pair.o
  python "$src/compact_eval.py" "$t" . --object bounded_pair.o
done
python "$src/check_group_hia.py" --objects moment_pair.o bounded_pair.o
python "$src/check_compact.py"
)
```

单独核对两个本机对象可在存档目录运行最后一条命令并给出二者的实际路径。训练与重建须在相同的数值环境中执行，程序会在预测摘要漂移时退出。原始帧、音频及解码缓存不进入 Git。原实验按方向并发，上例逐方向执行可降低峰值内存。报告的时间不应与不同环境的再运行逐字比较。

## 重发模型、稳定性、锁存和受试者轮换

下列各段从本目录开始。使用 Bash、先前的 `HAR`、`TINY` 和 `AUSTEN` 绝对路径。使用外部临时目录写记录。先核对[解析误差](ROLL_ERROR.md)和[反馈相变](ROLL_PHASE.md)，再实际运行写入和延迟。小数舍入、模型选择和秩检验在硬件切换时可能产生不同结果。存档对照须保留不一致信息。

```bash
set -eu
src=$PWD
out=$(mktemp -d)
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
export PYTHONPATH="$out:$src:$src/..:${PYTHONPATH:-}"
(
cd "$out"
python "$src/roll_bounds.py" > roll_bounds.json
python "$src/check_roll.py" --native > roll_numeric.json
python "$src/check_curve_box.py" --save curve_boxes.json
python "$src/roll_phase_box.py" --save roll_phase.json
python "$src/check_roll_phase.py" --save roll_phase_numeric.json
for t in ALL TINY AUSTEN; do python "$src/roll_memory.py" "$t"; done
python "$src/roll_tail.py" --save roll_tail.json
python "$src/check_roll_memory.py" --text-data
python "$src/check_curve_box.py"
python "$src/roll_phase_box.py"
python "$src/check_roll_phase.py"
python "$src/roll_tail.py"
)
```

重走活动识别前面 128 帧和所有分组头。`HAR` 指向内层 zip。只要运行已交付的权重，可在本目录有数据时直接执行 `python check_roll_paired.py --data`、`python check_roll_stream.py --native --har` 和 `python check_roll_compact.py --native --data`。完整重训含不同预算。相同折与相同种子须在同一数值环境重跑。不同折可以并发，计时对比保留折内原先的顺序。

```bash
set -eu
src=$PWD
out=$(mktemp -d)
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
export PYTHONPATH="$out:$src:$src/..:${PYTHONPATH:-}"
cp roll_transform.json "$out/"
git show 765f83b938d9074ec518467fe784c4bd92be5db7:tools/hcsn/hx_strip_20261224/roll_extend.py > "$out/legacy.py"
(
cd "$out"
for seed in 11 37 83 127 211; do
  python "$src/roll_har.py" "$seed" .
  python "$src/roll_teachers.py" "$seed"
  python "$src/roll_write.py" "$seed" "roll_write_$seed.json"
  python "$src/roll_min_eval.py" "$seed"
  python "$src/roll_log.py" "$seed"
done
for arm in roll call put linearized noqueue ssm lif tanh raw; do
  python "$src/roll_spatial.py" "$arm"
done
python "$src/roll_cross.py" --serial
python "$src/roll_cross.py" --fold {0..9}
for t in heads route size paired; do python "$src/roll_$t.py" {0..10}; done
python legacy.py {0..14}
python "$src/roll_warm.py" {0..14}
for t in har write spatial cross heads route size extend; do python "$src/check_roll_$t.py"; done
python "$src/check_roll_min.py" --native
python "$src/check_roll_paired.py" --data
python "$src/check_roll_stream.py" --native --har
python "$src/check_roll_compact.py" --native --data --save roll_compact.json
)
```

[校准记录](ROLL_EXTEND.md)同时保留原版和修订版。`legacy.py` 是生成原 40 轮 BP 和原温度臂的固定提交，浅克隆须先取该提交。`roll_warm.py` 用修正的温度重算受影响部分。若仅需运行当前版，`python "$src/roll_extend.py" {0..14}` 写入独立的 `roll_corrected_*.json`，不会覆盖历史比较所需文件。

## 静息逆、听觉和 HIA

先按 [SHD](SHD.md) 和 [时钟重建](CLOCKS.md) 把原始事件与 `bands.npz` 准备到工作数据目录，`shd` 指向该目录的绝对路径。`HEPTA_SOURCE` 见前节。只重训语音时，到 `check_roll_audio.py` 就可结束。对象文件在 x86-64 Linux 上组装和执行。

```bash
set -eu
src=$PWD
out=$(mktemp -d)
export PYTHONPATH="$out:$src:$src/..:${HEPTA_SOURCE:-}:${PYTHONPATH:-}"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
cp shd_counts.json progress_clock.json "$out/"
python contract_package.py "$out/chart_device.py"
(
cd "$out"
python "$src/speech_folds.py" "$shd" > speech_folds.json
for split in official fold; do
  python "$src/roll_audio.py" "$shd" . "$split" {0..4}
done
python "$src/check_roll_audio.py"
python -c 'from hepta.cli import hia_main;raise SystemExit(hia_main())' \
  build "$src/rest_filter.hepta" -o "$out/filter.o"
python "$src/check_rest_hia.py" --object "$out/filter.o" --save rest_filter.json
python "$src/rest_speech.py" "$shd" . --object "$out/filter.o"
python "$src/check_rest_speech.py"
)
```

## 内容寻址、改写、位监督

所有脚本从本目录启动。`CREMA` 和 `AV_CACHE` 设置同[视听特征](FUSION.md)和[追加演员](ADDITIONAL.md)，这里只需 `panel.npz` 和 `followup.npz`。此次从原始指针重新核对 2,064 个媒体。按原约定跳过两个已知损坏容器。FFmpeg 7.0.2 静态版在两批上复现 7.1.6 生成的 16 个数组摘要。8.0.1 得到的静帧和运动摘要均不同。不同 FFmpeg 使用分离的数据目录以避免复用旧的逐文件缓存。程序只接受与本仓元数据一致的特征。

只加载模型请参阅 [AV_BOUNDARY.md](AV_BOUNDARY.md)。全量重训用下列命令。新临时目录中生成分数缓存、选型记录、分组计数及三种写入。五个 BP 种子和一个直接写入批次可在各循环内并发。本次使用 HeptaRuntime 的 CPU 环境。`--replay` 依赖生成的分数缓存，运行时会再展开相同噪声路径。用当前脚本重建自己的记录时，核对新结果与本仓摘要，防止不同库生成的不同模型被当作同一实例。

```bash
set -eu
src=$PWD
out=$(mktemp -d)
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
export PYTHONDONTWRITEBYTECODE=1
export PYTHONPATH="$out:$src:$src/..:${HEPTA_SOURCE:-}:${PYTHONPATH:-}"
python smooth_package.py "$out/smooth_device.py"
python contract_package.py "$out/chart_device.py"
(
cd "$out"
for i in {0..5}; do python "$src/roll_address.py" "$i"; done
python "$src/roll_switch.py" select
for i in {0..5} longest; do python "$src/roll_switch.py" "$i"; done
for t in scale router risk short long; do python "$src/roll_decision.py" "$t"; done
for i in {0..5} selected; do python "$src/roll_fisher.py" "$i"; done
python "$src/check_roll_actors.py" --save roll_actors.json
python "$src/check_roll_actors.py"
for t in switch decision fisher; do python "$src/check_roll_$t.py" --replay; done
for i in {0..4}; do python "$src/roll_bits.py" "$i"; done
for t in null near; do python "$src/roll_bits_null.py" "$t"; done
python "$src/check_roll_bits.py"
)
```

复算 HIA 要求能够导入固定提交的 `hepta.cli`。`out` 沿用上一段，使用完整绝对路径。在检查已发布的 PyTorch 网络时，模块默认从其源码目录读取成套的参数和标准化文件，改测新权重可向 `AVBoundaryMemory(root=...)` 传入包含两份文件的目录。在原始特征、库版本与二进制均匹配时，下列代码交叉核对已发布的读出符号。

```bash
(
cd "$out"
python -c 'from hepta.cli import hia_main;raise SystemExit(hia_main())' \
  build "$src/byte_mix.hepta" -o "$out/byte_mix.o"
for name in stress tower field; do
  python "$src/byte_mix.py" "$name" --object "$out/byte_mix.o"
done
python "$src/byte_guard.py" --object "$out/byte_mix.o"
python "$src/check_byte_mix.py" --object "$out/byte_mix.o" --replay
python "$src/roll_view_stats.py" --save roll_view_stats.json
cmp "$src/roll_view_stats.json" roll_view_stats.json
cmp "$src/roll_field.json" roll_field.json
python "$src/check_av_boundary.py" --data --save av_boundary.json
cmp "$src/av_boundary.json" av_boundary.json
)
```

等宽的重发键与时间残量使用上面的特征和配对记录。先生成五份键，再按验证结果重放。运行目录与前两段相同。

```bash
(
cd "$out"
for i in {0..4}; do python "$src/roll_channel.py" "$i"; done
for kind in write lbfgs; do python "$src/roll_channel.py" "$kind"; done
for i in {0..4} fixed; do python "$src/roll_residual.py" "$i"; done
python "$src/check_roll_channel.py"
)
```

完成等宽试验并生成统计量后，从训练组一次写出双极性权重，再用解码特征重放。发布权重由模块直接加载，`cmp` 验证新旧文件的字节一致性。

```bash
(
cd "$out"
python "$src/write_bipolar.py"
cmp "$src/roll_bipolar.json" roll_bipolar.json
python "$src/check_av_bipolar.py" --data --save av_bipolar.json
cmp "$src/av_bipolar.json" av_bipolar.json
)
```

### 概率质量与单状态随机写入

依次生成位监督记录、物理按位重放、单状态末端导数、完整权重计时及省去外积后的结果。调参使用原始 24 组验证集。时间与库版本有关，不要求用时逐字节相同。各轮的权重临时文件只保存在工作目录。

```bash
(
cd "$out"
for i in {0..4}; do python "$src/roll_mass_fit.py" "$i"; done
for power in 1 64; do
  for precision in 32 64; do
    python "$src/roll_mass_av.py" "$precision" "$power"
  done
  for i in {0..3}; do python "$src/roll_dither_av.py" "$power" "$i"; done
done
for scale in 8 64 512; do python "$src/roll_dither_grad.py" "$scale"; done
python "$src/check_roll_mass.py"
python "$src/check_roll_dither.py"
for i in {0..4}; do python "$src/roll_weak.py" "$i"; done
python "$src/roll_weak_clock.py"
python "$src/roll_weak_terminal.py"
python "$src/check_roll_weak.py"
python "$src/roll_fast_bits.py"
python "$src/roll_tune.py"
python "$src/roll_sep_error.py"
python "$src/check_roll_fast_bits.py"
)
```

完整时序协方差按与位监督相同的环境复算，并保持相同的时间预算顺序。

```bash
(
cd "$out"
python "$src/roll_krylov.py"
python "$src/check_roll_krylov.py"
)
```

### 冻结跨语料复算

先复算上面的源训练，包括快速位监督和调参，再放入 [RAVDESS 官方语料](https://zenodo.org/records/1188976)。此段会下载约 13.36 GB 的语音视频，按演员验证并清除每一个临时压缩包。遵守数据提供者的 CC BY-NC-SA 4.0 许可。原始特征留在工作目录。本次两个解码环境均使用 FFmpeg 7.0.2 静态版本。精确摘要复算要求相同的训练和数值环境。也可在发布目录直接运行 `python check_roll_rav.py` 检查已有统计。

```bash
(
cd "$out"
python "$src/roll_rav_models.py"
mkdir -p public_rav
(cd public_rav && python "$src/roll_rav_media.py" {1..24})
python "$src/roll_rav.py"
python "$src/check_roll_rav.py" --replay
cmp "$src/roll_rav.json" roll_rav.json
)
```

位监督条件矩重写使用同一 CREMA-D 工作目录、五套已发布的编码和前面的完整信息方程。

```bash
(
cd "$out"
for i in {0..4}; do python "$src/roll_latent.py" "$i"; done
python "$src/check_roll_latent.py"
)
```

同一输入、验证位和键的条件能量及步长实验。历史的 HAR 暖启动脚本另见上文。

```bash
(
cd "$out"
python "$src/roll_moment_step.py"
python "$src/check_roll_moment_step.py"
)
```

完成两项语料的冻结对照后，以原始源验证位进行校准和按人复核。

```bash
(
cd "$out"
python "$src/roll_calibrate.py"
python "$src/check_roll_calibrate.py"
)
```

同目标的三实现、两损失与五种更新预算。预热后每个种子的任务顺序由脚本固定，重新运行时机器负载会改变计时。

```bash
(
cd "$out"
python "$src/roll_objective.py"
python "$src/check_roll_objective.py"
)
```

### 固定旧面额的解析解

在发布目录及开头的参考 Python 环境即可直接运行。生成数值记录可在独立输出目录调用原脚本加 `--save`。

```bash
python check_nominal.py
(cd "$out" && python "$src/check_nominal.py" --save)
```

在相同的解析环境中运行固定面额时钟和表界。常规检查重做较短路径，下面命令同时重做两套 4,096 帧的延迟误差实验。

```bash
python check_nominal_flow.py --full
(
cd "$out"
python "$src/nominal_bounds.py" > nominal_bounds.json
python "$src/check_nominal_flow.py" --save
)
```

半数留存与长时间扰动。较短的重放在标准测试中，`--save` 重做每个 2,048 帧试验。

```bash
(
cd "$out"
python "$src/nominal_difference.py" > nominal_difference.json
python "$src/check_nominal_stress.py" --save
python "$src/check_nominal_stress.py"
)
```

### 固定面额的听觉实验和检查点重放

先准备前文的 SHD 七频带、五折数据和源参考记录。`src`、`out`、`shd` 均为绝对路径。在发布目录运行训练命令，以读取现有时钟与划分摘要。检查器从工作目录读取新结果，并与发布目录中的原重发、线性、LIF 和 tanh 进行核对。首次编译需要支持 C++17 的本地主机。

```bash
(
cd "$src"
python check_nominal_native.py --native
for split in official fold; do
  for i in {0..4}; do
    python nominal_audio.py "$shd" "$out" "$split" "$i"
  done
done
(
cd "$out"
for f in "$src"/roll_audio_{official,fold}_*.json "$src"/{progress_clock,shd_counts,speech_folds}.json; do
  test -e "$(basename "$f")" || ln -s "$f" .
done
python "$src/check_nominal_audio.py" --replay "$shd" "$out"
)
)
```

使用以上未改动的 200 套权重及输出目录。检查点按原始内容摘要核验。校准实验只读取未标注片段编辑参数。

```bash
(
cd "$out"
for split in official fold; do
  for i in {0..4}; do
    python "$src/nominal_edit.py" "$shd" "$out" "$split" "$i"
    python "$src/nominal_pilot.py" "$shd" "$out" "$split" "$i"
    python "$src/nominal_shift.py" "$shd" "$out" "$split" "$i"
    python "$src/nominal_cov.py" "$shd" "$out" "$split" "$i"
  done
done
python "$src/check_nominal_edit.py"
python "$src/check_nominal_pilot.py"
python "$src/check_nominal_shift.py"
python "$src/check_nominal_cov.py"
)
```

沿用上述校准和前文固定的 HIA 宿主版本。此处编译的是实际编辑所需的整数乘加。

```bash
(
cd "$out"
python -c 'from hepta.cli import hia_main;raise SystemExit(hia_main())' \
  build "$src/pilot_dot.hepta" -o "$out/pilot_dot.o"
python "$src/pilot_dot.py" "$out/pilot_dot.o" "$shd" "$out" stress
for split in official fold; do
  for i in {0..4}; do
    python "$src/pilot_dot.py" "$out/pilot_dot.o" "$shd" "$out" "$split" "$i"
  done
done
python "$src/check_pilot_dot.py" --object "$out/pilot_dot.o"
)
```

重启选择、条件积分与定价方程。默认校验重做每组的递推和差分，完整模式加做每一组的年龄空间积分。

```bash
python check_restart.py --full
(cd "$out" && python "$src/check_restart.py" --save)
```

绝对边界重启算子。带 `--full` 重做 4,096 帧、完整区间和 160 万条周期采样的对照。

```bash
python check_restart_wire.py --full
(
cd "$out"
python "$src/restart_box.py" --save
python "$src/check_restart_wire.py" --save
)
```

相变证明、发放计数与低精度消息。相位轨迹与漂移实验较长，归档默认复核其摘要、理论系数和数值控制。下面命令也重放原始轨迹。在源目录用同一环境运行短检查时可以不加 `--full`。

```bash
(
cd "$out"
python "$src/restart_phase_box.py" --save
python "$src/restart_phase.py"
python "$src/restart_drift.py"
python "$src/restart_count.py" --save
python "$src/check_restart_phase.py"
python "$src/restart_precision.py"
python "$src/check_restart_precision.py" --full
python "$src/restart_log_box.py" --save
python "$src/check_restart_log.py" --save
python "$src/restart_fit.py" --save
python "$src/restart_fit.py" --full
)
```

双通道核需要 C++17。默认复核整数结点、插值误差与已归档的结果，附加选项重新编译和对照。

```bash
python check_restart_native.py --native
(cd "$out" && python "$src/restart_table.py" --save && python "$src/check_restart_native.py" --save)
```

按帧价格拟合和双层模型。重用 SHD 原始划分、五折及已有的历史基线记录。含 220 份权重的 NPZ 生成在外部目录，仓内存档仅保留验证摘要、耗时和学习曲线。

```bash
(
cd "$src"
for i in -1 {0..4}; do python restart_trial.py "$shd" "$out" "$i"; done
for split in official fold; do
  for i in {0..4}; do python restart_audio.py "$shd" "$out" "$split" "$i"; done
done
cd "$out"
for f in "$src"/nominal_audio_{official,fold}_*.json "$src"/{progress_clock,shd_counts,speech_folds}.json; do
  test -e "$(basename "$f")" || ln -s "$f" .
done
python "$src/check_restart_trial.py"
python "$src/check_restart_audio.py" --replay "$shd" "$out"
)
```

上节生成逐帧存档后，在原始 SHD 数据与相同五折上生成整句拟合。

```bash
(cd "$src" && python restart_pool.py "$shd" "$out" -1 0 1 2 3 4)
(cd "$out" && python "$src/check_restart_pool.py")
```

设备上的位置相关性对照。构建使用相同目录下的 C++、CUDA 模板、结点和已验证的驱动调用。CPU 缩小回放可检查编译与导数，最后一行需要单个 CUDA 设备和 NVRTC。

```bash
python check_restart_device.py
python restart_device_package.py "$out/pool_job.py"
(cd "$out" && python -c 'import pool_job; pool_job.measure(True)')
(cd "$out" && python pool_job.py)
```

四模态共享权重。在上文准备 CREMA-D 及 RAVDESS，并生成 `chart_device.py`、`smooth_device.py` 后执行。`public_rav` 目录放在输出目录中。复算时保持程序本身和标准化数据都在原目录，验证摘要的脚本从当前目录读取本批记录。

```bash
(
cd "$src"
for i in {0..4};do python restart_modal.py "$out" "$i";done
cd "$out"
python "$src/check_restart_modal.py" --replay "$out"
)
```

只给时间均值，在相同读出下复核新的割线更新。

```bash
python check_restart_solve.py
python restart_solve_package.py "$out/solve_job.py"
(cd "$out" && python -c 'import solve_job as a; a.case(a.create(True),137,128,2048,2)')
(cd "$out" && python solve_job.py)
```

字符因果预测。将 [字符文件](https://raw.githubusercontent.com/karpathy/char-rnn/master/data/tinyshakespeare/input.txt) 另存为输出目录的 `shakespeare_bytes.txt`。默认短检查不用原文。完整计数和 CPU 缩小检查先验证输入摘要。设备版本会读取同一公开文件。

```bash
python check_restart_char.py --file "$out/shakespeare_bytes.txt"
python restart_char_package.py "$out/char_job.py"
(
cd "$out"
python "$src/restart_char_counts.py" shakespeare_bytes.txt
python -c 'import char_job as a; a.run_char("shakespeare_bytes.txt")'
python char_job.py
)
```

用相同输入重新打包稀疏分布。首条包含逐行因果对照和地址重算。第二条在输出目录保存实际码流与汇总。

```bash
python check_restart_sparse.py --file "$out/shakespeare_bytes.txt"
(cd "$out" && python "$src/restart_sparse.py" shakespeare_bytes.txt)
```

双时刻定价实验复用同一语料与训练器。

```bash
python check_restart_pair.py
python restart_pair_package.py "$out/pair_job.py"
(cd "$out" && python -c 'import pair_job as a; a.run_char("shakespeare_bytes.txt")')
(cd "$out" && python pair_job.py)
```

高斯权重和均值观测的总体风险。默认重新核对区间、积分估计与抽样界。完整模式以四个固定种子重放全部价格及其 VJP。

```bash
python check_restart_information.py --full
(cd "$out" && for i in {0..3}; do python "$src/restart_information.py" "$i"; done)
```

比较四种单位范数读出与完整路径。

```bash
python check_restart_probe.py
python restart_probe_package.py "$out/probe_job.py"
(cd "$out" && python -c 'import probe_job as a; a.compare(a.create(True),123,True,32,512,3)')
(cd "$out" && python probe_job.py)
```

同一满秩设计下的风险分离。前两条复算解析常数、矩阵、设备记录与方法清单。第三、四条生成实际单文件程序并对比两种观测实现。

```bash
python check_rotation.py
python check_restart_rotation.py
python restart_rotation_package.py "$out/rotation_job.py"
(cd "$out" && python -c 'import rotation_job as a; a.sensitivity(a.create(True))')
(cd "$out" && python rotation_job.py)
```

在线字节写入和九策略混合。输出目录使用前述 `shakespeare_bytes.txt` 和 `pg1342.txt` 的同样版本。第二条还逐项比较原始元组计数与所有外测损失。

```bash
if ! test -e "$out/pg1342.txt";then ln -s "$AUSTEN" "$out/pg1342.txt";fi
python check_restart_online.py --root "$out"
(cd "$out" && for k in tiny austen;do python "$src/restart_online.py" "$out" "$k";done)
```

在同样的文本上重放 HIA。使用上述 Hepta 源码路径。最后一步在输出目录重建结果，要求在线实验已在该目录生成两份记录。

```bash
PYTHONPATH="$HEPTA_SOURCE:$PYTHONPATH" python -c 'from hepta.cli import hia_main;raise SystemExit(hia_main())' \
  build "$src/online_cdf.hepta" -o "$out/online_cdf.o"
python check_cdf.py --object "$out/online_cdf.o"
(cd "$out" && python "$src/cdf_validation.py" "$out/online_cdf.o" "$out")
```

重放平滑选择，逐项核验训练表、旧网格、每步新目标和预测指纹。第二条在已生成在线记录的目录中另存结果。

```bash
python check_restart_grid.py --root "$out"
(cd "$out" && for k in tiny austen;do python "$src/restart_grid.py" "$out" "$k";done)
```

稀有转移的有理数复核与原文重放。复用刚才的同一 HIA 对象，保留旧的加一记录以作对比。

```bash
python check_restart_tail.py --object "$out/online_cdf.o"
(cd "$out" && python "$src/restart_tail.py" "$out/online_cdf.o" "$out")
```

字符网络可直接用仓库中的 8 位权重，前两条不需要原文。完整重建先产生静态 256 步表，再编译四份权重。最后一条用 C++ 每帧遍历每个单元并核对独热化简。

```bash
python restart_boundary_model.py 'To be, or not to ' --dense
python check_restart_compile.py --native
(cd "$out" && python "$src/restart_decouple.py" . && python "$src/restart_compile.py" .)
cmp "$out/boundary8.hxb" boundary8.hxb
python check_restart_compile.py --native --root "$out"
(cd "$out" && python "$src/restart_select.py" .)
```

匹配窗口和独立重置的同权重试验。CPU 参考用原始训练器。GPU 作业额外保留重置分离和滑动注意力。无需重新训练即可用第一条重建六张计数表并对照。

```bash
python check_restart_context.py --root "$out"
python restart_context_package.py "$out/context_job.py"
python restart_decouple_package.py "$out/tempo_job.py"
(cd "$out" && PYTHONPATH="$out:$PYTHONPATH" python "$src/restart_context_cpu.py" . 409)
(cd "$out" && python -c 'import tempo_job as a; a.run_context("shakespeare_bytes.txt")')
(cd "$out" && python tempo_job.py)
```

可变成本差的反传和增益写入。前两项只需权重与存档，第三项从原始文本复做每一次选择，第四项另存结果。

```bash
python check_restart_jet.py --native
python check_restart_jet_fit.py
python check_restart_jet_fit.py --root "$out"
(cd "$out" && python "$src/restart_jet_fit.py" .)
```

有限群体的期望和梯度。第一条含最大规模的全计数求和。后两条在独立输出目录中重建，CPU 抽样会有环境相关的随机数差异。

```bash
python check_renewal.py --full
(cd "$out" && python "$src/renewal_exact.py")
(cd "$out" && python -c 'import json,renewal_job as r;print(json.dumps(r.run("cpu",16384),allow_nan=False,separators=(",",":")))' > renewal_cpu.json)
```

复验有限群体的方差校正。第一条核对全部理论预测与存档，最后一条在与原记录相同的样本量上重新模拟。

```bash
python check_renewal_correction.py --full
(cd "$out" && python "$src/renewal_panel.py" && python "$src/renewal_predict.py")
python renewal_package.py "$out/fluct_job.py"
(cd "$out" && python -c 'import torch,json,fluct_job as f;torch.set_num_threads(2);print(json.dumps(f.run("cpu",samples=49152),allow_nan=False,separators=(",",":")))' > fluct_cpu.json)
```

用既有 SHD 的 bands、bins 和五个 fold 文件重建编码器和九个读出。最后一条使用刚写出的模型，要求与存档使用相同 Torch 和随机序列。每条命令从研究目录调用。

```bash
python check_renewal_audio.py
python renewal_audio.py "$shd" "$out/renewal" official 0 1 2 3 4
python renewal_audio.py "$shd" "$out/renewal" fold 0 1 2 3 4
python renewal_reload.py "$shd" "$out/renewal" "$src" 0 1 2 3 4
```

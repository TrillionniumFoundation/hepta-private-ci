# 复算与证据边界

[结论](README.md) · [定价、动力学和反解](THEORY.md) · [通信](SIGNAL.md) · [训练](TRAINING.md)

## 不重新训练即可核对数字

以下命令从本仓根目录开始。汇总程序只依赖 Python 标准库。它检查任务、种子、留出人数、验证停止点、预测指纹、原生核与 FP32 分类一致性、顺序编辑与批量重算、因果前缀、量化传输及稀疏求解对照，然后打印正文的数值。汇总是对已保存观测的再计算。模型重建见后文。

```bash
cd tools/hcsn/hx_strip_20261224
python3 summarize.py
```

## 计算环境

本轮使用 Linux x86-64 CPU、Python 3.12.16、PyTorch 2.10.0+cpu、NumPy 2.3.5、SciPy 1.17.0、scikit-learn 1.8.0、mpmath 1.3.0、Git 和系统 C 工具链。独立任务和种子并发执行，每个进程单线程。已核对 [HeptaRuntime 的 Colab 和 Kaggle 接口](https://github.com/TrillionniumFoundation/hepta-runtime/blob/d47af0debb9c5dc3d07f334aa21ee8c9697b5f41/tools/cloud-compute/README.md)，后续经已配置的路由主机完成 [Colab T4 实验](CUDA.md)。其余标注为 CPU 的数据不变。未测能耗。

以下命令均在本目录运行。外部数据放在临时目录，生成结果与仓内存档分离。主机已有等价环境时可跳过安装。

```bash
set -eu
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
export PYTHONDONTWRITEBYTECODE=1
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

`probe.py` 从头重建模型，用本目录的 `classification.jsonl` 校验原预测。`sparse.py` 对照已保存的 `tiny.json` 和 `novel.json`。记录中不含原音频、模型二进制或可部署权重。所需模型按固定种子在内存重建。重复运行追加写入前应使用新的输出目录。不同硬件和数学库可能影响末位、同分排序和耗时。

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

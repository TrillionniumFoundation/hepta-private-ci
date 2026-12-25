# 复算与使用

[研究结论](README.md) · [全仓审计](AUDIT_ZH.md) · [材料索引与 SHA-256](MANIFEST.sha256)

## 环境

从本仓检出本目录所在提交。下列命令在仓根开始，使用 Linux x86-64、Python 3.12.16、PyTorch 2.10.0+cpu、NumPy 2.3.5、SciPy 1.17.0、mpmath 1.3.0、h5py 3.16.0，绘图使用 Matplotlib 3.10.8 和 Noto Sans CJK。脚本保留 Python 断言。大部分复查不需要登录或 GPU。GitHub 的其他历史分支需有本仓读权限。

```bash
export ROOT="$PWD"
export M="$(mktemp -d)"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
cd tools/hcsn/paired_renewal_20261225
sha256sum -c MANIFEST.sha256
python3 summarize.py > "$M/measures.json"
python3 evidence.py > "$M/evidence.json"
python3 compare_quotes.py > "$M/compare.json"
cmp measures.json "$M/measures.json"
cmp evidence.json "$M/evidence.json"
cmp compare.json "$M/compare.json"
```

三个汇总使用存档、Python 标准库和 NumPy，核对掩码、参与者、决策、重放误差、时间阈值和方法差值。重跑训练的时间一般会变。每次复现写入独立的临时目录，避免覆盖归档。

## 直接运行一个窗口

[推理程序](infer.py)只需 NumPy、PyTorch 和本目录源码、[训练集统计量](calibration.json)、[权重](har113.json)及[价格表](curve.json)。无须下载训练集。接收不含对象的数值型 NumPy .npy 文件，形状为 (128,6) 或 (N,128,6)。列顺序为总加速度 xyz（重力加速度单位）、身体陀螺仪 xyz（弧度每秒），采样率 50 Hz，需与原 UCI HAR 的设备方向和信号预处理一致。程序逐行给出零基类别索引、名称和六个未校准的分类分数。未测任意手机上的迁移表现。

```bash
python3 infer.py /path/to/windows.npy
```

已有完整数据时，在下文下载之后可运行 `python3 infer.py "$M/har.zip" --verify` 检查拟合统计量与全部测试判断的正误位图。`--calibrate` 仅向标准输出打印校准参数。

## 已保存的模型和梯度

```python
import torch
from deploy import restore
from paired import PairedEncoder
from quotes import QuotedNetwork, step_block, recover

model = restore()
x = torch.randn(4, 8, 12)
first, state = model.stream(x[:, :3])
second, _ = model.stream(x[:, 3:], state)
logits = model.head(torch.cat((first, second), 1).mean(1))
torch.testing.assert_close(logits, model(x), rtol=1e-4, atol=1e-5)

quoted = QuotedNetwork(PairedEncoder(dim=12, width=24, classes=6).double())
signals = x.double().requires_grad_()
loss = quoted(signals).square().mean()
loss.backward()
assert signals.grad.isfinite().all()
prices, local_state, speed = step_block(signals.detach())
torch.testing.assert_close(recover(prices), speed, atol=1e-10, rtol=0.)
```

`restore()` 加载 [HAR 113](har113.json) 的两个固定合同层和头，表格为 [curve.json](curve.json)。输入是按 [sensors.py](sensors.py) 处理的张量，顺序为总加速度 xyz、身体角速度 xyz 的帧均值，接同序的对数标准差。每段 16 个采样点、每窗八段，零状态开始。均值和尺度由原数据的拟合部分计算。类别从 0 起为走路、上楼、下楼、坐、站、躺。示例中的随机输入仅检验接口。第二个模型新建、使用原合同双精度公式，需单独训练。`step_block` 的第一项是输出边界，后两项仅作本地状态传递和复核。

```bash
python3 pricing.py > "$M/curve.json"
cmp curve.json "$M/curve.json"
python3 check.py
python3 quote_edit.py
python3 switching.py > "$M/switching.json"
python3 rate_bounds.py > "$M/rate_bounds.json"
python3 memory_fit.py > "$M/memory_fit.json"
python3 feedback.py
python3 local_edit.py > "$M/local_edit.json"
python3 solver.py > "$M/solver.json"
python3 probe.py > "$M/probe.json"
python3 ../boundary_channels_20261221/validate.py \
  --replay ../boundary_channels_20261221/OBSERVATIONS.json.gz --output "$M/old.json"
python3 ../fixed_upper_moving_network_20261222/qualify.py --out "$M/moving"
```

两个机制图由 `figure.py` 和 `memory_figure.py` 生成，后者读取存档的 `switching.json`。运行绘图脚本将更新同目录 SVG。最后两个结果节选在 [legacy.json](legacy.json)。原论文 [He 与 Xiong，2012](https://www.princeton.edu/~wxiong/papers/rollover.pdf) 使用作者提供的期刊排版 PDF，SHA-256 为 `5a99dcd43d4e71b09baca901ed7fa0e5ac7844042f2937720b224cdac337db21`。本仓保存公式实现，未上传原文。

## 动作识别

```bash
curl -fsSL 'https://archive.ics.uci.edu/static/public/240/human+activity+recognition+using+smartphones.zip' -o "$M/har.zip"
python3 bench.py "$M/har.zip" "$M/har_cpu.json"
python3 develop.py "$M/har.zip" > "$M/grid.json"
python3 fisher_eval.py "$M/har.zip" > "$M/fisher_results.json"
python3 quote_checks.py "$M/har.zip" > "$M/quotes.json"
python3 fit_quotes.py "$M/har.zip" "$M/repriced.json"
python3 adaptive.py "$M/har.zip" "$M/gains.json"
python3 native.py
python3 deploy.py "$M/har.zip"
```

[数据出处](https://doi.org/10.24432/C54S4K)。读取前检查整个压缩包的摘要。`develop.py` 重算扩展的 36 点网格，首轮 9 点另存于 [development.json](development.json)。评估用固定的 1.4 与 .001。仅在另一个工作副本里用 `deploy.py "$M/har.zip" --export` 重新生成权重，该参数会写本目录的模型文件。

## 听觉事件

```bash
mkdir -p "$M/shd"
for part in train test; do
    curl -fsSL "https://zenkelab.org/datasets/shd_$part.h5.gz" -o "$M/shd/shd_$part.h5.gz"
done
python3 spike_bins.py "$M/shd" > "$M/spikes.json"
cmp spikes.json "$M/spikes.json"
python3 event_clock.py "$M/shd" > "$M/clock.json"
python3 hearing.py "$M/shd/bins.npz" "$M/hearing.json"
python3 hearing.py "$M/shd/mass.npz" "$M/hearing_mass.json"
```

[数据说明与归属](ENCODERS_ZH.md)。两份输入摘要和数组摘要在运行时分别核对。请保持 `bins.npz` 和 `mass.npz` 的原名。按事件量归一化需要整条记录。`clock.json` 含耗时，预期不会逐字节相同。

## CREMA-D 原始特征和复验

需要 FFmpeg。归档使用 7.1.6，来自不同版本的像素值可能有差异。采用 [旧版解码器](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/a0c1d9c660dc6436296347e15c3461d9930809cb/tools/hcsn/hx_strip_20261224) 及其不可变指针。复验只接受原数组摘要和首轮共同方法的相同决策。数据使用遵循 [CREMA-D](https://github.com/CheyneyComputerScience/CREMA-D) 的许可。不要提交下载目录。

```bash
AVREF=a0c1d9c660dc6436296347e15c3461d9930809cb
git fetch --no-tags --depth=1 --filter=blob:none origin "$AVREF"
mkdir -p "$M/decoder"
for f in clips.py media.py; do
    git show "$AVREF:tools/hcsn/hx_strip_20261224/$f" > "$M/decoder/$f"
done
export CREMA="$M/crema" AV_CACHE="$M/decoded"
GIT_LFS_SKIP_SMUDGE=1 git clone --no-checkout https://github.com/CheyneyComputerScience/CREMA-D.git "$CREMA"
git -C "$CREMA" update-ref --no-deref HEAD 1658cd342dff90010aa843eaeebd53610a08b1dc
python3 "$M/decoder/clips.py"
python3 "$M/decoder/media.py" > "$M/panel.json"
python3 "$M/decoder/clips.py" --followup
python3 "$M/decoder/media.py" --followup > "$M/panel2.json"
p="$AV_CACHE/panel.npz"
f="$AV_CACHE/followup.npz"
python3 av.py "$p" "$M/panel.json" "$M/av_results.json"
python3 extension.py "$p" "$M/panel.json" "$f" "$M/panel2.json" "$M/extended.json"
python3 trajectory.py "$p" "$M/panel.json" "$f" "$M/panel2.json" "$M/trajectory.json"
```

## HIA 和 CUDA

新写的 [pair.hepta](pair.hepta) 由 [Hepta 62649f3](https://github.com/TrillionniumFoundation/Hepta/tree/62649f3b05e84ef1309837de52958ca6df8fb923) 的 hosted HIA 汇编器生成 Linux x86-64 对象，用系统链接器制成临时共享库。`pair_step` 参数为两路旧状态和两路发放量，统一以 $Q=2^{30}$ 表示区间 $[0,1]$。返回的高低 32 位分别为 $z^\pm_{new}=\lfloor(z^\pm_{old}+J^\pm+1)/2\rfloor$。`pair_decode` 接收旧状态与新状态，逐路检查 $z_{old}\le2z_{new}\le z_{old}+Q+1$，返回两路 $2z_{new}-z_{old}$ 之和，除以 $2Q$ 得速度估计。取整可能使上端略超过 1，反演不把这个估计当作精确的内部驱动。两个函数的非法值标记均为 $2^{63}-1$。局部可达性没有核对相位关系。

```bash
PIN=62649f3b05e84ef1309837de52958ca6df8fb923
git init -q "$M/hepta"
git -C "$M/hepta" remote add origin https://github.com/TrillionniumFoundation/Hepta.git
git -C "$M/hepta" fetch --no-tags --depth=1 --filter=blob:none origin "$PIN"
git -C "$M/hepta" sparse-checkout init --cone
git -C "$M/hepta" sparse-checkout set hepta
git -C "$M/hepta" sparse-checkout add --skip-checks docs/HIA_CORE_LOWERING_ABI.json
git -C "$M/hepta" checkout --detach FETCH_HEAD
python3 check_pair.py "$M/hepta" "$M/har.zip" > "$M/pair.json"
```

下面的 CUDA 检查在具备兼容设备和 NVCC 的机器上使用。CPU 生成两块只含公共数据、权重和数值参考的输入，程序计算预测、输入与权重导数、单次更新。仅计设备端内核的重复运行时间。

```bash
python3 pack_cuda.py "$M/har.zip" "$M" > "$M/cuda_input.json"
nvcc -O3 -std=c++17 -arch=sm_89 paired.cu -o "$M/paired"
(cd "$M" && ./paired)
```

[算力记录](resources.json)内两次 Colab 请求的脚本身份对应当时的源码。[HAR 提交](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/735a4ee60ed07f87505d8410176238de77428568) 的 `python3 bundle.py` 和[反馈提交](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/323d196e796ecef4221b1aadd2fb1d2b563e48c4) 的 `python3 feedback_job.py` 分别生成当时的单文件输入。后续做过源码排版和未用导入清理，当前脚本功能保留，源文件摘要会改变。两次原申请都没有提交内核。复现实验无需重放申请。

## 全仓扫描

先在完整独立工作副本中获取主树所有 blob 和分支头的树对象，Git 需支持 `--no-lazy-fetch`。在仓根运行 `python3 tools/hcsn/paired_renewal_20261225/audit.py refs/remotes/window`，在实验目录运行 `python3 inventory.py` 及 `python3 across.py refs/remotes/window`。后者需要历史提交 `12ef25af15e40b53b44b277e61d799f670127b4a`。只在独立副本内用 `git fetch --no-tags --depth=1 --filter=blob:none origin 'refs/heads/*:refs/remotes/window/*'` 获取新的分支集合。跨分支扫描会按需下载匹配源码，要求引用摘要与该副本的 `census.json` 一致。若分支已变化，在独立副本中先保存新清点结果再启动跨分支扫描。历史快照的数字应保持原样。

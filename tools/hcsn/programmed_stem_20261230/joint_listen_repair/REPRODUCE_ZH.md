# 运行与独立复算

在本目录执行，输入为已有的单词文件字节，不访问麦克风。主头和微型头都只返回待核对数字或未知。

```python
from package_head import receiver

primary = receiver("native")
compact = receiver("small")
a = primary.hear_wav(wav_bytes)
b = compact.hear_pcm(samples, sampling_rate)
```

也可以直接解开 [L8R1.b64](L8R1.b64)，核实它与 [LAYOUT.json](LAYOUT.json) 中的已知摘要相符，再调用 [repair.Ear](repair.py)。这条路径不需要原始主头系数、以前的 1,152 字节包、录音或开发数据。外部代码依赖与编码说明见 [GUIDE_ZH.md](GUIDE_ZH.md)。

```python
from base64 import b64decode
from pathlib import Path
from repair import Ear

packet = b64decode(Path("L8R1.b64").read_text().strip(), validate=True)
candidate = Ear(packet).hear_wav(wav_bytes)
```

## 不接触录音的检查

```bash
sha256sum -c RELEASE.sha256
sha256sum -c FREEZE.sha256
sha256sum -c CORRECTION.sha256
sha256sum -c PACE.sha256
python3 -IB audit_counts.py | cmp - AUDIT.json
python3 -B logic_test.py | cmp - LOGIC.json
```

标准库复核锁、参数包、相对旧版的强制和候选变化、两个错向、拒答守恒及其他数字的影响。[logic_test.py](logic_test.py) 另外用 7,560 个组合覆盖分差、排名、同分、持续长度、功率与原筛查是否通过的边界，需 NumPy 和包依赖。测试中有 184 个组合满足条件。主头的交付发生 68 次变化，微型头 104 次，与矩阵及门的参考结果完全一致。该检查不能替代真人录音测试。

## 从固定公开录音复算

对应 Linux x86-64、Python 3.12.3、NumPy 2.3.5、SciPy 1.16.3、单线程数值库和 curl。使用本目录及旧 [joint_listen](../joint_listen/README_ZH.md) 和 [joint_spoken](../joint_spoken/README_ZH.md) 依赖。脚本检查冻结文件的内容摘要。原声来自所登记的公开固定提交，采样率变换和实际浮点末位可能受环境影响。

```bash
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
trial=$(mktemp -d)
python3 -B package_head.py "$trial/packet"
for p in PATCH.b64 L8R1.b64 LAYOUT.json
do
  cmp "$p" "$trial/packet/$p"
done
python3 -B new_material.py "$trial/new"
python3 -B offer_ready.py "$trial/new" "$trial/results"
cmp "$trial/results/PREDICT.json" PREDICT.json
python3 -B score_anchors.py "$trial/results" | cmp - SCORES.json
python3 -B anchor_test.py "$trial/results" | cmp - ANCHOR_TEST.json
```

[new_material.py](new_material.py) 逐对象取回固定提交的指定编号，检查容器及长度。它通过 HTTPS 和记录的有序摘要做来源核对，没有单独下载新来源的对象树。计分端 [score_anchors.py](score_anchors.py) 先检查 [offer_ready.py](offer_ready.py) 写出的矩阵摘要，再根据下标生成答案。识别时不给组别、文件名、编号或配对信息。临时数组每行三项依次是强制首选、交付候选或 −1、是否触发。主体和附加窗在同一次取音流程中合并写预测，最后分别评分。每个录音都先独立转换为与原版相同的 8 kHz PCM。源摘要为各原始 WAV 字节 SHA256 小写十六进制串依序相接后再取 SHA256。

[类型名修正](PACE_ZH.md) 记录首个程序在变速分支中止，随后删除一个多余的类型名结尾字符，重新完整计算五种条件。原文件仍保留在 [offer.py](offer.py)。[参照修正](CORRECTION_ZH.md) 说明了补零分支为何要区分分数来源。保留原 [grade_fresh.py](grade_fresh.py) 可重放原断言。[anchor_test.py](anchor_test.py) 捕获原计分的异常位置，核算拒答差异，同时直接使用原版计数及重抽函数逐个复验未受影响的分支。详见 [ANCHOR_TEST.json](ANCHOR_TEST.json)。

## 复核开发选择

这一部分只解释旧例和退化，不是运行新测试的必要步骤。以下命令会重新取用 [前次方案](../joint_listen/PLAN_ZH.md) 的 480 条旧录音及 FSDD 开发压缩包。若已有校验通过的旧录音目录可直接引用。

```bash
python3 -B ../joint_listen/sources.py "$trial/previous"
python3 -B ../joint_spoken/download.py prepare "$trial/fit"
python3 -B material.py "$trial/previous" "$trial/base.npz"
python3 -B known_probe.py "$trial/previous" "$trial/base.npz"
python3 -B guard_trials.py "$trial/previous" "$trial/fit" "$trial"
python3 -B energy_trials.py "$trial/previous" "$trial/fit" "$trial"
cmp DEVELOP.json "$trial/DEVELOP.json"
cmp ENERGY.json "$trial/ENERGY.json"
python3 -B compare_old.py "$trial/previous" "$trial/fit" "$trial" | cmp - DEV_CONTRAST.json
```

[DEVELOP.json](DEVELOP.json) 的 win 和 harm 是原首选为 6 的情况下，真实为 8 与真实为 6 的分差直方图。all、weak 和 lead 分别指全部、缺少连续高频、8 位于前三，各有两个对应计数。其余键是饱和时长下限与分差上限。[ENERGY.json](ENERGY.json) 三个数依次是功率积分下限、饱和时长下限、分差上限。两份中每行四项是首选挽回、首选损失、交付挽回、交付损失。[DEV_CONTRAST.json](DEV_CONTRAST.json) 单列正式选择后各消融和已测面板。不能合并计入新样本数。

原始录音、压缩包和临时逐行数据只用于本地复算和核查。仓库不交付任何个人属性、音频或逐人模板。

## 冻结后数值复核

下面五项不更改已锁定预测。保留上一节完整复算中的 new 与 results 目录即可执行。

```bash
python3 -B sumcheck.py "$trial/new" "$trial/results" | cmp - SUMCHECK.json
python3 -B weight_form.py "$trial/new" "$trial/results" | cmp - WEIGHT_FORM.json
python3 -B fixed_evidence.py "$trial/new" "$trial/results" | cmp - INTEGER.json
python3 -B repeats.py "$trial/results" | cmp - REPEATS.json
python3 -B rounding.py "$trial/new" | cmp - ROUNDING.json
```

[SUMCHECK.json](SUMCHECK.json) 的三个误差与判断差依次对应饱和积分、连续最长段和功率积分。matching 是两头可逐行对到已锁定摘要的条数之和。[WEIGHT_FORM.json](WEIGHT_FORM.json) 区分总分数位置数、实际切换权重计算的行数、其中有候选的行数及两种实现的差异。未触发行原样沿用原得分。

[INTEGER.json](INTEGER.json) 分 fixed 与 normalized 两种输入尺度。tests 三列依次指饱和时长判断、前段高频判断、功率积分判断与原实现不一致的数量。再列三者合取的差异、结合两个原读头时触发和交付差异。完整输入中的原读头仍保留浮点计算。

[REPEATS.json](REPEATS.json) 对照同一来源编号 37、43 的两个发音。correct 是读对目标的四项计数，swapped 是把 6、8 听成对方的四项计数。每行依次为两个编号都发生、只在 37 发生、只在 43 发生、两者都没有。count_37 和 count_43 的首格为拒答，其后按数字 0 至 9 的顺序计数。这里只对两次都取到的同一来源配对。

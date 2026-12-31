# 如何使用与复核

## 最小输入

在本目录运行。只做数字假设，接口返回 hypothesis 或 unknown、digit、authority=DENY_ALL 与 external_actions=0。示例接受调用者提供的单词字节。请勿把输出当作授权。

```python
import base64
from pathlib import Path
from micro import Micro

packet = base64.b64decode(Path("SMALL.b64").read_text().strip(), validate=True)
reader = Micro(packet)
candidate = reader.hear_wav(wav_bytes)
# 或输入重采样前的单声道 numpy 小端 int16 数组
candidate2 = reader.hear_pcm(samples, sampling_rate)
```

上例只需 [micro.py](micro.py)、[rhythm.py](rhythm.py)、[SMALL.b64](SMALL.b64)、[waveform.py](../joint_spoken/waveform.py)、[stem.py](../stem.py)、[hia_theta.py](../hia_theta.py) 保留原相对路径，另需 Python 和 NumPy，非 8 kHz 再需要 SciPy。兼容核查见[包说明](METHOD_ZH.md)。若有原始 1,152 字节包可省去 base64。主头用下列读法，另需 [digit_listener.py](digit_listener.py)、[quadric.py](quadric.py)、[HEADS.json](HEADS.json)、[MAIN.b64](MAIN.b64)。

```python
from digit_listener import Listener
candidate = Listener().hear_wav(wav_bytes)
```

两条路径的纯推断均不下载、不访问麦克风，不要求 FSDD、AudioMNIST、旧实体页、预训练语音模型或原生 HIA 动态库。默认数学路径为 CPU float64。六位系数解出的比例和偏置来自 float32。已有输入先经整段对齐、筛查和权重计算。多词、错误语言、未充分裁切等不在输入合同内。没有证明这些输入一定会被拒绝。

## 无录音验证

```bash
sha256sum -c RELEASE.sha256
sha256sum -c FREEZE.sha256
python3 -IB audit_numbers.py | cmp - AUDIT.json
python3 -B packet.py | cmp - PACKET.json
```

[audit_numbers.py](audit_numbers.py) 只用标准库。它复核文件摘要、系数大小、交叉表、强制与拒答计数、组别和逐数字差、删除目录的上下界、预测摘要与二次诊断的一致性。[packet.py](packet.py) 以另一种位序展开方式复读 1,280 个六位系数，并用 99 个合成向量做标量内积对照。上述检查不重新执行真人录音识别。

## 复算开发权重

完整复算环境是 Linux x86-64、Python 3.12.3、NumPy 2.3.5、SciPy 1.16.3、单线程数值库与 curl。只在空的专属目录里准备公开原料。下面的旧面板含开发选择用的 120 条。所有权重拟合仅依赖 FSDD 的指定 1,800 条。录音目录和来源见[计划](PLAN_ZH.md)。

```bash
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
trial=$(mktemp -d)
python3 -B ../joint_spoken/download.py prepare "$trial/old"
python3 -B ../joint_spoken/download.py holdout "$trial/old"
python3 -B robust.py "$trial/old" > "$trial/GRID.jsonl"
cmp GRID.jsonl "$trial/GRID.jsonl"
python3 -B compose.py "$trial/old" "$trial/GRID.jsonl" "$trial/heads"
for entry in MAIN.b64 SMALL.b64 HEADS.json
do
  cmp "$entry" "$trial/heads/$entry"
done
```

[EARLY.txt](EARLY.txt) 由 [early.py](early.py) 接受 old 路径生成，第一部分第二列是运行秒数。各配置的 raw 或 pair 后缀 0、1、2 表示频率半宽。后面依次为两个 500 条组的正确数、预留为零的外部组列及千分尺度平均真实类超均值分。第二部分按程序循环列中心化、共用比例与正则候选，二元组为 1,000 条正确数与千分尺度的中位分差。线性行按下述六项读，外部三项为零。

[GRID.jsonl](GRID.jsonl) 的每个数组依次为前端、动态参数、频率半宽和读出组。各读出六项为 FSDD 已见 1,000 条的强制正确、门后正确、门后错误，以及 AudioMNIST 旧 120 条的对应三项。此时使用临时的分数门，无最终筛查与量化。[HEADS.json](HEADS.json) 给出量化后的正式分数门、预选位次与系数摘要。[KNOWN.json](KNOWN.json) 各行是旧 120 条在正式接口下的强制正确、候选正确、候选错误、拒答和进入分数门前被筛掉的数量。结果用于开发说明，不能并入新测试。

## 复算真实留出

设置 PAGE 为 [1B 投影](../joint_scale/PROJECT_10.json) 的 read10.u8 路径，SHA256 为 cba842bfdda5118b9791e83689dc19081d17585a083d084f108d116762173ce8。仅旧头对照需要这份实物。完整复核需仓内原 [HIA 绑定](../hia_theta.py) 及其中固定的编译材料。默认向父目录寻找，必要时用 HEPTA_REPO_ROOT 指向对应仓库根。库文件只在临时目录载入。保留旧版 [SOURCES.sha256](../joint_spoken/SOURCES.sha256) 和 [BASE.sha256](../joint_spoken/BASE.sha256) 覆盖的依赖。

```bash
export TMPDIR="$trial"
python3 -B sources.py "$trial/held"
python3 -B record.py "$trial/old" "$PAGE" "$trial/held" "$trial/pred"
cmp "$trial/pred/PREDICT.json" PREDICT.json
python3 -B assess.py "$trial/pred" > "$trial/score.json"
python3 -IB -c 'import json,sys
a,b=(json.load(open(p)) for p in sys.argv[1:])
assert a==b' "$trial/score.json" SCORES.json
python3 -B influence.py "$trial/pred" | cmp - INFLUENCE.json
python3 -B residual.py "$trial/old" "$trial/held" "$trial/pred" | cmp - RESIDUAL.json
python3 -B history_terms.py "$trial/held" "$trial/pred" | cmp - HISTORY.json
```

[record.py](record.py) 只向识别器提供波形，先写临时数组及分数、决定和前置门摘要。[assess.py](assess.py) 校验这些摘要后再由对象位置生成标签。不同 BLAS、FFT 或 libm 实现可能影响末位及摘要。不得将来源、系数或预测不一致的复跑称为逐字节一致。sources.py 采用固定提交和 HTTPS 取回录音，不读取人物资料。raw 文件的顺序摘要见 [PREDICT.json](PREDICT.json) 的 source，按各文件 SHA256 的十六进制小写串依次相接后再取 SHA256。取不全时按原位置记 missing，不补选。新来源只做此摘要核对，没有单独下载其 Git 对象树验证。

下载目录、压缩包、音频、临时分数和中间数组只在复算期需要。仓库交付物只保留汇总、脚本、共享系数和摘要。原始留出只在本地临时区供独立复验和后续连线时读取，连线复用不构成第二批独立样本。

# 复核与本地产物

最小方式只需 Python 3.12、NumPy 2.3.5、此目录和相邻的 joint_speech/PAYLOAD.json。下面在此目录创建四个未占用的 WAV 路径。新开文件不会覆盖原件。例子一和二是数字提示，后两条没有数字。全部为原创合成声，不能用于认证、确认或支付。

```bash
python3 -IB sample.py wait_02.wav --digits 02
python3 -IB sample.py wait_47.wav --digits 47
python3 -IB sample.py void.wav --withdrawn
python3 -IB sample.py denied.wav --unknown
```

[PORTABLE.json](PORTABLE.json) 提供四个例子的样本数、PCM 和 WAV 摘要。另可用标准库核对已发布记录的身份、包和统计。不同数值环境的样点或转录可能有差异。

```bash
set -eo pipefail
sha256sum -c RELEASE.sha256
python3 -IB audit.py | cmp - AUDIT.json
```

## 完整评测

保留全部相邻工程层级。Python 3.12.3，NumPy 2.3.5，SciPy 1.16.3，Linux x86-64。主要外部组件为 libespeak-ng1 1.51+dfsg-12build1、libpocketsphinx3 和 pocketsphinx-en-us 0.8.0+real5prealpha+1-15ubuntu5、libsphinxbase3t64 0.8+5prealpha+1-17build2。按 [DEPENDENCIES.json](DEPENDENCIES.json) 核对相邻来源与英语模型。Vosk 只供独立听写，需要两份核验的外部资源，均未随包分发。下载和使用依照各自的发布条款。

- [英语小模型 0.15](https://alphacephei.com/vosk/models/vosk-model-small-en-us-0.15.zip) 保存为 B 下的 model.zip。
- [Vosk 0.3.45 发行文件](https://pypi.org/project/vosk/0.3.45/#files) 中 Py3、manylinux2010_x86_64 的 wheel 保存为 B 下的 wheel.zip。judge.py 核对两份原始字节的 SHA-256，按需提取模型和动态库，退出上下文即清理展开目录。仅在可信来源和本机兼容的环境运行。
- P 为 [joint_speech](../joint_speech/README_ZH.md) 对应的未压缩实际页 source34.u8。其 SHA-256 为 95ac8810da8332ecb7cddb683e73d08b7bf8a1a1e4b8e4de828aef1c15df3cd6。F 是 [joint_emit](../joint_emit/README_ZH.md) 用 network.py 生成的目录。P 对应原发声页，F/34.f32 对应其后的 STY2，二者只共享所用 JR01 切片，不得互换整页身份。
- 设 W 为隔离的可写工作根，B 是其下专门放上述归档的目录。第一次运行时，下列 audio、score 和 storage 三个输出目录均须不存在。生成器、编译器和解码器用分离进程。实测指定三个数值库的工作线程为 1，未限制外部库的内部初始化线程。

```bash
set -eo pipefail
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
python3 -IB make.py "$P" "$W/audio"
for mode in vosk wide full
do
    python3 -IB decode.py "$W/audio" "$B" "$mode"
done
python3 -IB summary.py "$W/audio" "$W/score"
for name in SIGNALS TEXTS MEASURED TIME TRANSPORT
do
    cmp "$W/score/$name.json" "$name.json"
done
python3 -IB embed.py "$P" "$F" "$W/storage"
cmp "$W/storage/SAV1.b64" SAV1.b64
python3 -IB replay.py "$F" "$W/storage" SIGNALS.json | cmp - REPLAY.json
python3 -IB stress.py
python3 -IB orders.py
python3 -IB prefix.py
```

Vosk 主结果和 PocketSphinx 两个结果来自同一批音频。只需复核开发集时，可另外运行以下命令。开发摘要记录的是冻结前的独立复查，第一批工作进程的临时探索日志未计入冻结表。

```bash
python3 -IB recheck.py "$P" "$B"
python3 -IB - "$P" "$B" <<'PY'
import sys,json
from pathlib import Path
sys.path.insert(0,str(Path.cwd()))
import last
a=last.explore(*map(Path,sys.argv[1:]))
print('last match',json.loads(json.dumps(a))==json.loads(Path('DEVLAST.json').read_bytes()))
PY
```

首次生成 538 条波形只读锁定程序，后续 SAV1 运输复核另起进程。若中断解码，decode.py 只允许在相同 PCM 顺序和摘要下续写已完整落盘的行。该入口不保证多写者互斥或断电原子性。复核完可清理本次专属临时文件。未在系统注册任何服务。

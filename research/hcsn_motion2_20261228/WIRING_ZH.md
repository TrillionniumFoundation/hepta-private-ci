# 传感器子体的接入与复算

本目录与第一版 hcsn_motion_20261228 并列。模型仅输出六类候选，不调用动作或路由。原始传感数据、逐窗预测和受试者编号不随报告分发。

## 隔离条件

三个尺度从 parent.json 指定的 BANKING77 父行块各自生成子体。前十二个父行在子体中映射到首块行号 0 到 7 及 16 到 19，驱动和时钟各一份。子体读取的 DCT 通道为 861 到 884，输入包含 23 个定点坐标和 1 个补范数坐标。坐标由当前窗口生成。原始父体和 V1 子体不变。不能把生成的行直接覆盖旧任务文件，也不能只靠 DCT 编号不同就认定两套行可互换。

- 三档主子体分别改写 24,576、49,152 和 61,440 个 F32 元素。投影系数最大残差小于 2.31×10⁻⁸，增量在前 861 个正交模式的最大投影幅值小于 4.74×10⁻⁹。
- 在内存副本中把 V2 子行假设性接到 BANKING77 的既有输入，3,080 条的旧格点、候选集合及候选内第一名都不变。未校正 F32 第一名仍分别改变 15、26、36 条。此检查用于说明误接风险，未证明整网对任意旧任务都无遗忘。

## 末端时间因果性

stream.py 的 MotionStream 接收从 0 开始的连续整数下标和六个浮点数，前三个为以 g 为单位的三轴总加速度，后三个为以弧度每秒为单位的三轴角速度。每个来源使用独立实例。缺号、重复、维度错误或非有限值会被拒绝。数据有断点时用 clear() 清空历史并从零重新开始。采样率固定为 50 Hz，环形缓冲需积满 128 帧。第 127 帧第一次输出，此后每满 64 帧输出一次。每次仅用当时已知的 128 帧，缓存之外没有递推状态。调用不自动执行任何动作。

可直接从该目录导入接口，以下为接入示例。

```python
from stream import MotionStream

sensor = MotionStream(patch_directory, "0.1B")
for index, sample in enumerate(synchronized_frames):
    candidate = sensor.update(index, sample)
    if candidate is not None:
        print(candidate["class_id"], candidate["gap"])
```

三档合成流各有五个输出窗口。替换第 256 帧及其后的全部内容，前三个已完成窗口不受影响，最后一窗发生变化。逐窗对照相同输入的离线理想格点，第一名一致。该验证说明末端输出不依赖未来窗口，不能证明对真实环境因果机制的识别。

## 复算命令

需要 Python 3.12、NumPy 2.3.5 和同版 BLAS 才能严格核对所有浮点字节。变量 NEW 指向包含官方 train 目录的上级路径，OLD 指向包含官方 test 目录和 activity_labels.txt 的上级路径，两者可相同。BANK 指向第一版使用的父权重与归档目录，VOCAB 指向 BANKING77 的 vocabulary.tsv 文件。V1 指向已封存的第一版代码目录。原生复核另需 Linux x86-64 上的既有 HIA 编译模块和仓库根目录位于 PYTHONPATH 内。资料出处及固定哈希列在 PROTOCOL_ZH.md 与 sources.json。

```bash
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
python -B -m unittest -v test_motion2
python -B temporal.py
python -B seal.py "$BANK/patch" --emit child | cmp - frozen.json
python -B stream.py "$BANK/patch" | cmp - stream.json
python -B isolation.py "$BANK" "$VOCAB" | cmp - isolation.json
python -B replay2.py predict "$NEW" "$OLD" forecast "$BANK/patch" "$V1"
cmp forecast/commit.json predictions.json
python -B temporal.py --new "$NEW" --old "$OLD" | cmp - temporal.json
python -B native2.py "$NEW" "$OLD" "$BANK/patch" predictions.json | cmp - native.json
python -B replay2.py evaluate "$NEW" "$OLD" forecast "$(sha256sum predictions.json | cut -d ' ' -f 1)" | cmp - results.json
```

前两条不需要传感数据。请用空的新目录生成 child 与 forecast。完整复算失败时先检查版本、输入哈希与计算平台。设备浮点字节差异应独立核查，不能擅自放宽封存的入格容差。

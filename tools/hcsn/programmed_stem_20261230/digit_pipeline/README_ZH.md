# 笔迹、光学图像与语音数字的离线执行器

[统一命令](run.py)和 [Python API](pipeline.py)读取同一记录的任意非空传感器子集。输入三路时一次给出单路、两两组合和三路合计七个视角。每个视角区分候选数字、秩分差和是否满足共同提议条件。只有实际提交的完整组合能生成一帧离线 HCU1。权限始终为 DENY_ALL，无设备调用或生产入口。

## 运行

在本研究目录执行。使用 Linux x86-64、C11 编译器 cc、NumPy 2.3.5、SciPy 1.17.0、单线程 OpenBLAS，以及仓库现有 HIA 组件。权重参数是包含 paired.npz 的目录，默认使用本研究目录的 weights。即使仅传一路也会校验全部三个读出，因此 DATA 至少需要[原始 optdigits.tra](../optical/README_ZH.md)来恢复图像寻址键。模型只解析前 64 个输入列。

### 自己的输入

- pen.json 为 8 行、每行 2 个坐标的 JSON 数组，坐标为 0 到 100，y 轴向上。
- image.json 为 8 行、每行 8 个整数的 JSON 数组，取值 0 到 16，按从上到下的块计数。
- voice.wav 为 8 kHz 单声道 PCM16。取前 4,096 个样本，至少需要 200 个。空白、静音或越界输入拒绝整条记录，不能悄悄移除一路继续提议。
- 日志参数可选。目标应为不存在的新目录，已有日志不会被覆盖。

```sh
export OPENBLAS_NUM_THREADS=1
python -B digit_pipeline/run.py --data "$DATA" --weights weights \
  --pen pen.json --optical image.json --voice voice.wav --log-dir my_digit_logs
```

```python
from digit_pipeline.pipeline import Pipeline, Record, read_wave

pipeline = Pipeline(data_root)
record = Record(pen=points, optical=grid, voice=read_wave(wav_path))
report = pipeline(record)
print(report["views"][report["selected"]])
pipeline.verify(record, report)
```

程序以原生笔迹分数、图像场读出和静态语音读出生成三条独立证据。每条包括输入摘要、权重身份、十个有界秩分和唯一首选数字。pen.jsonl、optical.jsonl、voice.jsonl 分别留存各自证据，fusion.jsonl 记录组合、拒绝和提议。文件通过 record_id 对齐，不写原始传感器值、测试标签或文件名。摘要用于比对，不能替代身份认证。verify 会用原始输入重新执行并比对完整报告。

### 固定演示

另需[笔迹测试数据](../PEN_PROTOCOL_ZH.md)、[光学测试数据](../optical/README_ZH.md)和[V5 录音与固定清单](../delayed/README_ZH.md)，分别放在 DATA 中的 pendigits.tes、optdigits.tes、v5raw 和 fsdd/FSDD_RECORDING_PINS.json。演示索引为 0 到 499。下面三条命令依次对应一致、拒绝以及一次真实误接受。

```sh
export OPENBLAS_NUM_THREADS=1
python -B digit_pipeline/run.py --data "$DATA" --demo 0
python -B digit_pipeline/run.py --data "$DATA" --demo 0 --control shift_voice
python -B digit_pipeline/run.py --data "$DATA" --demo 16 --control shift_optical
```

|演示|笔迹、图像、语音首选|完整组合|
|---|---|---|
|0 同值|2、2、2|离线提议 2|
|0 语音错位|2、2、3|拒绝，hcu1 为空|
|16 光学错位|8、8、8|误提议 8，图像真值为 9|

第一个演示另通过直接 JSON 和 WAV 参数运行，输出逐字节相同。第二个演示中笔迹与图像单独组合相同，但完整记录不能借该子集绕过语音冲突。第三个演示来自检查后按顺序找到的第一项光学错位误接受，用于指出已知失败模式。

## 输入到提议

1. [笔迹读出](../native_head/README_ZH.md)将坐标规范化为 $[-1,1]$，调用原生 θ 高位编码和 HIA 有符号 192 维乘加，取 810 个原型的十类最大 Q48 分数。
2. [光学读出](../optical/use.py)使用同一个三代笔迹父检查点，复核父摘要、3,823 个支持键、1,620 个模板以及 inherited.f32 的 38,230 个系数。不重新求图场。图像端使用双态与 θ 的浮点实现。
3. [语音 V2](../audio_v2/transfer.py)核对锁、权重压缩包与解码后的 12×512 数据。执行固定频带、状态编码与静态投影。没有标签反馈或在线偏置编辑。其 80 条有标签原型构造样本和开发选择见[原协议](../audio_v2/PROTOCOL_ZH.md)。
4. 对每个数字，给比它低的每类记 2 分，与它同分的其他每类记 1 分。每路每个数字得 0 至 18 分，十项之和恒为 90，因为每个无序类别对合计贡献 2。使用 $m$ 路时逐项求和，各项不超过 $18m$，总和为 $90m$。秩和不具有校准概率含义。并列最高时不给唯一候选。
5. 至少要有两路，且所有在场传感器都必须有同一唯一首选。否则给出 single_sensor、ambiguous_sensor 或 conflict。通过时每一路都严格偏好该数字，求和后它也严格最高。秩和候选用于诊断，不能覆盖冲突。仅对完整组合通过的记录使用 [HCU1](../compiled_use.py) 编码单字符 TypeText，并复核 256 字节帧。第三代标记和离线摘要只供绑定，绝不授予实际输入权限。

## 后验诊断和泄漏边界

[配对器](panel.py)用两位已见说话人的 500 条 V5 语音作索引，每人每类 25 条。它先读取真实标签，按类别把笔迹、图像测试集各自的行号以固定 SHA-256 顺序排列，每类各取 50 个不同的行号给语音配对。输入模型的 Record 不含标签、行号或说话人。**这些是标签辅助构造的三元组，不是同一人同次采集的记录。** 三种数据和单路结果此前都已见。笔迹和光学还共享父权重，不能假设错误独立。下列数字只描述这次配对，不是新留出评测，也不能据此推断自然环境中的可靠性。

|输入子集|秩和候选正确 / 500|最高同分|若只提交该子集的提议数|提议中正确|
|---|---:|---:|---:|---:|
|笔迹|458|0|0|0|
|图像|390|0|0|0|
|语音|416|0|0|0|
|笔迹＋图像|447|28|366|365|
|笔迹＋语音|474|15|384|383|
|图像＋语音|438|29|344|336|
|三路|489|3|315|315|

三路秩和的 489 条正确候选包括未通过一致性条件的记录。严格一致覆盖率为 63%，拒绝 185 条。数字 6 在 50 条中只通过 2 条，图像单路也只对了 4 条。两位说话人分别通过 159 与 156 条。仅看同值样本的 315 条提议会低估现实风险。

每个控制重排同一批 500 份证据，一路内每个索引恰好使用一次。shift 系列在同一说话人的分组中将指定一路替换为下一数字的同序号样本，数字按模 10 循环。three_distinct 让图像加一、语音加二。shuffle 保持笔迹不动，图像和语音分别按独立的固定索引哈希重排。洗牌步骤不读取标签，但其输入池已由标签辅助选择。各控制共享原数据，不可将其相加当成独立样本量。

|控制|实际标签冲突|冲突中误接受|全部提议数|
|---|---:|---:|---:|
|aligned|0|0|315|
|shift_pen|500|5|5|
|shift_optical|500|30|30|
|shift_voice|500|0|0|
|three_distinct|500|0|0|
|shuffle|498|4|6|

光学错位的 30 次误接受中，23 次是真值为 5、6、5 却一致读成 5，另 7 次为 8、9、8 却读成 8。笔迹错位的 5 次为 9、8、8 却读成 8。洗牌甚至出现 8、9、3 被共同读成 8。**预测一致不能证明输入语义一致。** 这里不申请生产授权，也未据此调整融合规则。

## 复验

[完整结果](RESULTS.json)含六个控制的七种视角、每路日志摘要、错误组合、数据排列摘要和首次误接受。复验另外核对每个控制的四条原始记录、每个首次误接受、首条记录的七种独立子集、V2 原始语音入口、拒绝及篡改测试。两次完整结果逐字节一致。

```sh
OPENBLAS_NUM_THREADS=1 python -B digit_pipeline/check.py --data "$DATA" | cmp - digit_pipeline/RESULTS.json
```

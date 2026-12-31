# 从 1B 实际投影恢复并冷启动旧消费者

[实际 1B 投影](../joint_scale/PROJECT_10.json)的 read10.u8 能恢复 11 个文件，解压后共 222,723 字节。共享区还能结合既有词表元数据重建两份旧权重，合计 30,157 字节。13 个文件均与原件逐字节相同。恢复件与原件分别在两个新进程启动，完整任务的候选、拒绝、媒体摘要及租约回放结果全部相同。

这里用的是[存档矩阵的匹配层投影](../joint_scale/project.py)。上游忽略了非匹配层的微弱残差。本目录的宿主负责解包、组装旧程序和传递结果，后续运算由各原有消费者完成。文件可恢复和消费者可运行只说明这条集成路径可行。没有测得新增的通用理解能力，也没有证明 1B 物理模型直接生成了日程答案或语音。

## 读取接口

```python
from joint_consumers.archive import Archive
from joint_consumers.replay import query

image = Archive.load(read10)
npz = image.parts["lease"]
result = query(read10, main, compiler, hia, "明天有什么日程？")
print(result["answer"], result["symbols"], result["readback"])
```

read10 指向实际 read10.u8。main、compiler 和 hia 分别为下文的本地依赖根目录。示例仅查询预设的合成日历，参考时刻固定为 2031 年 3 月 1 日 12 时 UTC。返回 Mira Lake，以及按顺序排列的 I_JUMP、I_WALK、I_WALK 三个符号和三次读回判断。调用每次启动一个独立解释器，先进行租约模型回归，再生成本例的媒体并返回摘要。请用合成文本复验。进程不读取真实日历，也不播放媒体。

[Archive](archive.py) 不导入字段编译器。程序先核对整个 38 × 2,560 × 28 位流、地址重排后的摘要及前 61,440 行共享内容。另逐位核验[实际 0.5B 投影](../joint_scale/PROJECT_05.json)与 1B 每个对应地址相同。前者本身不含归档，作为 1B 输入时必须拒绝。

档案从逻辑位 1,720,320 开始。物理上先读前 30 层的第 2,048 至 2,559 行，再读第 30 至 37 层。按低位在前打包 670,240 位，得到 83,780 字节的 11 个独立 zlib 数据段。逐段用[冻结清单](../joint_scale/FIELDS.json)核对偏移、压缩长度、解压上限、结尾与原始摘要。未用空间须为零。文件内容是只读字节。

| 权重来源 | 真实消费路径 |
|---|---|
| lease | 原始 NPZ 经过主线 Stem.loads 和内存 Owner，实际执行 HIA binary64 状态乘加 |
| action_field、context_edit、bilingual_slots | 意图证据、上下文作用范围、日期槽与拒绝 |
| table_cell、table_where | 分别提议表格操作、列与可见表格的条件 |
| composition | 解析小型动作词汇，产生有序符号序列 |
| modal_spelling、modal_voice、modal_words | 地点的四路编码、英语拼字声和带 Maybe 的英语短句 |
| voice_output | 合成符号个数的数字读音 |
| 共享区 bilingual、intent | 第 21、22 层分别解码 650、423 行七维角色权重，以 [VOCAB.json](../confluence/VOCAB.json) 提供的词址和超参数重建旧字节 |

表中最后一行的两份权重独立于档案。旧程序、语音源参数、词址、执行环境与核验清单仍是外部依赖。

## 一次完整任务

[冷启动程序](consumer.py)只允许指定日期的日程查询。它先识别意图、限定上下文并取 UTC 日期，再用日期构造两条有限英文表格问题，分别索取地点和练习内容。宿主要求条件精确等于该日期键、目标列不变、匹配唯一。表格不含申请者资料，不构造 SQL。对动作文本只排序和计数，绝不执行。

| 日期 | 合成地点 | 练习序列 |
|---|---|---|
| 2031-03-02 | Mira Lake | 跳、走、走 |
| 2031-03-03 | Silver Mark | 跳、跑 |
| 2031-03-04 | Amber Crown | 看、看 |

中英文同义请求、参考日期移动后改用绝对日期、表格反序三项对照都保持预期输出。第一次查询的英文整句是 “Maybe Mira Lake.”。四个机器可读通道为笔迹、SVG、音码和触觉码，由原解码器分别读回并与候选核对。英语语音只比较生成摘要，未重新评定听感或识别准确率。

每次独立读回将缺失、比对结果、缺失三个信号送到恢复出的主线回执模型。无损时为 abstain、done、done。删去触觉轨的末字节后为 abstain、retry、retry，且不给地点。**把日期对应的地点换成另一合法地点时，音画均随之改变，模型仍读到 done。** 此处只核对传递的一致性，不能认证输入事实，也没有真实执行回执。所有回答仅为候选，权限为 DENY_ALL。

## 对照和失败

- 同一批 24 次固定数值事件的 9,024 次原生 HIA F64 调用复现主线输出及终态摘要。日程批次另有 9,024 次原生调用。表格两级累计 1,242 次、组合模块 5,616 次既有 HIA 定点插值。计数只覆盖各自记录的模块。
- 取消源事件后，三个媒体头均未通过原有读出检查。忽略 after 后首例动作变成走、走、跳。禁用旧数字声的动态包络会改变 PCM。首例表格使用静态读出仍能得到相同列和条件，不能以此例声称时序方案优于静态方案。
- 九个拒绝例包含缺日期、缺行、同日多行、闹钟、删除请求、另类中文措辞、词表外地点、未知练习与媒体截短。缺行时旧表格头可能省掉筛选条件，宿主据此拒绝。中文“明天的日历有什么安排”是本可理解却被旧槽位程序否决的负例。少数样例在开发过程中已观察过，只用于回归。
- 对 11 个压缩段各做一次内部翻位。同一批损坏分别在整流校验和单段解压校验处被拒绝，不能相加作为 22 个独立样本。另有 6 个格式或版本异常、5 个段结构异常和 26 个冷启动缺失或改坏文件检查均被拒绝。指纹只约束已知版本，不能单独建立来源信任。

## 重放

Linux x86-64、Python 3.12、NumPy 2.3.5、SciPy、C 编译器与本地链接器。JOINT 含两份实际 read05.u8、read10.u8。MAIN 与 COMPILER 沿用[租约复验](../confluence_lease/README_ZH.md)的主线模块及固定工具链。HIA 含 [hia_theta.py](../hia_theta.py) 钉住的原生 Q24 工件。源码和静态配置见 [SOURCES.sha256](SOURCES.sha256)。以下命令在本目录执行。

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
mkdir -p .scratch
export TMPDIR="$PWD/.scratch"
sha256sum -c SOURCES.sha256
python3 -IB replay.py "$JOINT" "$MAIN" "$COMPILER" --hia "$HIA" > .scratch/check.json
cmp RESULTS.json .scratch/check.json
python3 -IB replay.py "$JOINT" "$MAIN" "$COMPILER" --hia "$HIA" --recovered-only > .scratch/only.json
```

[重放器](replay.py)向两个独立临时目录分别写入固定的运行源码及所需权重。新解释器用隔离模式启动，不继承外部 Python 模块路径。恢复件一路不读旧 NPZ 或 12 个旧权重文件。默认另起一路用原文件作对照。只读恢复件模式省略原权重对照，结果应等于 [RESULTS.json](RESULTS.json) 的 consumer 字段。完整重放两次逐字节一致，只读恢复件模式独立复核一致。整个过程无网络、GPU、训练或设备执行。

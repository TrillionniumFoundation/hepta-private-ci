# 重放外部请求对照

[研究结果](MASSIVE.md) · [样本及署名](MASSIVE_DATA.md) · [预先规定的模型计算](MASSIVE_FEATURES.md)

## 不需要 SDK 或模型的复算

在本目录执行。work 为已有的专用临时目录，里面不应有同名输出目录。Python 3.12，NumPy 2.3.5，单线程。复算只读取公开派生结果，不能替代在原模型上重取输入的检查。

~~~sh
set -eu
umask 077
export OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1
python3 -B massive_data.py
python3 -B -m unittest test_massive
python3 -B massive_score.py "$work/scored"
for name in massive_counts.json massive_result.json massive_paired.json
do
  cmp "$work/scored/$name" "$name"
done
python3 -B massive_evidence.py . | cmp - massive_sdk_check.json
~~~

[输入验证](massive_data.py)核对元数据和分块、重建两步校准决定、验证复用和补零。[读出](massive_cell.py)给每个通过外部判定的提议附一个三位支持集合。示范的标签取自已通过的实际提议。训练源使用 S=1、Q=2、M=4。端点使用英文 1、德文 2、西班牙文 4、法文 8。相加表示集合。表示 m 是单一末位置，sqm 是三个表示拼接后缩放。ridge 是一次意图读出，separate 另学领域，bp 使用两层网络和交叉熵。在纯读出比较中，三种算法共用已算好的表示。

[完整计数](massive_counts.json)每行是名称、训练示范数、开发完整成功、原四语完整成功、新六语完整成功、删除两条重复后全测试完整成功。教师在此文件中训练数为零，表示没有用示范拟合学生。[成绩详情](massive_result.json)保留主要配置的领域和完整成功两项，顺序前者在前。train 为训练内表现，dev 为开发，seen 为原语言测试，new 为新语言测试，test 为完整测试，unique 只排除与训练逐字相同的测试实例。并非对所有测试内部重复去重。逐语言次序见 locales。training 下每行是端点范围、请求数、成功并集、意图覆盖及八个支持掩码的出现数。policies 把每行成绩与逐项决定共同绑定。

[配对文件](massive_paired.json)的左侧固定为主项，右侧为对应名称。differences 是同源六种新语言的净成功差从 −6 到 +6 的计数。by_source 依次为正、零、负。wins 和 losses 是逐语言实例比较，不能当作独立源题计数。所有试验共用基础评价材料。

## 从本地模型开始

在上述固定目录另行备好[模型、CUDA 实现](THREE_REPLAY.md)与[离线 SDK 依赖](DESK_REPLAY.md)。按照[样本说明](MASSIVE_DATA.md)在工作目录生成 massive_panel.json 和 local_text93.json。src 指向固定的模型工作树，NEIGHBOR 指向既有的只读 SDK 试验主目录。以下命令使用实际模型和本地工具。运行日志包含计时，重跑不应覆盖已绑定的参考文件。

~~~sh
export OPENAI_AGENTS_DISABLE_TRACING=1
for key in m s q
do
  model="$src/$key"
  lib="$src/implementation/engine.so"
  if [ "$key" = m ]
  then
    model="$src/m80"
    lib="$src/biased.so"
  fi
  python3 -B massive_capture.py "$key" "$model" "$lib" "$work"
done
~~~

依次比较每份元数据中的 source、panel、token_streams（在 profile 内）、teacher、calibration、features 中的原向量与主轴摘要，以及 streams 的解压后摘要。计时和压缩库版本可能不同。对话模板、权重精度或数值库变更也可能改变数值，需定位后重新评测。若要在新计时文件上跑下游，在临时源码副本里用本轮各元数据的实测摘要重建 massive_data.py 的 META，并明确标记为另一轮实验。保留原固定版本。

~~~sh
python3 -B massive_data.py "$work" packed
python3 -B massive_session.py "$work"
for key in m s q
do
  model="$src/$key"
  lib="$src/implementation/engine.so"
  if [ "$key" = m ]
  then
    model="$src/m80"
    lib="$src/biased.so"
  fi
  python3 -B massive_live.py "$key" "$model" "$lib" "$work"
done
~~~

[逐条执行](massive_session.py)按实际请求文本查已有模型决定，同文不同下标的结果必须相同。13 个策略各 3,504 条，不合并会话。3,483 个不同文本共 45,552 次只读工具调用，记录中合计约 345.13 秒。这个练习检查宿主和菜单，不能当作前向时间。另有[现场推理](massive_live.py)，按训练、开发、测试各段起点分别每隔 11、13、17 条抽一次，共 239 条。每次现场选择服务，在实际返回后，若候选多于一个就重新前向。校准中心只来自训练。三模型共 717 个独立执行的会话，1,345 次模型前向，S、Q、M 各 60、10、19 次只有一个可选意图。会话环节分别约 13.27、11.33、9.13 秒。所有现场轨迹与原记录核对一致。[回执复核](massive_evidence.py)不用 SDK，重新计算选择和应当收到的工具事件。它不能独立证明原执行来自哪一台设备。

## 原模型计算量

| 模型 | 首步次数 | 第二步次数 | 两段词元合计 | 首步秒 | 第二步秒 | 训练、开发、测试保留能量 |
|---|---:|---:|---:|---:|---:|---|
| S | 3,504 | 5,308 | 863,803 | 73.76 | 81.36 | 91.09%、88.35%、83.13% |
| Q | 3,504 | 6,146 | 879,919 | 76.55 | 106.60 | 94.35%、92.72%、84.13% |
| M | 3,504 | 5,134 | 735,208 | 75.57 | 69.73 | 89.40%、85.53%、83.40% |

三模型合计 27,100 次，2,478,930 个输入词元。每模型另有 12 处跨 CPU 核对和 GPU 同输入复跑，都保持首选。表中次数不含这些复跑。时间用每段 elapsed_ns 扣除 verification_ns，含分词、求值和选项处理，不含加载、投影和 SDK。原始与校准路线需不同菜单时各跑一次，同一菜单复用。保留能量为投影平方范数占比的均值，量化前计算。硬件负载及运行次序未做模型速度排名控制。

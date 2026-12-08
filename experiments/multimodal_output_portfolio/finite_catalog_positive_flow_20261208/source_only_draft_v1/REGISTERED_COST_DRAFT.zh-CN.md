# H2 / R64 资格设计的费用与停止界（尚未执行）

本草案按根代理建议组织四原 ancestor、每个两个独立估计，H=2、每估计一个共享 primitive cap R=64。Catalog 建议固定 source IDs 0..15 ×全部15个非空 subset，共240个完整 qualification cases；模型实际输入、case质量、seed、runtime和原任务 key 仍须由后续正式外层协议封存。没有在本地构造这些数据或运行模型。

## Catalog 与模型装载独立计费

当前 freezer 每个完整 case 实际调用一次原 `source` 和一次 `tensor_task`。如果全部240case成功，每 ancestor 的 catalog 是240次 source 构造、240次实际 public tensor 构造，覆盖16个 distinct source IDs；不能将构造次数写成16。四 ancestor 各自独立构造并保全一个 catalog，合计960次 source、960次 tensor_task。两个估计共享这一个已冻结的 catalog及质量，不共享任何未来样本。

`source` 的 procedural 私有 PCG 实例属于固定数据定义，其 receipt、seed和全部target/public原件保存；它与 native generation/action/posterior/coin owned streams 分列。每 ancestor 使用一次原 ancestor loader 和原 seed0新 heads 初始化；loader内部的基类/临时 core 初始化沿原实现，不把“一次模型装载”冒称所有内部 constructor 都只有一次。

固定 shape 下，每个 public 数值payload为77,848 B，其完整typed encoding为78,188 B；target数值payload5,904 B，typed encoding6,091 B。240组typed文件合计20,226,960 B；另外240份 `PUBLIC.pt` 的纯tensor payload合计18,683,520 B。Torch/NPZ容器、source/索引JSON、压缩、query traces、actor参数快照另计。此为静态shape计算，不是完整raw/archive实测大小，更不是压缩上界。原件目录与最终tar都必须按实际bytes经过2GiB存储、128MiB/32件完整export门；不为过门删除case、拒绝路径或失败prefix。

## 一个估计的共同约束

记r为public-root draws/encode calls，C为所有content proposals，L为全部leaf queries。新engine实际计数满足

$$r+C+L\le64,\qquad r\ge1,\qquad L\le C.$$

最后一个不等式来自H=2固定边界：每次leaf都有其独立的末步content proposal；根不是terminal，engine不会无前驱地反复查询同一个terminal state。因此 $L\le31$、$C\le63$。这些是**同时受共同约束限制的安全上界**，不能把各列最大值相加成合法人口，也不称每项都可同时达到。

| 工作量 | 实际计数 | 单估计安全上界 | 每ancestor两估计 | 四ancestor合计 |
|---|---:|---:|---:|---:|
| 全primitive | r+C+L | 64 | 128 | 512 |
| public类整数draw | r | 64 | 128 | 512 |
| 完整encoder初态调用 | r | 64 | 128 | 512 |
| 完整actor policy forward/动作draw/解析score | C | 63 | 126 | 504 |
| sampled-core `advance` 调用 | C | 63 | 126 | 504 |
| outer提议的last-layer autograd | O≤C | 63 | 126 | 504 |
| 完整四模态 `outputs`/emission | L | 31 | 62 | 248 |
| fresh posterior member整数draw | L | 31 | 62 | 248 |
| 实际lossless四媒体write/readback | 4L | 124 | 248 | 992 |
| 原frozen joint kernel评价 | L | 31 | 62 | 248 |
| 独立acceptance/failure/race coin | ≤C+L | 63 | 126 | 504 |
| 返回梯度的accepted live outer edges | E≤H | 2 | 4 | 16 |

Conditional `_query` 的函数进入次数为r+C，包含全部public root续值和每个content proposal的child query，至多64；它不是额外的primitive收费，native操作已在r/C/L中。内层拒绝后继续的每一个新proposal都会获得新的global call ID与primitive charge。虚拟根的失败类会完整重新draw/encode，同样计费。

各次 core transition 的动作可为image/audio/video/text/shared，实际dense计算量不同。primitive不是FLOPs或physical time，不能据上表称“等实际compute”的训练优越性。每个query保存实际CPU/wall，任务记录catalog构造、loader、验证与留存总耗时；actor只观察固定unit credits/horizon，私有target处理时间不回流到控制特征。

每次 `randrange`、Gaussian/core采样、codec和coin的实现工作都计入实际任务资源。R限制native查询数，不是任意内部RNG rejection loop的确定指令数界。公开类与posterior用各自owned整数randrange，原coin用stored binary64的精确整数threshold；不通过截断内部随机位再假称同一law。

## 停止与梯度边界

正常结果只有固定H边界或auxiliary kill；primitive cap由同一个sampler自己的独立异常标记触发，才对应 `primitive_cap_zero_gradient`。它保留已发生的所有r/C/L工作、返回前缀和原件，但**整个最终梯度向量为零**。真正的数值、文件、环境或callback异常必须失败并保留，不允许改成数学cap、补样或循环直到期望结果。

只有accepted且alive的外层content edges进入最终 `−Σ actor_score`。virtual data root没有actor token；inner oracle、rejected outer proposals的score只保留审计，不进入梯度。接受root用于检验的内部future被丢弃，后续外层未来有全新的query IDs与streams。

若last-layer逐动作score norm≤B，有限H估计向量norm≤HB，H2时最多2B；width32/Tanh原head的既有B²界为66。该实现声明的是相对原全数据positive-flow log-U梯度的截断估计量和偏差界。全primitive cap一般改变方向，尚未证明是某个独立scalar目标的梯度，不能继承whole-root N截断的共同缩放或同最优点结论。成本理论界与native实际计数要分开；本表不把数学期望当实际执行次数。

## 本轮资格范围

Qualifier对全部catalog typed bytes重新分组，用Fraction重算每个类和每个重复target的原质量，并穷举所有posterior整数位置；该检查不重新draw数据或target。对发生的native查询，它读取原完整state/policy/trace/media/coin/stream记录，逐事件核outer-only score、共同预算、forward-only H-score=None、模型/None梯度/ambient模式/global Torch RNG不变。

四祖先各两个估计只提供接线与有限执行资格。实际mixed posterior leaf数、是否出现cap/kill、成功类的分布均如实报告，未出现的情况不追加采样来制造覆盖。它不估总体方差、训练收益、conditional calibration、learned STOP、physical-cost portfolio optimum或全模态大模型能力。

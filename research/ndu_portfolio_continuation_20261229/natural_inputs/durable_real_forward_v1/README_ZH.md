# 真实三模态 forward 的数据库原子恢复

## 冻结源码恢复入口

本阶段的嵌套源码树已从当前 checkout 归入固定 Git 历史，避免 Windows checkout 的路径长度失败。原文件逐项的 Git 对象、字节数、SHA256 和完整目录树身份保存在 [冻结源码索引说明](../../../source-snapshots/README.md)。以下原研究结论、freeze、执行回执和旧公共包路径保持其历史含义；独有源码也可恢复。

在仓库根目录执行（目标必须是 checkout 外尚不存在的短目录）：

```bash
python3 scripts/hepta_research_snapshots.py export \
  --snapshot durable-real-forward-v1 --destination /tmp/durable-real-forward-v1 --fetch
```

Windows 可将 `/tmp/` 换成已存在的 `C:/hs/`。`--fetch` 仅在对象缺失时拉取索引固定提交，不切换或改写当前源码。导出的目录对应下表旧前缀的内部内容；原相对 import 与冻结字节均不变。

| 快照 | 原目录前缀 |
|---|---|
| `durable-real-forward-v1` | `frozen_repo` |

复现或复核时用导出目录替换原源码根路径；实际运行仍需原合同中的私有输入与资格二进制。源码身份核验可独立执行 `python3 scripts/hepta_research_snapshots.py verify --fetch`，任何缺失或不匹配均直接报错。

本阶段把已训练的文字、图片和语音 HCSN forward 接到durable owner上，实际执行
“完成事务已提交、结果尚未返回调用者时退出”，随后由全新OS进程使用原权重和
数据库恢复。一次固定科学执行通过：24项主条件和10项恢复条件全部满足，原模型
参考的8项最大绝对误差均为0，三个最终语义状态一致。独立只读复核的301项原件、
数据库、事件与预算关系也全部通过。

独立复核没有重跑模型；tensor数值相等是原冻结科学执行的观察，复核验证源码、
原件与元数据关系。主执行、两个子进程、全部原件及失败候选都保留。

## 固定模型与资源单位

使用原10个私有文件、原三份step100权重、原HCSN源码及36项源身份，未重新训练、
换数据、修改权重或重选checkpoint。模型generation为
`30da62fb1311a4486248bd25f20bbd314efd26690ac1c6172a36a302ed650366`。
三个模态仍是独立请求，本阶段验证真实forward持久化，没有添加共同语义context
或把不同任务损失直接换算为NDU。

新profile `hepta.durable-real-forward-resource-profile.v1` 将output_bytes定义为
首次生产并提交到durable outbox的逻辑tensor字节。重复读取已提交输出不是再次
生产，不增加该资源项。这个新单位单独绑定，不能追写到旧bridge报告。owner、
bridge、objective、generation、输入和动作集合均有不可变binding。

| 模态动作 | dense MAC | 根神经调用 | HCSN events | 新输出逻辑字节 |
| --- | ---: | ---: | ---: | ---: |
| 文字initialize，64输入事件 | 1048576 | 1 | 64 | 0 |
| 文字advance，每次 | 16384 | 1 | 1 | 0 |
| 文字readout，每次 | 0 | 0 | 0 | 1 |
| 图片initialize | 254464 | 1 | 28 | 0 |
| 图片readout并终止 | 58368 | 1 | 0 | 3136 |
| 语音initialize | 655360 | 1 | 64 | 0 |
| 语音readout并终止 | 270336 | 1 | 0 | 16384 |

文字固定16输出字节；语音包括实际执行的padding事件。dense MAC不含扫描、
非线性、采样、验证、加载及I/O；每动作另记计算、序列化和提交墙钟。声明的四轴
预算不是全部物理成本。

## 真实退出与恢复

故障路径先初始化三模态，再完成五次文字readout和四次反馈advance，共12个动作。
在 `text:009` 事务已经返回、bridge尚未收到返回值时，子进程1470474执行
`os._exit(61)`。文字revision为10，三个process仍active，12个操作均已提交。
故障目录没有另写 `.pt` snapshot。

新进程1470517收到数据库路径及固定摘要，其输入目录只有manifest、三份权重和
两份config。四个raw输入文件不存在，raw-input loader被替换成计数后拒绝的入口，
实际调用数为0。数据库恢复三个实际payload，并将epoch从0增至1。

恢复进程两次读取第五个文字输出，得到相同1字节tensor，与恢复history末项一致；
这些读取没有模型调用。首次本地确认返回true，再确认返回false，预算不变。
旧epoch与重复operation被拒绝且owner不变，然后继续剩余24个动作。

这是冻结源码的恢复路径资格，没有声称原文件在整个主机文件系统中不可访问，
也没有把本地确认解释为外部客户已经收到结果。

## 数值、顺序与预算

| 路径 | 动作数 | dense MAC | 根神经调用 | HCSN events | 新输出逻辑字节 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 已提交故障前缀 | 12 | 2023936 | 7 | 160 | 5 |
| 新进程恢复后缀 | 24 | 508928 | 13 | 11 | 19531 |
| 一次完整成功run | 36 | 2532864 | 20 | 171 | 19536 |

无中断与故障恢复run的四轴余额最终均为0，三个process均stopped，每run有36项
唯一reservation。各自72项admit/complete_state因果事件逐项对应，保留动作、
成本、revision和语义摘要；只去除run名、恢复epoch及序列化容器身份等管理差异。
原事件总数分别76和80，差异来自恢复和本地确认。

原模型参考、无中断run及合并的故障/恢复run，合计实际执行7598592 MAC、60次
根神经调用、513个HCSN事件，包含全部参考计算。全局CPU RNG、原权重及10个输入
文件身份前后不变。

图片状态/重建、语音状态/重建、文字初态/logits/第五字节后状态/终态的8项最大
绝对误差均为0；文字序列、私有RNG和pending状态也相等。最终比较实际tensor和
语义状态，不把两份不同容器的 `.pt` 文件声称为字节完全相同。

## 存储与实际执行

最终snapshot均为33931字节；无中断run保留outbox47906字节，总81837；恢复run
确认第五个文字输出后保留outbox46329字节，总80260。差额1577是1字节tensor的
序列化容器大小。确认释放序列化存储，不退逻辑输出预算。实际SQLite文件368640
字节，亦不是保留额度。每blob上限4MiB、每run额外保留额度64MiB、操作上限64。
未知pending不能免费重跑；本轮没有测试断电、跨机器事务或外部交付。

实际环境Python3.12.3、Torch2.9.1+cpu、affinity[0,1]、Torch线程2、interop1，
每进程AS2GiB；整树cgroup上限2GiB、CPUQuota200%，内存峰值441696256字节，
OOM计数0。科学墙钟6.641536秒，整组停止6.641800秒，监督器完整墙钟6.651996秒；
内部主报告6.132215秒，覆盖范围不同。

优先核实HeptaRuntime配置：已安装私有Colab契约允许1个affinity CPU，与固定2个
CPU要求不匹配，因此执行于ROG。旧readiness标明原观察时间，没有把它当作当前
可用性断言；没有修改provider限制或复用释放状态未确认的sunfo lease。

科学仅启动一次，job `1a2c2368f06-49c7-16f7a`，authoritative succeeded/exit0。
包装V1/V2在首次科学前修复了leader退出残留子进程及提前hash日志的问题，旧源和
原因保留。V3的两个真实标准库夹具验证提前退出、超时、活writer终止及停止后日志
稳定；正式执行同样在确认进程组停止后读取产物。

## 原件身份与适用边界

| 原件 | 字节数 | SHA256 |
| --- | ---: | --- |
| 科学SOURCE_FREEZE | 8964 | `4cf30d8bdc46b5c00b7950043d19ffcf1cd5e015d4b69e21da106c27bd1dfcb8` |
| 完整QUALIFICATION | 357193 | `851619f8a8034f60919a918c69b02b608bd72a21424813187f54339298a74688` |
| 实际ROG回执 | 4506 | `93aa09639a9cf8409326fc9fcd5909adae64f1a98c25507ec6b36875c33e1bfc` |
| 独立301项复核 | 20241 | `cafd5a0e553aee78aca983a8c2b2bbb9c7f9bc58592f8a9c9d7fbff26d9f52e0` |

22项实际原件、子进程回执、数据库关系与结果均可追溯；权重、raw输入、tensor与
SQLite保留在私有目录。本profile的通过不会自动修改尚未接入它的其他controller。
控制器与模型状态的联合原子提交、四模态接口以及质量NDU训练仍须分别完成；这里
已实现并验证真实三模态持久forward。

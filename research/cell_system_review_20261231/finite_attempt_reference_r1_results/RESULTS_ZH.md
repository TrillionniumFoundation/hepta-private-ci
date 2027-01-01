# h/a 有限尝试参考 R1：唯一实际资格结果

固定 R1 协议已在 heptaruntime 的 Linux 主机 ai395 实际执行一次并通过接受门：完成 1800 个 Fraction posterior 查询、1800 个独立 joint-history 查询，以及 54 个小状态完整策略枚举查询，合计评分 18,972 棵完整策略。

这里验证的是已知观察律下“成功槽 h”与“尝试槽 a”分离后的精确数学实现。真实观察来源、decoder、校准、原 owner 余额与费用绑定没有因此成立。R0 和 R1 的冻结记录仍保留“冻结时科学执行 0”的原事实；本文件单独记录冻结后的实际运行，没有第二次科学调用。

## 原身份与接受门

| 项目 | 实际记录 |
|---|---|
| Host / job | ai395 / 1a2cec2bad7-13a23-5fda |
| Stable key | a77714-finite-attempt-r1-ai395-qualification-20270101-v1 |
| Request digest | 77fa03508f257f31dba6a5f7aa6abe7a042025be11784fb18cbc1f7650581a2e |
| Source transport | c0c44213b9b290d4041e767f346fc36d59bdd9be |
| 执行记录 | [公开运行摘要](PUBLIC_RUNTIME_RECEIPT.json)；原始环境记录完整私密保管 |
| Protocol SHA256 | 253b30adde8e30c63fcca671a5b9d25e8d1557336985a76b50c59996082d93b2 |
| 原终态 | succeeded、exit 0，未超时、未取消、未重派 |
| 日志 | stdout 659 B、stderr 0 B；两流 EOF，output_complete / output_durable 均为 true |
| 原 RESULT | 466,108 B；SHA256 b1be6a177c3972c4b3f2fd139ebc18591dd35523ea520b7786cfbcfb5c20dc70 |
| FAILURE | 终态后，对精确路径的实际读取返回 FileNotFoundError / Errno 2 |
| 实际源码 | 四 Python 源和 PROTOCOL.json 逐字与冻结 R1 相同 |
| 未完成工作 | inflight=null，started 与 completed 全部一致 |

RESULT 经八个同一 immutable-read version 的分块取回，每块与完整文件 SHA256 均吻合。[原结果](RESULT.json)、[公开运行摘要](PUBLIC_RUNTIME_RECEIPT.json)、[接受记录](ACCEPTANCE.json)、[原 INTENT](INTENT.json) 与 [完整 stdout](STDOUT.txt) 保留在当前公开树。7 份原始环境、启动与完整运行时记录已逐字私密保管；其字节数和 SHA256 可由公开摘要核对。

接受同时要求原进程 exit 0、RESULT 存在、FAILURE 不存在及原源码/协议/计数一致；单独看到 RESULT 的 passed 字段不能接受。此次无 FAILURE 是终态后的具体文件观察，不是对任意未来写入的承诺。

## 真实计数

| 项目 | 冻结要求或上界 | 实际 |
|---|---:|---:|
| Posterior root 查询 | 1800 | 1800 |
| Joint-history root 查询 | 1800 | 1800 |
| 完整策略 root 查询 | 54 | 54 |
| 完整策略评分 | 18,972 | 18,972 |
| DP 展开状态上界 | 217,800 | 11,466 |
| 无缓存 joint-history 节点上界 | 217,800 | 26,100 |
| 全策略评估节点上界 | 246,636 | 206,892 |
| 科学进程次数 | 1 | 1 |
| HIA/native / 物理观察 / 模型训练 | 0 | 0 |

主网格为 90 组 prior + law 组合，每组 20 个 (h,a) 状态；H≤3、A≤4。完整策略枚举仅覆盖冻结的 (1,1)、(1,2)、(2,2) 与 18 组参数，结构策略数分别为 10、42、1002；每个三分支子策略组合均评分，包括零质量历史。

H=3、A=4 的全部笛卡尔策略数超过 3×10^21，没有被完整枚举；这些状态采用独立 joint-history 优化与 posterior DP 对照。这次资格不扩写为任意参数或无限时域的穷举。

实际断言还包括 h/a 单调、h=min(h,a) 饱和、标签镜像、值域、终态 Q=None、eta=0、E[K]=eta E[N]、费用分解与冻结计数。两种 oracle 共享 joint-branch/mass-sum helper，不能称三份完全独立实现。它们不导入 posterior、不做 posterior 除法；完整策略模式没有在固定策略内部选择最优分支。

## 指定反例的实测行

固定 b=1/2、p=3/4、c=1/5、h=a=1：

| 模型 | Q_observe | 最优值 | 行动 |
|---|---:|---:|---|
| eta=1/2，已解析失败也收费 | 17/40 | 1/2 | stop_zero |
| 错误地假定 eta=1 | 11/20 | 11/20 | observe |

这验证了参考中“失败收费却被当成必成功观察”翻转动作的有限反例。17/40 是反事实观察价值；正确策略停止，所以该策略的模拟 attempts/observations 质量为零，不是真实 provider 未收费的证据。

这里 stop_zero 选择标签 0，价值 1-b；stop_one 选择标签 1，价值 b。旧 native 的 q0=b 与这里的数字后缀不一致，不能按名字接线。本片没有改变旧 ABI、有限头 compiler 或已有 native qualification。

标签相关成功率的 4/5 对 2/5 例仍仅是[理论报告](../FINITE_SUCCESS_ATTEMPT_BUDGET_REFERENCE_R1_ZH.md)中的解析反例，未加入本次网格、未额外执行。其 p=1/2 和 label-dependent eta 均在当前 profile 之外。

## 三种时间口径

运行发生于纽约时间 2026-12-31 19:59:58.039 至 19:59:59.381；原运行时记录采用 UTC 时间戳。

| 时段 | 秒数 | 口径 |
|---|---:|---|
| RESULT 中 elapsed_seconds | 0.801341363 | 结果编码和 fsync 前取值 |
| stdout 中 publication completed | 0.815738139 | RESULT 完整编码、文件及目录 fsync 后；尚未代表外层退出 |
| 原 runtime created → terminal | 1.342 | 包含启动、materialization 与原进程终结的外层 wall-time；不包含后来下载和审读 |

pre-publication CPU 为 user 0.747026 秒、system 0.017372 秒；publication 后为 user 0.758517 秒、system 0.0185 秒。它们是不同取值时点，不混成完整外层 CPU 量。

R1 的 75 秒 timer 保持到 RESULT 保管和 stdout flush 后，并复核同一原 deadline。60/65 秒 CPU、512MiB AS 与 105 秒外层 supervisor 预算不变；原 materialization 实际记录 affinity=[0]、nice=10。运行时两端 wall-time 戳是观察口径，不当作硬单调时钟证明。此次没有触发超时、内存上限或失败保管故障，不声称已做这些故障注入。

## 环境与保存

用户优先的 Colab/Kaggle 原入口在当时的 ROG route 无法完成已认证可达检查；公开站点的 HTTP 响应没有被当作账户或分配资格。根据已审 envelope，改用实测健康的 ai395 完成一个纯 CPU 验证，没有新云任务。

实际解释器 /usr/bin/python3.14，版本 3.14.4，二进制 SHA256 为 52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41。新目录为 /var/tmp/hepta-finite-attempt-a77714-r1-20270101；原源码、协议、INTENT、RESULT、materialization 和 envelope 保留。健康检查与唯一 runtime probe 是独立只读过程，不计作数学查询。运行器与两个参考模块已在真实 Python 中加载执行；没有另跑 py_compile 或第二个科学网格。

## 关闭范围与下一接线

已关闭本固定已知律下有限 (h,a) Bellman 的精确参考、独立路径质量对照、小状态完整策略枚举和一次真实有界执行。有限 a 最优性、预算单调，以及有限 h、无尝试/时间上限时 c/eta 的可积截断仍是理论论证，不能用这次网格替代通用证明。

实际系统仍需提供 observation 内容、decoder、eta/p 校准及 label-independence；将原 owner 的成功槽、尝试预留、实际已付费用、未知 terminality 与原绝对 deadline 绑定后，才可合法消费数学头。未知 physical attempt 不能变成已解析 failure，也不能退款、恢复 a、清 pending 或重新派发。单个自适应策略流还需保留一个未决观察，避免在应停止后继续为并行观察付费。

本次没有创建第二 writer、全局预算 owner、信任源或 effect receipt，也没有取得持续 RSI 或任务收益结论。

## 公开材料修正 R2

实际查询、数值结果和执行资格仍为唯一一次 R1。GitHub 的仓库属性确认为 public 后，当前树去除了 7 份带有不必要主机账户路径的原始环境记录，替换为公开运行摘要；数学源码、协议、RESULT、INTENT、stdout、stderr 和接受记录的字节保持不变。原始私密 ZIP 为 34,634 B，SHA256 为 693b45eb842d33e99f6c7e54087eba468d77850f2471186af53516d72d29d6cf，已在原授权主机保管，尚未上传 Library。

本次没有改写已有 Git 历史，旧提交和旧对象仍可能保留原元数据。公开摘要不是原始运行时返回的逐字替代件，私密原件仍用于完整追溯。本修正不产生新的科学查询或扩大任何资格范围。

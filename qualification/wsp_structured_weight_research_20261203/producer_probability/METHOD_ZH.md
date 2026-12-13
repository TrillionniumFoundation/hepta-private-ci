# 原生产者的表示、后验与概率路径：固定回放方案

## 要回答的问题

前一项资格已在原 16 个世界核对 8,688 个状态的顺序、合法动作、费用和全部 public43 浮点字。这里继续检查剩下的 mass33、bank9、供应模型后验、终止奖励和观测分支概率，回答实际存储的 X85 与 GRAPH 概率是否来自已经恢复的生产者代码及 cce6 检查点。本轮不编辑权重、不引入新世界，不把供应模型的概率认证为市场真值。

## 唯一执行与算术

读取和验证原输入协议、完整模型包、16 个原图包及其内部成员哈希，验证先前离散资格结果与 owner 成功收据。原始 13 份源文件全部绑定。通过与 own_context.selected 同规则的 AST 选择器，从已经验证的源字节中抽取原方法；避免再次从未绑定路径读代码。保留原 checked_replay.MM 变换和 checked_mm，包括原显式 sum / einsum(optimize=False) 结果，以及实际 np.matmul 的有限值/差异审计。返回值仍为原 reference，不把审计省略或改成普通矩阵乘法。矩阵调用数、参考标量乘积数和 matmul 审计数分别记账。

原 NumpyPolicy.represent 经原 value_graph.semantic_inputs 调用，缓存键逐字保持 tick 与已完成历史的 observation_tick、observation、reliability；public43 每状态重新生成。它使用固定 core.tables 与 TRAIN-fitted confusion，未读取原 raw 参数重建 expm 或生成新转移矩阵。

原 Oracle 构造器、belief、future_mass、posterior 负责复算存储供应模型后验。原 outcomes 负责所有合法 continuation 的分支概率。Oracle.q、Oracle._uncached_value、NumpyPolicy.predict、NumpyPolicy.linear 被替换成计数后抛错的禁用门；固定 family 必须为 renewal。构造器仍建立 _value 缓存，但其容量始终必须为 0。这里有新的 Oracle 概率调用和矩阵计算，不能声称“零 Oracle”或“零计算”；神经网络前向、神经反向、策略 DP、最优 DP、优化器、新权重候选均为零。

## 固定比较与输出

| 比较对象 | binary64 字数 |
|---|---:|
| public43 | 373,584 |
| mass33 | 286,704 |
| bank9 | 78,192 |
| posterior | 8,688 |
| terminal6 | 52,128 |
| 全部存储边概率 | 9,449 |

每个世界保存完整重建 X85、posterior、terminal6、边概率与边顺序，共 80 个文件；每项报告逐字不同数量、最大绝对差、最大 ULP 字距离和前五个不同位置。资格只由全部原始存储字是否完全相同决定。若有数值差异而仍完成全部固定工作，结果为 COMPLETE_PRODUCER_NUMERIC_DIFFERENCES_OBSERVED，保持资格 false；这种结果不能悄悄改为容差通过，也不自动扩大预算重跑。

另固定比较 bank[7] 与原 Oracle.posterior。前者用矩阵乘法乘阈值 mask，后者对正坐标子数组求和，两条浮点归约不预设逐字等价。这项桥接诊断单列，不能将学得的 sigmoid B49 代替概率，也不能把 bank 与 posterior 数学上同一对象直接当成任意后端的精确等价。

原分支概率按原顺序相加，报告不严格为 1 的 F64 行数及误差；不重新归一化，不更改图，不把存储 dyadic 边自动声明为严格概率测度或完整 NDU 递归效用接口。

## 运行与成本范围

唯一科学运行，总 owner 加已等待子进程不超过 40 CPU 秒、60 墙钟秒。子进程合作检查 38 CPU / 57 wall，RLIMIT_CPU 39/40，58 秒 alarm。owner 从模块入口计墙钟，等子进程后核对全部输出哈希和工作量，再取完整自身与子进程成本；最后一份小收据的序列化/回读/打印和退出不在计时范围内。输出核验受最终 60 秒门控制，但没有异步 postchild watchdog。清理最多再等 5 秒且仍判失败，不放宽成功预算。

owner 只负责当前已固定、已审查源程序产生的一个 Popen 子进程，只对本次创建的进程组发信号；不依赖当前环境缺失的 procfs children 文件，不声称任意未知后代的隔离或完整成本。Popen 尝试数与已确认启动数分别记录。预验证或最终收据失败可能只留下外层 stderr，因此必须同时检查实际 owner 退出码，不能只信部分结果文件。

本轮 Python 3.12.16 / NumPy 2.3.5，原生产者 Python 3.14.4。线程数 1、little binary64、FE_TONEAREST；即使本次全部原字相同，也只认证这些输入上的实际路径，不推出全局 NumPy/BLAS/tanh/exp 等价。真实 First-Passage/Reset、金融 Call/Put、NDU 外部目标桥接和生产采纳仍需独立证据。

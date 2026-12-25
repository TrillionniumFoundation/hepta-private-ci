# 134 参数直接偏好接入：固定六 fit 执行协议

这是新训练 SOURCE ONLY 候选；本版本只经 AST/字节审阅，不代表训练已运行。原 design_v1 的两臂、初始化、输入、目标和 200 步预算不变。新资格已真实完成 894 个差分比较，但训练仍须本六源、完整 freeze、实际发布/回读和独立受管执行收据全部闭合。

## 科学与资格来源

复用已发布、已实际资格的 `preference_portfolio.py`、原三形成模块和五上游源，完全不改这些字节。科学资格发布为 `434de42c590092439881b25943cf6370f59c5c9d`，freeze `f02fb7f602938b6bc70a357f4df212c937997c4736135c02dcb49ae4eb7434e4`；执行发布为 `cf4632c59f0a8f9fb1daf5990f4d062f6b3e72c9`。

固定新 run manifest 为 `3bd1eed389c2b49a736fbe7c3b82328695c5c785938002da997cea1e939f88fe`，科学 execution manifest 为 `3b8d61ddc05c7c85a5ffeea8e0fa15528b087ce5b22ecafdd5601c4289af4218`。导入 NumPy/科学模块或创建优化器前，检查两目录完整集合与全部 SHA、真实 H succeeded/0/完整持久双 EOF、原 receipt 的同一 job 绑定、内层 Popen/kernel 0、最终 ECHILD 空集、无 timeout/cancel/error，以及 840+54、1799/6/5397、3 zero-v 面和零更新。仅内部 RESULT 不足以通过。

旧 876 资格继续由原固定 provenance helper 检查，仅读原件不重跑。新 894 科学 IDENTITY_BEFORE/AFTER 必须逐键等于训练实际再次核得的 qualified identities，包含原源、旧原件与解释器/三个包入口。冻结保存 ROG 原精确路径，不能用重新定位后的同 hash 字典冒充原路径相等。

## 两臂与固定优化

- preference_blind：原 131 可训练标量，`actor.preference` 严格为零，不建该参数的 Adam 状态；仍保留完整 134 参数和数学梯度记录。
- direct_preference：全部 134 标量训练。两臂都只优化 `loss=-mean(internal_J)`；固定外部 G 和同费用外部收益只观察，不用于选 checkpoint、修改学习率、选输入或改路线模式。
- 初始化标记固定 1103、2207、3301，顺序 AB/BA/AB。按排序名字及 C-order，将原 131 默认坐标加 `.001*sin(seed*.001+coordinate+1)`，v 初始零；每对全部 134 初始字节相等。标记不是三个独立随机环境样本，无 RNG 调用。
- 每 fit 固定 200 次全批更新；Adam lr=.002、beta=(.9,.999)、epsilon=1e-8，无 decay、scheduler、early stopping 或 clipping。显式二进制64计算使用 `1-.9`、`1-.999`，所有可训练张量即使梯度零也前进一次 Adam 时钟。有限性/原模型域失败立即保留失败，不换 seed 或调阈值。
- 训练格为资格三个 x 与 u0=-.35/0/.35 的 9 点；开发格使用 design_v1 固定三个偏移 x 与 u0=-.7/-.35/0/.35/.7 的 15 点。它是预先固定的有限开发格，不是真实分布 holdout。当前两个任务 targets 恒为 (.2,-.15)，不人为增加冲突或修改预算以追求阳性。

## 工作计数和保存

每 fit 的 200 步各产生 9 个 forward/reverse，共 1800；初末分别评估训练 9 点和开发 15 点，额外 48 forward。因此每 fit 固定 1848 forward、1800 reverse、5544 body 步、200 更新；六 fit 总计 **11088 forward、10800 reverse、33264 body 步、1200 更新**。步日志直接使用该步已有的九条完整路线值，不为日志暗增 forward。全三路线枚举与真实选一条路线的部署工作量不同。

每步保存完整参数前后 SHA、134 梯度 SHA/值、loss、内部 J、外部 G/收益、九个输入各自三路线概率/输出/终端 u/形成控制、两种折扣费用和全部路线指标。每 fit 的 NPZ/JSON 保存 201 个参数快照、200 个梯度与活动 Adam 一二阶矩、每张量时钟及完整初末训练/开发逐点结果。blind 的数学 v 梯度照常保存，但不用于更新。

前向/反向各自尝试数与成功返回数分开；声明的标量代数工作与底层 controller/population 调用分别记账，不称测得硬件指令。实际 Adam 张量/标量坐标更新数记录，不宣称等于 FLOP。若一次调用中途失败，已完成 trace 的工作合计不覆盖未完成调用；保留 last attempt/可得 trace/真实 body 累计计数，不能写成该次零成本。

每 fit 记录 CPU/wall、初始化时间、参数变化和进程累计 RSS 高水位。fit 时间到 finally 摘要构造为止，后续 checkpoint/final-event I/O 留在 whole-main；RSS 不是隔离 fit 分配量。进程启动、顶层 stdlib 导入和外层收尾另由 Owner/H 记录。模型费用为原 affine 效用率，不是实测 CPU 或 GPU 价格。

## 完整比较和后继解释

保留每初始化×初/末×训练/开发的 12 个配对表；另对相同输入先平均三个初始化再配对，增加 4 表，共 16。三个指标所有逐点正/负/零严格按保存 F64 比较，同时保留 12 个 train-minus-development gap 表。没有择优、显著性或独立样本外推。

这仍是根部一次 softmax 选择 joint/先0后1/先1后0，续步补缺失输出预设；五个形成控制可随特征和偏好变化。它不是中间状态重新选择生成、精修或停止的完整多步 Bellman 策略。共同廉价路线可能在所有 u0 上占优，训练“成功退出”不意味着出现有意义的路线分化或外部质量改善。全部负结果必须保留。

端点保存以后可另按已冻结逐点 route_internal/J 做明确事后分析 `max(route_internal)-J` 与优势排序；这只是在固定 body/formation/continuation 下三动作线性混合的上界，不是完整 NDU 全局 oracle，不进入本次优化、选步或验收。H=3 的质量/资源冲突案例和中间重新决策属于另一个待冻结研究设计。

## 退出与失败边界

直接科学入口只用纯 stdlib 完成来源门后才导入 numerical modules。固定 CPython 3.14.4 与 NumPy2.3.5/SciPy1.16.3/mpmath1.3.0 的原入口字节；这是解释器、版本及入口锚点，不是完整安装/ABI证明。使用 -I -B、不优化、全新空外部 pycache、OPENBLAS/OMP/MKL 各1；受管外层在每次执行前后完整检查 frozen sources 与原件。

main 内时限 1800 秒，检查覆盖每次模型调用和步日志前后；外层需独立收尾和真实 OS 退出，不能靠合作式检查声称抢占任意阻塞数值调用。输出 create-only，与全部旧源/原件互不包含。每条 step 日志 flush/fsync，任何早期日志异常锁存；首科学失败停止，finally 尝试保存参数/轨迹/最后调用/首错以及首末来源。完整 RESULT/MANIFEST 不替代真实外部终态；日志、保存、身份或时限失败均不得通过，也不自动续跑。

全六 fit 源须经 root 审阅并发布，确认实际 qualified gate 后才可给唯一训练请求。当前没有训练结果或训练收益结论。

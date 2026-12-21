# Hepta 多模态 NDU 输出组合：R6 实际进展与下一条实验链

## 研究判断

这一方向可以构造成有明确定义的随机控制系统。encoder 将输入压到初始状态；后续控制决定哪些输出过程继续生成、每种模态获得多少计算、何时停止，以及生成结果如何反馈到同一共享状态。要使用递归 NDU 做动态选择，状态还须包含公开历史的充分统计、剩余预算和任务要求。仅给一个 embedding 不足以保证后续问题具有 Markov 性。

Merton 的意义在于借用“状态—控制—递归价值—动态预算”的结构。多模态输出通常不能互相加总为可交易财富，故实际目标必须由任务质量、跨模态一致性、费用和风险定义。连续潜变量模型可形成受控 forward 过程和价值方程；包含 token、编码器量化、整数配额和停止动作的实现则是混合的离散控制问题。不能把连续代理的一阶导数直接称为所有离散分支的精确导数。

当前可证和可运行的增量，是共享反馈的一阶接口及其有界执行。完整模型的质量可行性、训练收益和 HIA 原生闭环仍各有具体未完成项。

## 已实际通过的反馈链

[固定结果](anchored_feedback_v1/functional_v2/actual/RESULT.json)、[完整运行记录](anchored_feedback_v1/functional_v2/actual/RUNTIME.json)、[原进程终态](anchored_feedback_v1/functional_v2/actual/PROCESS_TERMINAL.json) 和 [ROOT 独立接收](anchored_feedback_v1/functional_v2/actual/ROOT_RECEPTION.json) 均来自唯一 CPU5 作业 `1a2971d9452-d253-2705`。原代码、输入和前后像完整保存。

| 有限功能项 | 实际结果 |
| --- | --- |
| 固定菜单 | 14 项完整返回，包括 5 项预期 ValueError |
| 合成 autograd / 固定有限差分 | 8 次 / 2 次 |
| 图像、声音、视频反馈尺度 | 共 31,360 个 raw 值；声音尺度为 32767/32768 |
| 共享参数完整链导数 | 15/8，固定中心差分同为 15/8 |
| 冻结反馈控制导数 | 1 |
| 零耦合控制导数 | 两条路径均为 1/2 |
| 锚点值 | 包含负零和次正规数的 16 个 F32 原字保持 |
| custom forward / backward | 进入与返回分别 16/11、5/5；5 个 forward 拒绝属于固定非法参数菜单 |
| runner 断言计数 / ROOT 接收 | 59 / 35；不把它们称为所有内部谓词总数 |

对固定参考值，连续代理写成
`o_tilde(theta) = o_hard(theta_bar) + s(theta) - s(theta_bar)`。
共享参数的后续目标微分包含直接参数项、初始状态项及
`J_h T_o D_theta s` 这条反馈项。新实现保留当前 soft 分支的导数，只把参考值固定。合成控制给出的 15/8 与 1 的差别验证了此接口确实传递反馈链；它没有证明真实四模态质量已经改善。

实际工作为 8.301298824 CPU 秒、10.650188165251166 wall 秒，Python 峰值 RSS 为 274,493,440 字节。外层服务报告 9.014 CPU 秒、11.662 wall 秒，口径包括启动和收尾。[载体准入](anchored_feedback_v1/functional_v2/actual/ROOT_CARRIER_ADMISSION.json) 从内核读到 MemoryMax=1 GiB、SwapMax=0、CPU quota=100000/100000、CPU5、nice15、RLIMIT_CPU=12/13。单次固定工作预算仍为 10 CPU 秒、20 wall 秒；服务时限仍为 30 秒。服务日志里的 memory 字段没有被替代为 Python RSS。

第一次 CPU0 作业以外层服务 timeout 结束，完整保留[原终态](anchored_feedback_v1/functional_v1/actual/PROCESS_TERMINAL.json)和[原日志](anchored_feedback_v1/functional_v1/actual/PROCESS_LOG.json)。其目录只留下 ADMISSION；没有补造正常结果。后续[只读采样](anchored_feedback_v1/timeout_diagnostic/RESULT.json)观察到 CPU0 满载、CPU5 空闲和主机 I/O 压力。新配置据此选择 CPU5，并增加阶段日志；这些事后观测和新成功都不单独证明原停滞根因。CPU5 配置仅修改运行身份、affinity 和可观察性，数学菜单与所有预算保留原值，独立差异审阅在[追加 peer](anchored_feedback_v1/functional_v2/peer/REVIEW_ZH.md)。

## 真实模型上一轮结果仍然有效

前一轮三个 LP 端点的实际质量过门数分别是 84/96、74/96、66/96。完整实际端点和独立接收已经保留；保存的线性模型预测曾达到 92/96。对全部 288 个实际质量坐标完成的[精确分解](lp_proxy_defect_v1/actual/REPORT_ZH.md)显示 64 个失败，其中 16 个属于模型预测过门而实际失败。

分解为
`DeltaQ = M + P`，
其中 `M = sum p_new(q_new-q_old)`、`P = sum(p_new-p_old)q_old`。
将模型预测记作 D，则 `R = DeltaQ-D`，且
`kappa-Q_new = (kappa-Q_old)-D-R`。
这些恒等式解释了媒体变化、分配变化与总预测偏差各自的数值；它们不会唯一识别反馈遗漏、曲率或量化的贡献。

原先的质量代理已经按 codec 尺度计算 MSE，因此本次修复针对共享反馈链和锚点一致性，不以更换旧代理名称冒充新方法。整数 Hamilton 分配仍可跨 cell 跳变；补足反馈导数也不会消除这一事实。固定 cell 的条件及其确切 N=11 剩余配额见[数学附录](lp_proxy_defect_v1/actual/HAMILTON_CELL_ZH.md)。

预先固定的 (H,S) 比较仍保留历史参数点
`0f54dab2f46a6f386d1c4677597f4b9d30647c7b054f55596fb65222cdac08f2`。
不能因为某端点的通过数量更高就改用另一套选择规则。当前 `thetaF = null`；新双目标比较和新留出集成功尚未成立。

## 正在连接的真实实验

新协调器源码已由作者冻结并进入 ROOT 与独立 peer 审阅，尚未派发：

1. 从历史保留点加载完整 827,123 个 F32 参数，明确解冻 16 块以建立完整共享导数图。
2. 对 8 个上下文重新构图，计算 48 条新的 VJP；以原 theta0 的四个保护块做投影，不复用旧梯度。
3. 根据原始参数点与保留点之间的精确距离计算剩余半径，重算 48 个缩放量和全部 2,304 个收缩项。
4. 在同一 cgroup 内运行唯一隔离 LP 子进程，同时核父子整体 CPU 费用、子进程终态和输出字节。
5. 对三个预先固定步长全部执行真实 head、emit、decode、反馈和质量评估，按原 96 个质量门、保护块、总参数半径及三个概率法则验收。

剩余半径以最初的 theta0 为中心。设已接收的精确距离为 d，取最小整数 n 满足 `n^2 >= 2^20 d^2`，名义余量为 `rho=(127-n)/1024`。方向约束与系数 L1 约束给出名义总距离不超过 127/1024；形成误差和 F32 舍入另占保留的 1/1024。最终仍逐字重算实际候选相对原 theta0 的精确平方范数，不用名义三角界代替最终检查。若这一保守构造没有正余量，只表示该构造不可用，不能宣布原优化问题无解。详细条件保存在[独立数学审阅](anchored_feedback_v1/peer/MATH_REVIEW_ZH.md)。

这一条链仍是质量恢复阶段。通过后才有共同可行起点，继续比较递归 NDU 与其他预先固定目标的训练及推理行为。固定 encoder 的实验也不能替代 encoder 联合训练、真实任务规模化和新数据泛化评估。

## 仓库审阅与普通正确性修复

B36 的独立元数据接收实际正常完成，1,848,394 个核心检查、98 个完整原件及 98 个完整第二遍文本校验。ROOT 随后以 16,211 个独立完整集合检查接受新增 50 个源文件。对应[正式审阅](batch36_metadata_reception/formal/ROOT_REVIEW.json)与[完整集合接受](batch36_metadata_reception/formal/ROOT_FORMAL_FINAL.json)已保存。

正式全文语义覆盖为固定 9b849 版本的 1,793 个路径，以及 DD25 映射快照的 1,795 个路径。固定树共有 12,636 个 blob；候选之外的未审范围仍然很大。新查询的 main 仍为 7e6060e2290d126527565933ba74a50836990ed0，尚未把 DD25 的数字自动当成该 main 的覆盖。B37–B41 的作者成果继续累积，等待对应独立接收与 ROOT 完整集合接受。

源码已经确认真实 learned head、数值权重读取、CTMC/Bellman 计算、状态恢复及 native owner 消费链。它们的状态语义和目标并不相同；单个 NDU 命名的 digest 字段并不能完成递归效用求解。[B36 原始报告](batch36_metadata_reception/author/REPORT_ZH.md)逐条列出实现和消费者。

B36 的两项普通正确性修复已在此前提交 931df310d043ead54407973eebf966990f69ea6a 应用：聚合概率质量增加非有限检查，空白 tape 行进入既有 Result 错误通道。实际六个普通构建与 110 项功能检查通过，原结果 b93cac47c10cd914b9e92fbe7be6061e0a4d42db；没有据此声称整个 workspace 测试完成。原 B36 作者报告是修复前的冻结历史，其“尚未应用”由这一后续实际记录补充，原报告不被追写。

## HIA 和计算资源

HIA 可以承载明确类型、状态、效果和预算的模型算子与执行计划，前提是实际语言与后端合同覆盖所需数值运算。当前 HIA manifest 请求的原作业已定位为 exit127：配置的解释器路径不存在。没有收到新的实际语言 manifest，也没有新的原生 HIA 执行通过；这一部署阻碍仍需闭合。不会把 Python 功能结果记成 HIA 原生结果。

计算资源仍优先 HeptaRuntime Colab/Kaggle。当前可调用能力没有确认一套可派发的云 Torch 载体，旧 UNKNOWN 云作业没有被重放；本次明确使用已验证的 desktop CPU 环境。没有创建每小时续研任务，也没有把一次长计算当作持续研究时长的证明。

## 仍需闭合的结果

| 原目标 | 当前状态 | 下一项可核验结果 |
| --- | --- | --- |
| 全仓审计 | B36 正式；后续批次继续 | 剩余源语义审阅、有效差异迁移、必要功能修复 |
| 共享反馈一阶实现 | 固定14项实际通过 | 真实8上下文48梯度与完整端点 |
| 原96质量可行起点 | 尚未获得 | 原门全部通过的真实参数点 |
| 全局 NDU 训练/推理收益 | 有数学结构与局部原型 | 共同可行起点、完整目标比较和新数据评估 |
| encoder 联合训练 | 尚未完成 | 输入模态到受控生成全过程的训练证据 |
| HIA 原生后端 | manifest 启动路径阻碍 | 当前语言合同、相同算子语义和实际原生运行 |
| 云计算接续 | 未确认新可用载体 | 真实已准入的 Colab/Kaggle 运行和终态 |

这些状态是本提交时点的实际结果。研究继续以新推导、代码、真实实验与失败记录推进；全原目标尚未全部完成。

理论背景的一手来源：[Merton, Theory of Finance from the Perspective of Continuous Time（JFQA, 1975）](https://robertcmerton.com/wp-content/uploads/2015/11/Theory-of-finance-from-continuoustime.1975.pdf)；[Duffie–Epstein, Stochastic Differential Utility（Econometrica, 1992）](https://www.kellogg.northwestern.edu/faculty/skiadas/research/Papers/sdu_Econca92.pdf)。前述有限模型、反馈实现与实际验收是本仓库新增工作，其成功范围由本报告引用的原始记录限定。

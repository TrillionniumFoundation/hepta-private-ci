# HCSN 架构族复核与共享干细胞选择

## 选择依据

本轮共享干细胞采用输入条件化 Erlang 两状态 renewal 核，服务常驻事件状态、完整 latent 共享和独立角色读出。选择依据是 Neuron／Cell 的实际接口、可执行的三档实例、精确区间流、可恢复权重编辑及已有数值资格。当前任务数据还没有给出覆盖全部 HCSN 架构族的同预算质量排名，因此这一决定属于可落实的研究主线；后续比较仍以任务收益和成本决定。

HCSN 目录下存在几种数学上不同的系统。它们的状态、边界、事件和求解方式需要分别保留，才能正确转移研究结果与训练制品。

| 架构族 | 实际状态与计算 | 已读取的证据 | 对共享干细胞的作用 |
|---|---|---|---|
| 原概率 QVI／吸收与延迟 | 主动概率格点、remaining-age 队列、移动边界及有限体积推进 | 原生实现与历史 JVP／VJP 对照在既有审计中有来源记录 | 保留 first-passage、reset 和迟延的强语义对照；状态和执行开销逐项计入 |
| 反射上边界概率网络 | 固定相对宽度；上壁随下边界一起移动；反射通量与延迟释放 | 8-cell、166 参数网络，750 个全网络及134个局部导数检查，24次全参数SGD历史试验 | 可用于需要概率通量解释的专用 Cell；旧吸收模型权重只能作为显式初始化 |
| 固定 H 两状态相位系统 | 连续位置 x、恢复变量 v；Call／Risk 作为有界解析场；实际非线性 ODE | 耗散、Hopf 条件、三次系数、稳定周期轨道的数值证据 | 为振荡、相位协调和周期控制提供候选，单独评价相位稳定与任务收益 |
| 移动边界三状态相位系统 | x、v、b；b 的指数松弛精确，x／v 使用完整 RK4 stage | 端点／多步导数、边界形状链、连续与离散稳定性条件 | 可编辑边界与控制的研究基线；不能把 b 的解析流推广成整个网络解析流 |
| 固定上壁有限锚点构造 | 连续 sigmoid 子族与线性读出；n个锚点使用n−1个cell | 8个锚点、7个cell、3输出的显式写入与保留 | 展示有限目标可以代数写入；模型宽度与大权重成本限制直接外推 |
| 本轮输入条件化 Erlang stem | 每层两个动态状态，四个参与前向的dense矩阵；冻结率区间仿射流 | 0.1B／0.5B／1B实际实例、显式局部编辑、完整latent与角色读出资格 | 当前共享主线；长期记忆、多角色迁移与主体收益继续由独立任务检验 |

前五行属于对仓库固定记录的审阅，没有在本轮重跑其历史科学实验。最后一行的源码、真实训练和冻结评价在本报告目录另有完整工件。

## 四项直接影响架构设计的结论

### 1. 解析场、解析流与并行扫描需要分别证明

固定 H 相位模型给出 Call／Risk 的解析函数和导数，组成的 x／v 非线性流仍需数值积分。移动边界模型只有 b 的松弛在每个宏步精确；其 x／v 反向规则必须包含全部 RK4 stage。读取下层旧状态的级联，也不同于本轮逐事件层内映射。

本轮为获得可结合的时间更新，显式移除了同层旧边界对当前速率的反馈，使每个持有输入区间产生仿射状态映射。该选择改变了模型族，因此原非线性相位网络的 Hopf 性质、原概率模型的 first-passage 语义和旧 checkpoint 都需要独立映射，不能直接作为新核心的性质。

### 2. 相位活动和全局严格收缩适合承担不同职责

仓库两状态相位系统有实际 Hopf 构造；固定外部控制的三状态系统在 b收敛后的不变平面上保留相同相位动力学。稳定周期并不要求状态差全局严格收缩。严格自治收缩则排除了持续的非平凡极限环，并使初态信息衰减。

已有有限级联稳定性报告还展示了加权范数与原始坐标的差别：一个四层强耦合例子虽然在其指定加权范数中收缩，原范数在第52步仍有约18,654.77倍瞬态放大，范数转换条件数约1.28e10。这个记录提醒运行接口需要实际幅度和精度检查，不能只记录一个小于1的收缩系数。

共享主线优先处理受控的流式表示；若任务确实需要自主振荡，专用相位 Cell 应保留自身状态和时钟，按同一输入／输出契约与共享 stem 比较。当前尚未训练这样一个专用相位角色。

### 3. 仅传边界可能损失任务相关状态

移动边界理论明确指出：固定K时b趋向常数，即使x／v继续振荡，b也不携带其相位；margin x−b保留了不同信息。原历史表示试验也将最终时点和完整历史分开比较，避免把一个边界值当作充分表示。

既有五种子记录中，HCSN历史48维读出平均准确率81.33%，reservoir历史48维为86.17%，原始输入40维为85.55%。这些是已暴露开发集上的历史结果，支持保留强基线并检查表示瓶颈。

本轮完整latent接口因此保留1024／2048／2560维表示供新角色读取，同时为已知的原始单位量提供显式旁路。价格增量头就是一个已实现实例：当前观测经单位明确的decoder保留，主体用于预测未知增量。worker的16维metadata前端是独立领域适配，其随机固定前端不计作已经学会通用语义。

### 4. 精确写入的可达性与表征学习是两个验收问题

有限锚点构造可以在给定目标上达到接近机器精度的误差，但其宽度随锚点数增加、小投影间隔可能要求大权重，不能直接替代共享表征训练。时间轨迹编辑还需要整段目标处于共享权重特征像中；逐步物理可达不保证同一组权重能实现全部时间点。

仓库已保留一个有价值的反例：错误沿用旧轨迹特征时，教师强制表面损失变好，真实自由运行却从0.0218984恶化到0.0240121，因而被拒绝。主体更新后的状态重放与统计重建是实际接受步骤的一部分。

本轮真实0.1B方向检查进一步显示12个训练局部方向都降低总目标，但个别角色方向仍冲突。后续分化既要验证新角色，也要保留已上线角色；仅用一个训练总损失或净写入参数计数不足以决定发布。

## 固定来源与可复核记录

本轮补读的8份原文件及Git blob、字节SHA见 [SOURCE_MANIFEST.json](audit/architecture_followup/SOURCE_MANIFEST.json)，完整字节副本保存在同一审计子目录。它们固定于主仓提交 `bf0c17bac93e3cabe991dc5b399316f579554117`：

- [两状态相位理论](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bf0c17bac93e3cabe991dc5b399316f579554117/tools/hcsn/fixed_upper_phase_20261222/THEORY.md)。
- [移动边界三状态理论](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bf0c17bac93e3cabe991dc5b399316f579554117/tools/hcsn/fixed_upper_moving_phase_20261222/THEORY.md)。
- [反射概率网络](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bf0c17bac93e3cabe991dc5b399316f579554117/tools/hcsn/reflected_network_20261221/README.md)及[反射边界](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bf0c17bac93e3cabe991dc5b399316f579554117/tools/hcsn/reflected_boundary_20261221/README.md)。
- [有限锚点构造](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bf0c17bac93e3cabe991dc5b399316f579554117/tools/hcsn/fixed_upper_capacity_20261222/README.md)及[历史表示固定协议](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bf0c17bac93e3cabe991dc5b399316f579554117/tools/hcsn/fixed_upper_history_probe_20261222/README.md)。
- [12月27日稳定性／轨迹编辑研究汇总](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bf0c17bac93e3cabe991dc5b399316f579554117/research/hcsn_audit_20261227/RESEARCH_ZH.md)及[训练与比较设计](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bf0c17bac93e3cabe991dc5b399316f579554117/research/hcsn_audit_20261222/TRAINING_AND_COMPARATORS_ZH.md)。

其余HX、paired renewal、旧1.016B与本轮大模型的固定来源见主报告第4节及附录。架构选择会据新的跨角色质量、长期状态任务与完整成本结果更新，全部不利结果继续保留。

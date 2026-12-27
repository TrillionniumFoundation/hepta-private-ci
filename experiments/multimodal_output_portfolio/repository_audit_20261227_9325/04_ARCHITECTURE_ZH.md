# HCSN、HIA 与实施架构

## 1. HCSN 的真实能力和最佳接入位置

main 的 StructuredStem 接收 signal、target、uncertainty、budget 四个数值，生成十四个规则场输出，再将前两个作为 drive 和 boundary 控制送入三状态 HCSNCell。七个角色族、局部 head 编辑和状态快照接口已存在。

CompactProgrammableStem 持久化 1,438 个系数，每次单族事件最多使用 232 个。它把原本可由短公式表示的规则场编码为小型可编辑程序。旧 0.1B、0.5B、1B 参数表扩展了同类规则的离散表示，增加格点不自动增加新的语言、声音或视觉知识。

main 已记录同一冻结数值工作负载上的比较：

| 实现 | 参数数 | 场最大绝对误差 | 状态最大绝对误差 | 场中位耗时 |
|---|---:|---:|---:|---:|
| 紧凑 checkpoint | 1,438 | 5.3644e−8 | 9.5677e−8 | 38.402 μs |
| 小网格 smoke | 62,633 | 0.0343671 | 0.0219516 | 2,183.184 μs |

这不是三个大表的完整比较，也不是 GPU 或原生极限性能。本轮据此选择紧凑 HCSN 作为可编辑数值基座的优先接入候选，实际语义能力另由 encoder 和生成器承担。
来源：[compact.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c185339f0bdc1cfcd72ea3b63c2d217d32781984/tools/hcsn/foundation_20261227/compact.py)、[COMPACT_CANDIDATE.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c185339f0bdc1cfcd72ea3b63c2d217d32781984/research/hcsn_foundation_20261227/COMPACT_CANDIDATE.md)。

接入 MM4 时保留语义状态，构造增广状态 \((S_{400},h_3)\)。HCSN 提供记忆、边界、风险、控制残差和停止特征。将三状态视为任意 400 维语义状态的无损替代，需要额外信息充分性结果，目前没有相应证据。

单步两个控制通道最多提供二维瞬时控制方向；这既不保证三状态任意单步可达，也不意味着多步系统全局只有二维。应检查实际控制 Jacobian、时间组合和可达性，并固定状态顺序、单位、边界、reset 语义及步长。

完整训练端口需保留 successor state、共享场和 step tape，并提供对 state、control、有效权重的 VJP。上层 step 目前把结果序列化成字典；下层已有 pullback 并不表示已自动接通上层。
来源：[model.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c185339f0bdc1cfcd72ea3b63c2d217d32781984/tools/hcsn/foundation_20261227/model.py)。

## 2. HIA 的实际作用

HIA 适合部署小型控制器、显式状态转移、固定点概率／预算计算、插值和张量内核。明确的内存、所有权、数值 profile 和机器计划有助于控制细胞之间大量短调用的成本。

main 已保存实际 HIA Q24 lerp 共享 ELF。每个 Call/Risk 双通道查询进行双线性插值，共六次 lerp；表构造、主机坐标换算、隐式 HCSN phase solver 仍在 Python/NumPy。原生记录包含 196 个计划用例、189 个返回、7 个实际 trap，固定工作负载比较无不匹配。

对于固定主机坐标所定义的插值位置，nearest-Q24 表值误差至多 \(0.5u\)，其中 \(u=2^{-24}\)。一层坐标量化贡献至多 \(0.5u\)，一次 floor-lerp 再贡献至多 \(u\)。凸插值不放大已有最大误差，因此两级双线性插值的量化与舍入部分可界为 \(3.5u\)，再加记录的源范围 roundoff。该界不包含主机从 \(x,b\) 换算坐标的浮点除法／缩放误差、网格逼近误差和动态传播误差。

来源：[HIAFieldTable](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c185339f0bdc1cfcd72ea3b63c2d217d32781984/tools/hcsn/foundation_20261227/hia_field_operator.py)、[NATIVE_SUMMARY.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c185339f0bdc1cfcd72ea3b63c2d217d32781984/research/hcsn_foundation_20261227/hia/NATIVE_SUMMARY.json)。

执行顺序宜为：先冻结 forward/VJP 语义和作用域，再逐个迁移算子，最后验证组合图。每个内核绑定输入域、误差、梯度、成本、后端版本和失败行为。HIA 提供高效且可控的执行；数据、学习方法和外部验证决定模型能力。

## 3. 建议的运行接口

以下是接入契约，不代表这些接口已全部生产实现。

| 端口 | 必要输入 | 必要输出／绑定 |
|---|---|---|
| encoder 初始化 | 实际模态、缺失掩码、时间、来源 | 共同状态、可见锚点、encoder profile |
| 生成／细胞一步 | 当前状态、控制、噪声或事件 | successor、输出、step tape、耗时与消费 |
| 反向 | 冻结模型和目标、step 引用、cotangent | state/control/weight VJP，完整参数组清单 |
| controller | 剩余资源、状态、continuation 估计 | 可行行动／分布／停止，所用价值版本 |
| 终端解码评价 | 实际输出、固定 codec 和外部 J | 真正 bytes、分项质量、联合质量、费用 |

训练候选可同时优化生成器和策略；部署使用已评价的固定快照。硬输出使用概率控制或已声明的监督代理。末端始终评价真实解码结果，并在相同数据、时间、成本与输出要求下比较静态策略。训练阶段的目标标签不能成为运行特征。

全局 NDU 不要求所有 cell 同步阻塞在一个中心求解器。兼容版本的 continuation value、影子价格、预算和不确定性可沿神经回路交换或缓存；局部近似需要误差与时效信息。跨 cell 的共享工作只记一次成本，局部成功与全局效用分别记录。

## 4. 2025—2026 正式发表研究

以下文献支持方法组件，其论文结果不替代仓库实现证据。

| 研究 | 可吸收的内容 | 接入要求 |
|---|---|---|
| Transfusion，ICLR 2025 | 离散文字与连续模态统一生成 | 另接递归资源控制目标 |
| Adjoint Matching，ICLR 2025 | 生成扩散的控制优化与 adjoint | 匹配实际动力学、终端和可微范围 |
| Flow-GRPO，NeurIPS 2025 | flow 生成策略的强化学习 | 单独处理风险敏感递归目标和成本 |
| Tilt Matching，ICML 2026 | 倾斜分布目标下的生成优化 | 仍需数据和已有模型能力 |
| UniDFlow，ICML 2026 | 统一离散 flow 和任务适配 | 可研究并行／离散生成头 |
| Flow Matching Policy Gradients，ICLR 2026 | flow 策略梯度 | 与有限律 NDU 梯度分别推导 |

正式来源：

1. [Transfusion, ICLR 2025](https://proceedings.iclr.cc/paper_files/paper/2025/hash/12678c3948153f4bc391f51e2082bd6e-Abstract-Conference.html)。
2. [Adjoint Matching, ICLR 2025](https://proceedings.iclr.cc/paper_files/paper/2025/hash/852f50969a9e523ec41d26f2f68bd456-Abstract-Conference.html)。
3. [Flow-GRPO, NeurIPS 2025](https://proceedings.neurips.cc/paper_files/paper/2025/hash/3a10c46572628d58cb44fb705f25cbbf-Abstract-Conference.html)。
4. [Tilt Matching, ICML 2026](https://proceedings.mlr.press/v306/potaptchik26a.html)。
5. [UniDFlow, ICML 2026](https://proceedings.mlr.press/v306/susladkar26a.html)。
6. [Flow Matching Policy Gradients, ICLR 2026](https://proceedings.iclr.cc/paper_files/paper/2026/hash/3d43cc5692bf68944ee7cd31b97d0c11-Abstract-Conference.html)。

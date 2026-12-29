# HCSN、HIA 与实施架构

## 1. HCSN 的真实能力和最佳接入位置

初始审计 c185 的 StructuredStem 接收 signal、target、uncertainty、budget 四个数值，生成十四个规则场输出，再将前两个作为 drive 和 boundary 控制送入三状态 HCSNCell。七个角色族、局部 head 编辑和状态快照接口已存在。

CompactProgrammableStem 持久化 1,438 个系数，每次单族事件最多使用 232 个。它把原本可由短公式表示的规则场编码为小型可编辑程序。旧 0.1B、0.5B、1B 参数表扩展了同类规则的离散表示，增加格点不自动增加新的语言、声音或视觉知识。

main 已记录同一冻结数值工作负载上的比较：

| 实现 | 参数数 | 场最大绝对误差 | 状态最大绝对误差 | 场中位耗时 |
|---|---:|---:|---:|---:|
| 紧凑 checkpoint | 1,438 | 5.3644e−8 | 9.5677e−8 | 38.402 μs |
| 小网格 smoke | 62,633 | 0.0343671 | 0.0219516 | 2,183.184 μs |

这不是三个大表的完整比较，也不是 GPU 或原生极限性能。该证据支持把紧凑 HCSN 作为可编辑控制组件；下述最新 main 的事件骨干承担不同职责，实际语义能力仍需 encoder 和生成器学习。
来源：[compact.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c185339f0bdc1cfcd72ea3b63c2d217d32781984/tools/hcsn/foundation_20261227/compact.py)、[COMPACT_CANDIDATE.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c185339f0bdc1cfcd72ea3b63c2d217d32781984/research/hcsn_foundation_20261227/COMPACT_CANDIDATE.md)。

接入 MM4 时保留语义状态，构造增广状态 \((S_{400},h_3)\)。HCSN 提供记忆、边界、风险、控制残差和停止特征。将三状态视为任意 400 维语义状态的无损替代，需要额外信息充分性结果，目前没有相应证据。

单步两个控制通道最多提供二维瞬时控制方向；这既不保证三状态任意单步可达，也不意味着多步系统全局只有二维。应检查实际控制 Jacobian、时间组合和可达性，并固定状态顺序、单位、边界、reset 语义及步长。

完整训练端口需保留 successor state、共享场和 step tape，并提供对 state、control、有效权重的 VJP。上层 step 目前把结果序列化成字典；下层已有 pullback 并不表示已自动接通上层。
来源：[model.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c185339f0bdc1cfcd72ea3b63c2d217d32781984/tools/hcsn/foundation_20261227/model.py)。

### 最新 main 的两状态事件骨干

在本轮持续审计期间，main 推进至 0b508458，新增的主架构已明确选择输入条件化、两状态 phase-type renewal HCSNStem。它接收 [batch,time,32] F32 数值事件；每层以 drive/time/gate/out 四个稠密矩阵处理共享 hidden，每个坐标保留 boundary b 与 ready a。输入决定同层速率，因此一步是三角仿射更新，可顺序运行，也可做相容的关联扫描。

| 档位 | 层数×宽度 | 真实参数数 | 每条序列状态标量 | 已有功能资格 |
|---|---:|---:|---:|---|
| 0.1B | 24×1024 | 100,824,092 | 49,152 | 18/18 |
| 0.5B | 30×2048 | 503,687,196 | 122,880 | 18/18 |
| 1B | 38×2560 | 996,692,508 | 194,560 | 18/18 |

这些是实际 CPU 解析赋权、加载和完整消费者执行的事件模型，区别于上一节扩大数值网格的三档工件。GPU 只测试已经构造／编辑的参数。所有真实矩阵被调用，依然不意味着参数数等于独立知识数；其七个四维头仍是数值 probe。功能检查覆盖数值、顺序／并行／流式、因果、历史、编辑与回滚，尚未提供一般文字、音频或视觉生成质量。

主分支另有 0.1B 本地会话 v1.2：三个独立 CPU 进程在同一 profile 下验证前 3 个事件后保存状态、再恢复后 4 个事件，hidden、七 heads、b、ready 的 dtype/shape/原始字节全部一致；总编排 11.9483705 秒。这使本地在途续算比仅从默认初态重放更完整，但其 generation 是一致性字段，尚不是分布式 owner fencing，也不是语义长期记忆。

因此接入应分成两条明确路线：现有 MM4 保留其 S400 与已验证事件律，首先完成受控实验；下一代共享骨干可采用新事件 HCSNStem，再把三状态 MovingImplicit 作为特定控制／风险子算子。改变骨干、状态容量或语义编码必须重新冻结和比较，不能把三状态 HIA 证据直接移给两状态 dense 模型。

新的数值预算读出也已真实写入 324 个 F32 参数，平均成本由原紧凑控制器 0.197174 降为 0.168091，但零动作是 0.168976，16 场景仅 4 胜／12 负；反转、切换和斜坡全部失败。此结果支持从明确控制知识直接赋权的有限改进，同时指出模型假设与稳健任务质量仍需解决。

来源：[最新架构](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0b508458f7fa0d5b6ac3345eae5100e21929410f/research/hcsn_foundation_20261227/ARCHITECTURE.md)、[三档独立功能审阅](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0b508458f7fa0d5b6ac3345eae5100e21929410f/research/hcsn_foundation_20261227/direct_stem/INDEPENDENT_FUNCTIONAL_REVIEW.md)、[会话 v1.2](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0b508458f7fa0d5b6ac3345eae5100e21929410f/research/hcsn_foundation_20261227/direct_stem/local_session_v1/v1_2/execution.json)、[预算读出结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0b508458f7fa0d5b6ac3345eae5100e21929410f/research/hcsn_foundation_20261227/BUDGET_CONTROLLER_RESULTS.md)。本段是对已发表仓库证据的补审，未冒称本组另行运行三个大模型。

## 2. HIA 的实际作用

HIA 适合部署小型控制器、显式状态转移、固定点概率／预算计算、插值和张量内核。明确的内存、所有权、数值 profile 和机器计划有助于控制细胞之间大量短调用的成本。

初始 main c185 已保存实际 HIA Q24 lerp 共享 ELF。每个 Call/Risk 双通道查询进行双线性插值，共六次 lerp；表构造、主机坐标换算、隐式 HCSN phase solver 仍在 Python/NumPy。原生记录包含 196 个计划用例、189 个返回、7 个实际 trap，固定工作负载比较无不匹配。

对于固定主机坐标所定义的插值位置，nearest-Q24 表值误差至多 \(0.5u\)，其中 \(u=2^{-24}\)。一层坐标量化贡献至多 \(0.5u\)，一次 floor-lerp 再贡献至多 \(u\)。凸插值不放大已有最大误差，因此两级双线性插值的量化与舍入部分可界为 \(3.5u\)，再加记录的源范围 roundoff。该界不包含主机从 \(x,b\) 换算坐标的浮点除法／缩放误差、网格逼近误差和动态传播误差。

来源：[HIAFieldTable](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c185339f0bdc1cfcd72ea3b63c2d217d32781984/tools/hcsn/foundation_20261227/hia_field_operator.py)、[NATIVE_SUMMARY.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c185339f0bdc1cfcd72ea3b63c2d217d32781984/research/hcsn_foundation_20261227/hia/NATIVE_SUMMARY.json)。

### 从插值推进到完整 HIA phase

新 main 0b508458 已实现独立的 Q24 单 cell phase profile：边界松弛、真实 Call/Risk 表格、32 次隐式二分、recovery 与全部 x/v/b/margin/Call/Risk 输出位于 HIA 生成的原生机器码内。Core v9 为 3 blocks、313 operations，ELF 21,912 字节，借用缓冲区 ABI 的 state 为 64 字节。Python 负责输入量化、域检查和 FFI；物理 target 的 sigmoid 预处理也仍在调用端。

固定域为 x/v∈[−32,32]、drive∈[−8,8]及明确的 b/target box，表格 129×15×2、30,960 字节；非法域可能触发原生 abort，因此 wrapper 先做保守准入。7 条各 256 步、共 1,792 次原生调用与独立演化的浮点参考比较，最大 x/v/b 轨迹偏差分别为 8.9823e−4、2.9001e−4、2.3274e−7，真实解析场隐式方程残差最大 4.9659e−5。

这是完整有限域单步和有限轨迹证据。原生与 VM 的固定工作负载一致、编码准入通过；现有独立 Safe Core refinement 没有覆盖此处全部 borrowed buffers、signed 算术和一般循环，所以还没有全输入机器语义证明。reference 与 candidate 是同一不可变 ELF，也未形成速度改善对照。整个事件 stem、矩阵、encoder、生成头、NDU 组合和跨 ISA 执行仍需接通。

来源：[完整 HIA phase 及原始证据索引](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0b508458f7fa0d5b6ac3345eae5100e21929410f/research/hcsn_foundation_20261227/hia_phase/README.md)。本轮没有以该独立 profile 的前向证据替代 MM4 所需的物理 VJP。

### 后续 main 0ee2 的两状态 HIA renewal

后续main已把实际事件stem的两状态仿射更新做成另一套HIA原生组件：b_next=db·b+g·a+rb，a_next=da·a+ra，两者均读取旧状态。ELF为13,800字节。原生范围仅为此更新，矩阵、RMS、Call/Put/Hit、指数、time/gate/head及整网仍在外部，不能与三状态完整phase混用。

声明域为Q=2^24、状态及系数词在[0,Q]，另检查db+g+rb≤Q、da+ra≤Q及收缩行和≤floor(122Q/125)。系数floor后，完整分子加Q/2再右移24位，最大分子Q²+Q/2低于u64范围。源特定g=0.75·0.25·Hit·integral、lambda=0.5+Hit和duration≥0.05给出rho=122/125；对于同一实数系数序列，声明递推满足E_next≤rho·E+3.5/Q，统一误差界8.69234403e−6，不包含任意外部准备或整个F32网络误差。

| 新原生资格 | 已保存结果 |
|---|---:|
| 状态步／原生标量调用 | 6,144 / 12,852 |
| 与任意精度整数递推的最大差 | 0 |
| 与独立F64递推的b／ready最大差 | 1.3383468e−6 / 1.2745178e−6 |
| 独立RK4差 | 2.6225910e−11 |

另核对每种Torch dtype的77个系数点及128个冻结服务状态步。Float32准备曾有一个2.98e−8行和越界；显式float32入口允许2^-23原始准备预算，之后仍只floor并经过全部精确整数guards，旧失败保留。最终入口用显式require、拒绝-O、独立新输出目录及独占文件；两项真实回归确认优化模式拒绝、已有输出拒绝且原字节/名称/mtime不变。baseline与candidate为同一ELF，未提供加速比，也未声明独立Core到机器精化。

本段直接阅读最新README、资格、profile、334行适配器和回归原件，属于主分支既有执行的补审。来源：[两状态原生范围及原档](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0ee2e903989acacb471fdb183b163f6d6208fd88/research/hcsn_foundation_20261227/hia_renewal/README.md)、[最终资格](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0ee2e903989acacb471fdb183b163f6d6208fd88/research/hcsn_foundation_20261227/hia_renewal/QUALIFICATION.json)。

执行顺序宜为：先冻结forward/VJP语义，再迁移算子并验证组合图。连续速率须转换成已准入duration或另定profile，不能把任意小r·dt直接送进duration≥0.05的旧核。HIA提供明确的执行和验证接口；实际性能仍需批量内核及独立测量，数据和外部验证决定模型能力。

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

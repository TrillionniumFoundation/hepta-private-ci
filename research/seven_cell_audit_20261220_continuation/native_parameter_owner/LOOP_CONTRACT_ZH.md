# 固定 HIA 参数候选 → Python owner 闭环合同

本协议验证已知二维旋转衰减模型族的参数辨识和实际 owner 接线。只有 PRED 实例使用真实 HIA 参数与前向；其他六职责为冻结占位。它不证明自主 RSI、Rust Agentd 接入、七种学习能力、一般漂移识别或流状态迁移。原 frozen `hia_rot2_be` 与所有既有冻结实验保持不变。

## 预先固定的三个案例

`loop_protocol.json` 是完整预设；三个案例都必须运行并报告成本，不得根据结果挑选。

| 案例 | source Q8 (L,O) | 训练 teacher | 新评价 teacher | 目的 |
|---|---|---|---|---|
| adopt | (64,0) | (192,128) | (192,128) | 候选真实新评价及采纳路径 |
| hold-shift | (64,0) | (512,-768) | (64,0) | 有意固定的跨 teacher 失败夹具与真实 owner HOLD |
| no-information | (64,0) | (192,128)，全部 T=0 | (192,128) | 无信息 NoUpdate，不以它替代 HOLD |

HOLD 的评价 teacher 正好等于 source，因此在同一 BE/Q24 语义下 source SSE 应为零，严格改善条件自然拒绝。这是功能分支验证，不是自然泛化或一般漂移检测证据。若实际分支不符合预定目标，保留失败，不调整参数、命名空间或门槛重选成功案例。

每案训练 64 个完整外部 H/Z/T/U 观察，评价 8 个独立 reset 序列、每序列 16 步。输入用独立 case/role/episode/step 命名空间的 SHA256 映射，取明确有界的时间与 drive；这不是理想 IID 抽样声明。评价所有 T 在 64..512，D0 只作用于训练。每个序列从 Q24 零状态开始；外部 teacher 用物理单位 Fraction 求解 BE 矩阵，并在每步以 nearest、tie 向正无穷量化到 Q24。

## 外部观察必须真实进入 owner

完整 64 行 teacher 观察与来源声明先通过现有 `PopulationSessions.open` 提交为训练请求 payload。随后该 pinned source 请求用真实参数组件逐步执行 64 个原生 forward；每条原 committed receipt 绑定同一 session digest。teacher Z 与 source 实际输出分开保留。

这是已可用的离线完整观察批；`available_us` 表示本研究 replay 的 host 声明时钟，不声称真实环境的监督标签在线逐步到达。source 的前向输入仍只有原事件 drive/time，不读取请求载荷中的监督 H/Z。

拟合适配器从 `resume().payload` 及原 intents/receipts 读取数据，逐项核对 source/epoch、step ID、cursor、clock、available time、T、Q12 drive、状态轨迹顺序及 session digest。它不直接写训练表，也不从未提交的 host 列表组装拟合输入。dataset → session payload/digest → 原始每步 receipt → exact-set manifest → native source buffer 是可复算的完整链。owner 的持久化保证一致性，不认证外部 teacher 的真实性。

实际 HIA wide-LS 接收 64×`<iiiiHhh>` 原观察字节和 `<QHhI>` workspace；所有候选系数来自真实 native 返回。独立数学 reference 只负责事后核对，不能代替内核产出。状态 0 或成功输出同于 source 系数都单列 NoUpdate、不创建假 successor。代数 residual 最优不保证新实际 forward SSE 最优。

## 严格分阶段与独立评价

所有源、协议与两库身份先公开固定。prepare 只产生训练观察、实际拟合与候选；主线程外部封存 INDEX 后，评价阶段才生成新评价标签。外部 EVALUATION pin 固定后，admit 才调用原 `CellOwner.adopt`。随后外部 ADMISSION pin 固定，再启动独立 cold 进程。阶段失败记录、原始字节与日志全部保留；不得原地覆盖。

评价 source/candidate 都从每个 episode 的共同零初态自由 rollout，使用各自真实 native hidden state，不能每步强制替换成 teacher H。零输出 baseline 使用同一批 128 个目标。比较总计 256 个 Q24 坐标的整数 SSE：候选必须严格优于 source、至少减少四分之一 SSE、且严格优于零输出 baseline。所有乘积/总和用 Python 宽整数，浮点 MSE 仅供阅读。没有确认后改 gate 或继承旧 qualification。

Qualification 精确绑定 source identity、candidate identity、外部 EVALUATION SHA。真实接受时，Stage B 的同事务 validator 再核 64 条全部未消费观察；拒绝时不增 epoch/generation、不消费、不部署 candidate。管理 partition 上采纳重置 hidden state；旧 session 的模型、原时钟/起点与状态均保持原样。NoUpdate 不并入质量改善均值，但完整报告其评价、原生/host 成本。

## 旧新请求及冷恢复

旧请求在训练之前打开，捕获训练前沿前不向它追加 serving 观察。采用后才打开新请求，并分别保留一次 warm forward。独立 cold 进程只能按原 session binding 加载参数、时钟、起点及 retained state；先完整重放两次 warm 回执，再分别执行下一 timed step，并完整重放这两份新回执。四次 retry 都必须逐对象相同且 native 调用计数零增量。ADOPT 时新请求使用 candidate；HOLD/NoUpdate 时两个请求均使用 source。

记录每阶段起止时刻、CPU/wall、两内核实际调用数/nanoseconds、训练与评价目标数、实际 state steps、每条完整 receipt。owner IO 在阶段时长内；原生内部耗时是单独子集，不冒充全部成本。exact replay 不产生新的模型调用。此合同不声称任意崩溃下外部效果 exactly-once；pending/unknown 仍依原 owner 处理。

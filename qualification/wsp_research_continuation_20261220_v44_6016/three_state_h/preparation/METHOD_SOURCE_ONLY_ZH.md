# 三个保存坏排序状态的同平台 H 捕获与共享参数连接：冻结方法草案

## 1. 问题和边界

本项是原固定 177 世界三臂实验之后的一次小规模来源补全。原 177 实验、原 46,686 门、后续保存值残差诊断及它们的正负结果均不重算、不改写。这里只有三个预先绑定状态的新增前向计算，尚未执行。没有候选生成、训练、参数搜索、动态规划或新世界。

已完成的精确保存值诊断确认两条共同冻结 law 下均有三条负根路径。路径终点为 old33_08_train_07:23、old33_10_train_09:4、exposed128_iid_46:62。路径之前动作相同且旧、新 Bellman 残差严格为零；终点保存优势为负。这是原固定策略、固定 law 的局部存在性见证。它不证明该动作对所有未来策略都坏，也不证明修改路径上一点便修复全部负贡献。exposed128_iid_46:447 的 SUBMIT_0→WAIT 退化不在选定路径中，完整原件及后继全门必须继续保留。

原实际 Actor 将完整解析表示接到 85→48→4 读出。固定 177 输出保存每状态 50 个 F64 字：q6、belief、logit、mass33、bank9；没有保存 H48。本项补这一缺口，并用原保存输出的全字匹配约束新增 H 的来源。不能从旧平台 H、旧必要性诊断或矩阵文件抽取近似 H 来冒充本次同平台 H。

## 2. 原动作及比较身份

冻结 joint_task.py 中 ACTIONS 原字为：
STOP、WAIT、READ、REPAIR、SUBMIT_0、SUBMIT_1（编号 0…5）。

| 固定状态 | 原 R3 → 单轮 native | 原共同问题映射 |
|---|---|---|
| old33_08_train_07:23 | WAIT(1) → READ(2) | old33 全状态索引3679；group2037；原比较5091；共同活动行2635 |
| old33_10_train_09:4 | READ(2) → WAIT(1) | old33 全状态索引4228；group2287；原比较5740；共同活动行2898 |
| exposed128_iid_46:62 | READ(2) → WAIT(1) | 不是原old33＋fresh16世界直接成员；未检查跨域 H 别名，不造原比较编号 |

前两状态原安全集合分别为 {1}、{2}，但未来价值允许动作集合可以改变；本项不会把回到 R3 定义成唯一研究目标。三状态的完整 state/public/mask 和原输入 SHA 已在 THREE_STATE_SOURCE_MAPPING.private.json 冻结。第三状态属于已曝光的 128 世界集合，不是新 holdout。Fresh6 不读取。

原 common identity 字是 13,165×5 个 little-endian int32，列为 origin、original_row_id、group_index、witness、competitor。本次只复用已经完成的元数据映射，不重新编译矩阵、不计算旧 hidden、不计算旧固定 Belief dot、不再执行原 46,686 门。当前实际 Actor 分数翻转不能直接证明旧矩阵同编号行失败；两者的浮点表示来源仍须区分。

## 3. 模型、平台和输入

固定两份原始 JSON checkpoint：

- R3：162023 B，SHA256 90bfccc4a25c7facf56fa960f6cd613ee994602a7ed7cc97b3e9ec8ea80b1aff。
- 原单轮 native：162019 B，SHA256 fcfcab250494f24bdbf63d086aa6b8246ac35e13f4978cfb432eb033feb29348。

后来的八轮 native 不进入本任务。模型只有 Q 的前三个输出行及三个 bias 可以不同；完整其他 JSON 字段通过替回 R3 Q 后的 canonical 对象相等门检查，包括 W1/b1、Belief 行、解析 core、confusion、coordinates 等。实际数组构造仍逐 F64 字验证：R3 全 network 4324 字；native 仅完整 W2/b2 196 字。没有 F32 重新量化。

优先复用完成原 177 的 ai395 普通授权研究目录和原任务 venv。拟绑定原 Python 3.14.4、NumPy 2.4.6、NumPy core 与 BLAS 完整 SHA、一个 CPU、全部线程环境为1、实际线程池数1、FE_TONEAREST，以及原 profile 的平台字段。新的资源预算单独检查，不伪装为原 177 预算。此小任务的输入尺寸并不违反当前 Colab private-input cap；选择原 ai395 的理由是复用实际数值平台、完成同字输出门，而不是声称云不可用。若平台不匹配则保存拒绝，不调环境、不换场地或重试。

输入只包含三个原完整 world 文件、两份原模型、三个原 Actor 依赖源、三个世界两臂的六份完整保存 FORWARD 文件、原数值 profile 和状态映射。world 文件带有完整原 law，但本 worker 不使用它们做任何值计算。所有文件全 SHA 校验后，只抽取固定 state 索引的 400 字节保存输出。不得把截取片段另起数据身份而失去完整原件约束。

## 4. 真实新增计算

直接复用原 actual_actor.py 的 AST 定义装载器，装载完整原 prior_mass、NumpyPolicy 和两层 public_features。原 predict AST 不改写。NumPy 代理将未覆盖属性和函数直接委派；tanh 观察器仅在原调用返回后保存同一输入/输出数组的字节，再把同一 H 对象原样交回原 head。不调用第二次 tanh，不重建 X85，不改变 dtype，不原地编辑模型/表示。

固定顺序逐状态执行：

1. 原 R3 的完整 predict 一次。它实际重算 prior、解析 mass、已完成观测 Bayes 更新、三个 bank horizon、public43、W1/b1、tanh、W2/b2、clip/sigmoid 与 q6。
2. 保存该原 tanh 返回的 H48 与输入 Z48。H49 如需输出只附上原始 F64 的1字，不新增仿射计算。
3. 使用刚返回的同一个 H 对象，以单轮 native 的 W2/b2 执行原来的 head 表达式一次和原 sigmoid 一次。native 的 represent、body 和完整 predict 均不调用。
4. 用实际数组/标量的原字构造输出。R3 全50字必须与原保存 R3 行相同；native 新算前8字必须与原保存 native 行相同；native 的 mass33/bank9 复用 R3，仅在完整 non-Q 身份门已通过后，另与原 native 保存的42字逐字核对。

完整成功时是300个 F64 输出字对比：150 R3 字、24 native 新计算头字、126 native 复用表示字。这是有限输入的来源资格，不是全参数浮点误差证明。任何差异都保留实际字、源和计数，任务不因此追加不同精度、平台或候选。

固定完整成功工作量：

| 运算 | 次数 |
|---|---:|
| R3 原完整 Actor/predict、解析 represent | 各3 |
| prior_mass / linspace | 各3 |
| prior 中的 argmin（不是 action argmax） | 6 |
| mass33×33 解析表乘法 | 18（过去8、未来10） |
| mass33×3 mask 乘法 | 12 |
| confusion 的2×2乘法、一次 Bayes mass 更新 | 各1 |
| W1 的48×85乘法 / tanh48 | 各3 |
| W2 的4×48乘法 | 6（R3原3、native仅头3） |
| clip、exp、sigmoid | 各6 |
| action argmax、Bellman行、DP、优化器、训练、候选 | 全0 |

代理记录 prior/clip/exp/tanh 的开始与返回；native-only dot 也显式记录。完整解析表和 body/head 次数是原执行路径与成功 predict 的源码推导计数，不声称它们在失败中断时全部已完成。失败时分开给调用前 intent、已返回次数和不能确定的中间次数，不能把 intent 当实际完成。

## 5. 参数约束的合法用途

只对“围绕保存 F64 分数的理想仿射增量”模型，令 u=Δw_WAIT−Δw_READ、β=Δb_WAIT−Δb_READ：

- 状态23恢复旧 WAIT 需 u·H23+β ≥ m23；
- 状态4恢复旧 READ 需 u·H4+β < −m4；
- 因此 u·(H23−H4) > m23+m4。

这是 first-legal tie 顺序导致的一个闭端点和一个开端点。常数 post-score 校准对应 u=0，已由保存分数的正反下界排除。它不排除一般 W1/B/Q 编辑，不给任意实际 F64 bias 域全称结论。可由 Cauchy–Schwarz 推出必要的方向移动量，但本捕获任务不计算新 dot、norm、逆 sigmoid、规划或候选。

若要把上式应用于重新计算的真实参数，必须改用 H 与原权重的精确实数基点 dot，或将旧分数与新计算的舍入预算显式加入。有限 q6 原字相同不足以独自证明全候选误差界。旧 46,686 矩阵、旧 H 和原 gate 身份保持原样；新三点只成为一个明确新数据合同，不能在旧矩阵中原位替换。

未来价值安全目标可以使用自由 W 下界或允许动作集合，允许下游改善补偿本地负优势。三个旧动作恢复约束只是可审阅的诊断分支，不能直接当全局最优修复目标。新候选若出现，仍必须独立通过原共同门和固定177质量检查，并保留 state447 等路径外退化。

## 6. 资源、失败和准入

拟定独立 child：CPU soft5/hard6秒，wall15秒，AS512MiB，FSIZE4MiB，NOFILE64，单CPU0，nice15；内部预算在完成证据写入前留余量。父进程只启动这一 child，通过 wait4 保存真实终态与完整 rusage；父自身总成本、START 后成本分别报告。ENTRY_RESULT 不是独立 watchdog，也不是 Colab attestation。

继承已实跑的 native seccomp/audit 拒绝额外进程、线程、网络和 SDK/solver 导入；不在科学 worker 安装依赖。profile 只用 os.uname，不触发隐式 uname 子进程。保留实际 denied 事件与所有失败前缀。固定科学 key、create-only claim 和输出目录阻止重投；未知只读原 identity 对账。最终唯一 argv、输入 pins、协议和封套经 root 审阅后才准入。本方法和当前源文件写入均为0科学准备，不能冒充 H 已捕获。


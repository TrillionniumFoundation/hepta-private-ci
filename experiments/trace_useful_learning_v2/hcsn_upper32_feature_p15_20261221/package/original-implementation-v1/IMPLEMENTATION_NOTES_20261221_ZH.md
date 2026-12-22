# P15 保存设计诊断：实现补充与执行边界

本目录是对已审协议的一次性实现，尚未执行。原理论与协议冻结为 3c4dff0f2f781b960f4119bfa8fc40a2a234aa11b605101f972054eda90f8655，原文件不改。实现不新增特征族、数据、正则参数、容差、候选或模型执行。当前只允许源码、语法、身份与形状预算检查；科学执行仍须 root 审阅后单独批准。

## 数学范围的显式补充

保护等式的闭式式子要求完整二次项矩阵 \(Q\succ0\)，以及每列 \(F\in\operatorname{range}(E)\)，等价于 \(F-E\eta_*\in\operatorname{range}(E)\)。前一条件来自两个完整正定正则块；后一条件不可由伪逆补救。式子不处理不相容约束。本次完全不执行保护 QP，也没有真实旧任务保护集。

64 字节分组是实数输入相等关系的保守细分：+0 和 -0 分开，所以不声称识别所有实数相同的输入。相同 key 对允许读取实际浮点位表示的确定性 h 仍不可区分；普通实数函数也服从这个可能较弱的下界。额外合法状态改变观察集合。这不改变分组算法。

P15 是新 feature/profile 的保存设计诊断。原 166 参数模型、安装器、g4 数值目标与 R4 来源授权均未修改；新增 92 个 upper 有效系数不是旧布局内已有 32 个系数的原位更新。

## 具体数值实现

核心仅在显式 --execute-frozen-once 且 launcher 创建独立 execution-v1 后进入。launcher 拒绝已有输出目录；核心另以 create-only CORE_STARTED.json 拒绝重复。没有自动重试、改参数或延长预算。

原行按 32×80×4×9 解码，四个 Cell 分开处理。每个 key 只读取八个原 binary64 字；bottom-up stable mergesort 保持组内原行序。把组放入最小原行号槽位再顺序扫描，无须第二次排序。排序 key 比较和分组相等比较分别计数。

五个 boundary 按协议 clipping，再按固定 (i,j) 字典序各做一次 binary64 乘法。FEATURES.npz 保存 X/y、原字、clipped 值、逐项 clipping 标志、Z、列顺序、组号和 key 排序。严格比较的操作数是实际舍入后的 Z。

旧 X 一次 reduced QR，Z 正交补一次 thin SVD，rank 阈值保持原式，零 rank 合法。保存 Q/R/U/singular values/Vt、rank mask 和投影中间量。浮点等式缺陷直接报告，不用 tolerance 通过冒充严格证明。严格比较只来自后续精确有理数审计。

Gram 上三角按原行序，以 CPython binary64 独立乘法/加法形成，每项一次再镜像；RHS、target square 同序求和后除 2560。旧正则对角/RHS 与新增单位正则各加入一次，全部 masks 复用完整 Q。

每 Cell 四个 faces：无 active、6、7、6+7。每 face 一次 H_free 分解复用 b+15列 K，再一次 15 维 Schur 分解。旧/新各一记录，共4×4×2=32记录。只有一个固定正则目标，没有四个 λ 或额外128个候选。

Cholesky 调用 NumPy，前代/回代在源码中显式循环，不以通用 solve 隐藏额外 LU。完整 binary64 Schur 不对称平均、不加 jitter。NumPy Cholesky 读取 lower triangle；保存未修补完整矩阵和最大反对称缺陷。最终 KKT 在原完整 Q/RHS 检查，不能借 Schur 三角舍入绕过它。这是浮点求解，未给原生区间正定或最优性证明。

KKT 的 RHS 和容差分别对应 base/augmented。梯度字段是 Qη-b，即实际 J 梯度的一半。gain floor 严格比较，active 坐标赋原 floor；不截断自由解。全部系数、预测、残差、stationarity、dual sign、目标和失败保留。各类只按 KKT-valid 记录中的 binary64 目标和 mask 顺序选择。

精确审计四向量仍为原 anchor、P15 无约束投影候选、选中旧 ridge、选中新 ridge。把 X/Z/y/系数/尺度/anchor 解释为其实际 dyadic 值；不再精确拟合。保存精确 SSE/MSE/两个正则项/J、gain 判定、严格比较、按原行序的精确 residual 流 SHA。完整 binary64 预测/残差和全部操作数保留；不重复写逐行长分数 JSON。独立读者可从操作数重建逐行分数与总量。

## 完整成本与输出

OUTPUT_SHAPES.json 列所有正常数组的 dtype、shape、元素数和 raw bytes。SVD 两个 rank-dependent 数组按长度15给上限，实际长度照真实 rank；失败只保留实际已形成数组，不伪造完整结果。

16 H + 16 Schur、272 Cholesky RHS、544三角sweeps，另4 QR、4 SVD、4投影 R 回代保持不变。源码另外记录三角乘减/除法、Schur构造/右端/回代、完整KKT、所有face预测/目标、分组分数运算、精确残差/正则。LAPACK 内部 FLOP 未测；API次数、维度和真实CPU/wall单列，不用“无BP”隐去求解成本。

32 face 预测另有1,269,760乘积项、81,920 SSE square项。完整KKT为9,488矩阵乘积项；Schur矩阵/右端/回代分别25,200/1,680/1,680。Cholesky前后代14,240乘减项、4,064除法；投影R回代另112乘减和32除法。动态SVD rank项按真实rank记账。

JSON分数组数/十进制长度依赖数据，不能预先假称实测字节。数组raw上限与NPZ/JSON开销分开；总32MiB是执行后目录检查，partial/超限仍保留，不删结果取得通过。默认npz不压缩。

## 环境、失败与资源

ENVIRONMENT_SNAPSHOT.json 仅准备时的实际工具/库元数据。FREEZE绑定实现、全部原输入、Python/NumPy/BLAS关键文件。执行前后逐项核对；变化失败，不自行换版本。

子进程固定到当前允许CPU集合中第一CPU，BLAS/OMP等线程变量均为1。RLIMIT_AS 2GiB；CPU soft/hard 180/181秒：180秒信号用于保留终态，下一秒OS hard stop，不是第二次科学预算。core wall 240秒；终止宽限2秒再kill/wait；外层265秒alarm。启动目录至少256MiB可用。任何信号/未完成不得算通过。

外层保存实际PID、退出/超时、stdout/stderr、child CPU/maxRSS、输出字节和manifest。核心捕捉Cell/face错误并保留全部实际产物；资源/输入错误关闭。未知生命周期不得重启。root通知磁盘ENOSPC时，本目录没有execution-v1，也没有P15数组或解；后续仍需运行前空间复核。

native forward/law、body VJP/JVP、目标重生成、云科学请求、安装/采用、新验证样本和BP比较全部为零。获准执行后，这仍是包含特征构造、QR/SVD、回归和精确审计的真实拟合诊断，不能称零科学成本。

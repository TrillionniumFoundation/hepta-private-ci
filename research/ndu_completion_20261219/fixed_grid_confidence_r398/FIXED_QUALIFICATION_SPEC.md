# R398 固定网格资格规格（执行前冻结）

## 原件与唯一新执行

新身份为 `ndu-grid-confidence-282018-r398-local-v1`，执行目录为
`/home/agent/ndu-grid-confidence-282018-r398-v1`。冻结前完成独立源码审阅。
原 R397 候选、owner、qualifier、128 步实验均不再执行。

唯一基线是已完成 R397 的完整 RESULT：354464 B，SHA256
`7216d6da80902f62bc10317cc3adcab78ba59495917bf556e126c8b2fbcdb696`。
owner 将它作为冻结的只读 reference 输入；qualifier 再核完整字节 pin 并严格解析
JSON key 和 canonical reduced hexadecimal fractions，不读取其他文件。

## 固定公开调用菜单

| 部分 | 正常返回 | 预期拒绝 |
|---|---:|---:|
| 与保存基线六项参数相同的边界半径，J=12 | 6 | 0 |
| 公平 Bernoulli 的 n=1,…,128，alpha=1/10、e=K=p=1、J=12 | 128 | 0 |
| n=8192、alpha=1/20、e=1、K=4、p=8、J=12 的半径 | 1 | 0 |
| 保存的 pending/resolved 联合坐标误差，原计数与宽度不变 | 2 | 0 |
| alpha=0、n=0、bool epoch、p=0、J=21、后续网格指数上限 | 0 | 6 |
| 过大宽度、负 sampling bias、负 deployment bias、伪造 radius、零支持族、后续坐标位宽 | 0 | 6 |
| **总计** | **137** | **12** |

总公开进入数为 **149**。正常两个 `apply_radius`、伪造半径拒绝、后续坐标位宽拒绝
各执行一次内部完整网格重核；这 **4 次内部调用**不混进公开入口数。固定半径比较
共 134 条，NDU 误差比较 2 条。所有候选调用前先在 caller-owned report 追加输入与
RUNNING 前缀；任何失败都保留当前 case、已完成记录和实际错误。

指数上限拒绝输入固定为 `alpha=2^-65, e=K=p=n=1, J=1`。首项在 q=48 完成，
次项到 q=48 仍不满足整数不等式，拒绝第 49 次迭代。必须保留首个完整 GridPoint
及当前 index/q/left/right；拒绝不算返回，也不补造后续网格项。

后续坐标拒绝重用已得到的 n=1、p=8 半径 1；d=2、Gamma=C=1、width/deploy=0，
sampling bias 仅最后坐标为 `2^256-1`。其输入恰好 256 bit，前七坐标完成；最后
加半径后需 257 bit，必须保留七项结果及第八坐标的实际失败前缀。

## 算术与有限路径判定

每个新网格项保存 tilt、allocation、最小正整数 q、精确有理半径。qualifier 用
独立整数幂不等式核对 q 和 q−1，验证有限网格最小值、支持截断和望远镜预算和。
实现使用乘法递推，核对器使用整数幂；都不调用 log、exp、sqrt 或 isqrt。

公平 Bernoulli 面板用稠密整数数组计算全部 2^128 条路径的计数表示。每一步保留
surviving counts、首次越界数、累计越界数，检查存活与吸收路径守恒。新族的整段
全时预算为 `13/280`，每个前缀使用同一个预算，不重复花费。必须有正的有限越界
概率且不超过该预算。有限 law 计算不能代替一般超鞅前件。

所有新旧半径比较都只读取原保存值；不要求新界在每个参数点都更小，不选择两族
的逐点最小值，不把各用 alpha 的两族声称为共同 1−alpha 覆盖。

同一原 8192 提交前缀包含 pending=4096 与 resolved=0 两种保存状态。只替换统计
半径，原联合 anchor、未决宽度、sampling/deployment bias、物理计数和费用原件
均不改写。NDU 算术采用原声明 profile：d=2、Gamma=C=1、BV=2、beta=1/4、mH=2；
保存均值误差、中心二阶矩误差、方差误差、risk error 和 backup error。

## 有界运行与结论范围

candidate 的 count/epoch/K 上限 10^6、d≤8、J≤20、q≤48，使用原 Work 的
256-bit Fraction 输入/结果和 8192 次受检有理操作上限。新整数比较单项≤1024 bit，
最多 21×48 次迭代。J=12 是本次固定资格值；零正支持族由本新接口显式拒绝，
不冒充 R397 的确定性零支持分支。

新 owner 延续已审的 create-only owner 和完整 parent launcher；新配置固定三模块
（原 joint algebra、新 grid、新 qualifier），八个 source/reference 文件，单 CPU、
nice 15、CPU 10/15 秒、AS 256 MiB、FD 64、FSIZE 64 MiB、CORE 0、alarm 30 秒，
parent 45 秒加 cleanup 5 秒。RESULT 上限为 **8 MiB**，用于保留全部逐项网格、
失败前缀与有限路径记录；这个新规格在首次执行前明确冻结，不修改旧 2 MiB 实际。

输入、冻结、解释器均完整 pin；source/reference before/use/after 接合；所有流、首错、
次错、实际退出码按原 owner/parent 保留。没有云任务、模型调用、HIA 执行、真实
encoder 校准、回执有效性判定、UNKNOWN 费用结算、H 斜率验证或策略激活。

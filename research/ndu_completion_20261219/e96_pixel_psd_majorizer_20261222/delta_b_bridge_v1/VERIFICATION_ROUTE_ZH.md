# δ / B 验证路线、固定有限组件与预算

## 1. 本包可做的事

本包是 source-only 的三个无 CLI 数学组件与证明。没有读取/解码实际 checkpoint 或 NPZ，没有执行组件、import、AST、exp/log、模型、AD、LP、H；没有 Git ref 写入。SOURCE_MANIFEST 不是运行许可。ray 原28件、其原26例计划、old/sharp profile 与实际调用闭包保持不变。

certified_activations.py 原样导入被固定的 interval_math；pixel_ideal_gradient.py 实现正文 B2/B3 的值和解析梯度，或 derivatives=False 时仅求理想值。bridge_bounds.py 以旧 Work 执行B4/B5/B10/B12的精确消去，普通失败由未来外围保存。激活包围不代表 Torch 正确舍入，解析梯度不是又一次 Torch/AD，也不是现有实际接受门。它们缺独立外围来源/文件/时间/预算 owner，所以 execution_ready=false；不能直接派发本包做真实全数据任务。

## 2. 最小来源闭包

后继只用原训练域；不从新外部数据选方向。每 seed 必须固定以下完整原件及来源：

| 输入 | 精确角色 | 当前信息 |
|---|---|---|
| STEP600 checkpoint | V=image_refiner.0.weight 32×90、v0 32、W=image_refiner.2.weight 64×32、d0 64，以及全部21角色来源 | 旧 checkpoint 声明已有；本轮不重新打开 |
| baseline 的完整物理数组 | h、image0、image0_logits、feature_0/feature_1、全部141节点与320叶/111图像、保存 scorer 字 | 原完整 parent 物理证据；不得仅取摘要 |
| 同512 ID/target | 原 f32 目标、原输入顺序与 seed | 不换数据、标签或尺度 |
| E96 梯度 | gradients[x,2,:]，output64/hidden32 | 原浮点参考返回，不能先当作理想梯度 |
| T 顶点 | 原实际 T 原件，显式 old 或 sharp_quarter profile | 不改旧 T 数值或原射线键 |
| 拟验证字值 | 原96字和最后 proposed96字 | s=proposed−original；不是名义 αrz |
| 端点 B（如有） | 同 epoch 的完整实际返回/parent/H 与精确 cheap 差 | 未运行点没有该值，不能从别点复制 |

原 T producer 只导出了 T/W 相关结果，未导出本包需要的全部 Vc、h*、y* 和解析梯度。不能从 T 的96个非负系数反推出这些量。需要继续消费原完整 checkpoint 和 baseline arrays，而非伪造一个已保存的理想 hidden。

每个 x 先复用完整 q+ law 与像素消去门，取得110个208位公共分母计数。再核 feature_0/feature_1 的 context 字节、h/image0 和 one-hot 顺序；所有100个 TI context 必须等于相应 I context 才启用十 context 合并。实际110图像和 scorer 不合并、不以十份近似替代。

这些 source/data 身份和当前可读取性要由后继 owner 首末全读确认。本报告只静读源码、固定 Git blob 和先前完整源码快照，未对现场文件再作 H 读取。

## 3. 认证计算的固定求值图

所有原 F64 字先精确解码为 dyadic，再转160格包含区间；f32 target 可在160格精确表示。不能用 float() 近似构造入参。counts 非负且完整总质量≤2^208；β 分组保留原计数总和。

单输入 gradient 模式有十个 context，320次 tanh 包围、640次 sigmoid 包围。所有 sigmoid 最多一次原 exp；特殊零/尾部/全范围情况可以少作，记录实际而非补足。每次 exp 仍48项、10次原平方；额外三次平方作为原 interval_multiply 的新调用计费，不伪写进原 exp_squarings 字段。

值/梯度求和按明确的 context、output、hidden 顺序，无稠密 Hessian；输出96区间可直接保存。原 im.Interval 并不是 Fraction 字典消元，所有区间分母固定2^160。按 x 先投影再聚合同权重顶点，避免512个 Ω 异分母连乘。

导数与物理预测分别保存。若 interval 过宽，δ 可以很大，B5 有符号上端也可能不能证明下降；不能通过裁剪 δ、修改 κ、删除顶点或把误差设0“修复”。

## 4. 静态调用界与不能复用的旧预算

以下是逐循环手推的正常路径上界，未运行。原 COUNTS 计原区间方法和 series events；不是所有 Python 整数、比较、序列、哈希、JSON 或 IO 操作。

| 范围 | 原 interval COUNTS 上界 |
|---|---:|
| 单 sigmoid，完整非尾分支 | 222 |
| 单 tanh | 226 |
| 单输入 ideal_row，完整值+96梯度 | 366026 |
| 单输入 ideal_row，derivatives=False | 317706 |
| 建议单输入保守预约，gradient | 400000 |
| 建议单输入保守预约，仅 value | 350000 |

计数展开：固定 β/权重266；每 context，hidden32×(180+226)、output64×(1+64+222)、值/梯度输出64×15、hidden导数32×133。十个 context 合计366026。仅值删除 loss_derivative、两类梯度循环，保留每输出6次操作，得317706。输入原字转区间至多6052次 ratio/输入；其整数解码、counts分组、δ/方向点积和512顶点汇总另列，不能仅把表当完整 API 成本。

三 seed 的 baseline 总计最多1474560次新增认证 exp，gradient行预约为614400000 ticks。原 CE 的225000000总帽不能覆盖这个三组图。旧 npz_ce_budget.IntervalWork 还硬绑定1536 pair/3 root/6150 CE，完全不适合作为本包 unchanged caller。不得 monkeypatch 它的计数或谎称复用旧资格。

可实施的有限拆分是按 seed 单独计划512个 gradient 行：行预约204800000；其他解析/顶点/失败预算仍要在新明确 profile 中加齐。value-only 的一组512行为179200000预约。这里没有建议自动分段重试，也没有承诺这些预算能在某个 wall deadline 内完成；独立新请求必须由 Root 冻结、审阅、派发。本次无新的 H/key/AUTH。

bridge_bounds.linear_error_bounds 每次≤865个Fraction操作，point_residual为8个；均另计旧Work并保留失败。参考和方向输入 dyadic 分母指数≤1074，方向∞≤1、参考绝对值<2^1024；gradient区间整数≤4096位，线性误差核返回/乘积的保守位长<7300。point_residual允许完整q+像素及ε顶点增加的分母位数至1300，像素差∈[−1,1]。certified_pixel_upper只接受分母为2次幂且指数≤4096、分子≤8192位的像素项，四项和<12300位；任意异分母Fraction明确拒绝，不重演字典分母增长。所有实际返回仍受原16384位门。

新非线性组件给固定整数位界；解析/基线 affine 的实际有限 F64 范围可另用<4096位门。exp扩域内部的保守临时乘积<12610位，均低于16384。没有借原2,097,152位 acceptance codec 放宽本算法。任何越帽、域拒绝、宽区间或 deadline 保留失败/未决。

外围必须在一个行块开始前预约、finally记原 COUNTS差，即使 ordinary need 或 checkpoint 先失败也要保存首错、已尝试和返回范围。旧 Work.first_failure 只覆盖自身 arithmetic reject，不能当全部错误是否发生的判据。本组件故意不另造通用 owner；上述外围尚未实现，不宣称全任务就绪。

## 5. 最低成本的三种检查目的

A. **先关闭 δ**：每 seed 只作 baseline 的解析区间梯度，保存完整96区间、B4和可选固定方向B6。无需新物理 forward/AD，但认证 exp 是新计算。即使 δ 大也保留结果；这一步不自动证明 B。

B. **解释一个已完成点**：沿已保存 actual s 在相同理想图求 value-only 区间，使用 B10 和原 exact pixel decomposition 的 Rscore/L/Q。已有实际数组无需再 forward。可以证明该已返回点的机器−理想有限差范围，不能把它当未来点的统一界。

C. **新点的可验证数值预算**：事前声明 image/scorer 容许误差，候选实际返回后逐输出与认证理想区间检查；失败保留，不以值在宽区间中就称正确舍入。若要在物理 forward 之前证明所有未来点，则需完整内核域的误差定理，当前材料没有它。

A与B能明确区分参考函数差、参数曲率、输出计算和 scorer；仍不能仅凭差值把源头唯一归为AD。C可与原实际九门并行核验，但不得改变原选择或追认历史实验新增门。

## 6. 纸面检查点，不是已执行资格

以下只供后继有限资格设计，不调用候选：

- sigmoid([0,0]) 精确返回 [1/2,1/2]；tanh([0,0]) 精确返回 [0,0]。
- sigmoid([160,161]) 为 [1−2^-160,1]；sigmoid([-161,-160]) 为 [0,2^-160]。
- tanh([80,81]) 为 [1−2^-159,1]；负对称区间为 [−1,−1+2^-159]。
- 跨越[-160,160]的 sigmoid 可以返回[0,1]，必须允许“数学包含但不能认证方向”的正常结果。
- y=1/2、target0 的 loss_derivative=1/4；target1 为−1/4；hidden0 的 tanh_derivative=1。
- 原im.Interval类型、4096位profile、单位 target、exact target、固定维数、one-hot、110 counts 总质量的拒绝应单独保留。
- W=0 时全部hidden偏导为0。若又 skip+d0=0、总κ=1、target全0，则理想值1/4、每个output导数1/256。β在160格产生的外包不必逐字退化为这个精确值，资格应核包含；不能把真值与返回区间相等混淆。
- 两个相同输入集合的真实同 source/context/epoch 必须先成立；缺110→10 context 字节证据时不可把数值 kernel 的成功当生产来源通过。

没有固定并运行一套新资格入口；原 T16、ray26、其他历史资格均不自动覆盖本新组件。后继资格应独立给实际调用图、准确预期和失败账，保持 source-only 与 actual 分离。

## 7. 退化情况要如何解释

B0常数底、δ相对裕量过大、zero-slack硬行、原20位α网格或F64实际字格都可使 B12 未证正步。结果应是该保守证书/该固定ray未闭合，而不是原问题不可行、训练成功或库数值错误。

有用情形是：认证理想梯度方向仍严格下降，sharp二次项和机器预算能落在该方向裕量内，且固定八槽存在经实际字值复核的点。必须分别验证原2048行、512新增像素条件以及物理九门；没有以均值五门替代固定ε。

no-update保持独立：同字同基线的实际增量为0，但不满足严格root改善；不能用含2ε常数的保守式声称它必可行，更不能把它算作任务成功。

## 8. 原依赖的精确审计范围

interval_math 的整数 exp 可以为 B3 提供理想 tanh/sigmoid；没有真实 forward 误差接口。saved_error_math 的 mean_grid/hard_support/robust 只能聚合调用者已给出的包含量；其 log-free root公式不涉及本新激活，也不补全 B。saved_error_budget 的16384位返回检查与普通 need 首错边界仍成立，但本模块新 im COUNTS 不在旧8M Fraction帽内。

本次 interval_math、saved_error_math、saved_error_budget、npz_ce_budget 四库及原 root_acceptance、saved_ce_functions 两个 CE 来源均完整通过固定 Git ref 读取，SHA/bytes逐一核对；原11件架构/证明使用此前已完整首末核过的全文快照，不新增 H 读取。所有来源与是否当前重新读取均在 SOURCE_BINDINGS 逐项列出。没有假称一个库名字或已通过的旧资格等于完整浮点内核证明。

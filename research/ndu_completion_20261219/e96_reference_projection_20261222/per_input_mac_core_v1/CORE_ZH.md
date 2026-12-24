# 已保存 E96 的逐输入 anchored MAC 与固定污染顶点行

## 目的与明确边界

本包是 SOURCE ONLY 数学/数据核心，未 import、运行、解压 NPZ/gzip 或进行有理数科学计算。
它不另建 owner。薄受控入口及输出 profile 将独立交付后才具备可派发闭包。
固定三个 seed、原 512 个训练 ID、原 STEP600 和两个参数块顺序；不读取 USPS 结果调参。
epsilon=1/512、eta=5 保持已发布 vertex_rows 合同。
输出是 512×96 的锚定 MAC 参考导数及一个根目标和 2048 个一阶顶点约束。
它不是 integer q+ 的导数，也不证明非零可行方向存在；本步骤没有 LP、模型、AD 或端点评测。

## 同一锚定函数的逐输入分解

沿用原 CostExpansion，原输入 p0/actor0 整数、保存的 actor2 概率、已保存归一化/字值锚点以及原 image_i 全部逐字段复核。
每输入 x 的 10 个前缀、64 个输出像素、32 个 hidden 坐标仍用原 dyadic 路径运算。
设 Q=2^52，w_xi=p0_count·actor0_I_count/Q²，π_xi 为原固定锚点，y_xij 为保存像素，h_xik 为保存 I 隐藏字值。
记 A_j=(alpha_j,T−alpha_j,STOP)/scale_j，W_jk 为同 STEP600 的 image_refiner.2.weight。
t_xij=w_xi π_xi(1−π_xi)y_xij(1−y_xij)。
旧块 c_x,j=3200 A_j Σ_i t_xij。
新块 c_x,64+k=3200 Σ_j A_j W_jk Σ_i t_xij(1−h_xik²)。
h=±1 按原饱和常值延拓导数为 0；不使用未定义的 atanh(±1)。
上述导数定义完全保持既有延拓，不换成另一种概率归一化参考。

PerInputMAC 在原 add 前浅拷贝 dyadic 累计表，add 后用独立算术账本取差。
dyadic tuple 不可变，故差正是本输入新增量；原 64×32 累计表和原计数不被更改。
把 3200/512 的原聚合换成每输入 3200，再精确平均 512 行；结果必须等于原完整 96 维成本向量。
同时原 CostExpansion.finish 的 cross、A、W、旧64和新32原文，以及原 Aggregate.finish 的全部 projection 字段必须完全重建相等。
这避免仅用最终均值碰巧相等替代完整因子核验。

## 已保存逐输入三项导数

读取原 E96_REFERENCE_VALUES.npz 的 moment/quality/pixel_error 三组96维导数与正 moment。
新文件的每一个旧64梯度字、3个 moment 字和4套320叶字都与旧 REFERENCE_VALUES.npz 直接逐字对照。
旧 weak、COST、PROPOSAL 三源进入原 admit_old，保留原 bias 身份、三行梯度、成本旧切片和原 primal/dual 等值核验。
这只是重核已保存证明，不求解新的 LP。
hidden 的 ID/行对应来自固定原 NPZ 和 SOURCE_ROWS；以前完整前向/hidden 字绑定通过的原 RESULT/OWNER_RESULT 被完整 pin。
本轮不重演旧15次forward ledger；继承证据与此次字值复核明确区分。
W 从原 COST_EXTENSION 精确有理记录恢复为可精确表示的 F64，并重算整16384字节 SHA，必须与原 actual_fixed_weight_binding/STEP600/21角色身份相等。
若负零等字值不能从该记录恢复，字节门拒绝；不凭旧 c 相等猜测 W。

## 顶点接口与符号

硬约束三个 signed 行分别是 −quality 梯度、+pixel 梯度、+c_x。
moment_derivatives 是原 exp-moment 的导数，不能误当条件 CE 梯度。
原 vertex_rows 的均匀根目标为 −mean(dM)/(5 mean(M))，必须精确等于原96维根梯度。
对每项硬约束及全部512个污染顶点生成 ((511/512)mean(a)+(1/512)a_x)·d<=0，共1536行。
根改善另生成全部512个顶点的 −dM_vertex/(5 M_vertex)·d>0，不把严格条件降成非负。
总计1目标+2048行/seed，全部保留输入 ID、种子、坐标序、符号和 exact hex Fraction。
未完成迭代只能是 incomplete，不能被下游解释成不可行、零最优或成功。

## 预算与原件

INPUT_PLAN 固定33文件，首末66次读取共66585064B，低于原64MiB数据帽；没有扩大原 ReadSet。
两套 NPZ/seed 共6套，完全受原 NPZ目录、成员、shape、pickle禁用和64MiB展开门。
六 gzip 流保留原16MiB SOURCE_ROWS/8MiB anchors，每流1个独立EOF字节，合计72MiB+6。
原三核心完整算术账本仍为1135929 Fraction检查、67875840 dyadic操作和1489920 dyadic输入。
新增账本每seed4400994个预预约 Fraction 操作，另全局零常量1次；总13202983，帽15000000。
新增dyadic差3244032，帽4000000；返回Fraction/原dyadic位帽16384不变。
vertex内固定小常量构造每seed395010和import2次另列，不混入887874个primitive请求。
输出 raw stream 帽拟从原32MiB明确变为128MiB，以容纳逐行精确分数；原184MiB数据写帽和8MiB元数据预留合为192MiB。
这是新输出 profile，不能声称全部IO帽未变。原192MiB总帽不提高。
一次请求拟H900s、1GiB、CPU100，研究840s、收尾880s；须薄入口真实执行全部门且Root实际H0/双EOF才可称完成。
目前没有新结果。均值相等、位帽是否够用和全部顶点构造尚待Root审核后的唯一实际请求。

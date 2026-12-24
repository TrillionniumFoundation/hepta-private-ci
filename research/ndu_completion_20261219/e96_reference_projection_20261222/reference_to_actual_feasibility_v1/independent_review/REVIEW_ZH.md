# 参考约束到实际端点桥：独立静态审阅

## 结论与范围

完整 13 件原包共 72,981 B 已读取并末次逐字核同；未发现本次充分条件、20-bit 条件线段核或所列位界的确定阻断。
结论限于条件定理与纯源码。grid_repair 不产生余项依据、不认证物理可行性、不形成 F64、不替代原端点门；未知全段界必须由调用方保持 unresolved。
本轮没有 import、AST、运行 grid_repair、模型/AD/LP/exp/log/NPZ/gzip、H 或 Git。12 项纸面 oracle 没有执行。
另核固定模型、reference_graph、row_metrics、e96_cost、vertex_rows、Work 和保存 rows/mac 依赖；复用三个完整已闭合 DIAGNOSTIC，只做 360 项带类型字段相等比较，全部一致，没有新增保存数据 Fraction 计算。
完整读取身份与范围见 READ_IDENTITIES.json。依赖未全部重复末次读取，不能将本报告称为新执行环境准入。

## 原包身份

原根：/home/qian-qi/.cache/ndu-e96-reference-to-actual-feasibility-282018167c22-v1。
SOURCE_MANIFEST.json：1,770 B，SHA256 51374b010ca9cbbc7dc17a470c85dc29106ccc85eff77ee051c90f73cff716a2。
THEORY_ZH.md：13,375 B，SHA256 74e2ccf6f523e44fa1816512b137a70b589accd537fb24110c8ae62ddb59e033。
grid_repair.py：6,127 B，SHA256 80d70d8f820c36439476c96cf16a11a5bef2c36be36a93460a9a89b6bc9a4e01。
SOURCE_BINDINGS 正确声明 helper_execution_ready=false，原科学来源、r=1/16、八个 t、512 ID、96 列、eta=5、epsilon=1/512 均未被本核改写。

## 同权重有限污染集合与参考量

W 是 (511/512)u+(1/512)Δ 的凸包，前后端点使用同一个 w；不是 TV 球，也不是分别最大化前后 moment。
hard 均值随 w 线性，1536 个顶点非增与全 W 非增等价。root 以正 moment 的 log 单调性转成 512 个配对 moment 差严格负，有限顶点严格性给正的最小增益。
任意混合的 moment ratio 是顶点 ratio 按 λ_j M0_j 重新归一的凸组合；最差 root 对应最大顶点 ratio，分母不能替换成其他权重。
已逐字核 vertex_rows.py：正参考因子 mhat 与 moment 导数均按 (511 mean+单行)/512 混合，R_j=-dhat_j/(5 mhat_j)，uniform g 同理。
实际 M0 与参考 mhat 是不同对象。原有理行、机器 q+、数值 proposal 容差和实际 endpoint 分开，文稿没有将保存系数自动称为 q+ 导数。

## 充分条件与零新增 log 界

式(1)的有利量下界给 root 严格 >、hard 弱 ≥；单侧 rho 可以为负，零参考 slack 本身不能判定有限步可行或不可行。
原 Armijo 使用实际字差上的 p=g·s。真实增益下界仍需扣保存 CE 下端损失 omega；p>0 与 rho+omega≤3p/4 才是保存门的充分条件。
moment 恒等残差 E=ΔM+5 mhat R·s 保留两个基线。B<5 mhat R·s 给 ΔM<0，不要求 mhat=M0。
当 d=5 mhat R·s-B>0、M0≤U0 时，增益≥d/(5U0)。独立 ratio 界则用正 L0 与 (1-U1/L0)/5；原稿明确不混用两种分母。
式(4)保留 U0 和 omega。若改写为 5(mhat-U0/4)p≥B+5U0 omega，系数可能非正，不能未经符号判断直接除。
保存 moment/CE 包围宽度与真实量的严格改善不同；未知数值误差不能置零以保证保存门。

## 残差、像素及 MAC

式(5)拆成参考系数差、光滑 Taylor 余项、paired 机器桥，式(6)必须覆盖整条实际线段；单点 Hessian、基线桥或两端残差不替代全段上界。
正权重传播逐输入界时不额外乘 512。TV 与 span 界须用同一 payoff；moment 的 exp reward span 不能由 pixel 的 [0,1] 代替。
固定上游计数与完整共同叶语义下，I/IT 的同一图像/pixel 使 actor2 与 pit 分流抵消；pixel 失败不能直接归因更多 I→IT。
路径 MAC 的 3200 增量与两端 normalized 概率的 9600 sum(w)/Q 窄界相符；它只控制整数分配部分，不控制 normalized forward 到参考延拓的差。
原 weighted pixel 采用 (1+3 target) 归一权重。D/H 的 tanh-sigmoid 链界给 |Y'|≤D/4、|Y''|≤(D²+H)/4，进而 5D²/8+H/2。
actor logit 链给 S1²/64+S2/16，乘 Taylor 的 τ²/2 与 3200 系数得到 1600 τ²。式(10)中 C_MAC 应按本节“Taylor 余项”理解；正式排版宜显式写 C(τ)-C(0)-τC'(0)，不能读成总 MAC 的界。
饱和常值延拓、F64 reward 的 5e-6 费用和理想图/机器图差别均有保留；未发现将这些界冒充已证实际 Torch 误差的声明。

## 20-bit 网格核的精确裁剪

2049 行固定保留：三组 hard 1536 行、root 512 行、uniform Armijo 1 行；root 索引 1536..2047 严格 >，其余 ≥。即使交集已空也继续构造全部行。
对 P=np/dp、C=nc/dc、b=nb/db，正分母交叉相乘得到 mA≥D 或 >D；A=(nc dp-np dc)db，D=2^20(nb dp-np db)dc。
A>0 的弱下界为 ceil(D/A)，严格为 floor(D/A)+1。A<0 的弱上界为 floor((-D)/(-A))，严格为 ceil((-D)/(-A))-1；代码 divmod 的向下商也适用于负数。
A=0 显式检查 0≥D 或 0>D，严格相等拒绝。格外阈值用 GRID+1/-1 保留空域，不被夹成合法端点。
交集内按精确 uniform 仿射目标或明示的仿射下界目标选端点；零斜率确定选下端。然后重新核全部 2049 个实际整数残差。
该选择只在线段和给定充分条件上最优，不能称全96维 LP 最优，也不能称 RN 后 actual p 最优。
输入 Fraction 精确类型、分子/分母各4096位，正分母由 Fraction 规范化保证；bool 索引不被当 int。checkpoint 和 Work 异常记录首错/partial 并重抛。
fresh observation 前置失败在进入 try 前拒绝，正文已将错误保存保证限定于有效 fresh observation；本核没有伪造原 owner/H 成功。

## 位界与费用

每行构造 9 个登记整数操作；最坏负斜率裁剪 5 个；代表点最终复核 2 个，2049×16=32784 个登记操作。
输入、divmod 双返回和 objective 等整数检查的保守数少于 80000；caps 为 Fraction16、整数100000、检查160000，原返回位帽16384不变。
4096位各部给 |A|<2^12289、|D|<2^12309、|mA-D|<2^12310。目标中间 Fraction 用未约分保守界仍低于12311位。
objective 的 sub、ratio、mul、add 共4个 Fraction 操作。计数范围不包括比较、格式化、Python分配或 GCD 内部临时整数，原稿没有将它们冒称免费实际时间。
全部真实 wall/RAM/来源/保存门仍由后继固定 caller 承担；core 本身不是已就绪执行器。

## RN 与原科学合同

名义 u=rtz 和实际存储 s 分开；已经核 a·s 时不能再次扣相同线性舍入误差。半格/整格界要求有限相邻字与正确 inward，原形成器仍须逐字核。
两个盒内 binary64 端点的 20-bit 精确混合仍在盒内，分母界 2^1094 合理；这不保证加到原 bias 并 RN 后仍满足参考行或模型门。
后继仍从同一 checkpoint 形成八槽、核 actual s/2048行/exact p与p/4，再执行原五门及 first-feasible。某个 certifying_k 的充分性不保证更早被接受点的额外 robust 分类。
At-Bt²-E 的可行窗可有正的最小步长；八个固定 t 不保证命中。交集为空仅否定该线段/这些界/固定网格。
未知余项依据必须由上游保持未决；本核接收 Fraction 并不验证物理来源。输出的 residual_evidence_verified、actual_words_formed 和 physical_feasibility_claimed 均为 false。

## 已闭合证据的使用

EVIDENCE_SELECTED 的360个带类型叶字段与此前完整读到的三个 DIAGNOSTIC 相等；没有重算作者引用的 Root 6225 次比较或新读 ROWS 流。
三个均值五门接受仍保持。固定 epsilon 下 root/quality通过、pixel/MAC失败，7个 cheap 拒绝未算 CE，14个 first-pass 后未运行槽不补为失败。
非负逐输入量化界 b 给 sup_W |w·e|≤(1023/512)mean(b)，严格小于2mean(b)只在mean(b)>0时成立，零情形单独处理。
由保存的严格比较可推出 normalized MAC support 仍正；不能把全部缺口归于整数投影。该结论不识别 AD、机器桥或连续曲率。
实际 hard 最大参考上界为负，E≥S_h-U_H 是有限点余项下界，不能反向拿作全段上界。缺完整 g 时 g·e 仍不可识别。
这些材料没有闭合原全模态目标或后继实际可行性，不能用本报告替换真实资格、科学执行或完整收尾。

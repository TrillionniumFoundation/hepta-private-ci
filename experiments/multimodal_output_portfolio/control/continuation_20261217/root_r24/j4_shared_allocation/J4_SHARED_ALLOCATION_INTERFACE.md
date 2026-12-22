# 44维共享潜状态配置接口：顶点兼容、同预算反馈对照与初值阻断

本交付实现一个可接原神经网络的独立源码接口。它使用原全部 827123 个 F32 参数，在同一次共享 flow 中同时输入四个配置系数，再真实生成、编码和解码四个模态。顶点配置直接调用原 productive operator；没有新增网络参数，没有修改 J1 的24槽、J2四路线、J2 cold 或 J3。

这不是已执行的新科学实验。提供了可运行的 target-free forward/tree 源码、明确的两臂选择规则和逐项调用预算；没有 H 请求、Python 编译、模型运行、训练或新的 NDU/质量成功。新7叶评估 adapter 和正式资源登记尚未封装，因此不能用本包替代任何原实际验收。

## 1. 真实源码和参数映射

已全文读取原 model 281650ab9c84f747bf87d44b771c5837e12ae51b、joint core 7df2baa1e8daac7fb930845b40462c78b96fcb2e，以及原 NDU 496220f29ebef58f818ae9a0331ce38c8f664295。新接口 b3bc4f487cf3256f1013ea254d7a89b55850b57c；合同 55f032cfa007ade1fca2c9a10c30c62a00a8eece。

| 原共享参数块 | F32词数 |
|---|---:|
| 四输入 adapter | 12304 |
| 44→32→16 flow | 1968 |
| 22→5 policy | 115 |
| 四输出 head | 812736 |
| 合计 | 827123 |

原完整 theta7 为 6e23126d078e4eadb22154bd8598bcd25d83f877。新源没有重初始化、补参数、optimizer、encoder 或目标读入。后续正式训练仍须逐字检查原 THETA0 对应的全词半径平方1/64和参数盒；本源的函数签名不替代外层这些门。

44维输入顺序为 h[16]、[w0,w1,w2,w3,0]、实际输出反馈[16]、remaining-1 的onehot[3]、mask[4]。w来自四个非负整数k，和为65536，w=k/65536。

令共享原 flow 为 d_theta(h,w,o,t)。预生成控制为

    h_pre = tanh(h + (1/8) D(w) d_theta(h,w,o,t)),
    D(w)_jj = 1/4 + 3 w_floor(j/4)/4.

四个 head 都以同一个 h_pre 和同一个原共同创新 sigma∈{-1,+1}生成；每个输出实际经过原 codec.emit 与 decode。再从这四份公开输出计算反馈，执行

    h_next = tanh(h_pre + d_theta(h_pre,w,o_actual,t)/8).

没有把四份独立forward的输出做凸混合，也没有把 sigma 直接带入公共潜状态。跨时段使用独立的 tau，公开历史保存完整配置及所有已公开输出字节；sigma/tau标签只保留在物理分支审计中。

这是潜状态控制系数的同时配置。四个block gain之和为7/4，但 flow 本身依赖w，所以不能把该代数等式宣传成能量守恒，更不能称其为实际CPU、token、采样率或帧预算百分比。所有head仍实际执行。真实计算资源分配器仍是后续独立接口。

## 2. 顶点逐算子兼容的证明

若 k=65536 e_m，则新的 control 函数直接 return joint.control(..., action=m, ..., post=post)。因此顶点路径没有重新实现 tanh、线性层或F32算术；预算onehot、mask、pre缩放、post公式和原计数入口都直接沿用冻结函数。

即使不采用这个委托分支，输入[w,0]也逐字等于原5项onehot，block gain恰为选中1、其余1/4。委托分支消除了不同写法可能引入的浮点重排。

生成块按原顺序执行同一个 model.head、UTF8 token规则、codec.emit、codec.decode和四模态feedback。顶点公共key保留原整数动作m，不附加新的标签。由第一步状态相同开始，沿任一固定顶点动作序列和同一sigma/tau序列归纳，所有productive操作、输出和后续公开状态与原对应路径相同。这个结论要求同 checkpoint、相同确定后端及原函数绑定；不是新native replay记录。

完整过程的概率律并不等于旧J1。新过程合并原四项productive概率，只执行当前确定配置；它不能借顶点算子兼容宣称旧73叶分布或旧总NDU逐字相同。

## 3. 同theta的自适应顶点对照

两个控制器读取同一个原5项F32 policy，且每个完整公共历史重新选择：

* adaptive_vertex：取前四项最大者，tie选最小模态索引，全部k给该顶点。它不是整条轨迹固定一个模态。
* simultaneous_dyadic16：前四项按其精确表示值条件归一化，用65536单位Hamilton取整，tie同样选最小索引。

两者的STOP均保留原完整五项规律的q4，然后将其他四项质量合并为CONTINUE。必须先构造原五项规律，不能对合并后的二项重新套floor。原fine64潜在Hamilton规模是2^60、最终分母是2^64，新源已精确保持；不是对2^64单位做另一次舍入。

因此每个节点STOP至少1/16、至多3/4，继续质量至少1/4。该接口不允许纯STOP，也没有迁入J3的immediate STOP=Phi约定。接全局目标时仍应沿J1/J2的原两层h逆与公共历史分组，而不是把节点NDU相加。

两臂同theta、同innovation、同fullhead工作量。独立训练时必须给adaptive_vertex同样的全部generator/policy可训练参数和实际proposal、gradient、评估预算。不能用冻结生成器的顶点对照去证明重新训练的同时配置优越。

该神经对照相对“固定一模态”更强，但不是所有公共历史上的tabular最优。接口可接所有顶点，不意味着原参数球内两个selector的可表示策略族相互包含；本交付不推导自动的最优值排序。

## 4. 为什么没有把四单位粗网格当主臂

使用完整实际theta7的115个policy词，在原h∈[-1,1]^16、mask全1、remaining∈{1,2}上进行精确有理计算。四个productive的饱和logit两两差满足

    |ell_i-ell_j| <= D = 38013417 / 34359738368 < 0.001107.

计算逐对保留了16个h系数绝对值和、时间项、4个mask项与bias。由tanh的1-Lipschitz性、原1.5倍缩放和

    exp(D) <= 1/(1-D),

条件概率u_i=p_i/sum_{j<4}p_j满足

    (1-D)/(4-D) <= u_i <= 1/(4-3D).

实际精确端点为

    34321724951/137400940055,
    34359738368/137324913221.

两端严格位于(1/8,3/8)。于是4u_i∈(1/2,3/2)：floor只能是0或1，floor为0的余数严格大于1/2，floor为1的余数严格小于1/2。剩余award数恰等于floor为0的坐标数，因此Hamilton4总给(1,1,1,1)。

这是固定theta7解析chart的全h结论。没有证明Torch线性/tanh/softmax在全状态域的统一舍入桥。另对已有J2 identity的72个完整实际F32 actor记录独立按精确表示值重算，72项确实全落在均匀粗配置；这是旧观测的代数复算，0次新forward。

因此在任何J4执行之前选择细的65536单位接口，原35个quarter点仅作为兼容诊断子集。细网格的每个系数和gain都严格可表示为F32：w=k/2^16，而gain=(2^16+3k)/2^18，最大整数分子2^18小于F32整数有效位范围。每坐标Hamilton误差严格小于1/65536。这只是配置舍入界，不是NDU误差界。

同一批72个旧记录中，8个root得到(16389,16388,16371,16388)，64个child得到(16388,16388,16372,16388)；adaptive_vertex均选0。它们不能当作新7叶过程的运行结果，也没有证明新模型取得非平凡收益。

Hamilton选择在cell内部仍是局部常数。后续可用连续配置的可微模型产生proposal，但不能称其梯度为完整量化codec目标的精确梯度；全实际门仍决定接受。

## 5. 完整调用预算和目标接线

新两阶段确定配置控制有7个物理叶：根STOP一个、两个sigma分支各一个child STOP、四个sigma/tau终端。相同公开历史允许合并条件评价，但不删除物理分支。

| 每个context | 次数 |
|---|---:|
| initial / policy | 1 / 3 |
| pre flow / post flow | 3 / 6 |
| 实际四头head / emit | 24 / 24 |
| decode / feedback | 28 / 28 |
| 模型method合计 | 37 |

TRAIN8每臂296个模型method；两臂592个。两臂另有384次emit、448次decode和448次feedback，全部实际发生。encoder读取已有缓存，新encoder调用0。

原四顶点control distinctness不能从“当前只选一个配置”冒称已验。单独资格函数对每个actor node执行四个原顶点pre flow；3节点×8context×2臂共额外192次真实flow。此项与生产调用分开计费，不作为人为填充的推理工作。

build_tree返回全部原始媒体字节、完整latent/feedback words、三law的精确7叶概率质量和公共key，没有质量或NDU成功布尔值。评估端必须重新decode/quality并保留原32项每law的raw-floor不等式，共96项，以及每叶实际净值/Q32的[0,1]域、全词球和cold门。

冻结的ndu.recursive可接受任意完整branch叶索引；冻结joint.assessment和law_rows分别硬编码73叶与9节点，不能不改adapter就把本树传进去。新评估adapter只能调整树结构，原h/方差/Q32/公共分组primitive继续保留。费用若沿用10/64、25/64、39/64和三价全集，需在新的有限协议明确冻结；它们是结构效用价格，不是实测CPU价。

源码没有创建新H请求或resource manifest。原45/46 CPU、60秒wall、1GiB AS、4MiB/file、64 FD、affinity1、nice15，以及ROG aggregate512MiB均不拟放宽；592次method不能替代真实CPU/RSS验收。

## 6. 原质量阻断仍然成立于冻结顶点生成器

已读取原实际质量证书8fb6bb0d5686fe0d8a50374078181fe9dff24b79的完整actual_fixed_generator部分。它基于已完成J1全树，保存8个context全部576个nonSTOP叶：text全部高于raw，image/audio/video全部严格低于raw。24个严格delta均为精确正有理数。

在同一冻结生成器下，新任一顶点动作序列都是旧完整productive树中的路径。若delta_cm=raw_cm−max_nonSTOP quality_cm，则新STOP质量s≤3/4给出

    E Q_cm <= s raw_cm + (1-s)(raw_cm-delta_cm)
            <= raw_cm - delta_cm/4 < raw_cm.

因此仅改actor、继续保留这套旧生成器与positive continuation的顶点臂，不能过三数值模态raw floors。该推论也覆盖比神经argmax更强的任意反馈顶点选择。它是对已认证旧输出集合的条件推导，没有重新执行模型。

新的interior latent配置产生旧集合外的输出，所以不能直接沿用这项排除去宣称它也不可行；同样不能反过来把未检查的新输出当成可行。两臂共同更新generator可能改变上述旧集合，因此这是明确的初值/actor-only阻断，不是共享参数球全域不可行或原研究构想不可行。

## 7. J3强对照与复验

完整阅读J3原协议/报告以及adaptive-vertex增补。eta=3/4时all35对adaptive-vertex的全局差约1.903235554729e-6；双方按同一注册共同eta候选训练后都选eta=1，得到完全相同的规范代数表达式，约0.5858530323191035。引用的正式增补协议05795519c3895d17dd723b910126774c08bf0aa4、报告eb74da9765b7d520d9241012c2b63c97df06e040保持原样。这里没有重跑其479243+14273证书，也没有把toy结论搬成神经结论。

本接口检查器a4ebf3a9c578c2fd0bf6dd3bc27375d341be6a6e完成1353项源绑定、精确形状、顶点系数、历史tag、调用预算、旧实际三law、配置舍入及全h初值界检查；结果5de3c06984c6dd40ff644aaef0fcc3d721632a67。完整复现输入映射6470d60631b37205d7b17469e5305bc82d16ba5a。

这些检查没有执行Python或Torch。source-check编写时曾把原常量tuple赋值错当为分立赋值，检查器因此拒绝；已按原源码修正静态guard并保留该编写记录。没有失败科学实验被覆盖。

实际cold qualification仍属于冻结J2的独立任务；这里不抢占、不替代它，也不把未来运行当作已经完成。

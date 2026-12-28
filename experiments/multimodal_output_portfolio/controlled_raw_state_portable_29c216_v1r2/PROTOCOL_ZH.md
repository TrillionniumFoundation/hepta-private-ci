# 固定 public600 源码协议

## 执行范围

本包是独立的新有限合成任务。交付时只完成源码、AST和编译静态检查；没有调用candidate函数，没有生成row、训练梯度、FD端点、hard字节或DP数值。根代理在源审与实际task-owned Colab准入后，负责唯一一次实际调用。失败保留原件，不自动换超参、减样本、选方向或重跑。

没有旧B2/N7、私人数据、encoder、native或云秘密。输入和目标就是源码公开定义的四位复制任务。原H2、旧实验及失败不改变。

## 预声明矩阵

全部16个四位符号输入、六个固定warmup，共96行。正号个数为偶数的八输入共48行训练；奇数48行只作预声明before/after评价，始终不参与更新或菜单选择。

两臂coarse/raw_aware同零起点、115词。四新增槽固定为(1−x_j*r_j)/2，coarse计算后遮为0；不是直接signed raw。输入本身就是本合成任务复制目标，这是公开模型假设。相同架构与名义参数量不意味着遮蔽后的函数类相同，这正是信息消融。

每臂固定16步；110权重和5偏置各自L2归一，step1/16，盒±4；零块方向0。全部梯度/norm/direction/未投影值/新owner/clipping索引保留。没有线搜索、early stopping或依评价挑checkpoint。

两次预声明初始FD（每臂一次），四个完整48行端点。方向与h/atol/rtol在protocol.py；门为abs(ad−fd)≤atol+rtol*max(abs(ad),abs(fd))。只检查实际训练的有限光滑policy/value链，不证明所有方向或完整IEEE误差。

固定refinement和hard字节独立于policy参数。反向累计每层actor直接路和后继value路；没有假称训练了encoder或生成器参数。

## 费用与指标

P=1/2000。每个有正预算的控制节点在规范化action CE后付actor P；每条refinement在F inverse后付P；warmup nP在行根外扣一次；H0无actor。rho=1/20、kappa=1/32固定。A=3/16只记录为重复孩子Z0的限制，风险恒0；不调用旧native。

- recursive_training_NDU：F、action CE及各层费用递归，行根减warmup，随后48行均匀context规范化CE。
- external_hard_net_CE：完整terminal path law上的实际hard G减warmup/refinement/actor现金费，再作path及context规范化CE。此处没有F耗散。
- expected_hard_quality、expected_refinements、expected_actor_calls另列。

两种CE不能互换。离线全树枚举次数与选中单路径最多两步的规范费用分账。P是新问题事前数学价格，不是硬件tariff测量。

## 对照与oracle

入口Stop不运行actor，G−nP。固定schedule训练集完整比较长度0/1/2的21菜单，只按训练recursive值选一次，tie取最早枚举；随后该菜单固定评价所有96行。schedule不付actor费，真实refinement仍收费。额外菜单搜索工作独立计数，不冒称与学习臂优化步骤相同。

DP是同actor收费的全状态H2控制入口参照；每个inverse端点固定64次Fraction二分。所有完整21节点、原端点/F值/输入保留；重叠区间列出全部可能最优动作。另报告入口freeStop与DP的max区间，二者不混作一个免费oracle。

DP行区间是名义精确实数参照；context使用中点F64 CE，明确只是诊断，不是严格context包络或learned IEEE regret界。oracle不能部署为免费target策略，不增加生成器能力。

alias门只在实际原DP区间确认四个same-observation行具有不同唯一继续winner且正gap时通过；任意共同coarse law中至少一行π_best≤1/4，由CE≤mean得到该行≥3gap/4。门不通过也保存，不硬编码16组成功。

## 公共域与光滑性

所有refinement单坐标误差不增，G≥127/255。对y∈[0,1]，F(y)≤(173/160)y，F'≥1+rho。设lambda=160/173：
V1≥lambda*127/255−2P；
V2≥lambda²*127/255−2P*(1+lambda)>0。
上界≤1，故本固定树的inverse child输入都在[0,1]。这不推广到任意continuation/费用或旧H2。

实数训练目标对θ光滑，因为raw和hard terminal不依赖θ；有限sigmoid/CE/隐式root链可微。实际F64二分、exp/log不是严格微分或区间算术。所有F64端点与残差保留；Fraction oracle不自动提供全图IEEE外包。

## 固定成功路径工作量

|类别|数量|
|---|---:|
|公开可达row / train / evaluation|96 / 48 / 48|
|warmup refinement|384|
|actor row forward / reverse|2016 / 1536|
|actor决策forward / reverse|10080 / 7680|
|actor枚举refinement边|40320|
|参数更新|32|
|FD检查 / endpoint row forward|2 / 192|
|训练schedule rows|1008|
|固定winner后重新生成的全部rows|96|
|DP rows / 边 / inverse endpoints|96 / 1920 / 3840|

schedule训练refinement总1728，winner后增加0、96或192；实际分账。每个F64 inverse固定64轮加3次最终F计算。DP端点64轮加2次最终F计算，原返回验收再计算2次F。这些是一个固定矩阵内部工作，不是独立科学实验数。

## 原件保全

每个Store.call先durable request，返回后先存完整typed return、fsync、全字读回，随后才验收。异常保存type/message/traceback并保留open/failed frontier。F64以小端原8字节保存，非有限词也先保留；Fraction存n/d原整数，tuple与list有不同tag。

row、owner、forward、reverse可引用先前完整durable原帧，引用必须匹配SHA；不重复复制图，不用摘要替代实际输入。每次更新绑定当前owner和完整context gradient。

forward保留21节点、576 F64词、raw/hard bytes/quality/features/head/logits/prior/posterior/Q及20个inverse最终端点/F值/残差。reverse保留115梯度、每个decision所有actor/Q/child bars。内部二分迭代不是独立调用；保留完整函数输入/最终返回与固定轮数，不声称逐迭代trace。

关闭阶段全RETURNS.bin逐帧SHA、raw全字、类型范围、引用、request/return及EOF读回；ZIP_STORED逐member SHA/CRC/EOF读回。缺return、非EOF、源变更、byte cap或归档失败不能PASS。

## 资源与单entry

标准库单进程；math wall480s，关闭≤60s，总540s；CPU500/540s，AS512MiB。public profile600/work1GiB/art32MiB仍由根实际owned准入。

records≤27MiB、index≤1.5MiB、全部原件≤29MiB、ZIP_STORED≤30MiB、独立RESULT/RECEIPT各≤0.5MiB；三个artifact合计≤31MiB。source/pycache/原件/ZIP/小控制在64MiB工作预留内；启动空闲门64MiB。最多12000原帧、128 archive成员。超门保留前缀，不裁剪、不依据旧压缩率声称必成功。

这是资源硬上限，非已测耗用。实际Python/float ABI原样保留，不拿旧ROG环境锁冒充Colab。完整source before/after与自包含ENTRY原字均回存。


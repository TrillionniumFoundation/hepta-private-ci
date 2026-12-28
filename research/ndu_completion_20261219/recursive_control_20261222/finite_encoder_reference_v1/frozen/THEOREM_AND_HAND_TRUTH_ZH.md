# 有限 encoder / 递归 NDU 参考：固定模型、充分状态与独立真值

## 0. 身份和边界

这是 Root 明确给定的有限公开模型参考，不是自然模态模型、参数训练或真实设备试验。
当前 source-only；没有运行本入口、H、Rust、原模型或任何旧 reference。
N∈{0,1,2,3}、normal/slow 各是固定且公开的 profile。
本次 16 个根为每个 profile 下 x=0/1，初始 k=0,b=c=3,mask=0。
执行域是这些根沿全部合法动作和全部四个正质量分支可达的完整 history；
不声称遍历所有不可达的 (x,k,b,c,mask) 数组。

N 和 duration profile 不在五项 encoder 元组内，但属于该次模型的固定公共参数。
DP key 显式包含 profile；不能把不同 N 或 normal/slow 的相同元组跨模型合并。
例如 x1 的 N1 normal 与 slow 根元组相同，最优动作和价值却不同。
这个限定不更改模型，而是明确状态充分性比较的同模型量词。

## 1. 完整公开 history 和原算子

h=(x;(a1,s1,r1),...,(ak,sk,rk))，其中 a 是动作，s 是公开成功位，
r 是每次完成时新公开的独立公平 nuisance bit。
服务段内无其他公开信息或可选动作；在完成边界同时揭示 s,r 并更新资源。
四分支分别有 p/2,p/2,(1−p)/2,(1−p)/2 的概率，保留它们的完整身份。
本参考不生成随机样本；它精确枚举声明的离散 law。

动作序为 stop,text,sound,image,video；所有比较只在严格较大时替换，
故相同值优先 stop，其后按上述次序。
四个非停止动作 cost=(1,1,1,2)，normal duration=(1,1,2,2)，
slow 只将 video duration 固定为3。
条件 cost≤b、duration≤c、k<N 全满足时才合法。
已成功的输出动作依然保留；成功/失败若给相同后态，可在 pushed kernel 中合并。
k=N 时菜单严格只有 stop。

x0 的 weight=(14,4,6,4)，x1=(4,6,4,14)，两者总和都28。
成功概率分子分别 (6,4,4,2) 与 (2,4,4,6)，分母8。
x0 的优先位是 text，x1 是 video；该位已成功且当前动作不同才把分子加1。
本域分子在2..7，近似加1/1024后也严格在(0,1)。

停止净值为 g=−(尚未成功位的 weight 和 +3−b)/8。
累计费用只在这里扣一次，服务 backup 不再扣 cost。
全域 g∈[−31/8,0]⊂[−4,0]。
每个服务动作 Q_a=Φ_(2^duration)(Σbranch p_branch V_child)，
Φ_E(m)=4Em/[4+(1−E)m]。
先对完整条件 child law 求均值，再做一次 flow；不交换这两步。
E≥1,m∈[−4,0] 时分母≥4，Φ 保持该值域。
E=2^duration 是此声明数学 profile，不是已测 canonical P/硬件耗时。

## 2. 精确 encoder 和可实现在线更新

e(h)=(x,k,3−Σcost,3−Σduration,OR_i(si·2^ai))。
它丢弃 nuisance 和无关的动作/结果顺序，但不丢 x、费用余量、时钟余量或成功位。
独立在线更新 T((x,k,b,c,M),a,s,r) 为
(x,k+1,b−cost(a),c−duration(a),M OR s·2^a)；
r 仍须是合法公开位，但不参与状态值。
完整 history encoder 使用累计量重算，不调用这个更新函数。

对同一固定 profile，任意 e(h)=e(h′) 有：
菜单相同；stop g 相同；每动作 E 相同；
每个公开四分支经 e pushed 后的完整五项状态概率相同。
原因是成功概率只依赖 x、当前动作和已保留的优先成功位，
而新 nuisance 独立公平且不影响任何未来参数。
因此两 history 的完整条件核在该 quotient 上一致，而非仅均值碰巧相同。

从 k=N 的 g 开始倒向归纳，逐动作均值和 flow 完全相同，有限 max 也相同。
所以原 history oracle 与 latent DP 的每个可达 history 上的所有动作值、
最优值及固定 tie 动作都相同。允许原 oracle 依完整 nuisance history 决策，
仍不能提高这个固定模型的最优值。
对任意固定可行 latent policy，在线 lift 的真实 history 评估和 latent 评估
也逐点相同；这不是将 Bellman policy 拼接结论扩成某个共享神经参数类。

源中另固定 first-legal-modal policy：按 text/sound/image/video 找第一个合法非stop，
若无则stop。它可重复已成功位。完整 history 版本与 encoder lift 分开实现并核对。
最优、nominal、latency 和 approximate policy 的真实评价也使用原完整条件核。

## 3. 两种故意受限的 planner

context-blind nominal planner 去掉公开 x：
weight 分别取两组的算术平均 (9,5,5,9)，
p 在每个当前 mask/action 上取两个 context 概率的算术平均。
优先位加分先在各 context 计算，再平均概率。
这个独立近似模型不是真实 Bayes posterior，不是隐藏 x 的正确联合混合律。
尤其平均 weight 与平均 p 的乘积不等于平均 weight·p。
这里只用它生成可行 blind policy，所有报告的 true value 均回原两个 x 的真核计算。

latency-blind planner 仅把规划时 E 改成1；cost、duration 导致的合法菜单和
资源/clock 后态仍保持。其 true evaluation 使用原 E=2^duration。
这些 planner 不能反过来修改 oracle 的目标、P、成本或真实 law。
人口 regret 是两个已经公开 x 的条件 regret 的等权平均，不把它们放入一个新 flow。

## 4. 固定微扰的统一误差

仅 normal,N=3 使用 p_hat=p+δ，δ=1/1024，不改变菜单、g、E、后态或支持。
四个公开事件概率的 L1 距离是2δ，故 TV=sup_B 距离恰δ。
推送至完整 latent 后态后 TV≤δ；若当前输出已成功，四分支给同一 latent 后态，
该 pushed TV 恰0。源码分别核完整事件 TV 与完整后态 TV，不只看一个边际。

Φ_m=16E/[4+(1−E)m]^2≤E，normal 每动作 E≤4。
任意 [-4,0] 值函数的条件均值误差≤后继值误差+4TV。
因此 ε3=0、εk=4ε(k+1)+16δ，得到
(ε0,ε1,ε2,ε3)=(21/64,5/64,1/64,0)。
对 stop 误差为0；对完整菜单取max保留该界。
同样的递推适用于每个固定可行policy，因此 approximate 最优policy在真模型的损失
0≤V*−J_true(pi_hat)≤2εk，根上界为21/32。
本证明适用于同profile所有合法状态；本次程序逐原可达history检查。
实际差可以为0；没有预设正改进，不改扰动、不调目标直到出现期望结果。

## 5. 运行前独立手算 N1 真值

初始 mask=0，无优先位加分。对任一动作，单步真实 terminal 均值为
m_xa=−(28+cost_a−weight_xa·p_xa)/8，随后只做 Φ_(2^duration)(m_xa)。
据此逐动作算得：

| 场景/context | stop | text | sound | image | video | 最优 |
| --- | --- | --- | --- | --- | --- | --- |
| normal x0 | −7/2 | −296/101 | −216/59 | −208/55 | −464/119 | text |
| normal x1 | −7/2 | −56/15 | −104/29 | −432/113 | −624/181 | video |
| slow x0 | −7/2 | −296/101 | −216/59 | −208/55 | −928/235 | text |
| slow x1 | −7/2 | −56/15 | −104/29 | −432/113 | −1248/337 | stop |

例如 x0 text 的成功/失败终值为−15/8、−29/8，p=3/4，
故 m=−37/16，Φ2(m)=−296/101。
x1 video 的成功/失败终值为−2、−15/4，m=−39/16，
Φ4(m)=−624/181，Φ8(m)=−1248/337。
真 x1 text 的 m=−7/2，Φ2(m)=−56/15。

nominal 的 text/sound/image/video 均值分别为−49/16、−53/16、−53/16、−51/16。
normal Q 分别−392/113、−424/117、−848/223、−816/217；
slow 仅 video 改为−1632/421。两场景都严格选text。
真实两context的 text terminal 均值平均为−93/32，nominal均值为−98/32；
二者不同，程序不会把 nominal 概率/utility 冒充真实 mixture 联合 law。

normal x0 的 blind policy 正好与最优相同；x1 的真损失为
−624/181−(−56/15)=776/2715。
均匀公开 x 人口的平均 regret 因而为388/2715。
latency-blind x1 将 video 按 E1 评为−39/16并选它；
slow 真评价为−1248/337，真最优stop为−7/2，
所以损失−7/2+1248/337=137/674。

所有分母为正，最优比较可直接交叉乘法核对。
FIXED_TRUTH.json 固定完整 N1 菜单真值，而不只核几个动作结果。
N2/N3 的实际策略、数值和近似误差没有预填；执行后原样报告。
这些手算与 runtime_hia 的纯符号窄核相符，但不是已运行结果，
也不构成对整份源码的外部审阅通过声明。

### 独立完整 history 计数

菜单只依赖剩余预算、clock和k，不依赖成功结果或nuisance，且全部四分支概率正。
normal 的深度0/1/2/3节点数为1/16/192/512；slow为1/16/128/512。
深度2的动作序列数分别为2·4+2·2=12和2·3+1·2=8，再乘4²；
深度3只能是三个text/sound，8个动作序列各有4³条history。
故每个x在N0/1/2/3的完整节点总数分别为
normal (1,17,209,721)，slow (1,17,145,657)，16根合计3,536。
这里计 decision histories；stop 在原边界直接评价终值，不另外生成服务/披露分支。
这是运行前菜单组合计数；源码要求未来实际完整展开与之相等，不能预填实际成功。

## 6. 独立实现和检查范围

source/HISTORY_ORACLE.js 从完整 history 单独重算累计费用、duration 和成功标记；
它不调用 encoder、latent transition、latent probability 或 latent Bellman evaluator。
按每个合法动作的四分支递归枚举，完整 history key 保留动作/结果/nuisance 顺序。
source/LATENT_DP.js 只按明确的五项状态缓存，nominal额外故意去x；
两个优化递归各自做全部动作，不从对方读取最优值或动作。
公共 BigInt 算术与声明的 Φ 函数共享，完整 N1 独立分数为算子提供外部真值锚点。

每一个已枚举 history 均核：完整菜单/顺序、g、每动作E、所有动作值、
最优值/动作、四事件概率与身份、完整 pushed kernel、每分支在线更新。
另核 nuisance 分支合并及确有已成功动作仍合法、确有优先位概率加分路径。
固定 policy、最优 lift、nominal、latency 的真实评估各自与 latent 固定policy递推相等。
normal N3 再逐history核四事件TV、合并后TV、εk和真实policy regret≤2εk。

原history/latent评价分别有自己的缓存，缓存只复用同一完整key的已完成值；
没有把同一历史写成新增独立样本。每个输入都有有限树深≤3。
成功记录须同时满足全部16根、全部history逐点检查以及全部计数闭合。
任何失败保留原错误 code/message/detail/stack、当前history/阶段和已完成root行，
不修改真值或参数后重试。

## 7. 固定资源与未执行状态

显式算术帽：有理请求2,000,000；整数包装30,000,000；GCD10,000,000；
有理比较2,000,000；结构步骤10,000,000；BigInt实际和预飞模长≤4096 bits。
有理请求在其整数运算前计数；高位乘积/和差在执行前检查保守位宽，
GCD的比较/求余也进入包装计数。JS模型索引、4-bit mask、费用/time小整数及
有限计量元数据另由固定小范围保证精确，不冒成任意 f64 数值计算。

30,000ms 是 Date.now 前后检查的协作式时间帽；时钟倒退也拒绝。
它不声称抢占式中断或已测CPU上界。无Math.exp、log、sqrt、随机数或外部调用。
Φ 的 E 仅为固定1/2/4/8，目标算术全部BigInt有理数。

状态请求帽：原history20,000；规划latent30,000；真实history-policy120,000；
真实latent-policy60,000。另branches2,000,000、checks2,000,000、
pointwise20,000、kernel100,000、online400,000。
忽略资源剪枝时每根最多 Σ(j=0..N)16^j 个history；
16根合计≤4(1+17+273+4369)=18,640，故history帽有明确余量。
相同profile的可达latent比所有合法tuple更少；按完整域粗界，
true/latency各≤10,240、nominal≤5,120、approx normal N3≤2,048，总≤27,648。
五个原history policy缓存加approx至多5·18,640+2·4,369=101,938，
四个真实latent-policy缓存加approx至多4·10,240+2,048=43,008。
这些界不是实际状态数；结果须打印本次真实缓存与检查计数。
其余操作/时间帽可真实耗尽，不能由源码预计覆盖而伪造成功。

输出只保每根的实际策略/精确价值/损失、完整覆盖计数、最大实际误差和失败前缀，
不把指数数量的所有中间分数重复写入报告。
单row≤36,000字符、累计row≤400,000字符；最终UTF-8输出预算480,000 bytes。
若输出预算失败，入口抛出明确OutputLimit并保留snapshot供原件捕获；
snapshot读取不再计算或重放入口。源码文件与固定输入各小于512KiB。

入口 closure 在开始前永久 consumed；成功、失败均不能再次run。
重新构造closure不是授权重跑；跨运行“一次”还依靠Root固定请求/原件账。
当前仅允许 Function 构造作语法解析，不能调用各factory或run入口。
现 Rust/H/数值/模型运行数均0；旧18/201/585及其他reference均未重放。

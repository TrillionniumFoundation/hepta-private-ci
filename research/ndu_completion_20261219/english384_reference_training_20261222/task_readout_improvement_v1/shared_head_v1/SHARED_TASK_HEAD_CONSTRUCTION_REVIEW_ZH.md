# 原共享任务头：一次精确构造与几何缩放实际记录

## 已完成的结论

在原FIT64的完整输入上，现已得到原384+偏置、左右共享、原参数C内的整数task head候选。
base和scaled均使用原公开384词，输出两门最终open/closed二元状态；没有新增输入、交互层、lookup或actor标签。
本次实际计算发生在缓存V8：1次有监督精确Gram构造、2次各64-key原整数reader。
Python实际typed导出、原生执行以及新图/NDU尚未执行。本报告不把这些写成已完成。

这给出有限FIT64上的参数化零错误见证，说明原10/64、11/64不是原接口的不可约风险。
旧下界仍正确地属于旧冻结task decoder。新head必须产生新的返回、assessment和价值证书。

## 原始监督与独立接合

PUBLIC_TASK_SUPERVISION.json：
blob b6110b100c238048ef4eacb1c641e423ca53d736，327976B；
SHA256116f0e6fa9ecd83a350143ef4dae2f4d03f5a80e888521aa0a2a733905c25105；
Root正常提交49c431eb1c0bc375472f7ef7444e252d5a81b69a。
已完整获取和核bytes/SHA，随后归还唯一GET窗口。

1619个接合检查恢复并确认：
- 原图56个终端恰覆盖64world，各完成两侧交付；
- 原条件risk及输出精确恢复binary label计数，旧错误质量10、11；
- 64 full384 key（左右各32）全部label纯净，128 output-observations的共享Bayes错误质量0；
- 32 prefix384 key（左右各16）的128 observations最小错误质量32；
- 全部full词与既有公开rank capsule按完整384词集合相等，无feature截断、ID或labels输入；
- 63行重排只是回到原公开packet注册序，不是新的候选选择。

prefix的32/128=25%明确属于单侧共享384任务接口放松，不能未经联合重聚合称整个I0必25%。

## 1次全384最小范数构造

预先只根据公开输入计算：
Q=16777216，maxΣ|x|=267106971，
系数舍入与一次head RNE偏差上界Emax=283884187/33554432 ticks。
最小严格整数响应幅度9，预定单一2幂M=16；未使用labels选择幅度。

全矩阵X为64×384；G=XX^T。
以纯净label z∈{-1,+1}64求Gv=16z，w*=X^T v，p=RNE(Qw*)，bias=0。
使用原fraction-free Gram核，唯一扩维是48行帽改64。未使用首64列右逆。
原64×384整数矩阵rank已证明64；所有Gram pivots、余数与独立G残差实际通过。

实际V8耗时1082ms，不代表service时钟。
实际计数：
- 2080 Gram dots，798720 dot乘法；
- 64 pivots；
- 258048 exact除法及同数余数检查，516096乘法、258048减法；
- 4096独立Gram残差乘法，64行完整残差；
- 24576右逆乘法，384系数RNE；
- 最大除法前整数5367bits、最大矩阵entry2704bits，小于原8192bit帽。

## base原整数结果

base参数Σp²=2433106，原内缩C上限2097120²=4397912294400；
L1=24646，max|p|=243，bias=0。
严格原C和原typed/coordinate域均通过。

真正执行原4-dot integer head共64次：
98304 projection乘、384 RNE、64 attention pair，所有clip计数0。
32个key得score+16、32个得−16，64/64符号匹配；
按原各cell质量累加，两侧risk均0/64。最小signed score margin16 ticks。
监督只用于预先响应和离线比对；运行时函数仍只有384词。

base候选15149B，
SHA256be76a9e2de22ce01167512cbf96f5fc169bdf3a1cb9b2720311fa72dc4e90e14。
完整base数值结果102605B，
SHA256600ee7949d030ae06cf4e868a376334fbf3f2cadd383b31f7e701d36e67b59a6。
后续缩放没有改变这两件原字。

## 单独的K1024几何successor

只用base的平方范数、L1与逐坐标约束，选择满足所有原约束的最大2幂K=1024。
没有重解Gram、目标搜索、额外gradient fit或改bias。
新p_K=1024p；不能称为重新对理想w*量化后的结果。

Σp_K²=2551296557056<4397912294400，L1=25237504，max|p_K|=248832。
下一倍K2048：
- Σp²=10205186228224，违反原C；
- L1=50475008>3Q=50331648，亦违反typed L1；
- 坐标上界尚未触顶，但不足以使下一倍合法。
因此最大2幂选择不依赖label或质量目标。

实际第二次64-key原reader耗时32ms：
再执行98304 projection乘、384 RNE和64 attention pair；
另有24576独立整数dot乘及64独立signed-RNE用于核算序，不冒称零计算。
64/64匹配，原128 output质量两风险仍(0,0)，最小signed margin15994 ticks，clip0。

scaled候选16772B，
SHA2566c0863a38f20bc7ed489e0bf945f77fd13f04882378e548d0570fb4c15f13859；
完整scaled数值结果43246B，
SHA25665d0cdcff82fba91eed930551b8a8fb5d82e7d18cf56b4e40bcd2e7fa0ecf5c0。

## 精确量化与输入扰动界

新的master是p_K/Q，F64精确表示；原系数量化误差0。
相对原M16理想Gram解的舍入误差则放大K倍，逐系数最多1024/2 tick；
没有偷换成重新量化的半tick。
由公开输入L1得到相对理想16384响应的保守signed margin：
276221498368/33554432 ticks >0。

独立整数dot给最小signed pre-RNE numerator268332051456，分母Q。
最终一次head RNE误差最多1/2 tick。
当每个输入坐标变化绝对值≤δ个Q24 tick，且保持原输入域，
signed score至少：
(2*268332051456 - 2*δ*25237504 - Q)/(2Q)。

δ=256时下界523725723648/33554432=15608.242858886719 ticks。
该统一保符号界允许的最大整数δ为10631；其下界仍47515648/33554432>0。
所有这些扰动也保持原[-Q,Q]域。这里只证明统一代数界，没有运行噪声数据或作容差验收。
真正原输入读出仍要求逐条精确匹配。

## 费用、路径与后续范围

本候选是TASK两头，非CRITIC八头，且没有使用单cross扩展。
shared384输入、4个原projection loops、bias0、两个原task service完全相同。
在现名义profile下每次仍1个task_reader资源、1 service unit、1/1024费；没有新增免费运算。
离线Gram与两次缓存验证的真实工作另行完整记录，不算episode service成本。

task返回以后无后续query，故不会经query_x32影响此前actor动作。
但新score/bit、state.outputs、terminal错误和utility改变，旧NDU不能套用。
可保留同原可观察支撑拓扑，重新物化原head返回/终端并沿同law备份；
只有要新policy最优时才重新求oracle。
full64零误差也不自动证明旧adaptive在prefix侧的输出改善。

所有数学/经验结论限定已固定FIT64。没有新增CAL/TEST、一般化断言或生产采用。

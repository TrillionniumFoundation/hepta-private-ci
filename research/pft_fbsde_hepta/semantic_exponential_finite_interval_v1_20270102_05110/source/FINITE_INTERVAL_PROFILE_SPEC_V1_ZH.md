# finite_interval_v1：指数语义场候选训练器与独立 reader

## 1. 首次执行前状态与证明来源

本包是新的 semantic-exponential-finite-interval-v1 命名空间。
没有导入、运行或修改既有192-bit profile、其测试、其首次执行记录。
本作者只做文本编写、恢复、源字节核对、AST parse、打包和持久化。
新科学入口、测试和模型拟合的执行次数均为0；首次执行由根节点冻结后安排。

数学来源为 SEMANTIC_EXPONENTIAL_FINITE_INTERVAL_ALGORITHM_ZH.md：
469行，SHA256 8d64d1049f816edf5dd63b9a6c7252acfe70179d3d527faf07811cfc27e45f78。
该原证明逐字随包保留。根节点已独立全文审阅，未提出须修改的数学问题。
本有限资源实现仍可拒绝/inconclusive，不能把任意精度存在定理直接改称硬件完成保证。

## 2. 模型、数据与训练语义

固定encoder后的精确向量x、H、T、sigma、nu、类别顺序与全部样本权重。
lambda=sigma²/nu；保存的是初始logit beta与simplex行B：
\[
q_j(t,x)=\beta_j-(HB_j)^\top x/\lambda-\sigma^2t\|HB_j\|^2/(2\lambda^2),
\quad R=\operatorname{softmax}(q)B .
\]
log-mass按 beta−sigma²T||HB_j||²/(2lambda²) 解释；
不另存会与更新后B失配的旧mass。仍对应零driver的解析指数热场族。
目标只在训练时间t=0，是全局W归一的conditional NLL；物理[0,T]用于保留域。
不是Gaussian density profile，也不是带补偿driver的另一族。

Field和Task均为新的冻结dataclass。数值要求显式Fraction，拒绝bool/float和隐式转换。
K,V,d为1至8，样本N为1至16；labels必须精确int且在类别域内。
初始参数、H、物理量、Task每个Fraction最多256bit；物理量为正。
delta为dyadic，0<delta<1/V；B逐项至少delta、精确行和1且为dyadic。
beta可为一般有理数，例如1/3，不强行变成浮点。
weights非负；包括零权重行在内的shape、label、类型都必须先验证。
0<retention<c<1，epsilon>0；保留盒半径非负。
训练x不必在盒内；规划中的指数跨度使用真实数据Zmax。

W=0时mean无定义，返回no-op；V=1时语义输出恒1，直接平凡停止。
此接口核对实际给定值及对象身份，不认证encoder、label、权重或外部数据来源。

## 3. 文件与支持的公开入口

| 文件 | 职责 |
|---|---|
| finite_common.py | Field/Task/Interval、显式预算和有理区间基础 |
| finite_inputs.py | 共同输入语义、固定物理量与坐标 |
| finite_plan.py | build_plan：显式精度、网格、步长、理论Nmax与资源前置界 |
| finite_exponential.py | exp_negative_bounds：有理Taylor包围 |
| finite_statistics.py | enclose_parent：producer当前行统计 |
| finite_merit.py | 共享一阶区间量；不是外部梯度oracle |
| finite_producer.py | propose_candidate：停止提议或网格候选，不自行接受 |
| finite_storage.py | write_field_bytes、read_field_bytes |
| finite_reader.py | verify_stop、verify_candidate：重新读bytes、另写逐行统计 |
| finite_training.py | train_once：独占新目录、真实写入/读回、有限更新 |
| finite_fixtures.py | 首跑前固定手写有理输入与7组顺序 |
| test_finite_interval.py | 仅由根节点首次受账执行的7组测试 |

公开入口共9个，均要求显式同命名空间Budget。
其他算术、输入和merit函数是共享内部基础，不作为外部兼容API承诺。
reader不import producer或producer的statistics模块。
它共享Fraction/Budget、planner、指数包围、merit与bytes语义；
不是第二套完全独立软件，也不接收生产者自报counts/gradient来替代重算。

## 4. 精度选择与有限预算 admission

build_plan按原证明固定xi、eta、Q_B、Q_beta、E、E_Omega、E_Q、d0、Nmax。
候选使用裁剪到[-1,1]后的beta区间中点；
reader保留原始区间，完整支付13Kxi费用。
实际保存量的验收是
\[
-\bar m\cdot\Delta-\sum e_a|\Delta_a|-\tfrac12L_*\|\Delta\|^2\ge d_0 .
\]
它不是中点预测下降，也不使用旧parent统计停止。

网格最大2048位；保存参数分数最大4096位。
工作Fraction最大65536位，临时预测上界131074位。
单个非零指数最多4096项；每个Budget限额为1至2,000,000个显式包装操作，
默认1,000,000；首跑fixture预定2,000,000。
更新cap为0至64，首跑完整停止case用16，单步cap case用1。

任何网格shift、指数循环或相应大数运算前先核验上界。
均匀理论指数阶数作为报告保留；每个实际a使用不大于该上界的局部阶数。
a=0直接给[1,1]，不展开正Taylor和。
非零a使用
n≥max(1,ceil(6a),1+bitlen(denominator(zeta)))；
后一个量保守满足2^(1−n)≤zeta，不需要log或真实超越数分支。
本包没有加入新“大a截断”近似，也不调用libm或旧192-bit指数。

若实际阶数/位数超过profile，明确拒绝并保存原预算，不偷偷改变精度。
2^P形式的巨大理论中间位数界只保存符号表达，不计算或按它分配内存。
uniform_exp_order_within_profile只比较阶数；
它不证明全部中间位数、总工作、磁盘、墙钟或迭代cap都足够。

## 5. Budget的口径与失败计数

Budget区分attempts、admitted、computed、returned、refusals，并按操作类保存计数。
原结果产生后先增加computed，再验证结果位数与返回；
超预算尝试不能被事后编码丢成“没有发生”。
保留实际结果位数、请求的预测位数、已admit的预测位数和最后操作。
指数阶数/端点位数及网格拒绝另带请求值与上限details。

计数单位是显式包装的有理四则、比较、floor、输入验证等。
Python控制、常量构造和有界维度整数管理不是这些计数单位；
Fraction内部整数乘法/约分也没有逐CPU指令计费。
它们不能当成原生运行成本、模型价值或经济credit。
同一个Budget贯穿嵌套API；累计快照不能跨层相加成总工作。

单个字段bytes上限1MiB；真实磁盘读回另允许预先admit一个探测字节。
总bytes admission上限16MiB，覆盖序列化、解析和训练器实际读写。
admitted与实际completed分列，失败或短读不虚记全部完成。
外层仍须独立限制CPU/wall/RSS、capture大小、总记录和归档大小。

## 6. 保存与独立reader

新格式为semantic-exponential-finite-rational-field-v1，使用规范ASCII JSON。
有理数以约分后的小写十六进制n/d字符串对保存，拒绝别名、float、重复key和空白改写。
十六进制也避免把大整数送入Python十进制转换的默认位数门。
B_grid_bits是实际delta/B表示的最小共同网格位数，不是动态planner的全部网格身份；
reader另核对实际B分母整除计划Q_B，候选beta分母整除Q_beta。
本格式不要求或声称binary64可精确保存超过53位的B。
beta=1/3必须完整读回；不附造假的浮点精确声明。

输入先作bytes、ASCII、深度12、token8192、字符串长度门，
再用禁止float、禁止重复key的JSON解析；
最终重新规范编码比对原bytes，并重新验证Field语义。
read_field_bytes不调用writer。全部实际数据值可从原bytes恢复。

verify_candidate重新解析initial、parent、candidate，
重新计算同父同数据同全局W的原始区间，并用实际保存增量验收。
retention_lower只在候选满足逐项cB时具有该下界含义；
系数门失败时返回None，另一个明确conditional字段保留条件数值。
即使下降为正，也必须核对实际全时域盒Omega、cB及要求的保留率才accepted。
SHA只绑定给定bytes身份，不认证数据来源或执行历史。

## 7. 训练器的实际文件链与一次性边界

train_once只接受新的绝对输出目录。
完成两个启动参数检查后先独占mkdir并写TRAINING_STARTED.json，
然后才build_plan。重复同路径不会先重新规划或训练。
这只是合作环境中每个输出目录的一次性约束；
全局单次运行、固定source/fixture身份和禁止重启由根节点outer提供。

初始场、每个实际候选均先writer→xb写原bytes→flush/fsync→真实读回，
严格比较同值后再调用bytes reader与fresh verifier。
只有reader accepted才推进selected；拒绝文件也保留，不覆盖原文件。
控制器把真实I/O事件另记，不修改科学bytes API返回的
disk_readback_performed=false或external_origin_authenticated=false。

实际更新上限取min(实用cap,理论Nmax)，每个上限位置仍先检查当前parent。
cap耗尽未停止是inconclusive；不能把正下降或读回成功当成停止。
终态停止由独立reader的当前A上界给出，不由历史counts或旧gap代替。
输入拒绝/数值预算不足保留最后接受场；初始验证未完成时selected为None。
未知异常继续抛出，供outer完整保存原异常，不自动重试。

本函数只写START与场文件，终态return及原始调用由outer持久化。
它没有内部可恢复训练checkpoint；硬中断的未持久化后缀必须unknown。
不得据残留文件猜测未记录的accept或恢复并重跑科学后缀。

## 8. 首次固定7组与手算基准

TEST_ORDER与测试类FiniteIntervalTests是唯一指定顺序，不自动扩展discover。

1. plan/midpoint：H=(-1,1)、两basis、x=0、单标签0；
   B两行(3/4,1/4)、(1/4,3/4)，delta=1/8。
   真A=7/8、L*=129/2、eta=1/3096、xi=1/256，核对shared-B梯度和实际非零候选。
2. bytes与reader：候选严格读回、独立重算后验收；另核beta=1/3保存。
3. 完整停止与实用cap分别记录。
   H=(-1,1)的case cap=1，预定接受一步后因cap返回inconclusive。
   完整case为K=1,V=2,H=0,B=(1/2,1/2),delta=1/4，
   单标签0，c=3/4,r=1/2,epsilon=49/100,cap=16。
   预期在固定cap内通过当前reader停止门；接受次数留待首次实际执行，不预报结果。
4. 初始已停止、W=0和V=1平凡边界；不把mean null当NLL零值。
5. exp(0)精确、exp(-1/3)与手算粗界[2/3,3/4]及目标宽度；
   低工作预算、超过4096项、bool和float拒绝。
6. 非规范bytes、duplicate key、非dyadic B、错误行和、零权非法label、
   257bit初值和cB失败时不输出无条件保留下界。
   最大bytes负例是b'x'重复1,048,577次，必须完整base64捕获，约1.40MB。
7. reader改用明确的逆标签Task重算：
   raw counts必须变为[[0,1/4],[0,3/4]]，原候选下降门应失败并选回parent。
   这验证不复用producer旧统计，不认证任何Task的外部真实性。

全部数据是手写有理功能fixture，没有新增真实质量样本、测试标签或参数搜索。
失败必须保留，禁止按运行结果调整阈值、cap、精度、预算或预期后重跑。

## 9. 接一次性outer的要求

根节点负责新的source freeze、唯一request/锁与一次worker启动。
只加载本包已核对字节；不得顺便调用旧7组或旧优化器。
按9个公开入口记录每次原attempt/invocation/return/raise与Budget前后，
包括全部嵌套exp和reader重新计算，不从静态计划初始化实际计数。

Fraction与任意大int需可无损恢复，建议n/d hex；
bytes必须base64；保留Field/Task/Interval类型与Budget全部属性、原异常details/receipt。
请勿只存hash、浮点摘要或把缺失budget解释成零。
原函数完成计数须先于post-event编码；evidence failure使资格失败。
训练器已做真实I/O，outer不要重复套旧writer磁盘hook再额外执行科学。

为测试真实文件链，outer创建全新目录并设置PFT_FINITE_TEST_OUTPUT。
该目录内固定子目录为one_step、complete_stop、initial_stop、zero_weight；
所有实际场文件都应列入证据归档。测试不删除它们。
若某次训练接受m步且末次检查完成，训练器场链通常有m+2次写入
及1+parent_checks+m次读回；实际值以io_log为准，不从预期补填。

正常终态可按旧合同有界缓冲并少量批量持久化，不逐标量fsync。
outer额外记录wall/CPU/RSS、审计IO和归档成本，nested时间不可重复相加。
只检查metadata的末层不得import新科学模块、重算梯度或再训练。

## 10. 交付与范围

SOURCE_FREEZE.json绑定本包每个原件；STATIC_PARSE只记录AST与字节身份。
PREPARATION_RECEIPT必须保持science/test执行次数0。
Library与未引用Git tree保存完整源码；没有移动任何Git refs。
首次运行结果由root新增独立回执，不能回填成本文件为“已通过”。

有效停止是指定指数族的联合一阶上界，不是非凸全局最优或foundation-model质量。
保留只在声明盒/时间域内，版本连乘会衰减，也不保证Brownian路径留盒。
这里不包含encoder训练、原生PoN工件、支付资格或生产环境廉价验证的结论。

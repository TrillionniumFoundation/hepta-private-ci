# 有限公开历史、四模态质量底线的 entropic 策略枚举器 V1
状态：源码、固定解析输入与正常 Colab 单文件候选；尚未执行。本文件不改变任何已冻结四臂源或本轮 B 接受门。
## 1. 这次实际实现的域
依据质量承诺附录 9d380d1b4cd3ccf9bf42aaef28d087e217df1b6a 的有限公开历史部分；不实现该附录的连续 HJB、对偶求解或真实 owner 控制器。
研究树 a7a224d1490d709f61f760cd1213bbcb05403793 与 codec1e6ede5207f0a41ab642e5d551460e025e1b5f97 只作为接口依据，均不导入、不运行、不改写。
固定 η=1、动作0..3为模态、4为STOP、horizon为1或2。每个实际合法动作概率是正整数count/16；非法动作count=0，总count=16。
合法菜单由 requested/complete/剩余深度确定：剩余深度正时所有requested模态可选；仅所有requested模态已complete才加STOP。STOP后只能到complete终态。
终态包含四个[0,1]精确有理质量，以及[-1,1]内的Q32净收益R。未完成horizon/budget失败净收益固定−1，原概率和原质量保留。
所有费用已包含R；本实现不再扣费，也不能从这个声明推出生产费用完整。complete/UTF8/clock/owner有效性仍须由真实生成器的来源合同证明。
本实现的控制类Π是：给每个完整公开历史指定一个合法count向量。可以按观察到的历史选择，却不观察hidden node ID、目标标签或未公开创新。
同一冻结生成器下，这可成为可拼接公开策略的有限放松；不是共享NN参数全局训练，也不允许声称改变head/decoder后的生成器已被同一次优化覆盖。
不额外抽取一个私有“整表策略ID”作跨时相关随机化；只包含所声明count动作随机化和输入给定的联合创新law。
## 2. 输入与公开不可区分性
输入是完全展开的有根latent forest：节点ID仅供读取拓扑；每个节点恰一个父边或root，不接收共享节点DAG、环、遗漏节点。
root概率和每个action下chance概率均为严格正的规范有理数并精确和为1；所有合法action分支必须完整列出。
公开历史键是“完整public_initial_hex + 按顺序的(action, observation_hex)”的原字tuple；分组比较使用完整原字，不使用SHA判等。
同一公开历史的decision/terminal性质，以及requested/complete/剩余深度/合法菜单必须一致；否则拒绝不充分的公开状态表示。
相同公开历史的多个hidden节点共用一个策略变量，不能在递归里分别选最佳动作。输出SHA只是短索引，须与原输入重新绑定，不是内部合并依据。
允许hidden节点拥有不同终态质量/收益和不同chance law；每张公开策略表都在原latent forest完整积分，所以隐变量相关性不被重新选择或边缘化后伪独立。
fixed_initial要求所有roots有同一个可观察初始原字；它可含多个条件hidden情形，不等于逐hidden ID分别承诺。
population按声明的root总体混合计算E Q，并先混合partition再取log；不能把每个初态CE平均，也不要求每个不同可观察初态各自满足同一个κ。
缺失/负值/非有限/float/bool伪整数/非规范有理/错误概率/缺菜单均不变成0；返回rejected_input，无最优结论。
容量或共享工作/期限/有理位数触顶返回unknown_resource；不是infeasible_exact。input_provenance_verified始终false。
binding四个SHA只核格式并保原值，绝不证明真实trace来源、模型同一性、目标同域或执行权限。
## 3. 递推量、精确枚举及命题
对策略π，定义 C(π)=Eπ[Q]∈[0,1]^4，P(π)=Eπ[exp(−(1+R))]，J(π)=−1−log P(π)。
κ在查看相应eval之前由输入冻结。可行条件是四坐标C(π)≥κ；当前实现没有把κ追溯替换本轮B。
终态记录(Q1,Q2,Q3,Q4,exp下界,exp上界,1_failure)。chance、action和root的每一级都对同一七元向量按同一精确概率求和。
Q和失败概率全为Fraction精确算术；partition端点由原区间模块计算且只用非负权重加权，不通过中点比较声称精确胜出。
对K个合法动作，枚举所有正整数组合 n1+…+nK=16，数目C(15,K−1)；K≤5最大1365。
不同公开组的菜单做完整笛卡尔积，绝不按私有节点拆表、不只取T16极点，也不进行近似pruning。
命题1：输入完整且资源允许枚举完全部表时，精确判断该有限Π的质量可行性，并包住其最大J；若可行表数0，infeasible_exact成立。
证明：合法组合生成器依次枚举前K−1个正整数及唯一正余量，故无遗漏/重复。每张公开表对应唯一Π元素，反向也成立。
固定表的七元递推由全概率公式逐层归纳给出C、P包络与失败概率；group共享表保证历史可测性。所有Q比较是精确有理比较。
令可行表的partition区间为[lπ,uπ]，则 minπ lπ ≤ P*=minπ Pπ ≤ minπ uπ。取û使uû最小，其策略真实可行且Pû≤minπuπ。
因此J*∈[−1−log(minu),−1−log(minl)]，J*−Jû≤log(minu/minl)。源码用有向log端点并与[-1,1]相交，返回相应宽度上界。
这里“枚举complete”不宣称û就是实数目标的唯一/精确argmin；若数值区间重叠，仍只给严格值区间和所选可行策略的regret上界。
命题2：任意提前停止，只要已有一张完整评估且四Q过门的表，仍可保留该表及其质量/失败概率/partition区间。
此时全域下界取1/16、上界取该表u，不拿局部最小l当全域下界。因为R∈[-1,1]，P≥e^(−2)>1/16；例如e<3已足够。
若没有完整可行表，feasibility=unknown；不得把未搜到表当不可行。未完成的单表不记checked、不当候选。
CE变换若剩余资源不足可为null并保partition；null不是0。已完成全表枚举的partition结论不因可选log未完成而改写。
## 4. 固定解析验收例：先验而非运行结果
输入文件7f1a6cbba6fbff7af42633de11736c3156da924e；期望cbf2fc69dec02e4e041419304c9225a3e5072931。
以下所有数字是构造与手工证明，实际case结果、CPU、wall和完整验收仍待正常运行。
记e1=exp(−1)、e2=exp(−2)。两动作的概率k/16，k=1..15。
|例|完整策略数|可行表数|解析最优partition/含义|
|---|---:|---:|---|
|interior_floor|15|8|(e1+e2)/2；STOP质量1/收益0、text质量0/收益1，κtext=1/2，最优count8/8|
|positive_counts_make_floor_one_infeasible|15|0|相同law，κtext=1，但STOP最多15/16|
|hidden_aliases_share_one_policy|15|0|两个等概率hidden初态公开原字相同、动作质量镜像；任何共表text质量1/2，κ=3/4|
|observed_separation_allows_distinct_policies|225|28|(e1+15e2)/16；观察可区分后各以15/16选好动作；可行计数∑s=24..30(31−s)=28|
|population_floor_is_not_every_initial_floor|225|225|(e1+e2)/2；两个可观察初态固定质量0/1，等权总体满足1/2|
|fixed_low_initial_is_infeasible|15|0|只取低质量初态，固定初态κ=1/2不可行|
|observable_quality_promises_do_not_reset_floor|225|225|(e1+e2)/2；先观察L/R，条件质量分别0/1；不能在L又要求1/2|
|failure_probability_and_net_payoff_remain|1|1|(1+e2)/2；half失败仍以−1净收益结算、失败概率和四Q均1/2|
|all_five_legal_count_menus|1365|1365|e1；全五动作同结果，完整C(15,4)个菜单|
九例先验完整策略数合计2101。第三例若错误地按hidden ID分别选表，能伪造15/16质量；本例特意拒绝该信息泄漏。
第一例也说明，带质量约束时只取无约束T_(16,A)的极端菜单会漏掉真正最优count8/8；新枚举没有复用旧树无约束oracle来充当答案。
验收独立参考是手工最优值公式及u=0,1,2的32/33阶有理Taylor界；不是调用同一优化器或重新运行旧grid作为oracle。
对u≥0，exp(−u)的Taylor余项符号给出33阶多项式≤真值≤32阶多项式；此界与原模块的缩放/192位区间算法独立。
正常完整结果必须同时符合策略数/可行数/公开组数、精确Q/失败质量、解析策略（有唯一已指定者）及上述解析partition包络。
额外资源例：五菜单例policy_cap=1必须unknown但保真实可行incumbent，opt下界1/16；max_work=0必须unknown且没有validated input/可行策略。
12域拒绝固定为duplicate key、float、bool reward、负κ、缺κ、null质量、root概率和错、缺合法action、非法STOP、同公开历史不同menu、环、不可达节点。
所有解析输入均为合成小law，不是当前自然视频/真实head原件；不从这些例子预填生产κ或head误差。
## 5. 有界实现与可扩展性
core35475f747f53b325c85425244e430ba74952095a：370行；所有实际数学计算仅整数/Fraction及已冻结区间模块。
输入≤4MiB、root≤16、latent nodes≤1024、public groups≤128、每chance≤16、history深度≤2；raw initial≤4096B，每个观察≤32768B。
输入有理数≤128bit；内部Fraction每次运算后≤4096bit。单步中间乘/公分母最多是两个已限长操作数的积，不借任意精度无限输入。
完整策略表评估次数上限4096；共享work≤2000000、共享计算deadline45秒。每个加/乘/遍历先查门；固定exp/log循环先预占相应work，调用后再查时钟。
work是明确的算法计数，不是CPU周期。单步运行时间没有另称WCET；普通外层60秒及CPU硬限负责最终边界。
同一合法动作集合复用菜单；五动作的31个非空子集最多合4845个菜单向量，不保存所有已评估的策略表。
对G个public组，策略总数M=∏g C(15,|Ag|−1)；时间O(M·(节点+边)·有理运算成本)，空间为输入、菜单、当前表和一个可行incumbent。
当前8context/73路径生成器可以有许多公开组，M会乘法爆炸；本profile不保证把其真实全部策略枚举完。4096表触顶就unknown，不能靠措辞把它升级为可扩展生产解法。
完整科学tree_record摘要包含history SHA不等于完整raw history。真实接入须另恢复同一checkpoint/生成器、全部公开原字、所有私有分支概率、质量/R/失败、费用和时间语义。
没有这批真实原件时只运行本固定解析suite。增加剪枝、LP/DP压缩或更大预算都必须另作版本与证明，不在本源码偷偷近似。
## 6. 正常 Colab 单文件及失败保存
单文件4458418206594461094eb13905c97971161d3a7d，321物理行/91430B，SHA256e614e3f73e5cd057c2a6069a6cfafc9cb63385234f61e800fc79fc811115b661。
它机械嵌入原字core与empirical_entropic_interval e51a06cf2e183f5648374ed8bf4cd5bbfbe1ca40（242行/8862B），各自在加载前核SHA。
固定fixture和analytic expectation也按嵌入原字核SHA。模板57c6e13b7dc00c72b45ebeb38d583bdc43ead2c8中的唯一占位符由这些字面数据替换，不隐藏新增求解模块。
源≤262144B正常上传界；只使用stdlib，无模型/网络/子进程/第三方包/随机数/训练或eval数据读取。
正常执行必须是已有Colab路由的独立普通子进程，不在持久kernel中施加RLIMIT；ROOT负责plan/execute/inspect/collect/release。
该source要求Linux CPython3.13.18；这是上次实际观察的显式兼容域，不把最新ready观察当已分配或版本保证。若实际不符，失败保原，不伪改sys。
CLI参数只记录未消费数量，不读其值、不作为科学输入；自读实际code file的regular/nlink1/size及前后stat并记录完整SHA。
固定out目录create-only；已有目录即拒绝，不覆盖旧数据。每文件create-only，flush/fsync；原字hash是写入内容身份，不冒充独立回读。
资源：普通外层60秒；共享数学deadline45秒；55秒进程alarm；58秒出版入口检查；CPU软55/硬56秒、AS256MiB、nofile32、CORE0、nice+5。
FSIZE降至1MiB，比实际Colab原32MiB更紧，不抬高profile；普通单线程算术，无GPU请求，无物理CPU配额保证。
正常成功14件：case_00..08、unknown_cases、rejections、report、failure、manifest，均JSON；最多16件，所有已尝试写入的预占字节合计≤1048576。
普通文件各≤65536B；failure/manifest各≤16384B。普通写入预留32768B给这两终末件，失败partial的全部预占仍算在总额，不能在失败后返还为0。
manifest不纳自身；failure列出已尝试而未核完整的文件名。硬杀/磁盘错误仍可能缺终末JSON，正常外层日志与实际已落文件必须另收。
每个完整core结果先落case原件再做解析断言；若验证失败，不能删除原case。资源耗尽保已有结果并以unknown/非passed结束，不宣称数学反例。
共享Budget贯穿正常case、独立Taylor验证/check及域拒绝；零work例只额外建立工作量上限0且同deadline的对象，不获得新的科学时间窗口。
最后usage/wall是出版前观察，未包含全部fsync/最终metadata成本；stdout只给一个有界摘要，不能用它替代14原件接收核验。
报告passed只在固定suite全部必要检查结束后置真；真实验收仍需normal terminal、source SHA、全部manifest成员原字与错误原件。
## 7. 与当前 NDU/训练的接口边界
同一公共可行域、同一law与η下，policy partition interval可供已审的局部误差/全局残差组合接口；若生成器/encoder/head/STOP/费用变了，先重新绑定或给出相应误差界。
本实现不提供critic导数、全域Bellman residual、模型误差、encoder充分性、真实成本上界、跨host F32等价或共享参数类逼近界；这些未观察量不得填0。
固定κ是本新input声明，不是旧B“每模态严格提升”的追溯改写；当前B仍为独立已冻结接受条件。μ均匀73路径和本EπQ是两个不同统计量。
quality floor可行并不授予producer/owner/ledger/重派权限；STOP只是一项已声明动作语义，不跳过实际预算和提交门。
真实actor不能接收oracle的hidden node ID/质量标签；输出的public_group仅是原公开字节历史的可核索引，实际部署适配器须重新核完整历史与同输入身份。
这一版本的可证明新内容是：公开信息约束下的全表有限放松、四质量与partition共同law、严格枚举/unknown区分，以及独立解析验收。不是大模型全局最优或自然任务收益实验。
所有源/输入/expectation/资源先冻结，再由独立审阅与ROOT正常执行决定。当前没有已运行的成功结果，也不从已看eval选择κ或扩大轮数。
旧wrapper c502为未执行中间态；5处共享验证预算修订 c3ad4dbb174e55b724ecce4542dd198269be5151 可逐字正反恢复，内嵌数学/输入不变。
正常请求id为ndu-public-history-floor-oracle-colab-20261218-v1；rog flat源/home/qian-qi/ndu-public-history-floor-oracle-colab-20261218-v1.py。
PLAN4fbca11cb7c251a583b2fea0d7238bade8d2bdbc；EXECUTE88d27b84d259fca3a5b5374d6b6019558f9bf367；INSPECTf3964765594a2fd5463ddc02e60b2884b6263c94；COLLECT0bd5cb5947ceb5bd40a435d25f2761af54675904；CREATEdd8268a9069afb6ea577ea28744eb569252314a5。
正常ROG管理CLI的90/600/90/300秒沿原接口；remote compute仍严格60秒。collect上限1114112B=科学文件1MiB+外层日志64KiB收件余量，不是新增科学输出或自动重试权。

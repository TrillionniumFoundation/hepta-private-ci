# TV104 → P256 最小适配器 V1

状态：SOURCE_ONLY_REVIEW_REQUIRED。新代码及普通单元测试均未导入、AST、执行；不修改旧 TV24、M20 或其他冻结源码。
本增量落实已接受方法 2e531d482cc2ae5559756216115fc5a63efd3956，同行审阅 7ce0fc838dc58175f2248d700b219fa6aa34f2b0，ROOT接纳 07f79068be7429b5a6a3e7419ca7192987c6f2ab。
实际主机、真实采样/校准、费用以及完整稳健消费者均没有因这项源码交付而闭合。

## 1. 单个公开接口与不可变原律

唯一新数值入口是 enclose(law, *, expected_scope, work, progress)。
LawScope 保存 row_id、model_id、objective_id、joint_axis_id、epoch 和完整有序 child_ids；四个ID须为1..64 ASCII字符，epoch为严格u64，孩子为互异严格u32，数量1..256。
这些标识是调用方声明，不是身份认证、真实条件律证明或持久全局防回滚。expected_scope须来自调用方当前同一任务视图，逐字段/孩子次序相等才接纳。
CommonDenominatorLaw 保存scope、原counts、N、A、B、C和完整n tuple；所有概率零项都保留。接受后其所有字段是冻结dataclass、tuple、严格int或str，因而是递归不可变的数据。
公开dataclass构造本身不等于接纳：enclose对每一个新构造或手造名义对象重新检查。不继承或伪装成旧ChanceNode，不把任何Boolean当成执行权。
P256Law 返回同一精确law、真正的原库Interval tuple、L1分子/门限以及网格下/上端之和。它不是旧Problem或robust-result，旧公开admit不会因此接受它。

## 2. 完整准入与整数顺序

先验证两个scope和完整观察轴，随后检查严格整数 1≤N≤2^40、1≤B≤2^64−1、0≤A≤B。
逐个counts检查0≤count_i≤N，使用 count_i≤N−prefix 后才加法，最后sum counts=N；bool、浮点、list和零样本均不接受。
观察counts与半径完成准入之后，才检查 1≤C<2^104 和 C=N*B，并检查完整numerators轴。
逐项验证严格整数0≤n_i≤C，以 n_i≤C−prefix 防止未归一坏输入的中间和膨胀，末和须等于C；不自动归一、截断或丢孩子。
随后中心分子c_i=count_i*B，并计算 L1=Σ|n_i−c_i|，要求 L1≤2*N*A。
由于两条非负行都已经归一，L1及所有前缀≤2C<2^105，右端亦≤2C；这项105位界不被错误地用于先决检查之前。
TV(p,counts/N)=L1/(2C)，C=NB，所以该整数门与TV≤A/B精确等价。半径不必约分，原A/B表示和共同分母仍保留。
这里只证明所声明球内的一行可行性，不信任或产生“worst”标签，不证明跨行共同参数/统计事件/可见策略成立。

## 3. 原P256值类型与数值界

逐项直接调用已冻结 interval_fixed.rational(n_i,C)，其返回值须为该模块真正的Interval类型。没有复制或替代有向除法内核。
S=2^256，原有实现返回 lo=floor(n_i*S/C)、hi=ceil(n_i*S/C)，因而0≤lo≤hi≤S、hi−lo≤1，且lo/S≤n_i/C≤hi/S。
C最大为2^104−2^40，需要104位；乘网格分子 n_i*S<2^360，需要360位。端点S本身需要257位。原库4096位整数门足够。
n_i=0或C的区间零宽。精确行已归一，所以Σlo≤S≤Σhi；下端行和上端行各自不必归一，不能拿它们单独当另一条概率律。
适配器不生成归一化点量化律。输入仍是原精确p；每个包围宽≤1/S。若以后另选一个归一q且每项落在本区间，才可推出TV(q,p)≤L/(2S)，并须单独记录该选择及后续价值传输误差。
这里只界定初次概率转换。整个NDU平方、超越函数、根/梯度仍受原有各自容量与闭盒条件约束，不能把360位称为整条算法或HIA ABI的宽度。

## 4. 共享工作、截止与失败保留

work必须是调用方持有且不被重置的take(kind,units) / check()对象。已有消费者control.Work具备这两个方法；本适配器没有创建自己的额度或时钟。
每一受计步骤在take之前与完成之后显式check。调用方须将同一对象或同一真实累计预算用于所有行及后续求值；对旧TV排序、其他public API和导入/序列化成本还需显式累计或预留。
Progress须为全部默认字段的新实例，不能只把entered改回False复用。原law和expected_scope在首个步骤前保存；每个阶段/index、前缀、TV三元组及已完成Interval均保留。
Progress显式检查次数仅计本模块checkpoint，不包含work.take内部可能进行的检查。失败时原work和Progress由调用方继续持有，本模块不做I/O、清理或异常替换。
每个conversion在调用前增加rational_attempts，返回后先保存last_interval和rational_returns；全部行组装后的provisional也先保留，再做最后return checkpoint。最终检查失败不能产生成功返回。
共享work的实际异常原对象/traceback直接传播。本模块不捕获它并改成另一错误；没有自动重试。Progress.returned只有最终检查成功后才为True。
普通检查器/费用账本不能据此断言真实宿主费用已知。当前标量reservation单位是这个新接口的有界工作约定，宽整数的实际CPU、内存和物理费用未知。
旧P256模块导入会执行其既有常量初始化；该启动成本不在每行L次rational计数内。未来执行者必须保留导入/宿主成本，不能把它默认为零。此阶段未导入。
合作式check不是强制进程超时；真实外层期限/资源收取继续由Runtime绑定。本源不新增runner或provider路线。

## 5. 静态工作上界

合法L行的step数量是24+6L，最大1560；本模块显式checkpoint为2倍，最大3120。未通过guard的路径只保留已经尝试/完成的前缀。
固定24步含law/grid2、两scope各4、scope_match、observed_axis、N/A/B3、count_total、C/C-product2、numerator_axis、mass_total、TV-limit、TV-membership、interval_sum和return。
变量部分为两次scope_member、count_coordinate、mass_coordinate、tv_coordinate、p256_rational，各L次。
两次scope_labels各预留4单位；scope_member每项2、count/mass每项3、TV每项4、P256每项10，其余1。总reservation=30+24L，最大6174。
这是有明确定义的逻辑预留单位，不把它称为CPU指令数、旧费用同价或已测耗时。所有take请求都发给同一真实work对象，未复制或复位其累计计数。
P256每行恰L次尝试/返回仅对成功路径成立；阶段失败保留实际数，不自动补齐。原库不做sqrt/log/inverse，本适配器不调用这些科学入口。
内部最多256个孩子和每个前缀list各256项；每个scope的四个ID共至多256 ASCII字节、原count至多41位、mass104位、TV105位、Interval端点257位。没有面向外部文件的序列化/字节配额实现，不能冒用旧输出帽。
新增生产213行（adapter211+init2）和测试142行，共355新Python行。另131行原P256依赖逐字复制，不掩藏为新实现。

## 6. 实际consumer尚未接通的部分

新模块已直接产生现有低层Interval，单行准备API可以调用；旧M20 contract.rational的32位门及预测floor、权重、eta和费用域均未改。
旧evaluation._moments消费精确Fraction行而不是P256Law；本版未改旧公开admit、未把新对象塞进旧Problem、未调用旧optimize/evaluate。
下一消费者版本需要显式接纳同一完整任务的宽条件律，meter精确Fraction准备或直接使用本包围，并保留同点V/G和全部固定law/face/fee/epoch绑定。
下端稳健传播、上端各自排序的TV最坏律、跨行矩形性、一个完整P0以及独立robust L的组装尚未实现；旧固定P0下界不得重标签为robust下界。
本适配器不验证概率生产者真实性、自然联合数据覆盖、未来漂移、实际费用或可观测状态充分性，不扩充神经参数的全局最优范围。

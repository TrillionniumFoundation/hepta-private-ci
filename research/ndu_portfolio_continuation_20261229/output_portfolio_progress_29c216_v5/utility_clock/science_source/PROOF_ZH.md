# Objective-clock 精确语义参考：数学合同与独立保存核验

## 1. 身份与适用范围

本包是 objective-clock-semantics-reference-29c21622-v1，独立于 Q4、旧八图和所有模型训练。
父文是 UTILITY_ORIGIN_AND_WAITING_FINAL_ZH.md（9391 B，SHA256
4cbe8c7830f9387a19e3f95d401cb8c2a2ebcd45c45d5e8468793f13951607c7）。
本包只实现该文的有限算术第一阶段，不更改旧目标或结果。

固定14个例子、16个完整单点变异。所有数学量是 Fraction；时间、资源观测中的浮点不用于数学。
这里只支持登记的小型正支持风险行和严格降 rank 的有限 own-policy 图，不是任意支持集、
无限循环、神经网络、最优控制或在线推理求解器。完整根构造至多3次是本输入的计数，不是普适固定成本。

## 2. 所用概率约束风险算子

对正概率 p、h>0、beta>=0，设密度 r_i>=0、sum p_i r_i=1，
N=sum p_i(r_i-1)^2<=h beta^2。定义

G+(p,v)=inf_r {sum p_i r_i v_i + h beta - sqrt(h^2 beta^2-hN)}.

当 beta=0，唯一密度是1，故G+=mean。令 m=sum p_i v_i，
C=sum p_i(v_i-m)^2。先允许 r 的符号放开，设 z=r-1。把
z 与 s=sqrt(h beta^2-N) 合并，Cauchy–Schwarz给

G_signed = m+h beta-beta sqrt(h(h+C)),
tau=beta sqrt(h/(h+C)),
r_i=1-tau(v_i-m).

如果这些 r_i 非负，该解也正好达到G+；不是把负密度当概率。
本参考采用更强的可核条件

1-beta max_i |v_i-m| > 0.

因为0<=tau<=beta，它保证所有密度严格正。条件不满足时返回
REGISTERED_FULL_SUPPORT_ONLY，绝不偷偷使用 signed 值。固定输入全部处于该域；
常数行直接给G+=m、q=p，不构造根。beta=0也不构造根。

producer从原始一、二阶矩计算C。saved checker独立用
sum_{i<j} p_i p_j(v_i-v_j)^2 计算C，核对所有p、values、m、C、tau、q和value端点。
q是值方向的风险倾斜概率；后文风险溢价的递归权重仍是名义p。

## 3. Q96向外根区间

对非负有理rad和Q=2^96，producer计算
k=isqrt(floor(rad Q^2))，lo=k/Q。
若lo^2=rad，则hi=lo；否则hi=(k+1)/Q。

整数k^2<=floor(rad Q^2)等价于k^2<=rad Q^2，所以这是规范格点区间。
saved checker不调用isqrt、不枚举根，仅核：

- 两端为非负Q96格点；
- lo^2<=rad<=hi^2；
- 等端点时平方精确相等；否则hi-lo=1/Q且两边严格平方不等式成立。

这唯一确定保存的规范区间。正支持行内保存
G区间=[m+h beta-beta hi,m+h beta-beta lo]；
tau区间=[h beta/hi,h beta/lo]；乘以每个有符号偏差时明确取两个端点的min/max。
此处lo>0也单独检查。构根不意味着浮点近似或误差忽略。

非平方例p=(1/2,1/2)、v=(0,1/2)、h=1/4、beta=1/2，
C=1/16、rad=5/64，G+=3/8-sqrt(5)/16。其value区间宽为2^-97；
程序保存根、tau、q及value的全部有理端点。该例不嵌入另一非精确风险层。
图求值遇非精确child行明确拒绝 NONEXACT_CHILD_NOT_REGISTERED；不把区间中点当真值。

## 4. 原等待反例与无折扣对照

统一P=1/2000。Stop值为g-P，等待值为
-P+gamma(g-2P)。g=-1、gamma=4/5时，

V_wait-V_stop=1-gamma-2 gamma P=249/1250>0.

物理质量、风险和信息不变；这只是原负零点与折扣的激励，不是质量改善。
gamma=1/rho=0（h=1/4）且同费用时，差为-2P=-1/1000。
把等待pre/post费用设为0而保留同一Stop费时，差为0。

两条gamma=1关系只在该有限、严格降rank图内成立，不推出无限循环Bellman唯一性。
所有图边都必须严格降低整数rank；Reset不增加Flow次数，也不消耗折扣因子。

## 5. 非负质量与Stop费用判据

对这份确定常数续程，本节R指quality-origin，W=R-c_stop。若R>=0，等待差满足

V_wait-W=-c_pre-gamma c_post-(1-gamma)W
       <=-c_pre-gamma c_post+(1-gamma)c_stop.

故margin=c_pre+gamma c_post-(1-gamma)c_stop>=0充分保证等待不优；
margin>0给严格劣势。本参考保留：

- R=0、pre=post=stop=P：差-1/1250；
- pre=P/5、post=0、stop=P：margin=0，差0；
- pre=post=0、stop=P：margin<0，差1/10000>0。

因此“质量非负”单独不够。判据未通过也不在一般模型中证明等待改善；
本第三例另外有精确正差。对负质量基准例，程序不会错误应用非负质量前提。

## 6. 域内补偿与域外拒绝

一般有限own递推：

Stop: R-C_origin-c_stop；
Reset: V_child-c_reset；
Flow: -c_pre+gamma G+(p,V_child-c_post)。

把每个终端g加常数s，并把每个Flow pre费用改为c_pre-(1-gamma)s，
Reset/post/Stop/setup费用不变，有限rank归纳给每个节点值和root值都加s。
现金平移性质来自风险目标的概率归一，含风险行也成立。

固定mixed图含非零pre/post/Stop/reset/setup，s=1/4000时
pre由1/2000变为9/20000，仍在非负费域。程序保存原图、完整新图、每节点两端差和root差。
gamma=1时取s=3/4，pre无需改变，同样逐节点平移。

变异N04取s=1，产生负pre费，明确拒绝
COMPENSATION_OUTSIDE_NONNEGATIVE_DOMAIN。拒绝的是本非负费用schema的域外输入；
代数补偿恒等式本身在允许有符号费的另一个模型中仍可成立。
不得把这项拒绝写成“数学恒等式错误”。

## 7. 可转移性的失败边界

ready例：当前与未来raw均0、动作名称/费用相同，ready由false变true；
同一未来动作的终端质量从0变1，等待费1/4、gamma=1、beta=0。
直接值0，等待值3/4。完整终端支配条件失败，记录
TRANSFER_TERMINAL_DOMINANCE，而不是误判付费等待必劣。

信息例：隐藏公平bit，两个预先可选动作的收益分别为(1,0)、(0,1)。
当前最优预承诺均值1/2；观察bit后选择匹配动作得1，扣等待费1/4后为3/4。
当前信息不可测的转移映射被拒绝 TRANSFER_NOT_ADAPTED。

这里的certificate只表达这两个有限字面证人的条件，不是任意策略可转移性的算法。
一般支配定理仍需完整条件续程树的同law/风险参数/信息结构、动作可行性、
终端质量不降与未来逐项费用不升；同动作标签不能替代这些条件。

## 8. beta=0的完整费用分解

mixed图根在两个分支间取p=(1/4,3/4)；第二分支先付Reset费，再走第二个Flow。
终端p为(1/4,1/4,1/2)，Flow次数分布为P(N=1)=1/4、P(N=2)=3/4。
每条路径保存概率、完整节点route、N、gamma^N、R、origin以及逐项费用：

- setup和根pre在指数0；
- Flow post在该次Flow之后的指数；
- Reset费用在当前指数，Reset本身不加N；
- Stop费用在终止指数。

setup在每条完整路径出现一次，由路径概率和1保证外部期望只收一次。
逐层线性期望给
J0=E[gamma^N R]-E[gamma^N C_origin]-E[discounted fees]。

登记mixed图的精确手算量是：
E[R]=3/4，E[gamma^N R]=49/100，E[gamma^N]=17/25，
E[N]=7/4，未折扣费=43P/4，折扣费=222P/25，
J0=-4861/25000。它们不是由运行获得的actual；代码从完整原路径算出并由reader逐项核。

另一个单独有限例保留old N=1、new P(N=0)=9/20/P(N=2)=11/20。
平均N由1升至11/10，但折扣矩由4/5升至401/500。
因此不能用平均N替代E[gamma^N]。

## 9. beta>0两层风险局部累积

使用同gamma=4/5、h=1/4、beta=1/2和非零全部费用。
孩子a的两终端R=(0,3/4)，孩子b为常数R=41/32。
这只是新有限算术输入，不继承原Q4质量盒。
每个Flow pre/post和每个Stop费均P，root另收setup=2P。

孩子a和root的C=9/64，sqrt(h(h+C))=5/16，局部
delta=E_p[Y_beta]-G+(p,Y_beta)=1/32；常数孩子b的delta=0。
各孩子风险差Da=1/40、Db=0，root风险溢价为

D_root=gamma[(Da+Db)/2+1/32]
      =gamma/32+gamma^2(1/2)(1/32)=7/200.

完整恒等式来自
D_flow=gamma sum p_i D_i+gamma delta_flow，
D_reset=D_child，D_stop=0。
费用两边按同位置相消，setup也相消。每个节点的D、delta、nominal continuation和rhs都保存。

原名义根值53/100-(147/25)P，风险根值99/200-(147/25)P。
风险行root的q=(23/40,17/40)，若错误用q累计孩子风险差，会得73/2000，
不等于7/200。该反例在输入和输出中明确保留；N10将其冒充正确premium并须拒绝。
局部delta恒等式使用实际风险孩子值，不是另算名义孩子上的风险惩罚。

## 10. 独立核验与固定计数

producer使用原始矩与isqrt；verify_saved只使用pairwise方差、原节点关系、
完整路径逐项费用、端点平方及Q96相邻条件。它不导入exact_math/construct_cases，不构根。
所有正例以及16个变异都保全完整case输入和完整输出，负例另保留唯一修改路径、old/new、
注册拒绝码和实际捕获的拒绝码。只改摘要或只删文件不能获得通过。

固定正例构造：14 case；13次graph_value；54个node rows；23次risk_row
（含常数和beta0行）；27条完整名义路径；3次sqrt_box。
这些是命名入口/保存对象的计数，不是全部Python/Fraction函数调用数。
每个角色验证14正例+16负例=30次verify_case；不宣称全局累计断言数。
风险准则、source或资源失败不会被归类为某个已注册数学负例。

代码限制每图8节点、8边、8路径，每路径最多8个费用事件；
注册图实际最大6节点/5边/3路径。本包不调用项目模型、HIA、梯度、训练或未登记的根求解器。

## 11. 字节、工作与失败边界

单个保存record最多128KiB；14条CASES和16条NEGATIVES分别最多1.75MiB和2MiB。
成功producer11文件，失败prefix另1个；16个名字槽和每角色8MiB不可退款逻辑写帽。
按注册行数，14×128KiB+16×128KiB+10×128KiB其他/失败记录合计5MiB<8MiB。
即使只按两个stream各2MiB的独立文件帽计算，合计也只是5.25MiB<8MiB。
fresh reader成功8文件、失败另1个，不重拷所有producer正文；两原目录必须一并保全。

注册有理输出的最大位长保守取104bit，非平方例的Q96分母和倒数端点也在此界内；
256bit有理检查和80字符规范分数字符串门额外拒绝域外数据。输入原件<64KiB。
另用独立的纯结构元数据脚本列出14种case和16种完整变异的JSON形状；每个标量
（包括原本更短的整数、bool、null）都替换成80字符ASCII字符串，每个风险行一律
采用更大的非null根对象，保持所有实际键、容器和数组长度。该结构上界的最大序列化
长度为56052 B<131072 B，完整30行容量表在交付STATIC_METADATA.json。此脚本不导入
候选、不算Fraction/根/效用，只枚举固定schema。实际序列化仍逐条强制检查，不能截断或扩帽。

每角色work10s、close至多5s、absolute15s；CPU10/15s、AS128MiB、
FSIZE4MiB、NOFILE64、一个已有CPU、nice>=15。每次写把累计bytes、全部名字和各名长度
作为单一tuple在open/write前发布；即使只写出部分正文，失败也不退款。所有新文件显式0600。
信号和普通异常都先arm同一个绝对关闭钟；不会在异常路径重开新的预算。
入口在初始化之前持有唯一Clock和Capture对象；输出目录已经创建但构造尚未返回时，
异常仍可沿同一对象保存FAILURE_PREFIX。工作闹钟从原started取剩余时间；close反复调用
只取已有截止、started+15和本次进入+5的最小值。已设关闭handler后再来信号会硬退出。
逐文件/逐行fsync后同步输出目录，新目录同步其父目录；成功收尾再次同步输出目录。
已fsync JSONL前缀保留；部分最后一行/缺INDEX/缺RECEIPT不属于完整成功。
这些帽不是完成保证；到期/超帽允许失败。信号时效依赖操作系统，不承诺不可捕获杀死、
断电或I/O失效后仍可新写失败文件；没有新写成功的部分不冒称已保全。

normal的外部timeout为20秒TERM再2秒KILL。它限制Python分支，不证明整个tee或工具服务
在22秒内必然返回。root负责外部真实请求/exit/full stdout/stderr与最终完整归档。
Clock的10秒工作计时从标准库加载与argv解析之后的唯一started开始；外部timeout覆盖这些启动工作。
本包只在实际执行后打印passed；本次作者未import或调用候选、未运行数学、未H/Git。

## 12. 父合同与本阶段的精确边界

INPUT_CONTRACT.json把全部14个字面输入和16个拒绝例接回固定文件pin；它不省略原始输入。
PARENT_STAGE1_CONTRACT.original.json同时包含未来13参数点/物理own-policy后继的要求。
本包只完成其中minimal_semantics_stage：没有theta优化、真实encoder、候选接受或参数梯度。
固定经验law是显式输入，两个transfer例只是否定一般转移前提的证人。非负费用仍是输入门。
future reader复用同一已复制source目录，producer结束后不得更改其文件/mtime/ctime/inode；
source前后相等以及root明确绑定的INDEX/RECEIPT共同识别这次保存实验，不能继承旧actual。
根的外部真实normal、stdout/stderr与exit仍须独立保存；本小reader不将自身receipt当作外部执行证明。

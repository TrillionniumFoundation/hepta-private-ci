# H36 权重终值族 V1：实现前接口、位宽与共享账表

状态：SOURCE_ONLY 的首份实现合同。它落实已接受设计 af014dc7de1dad3f44fac1ae1fc6a2bec664d321 / ROOT532a6cd97c61f5f98558bf67e9ccbc6c89c46243；没有真实银行、owner 接入、AST、导入、测试或科学执行。
三个入口分别是 prepare_recorded_family、evaluate_point、有限 cover_state 更新。没有 runner、无新 Work、无 provider、无 dispatch。
原 source129 / source96 / 原实际均不改。完整旧 source129 为 f81fa6baca4288e7707be115bb09089b935d0cda。

## 1. 严格输入和身份

准备输入为一个有界 canonical ASCII binding 原字、其预期 SHA256、以及1..4份原 canonical QualityEvidence bytes；每份<=131072B。binding<=16384B。
只接受精确 bytes/tuple/int/bool/str 类型；bool不代替整数。质量内容沿原 read_evidence 全部验证，包括两个F32轴、所有元素、实际保存的loss字段和原声明票据形状。
每个分量都是完整 I/S output tuple；全部 target 原字、valid_count和目标树摘要必须相同。模型/来源可不同，但每份完整原 scope/参数/ticket/cost字节保留。
binding冻结：新版本、明确evidence_kind、family_id、原source129 generation、调用者的source generation、owner run/snapshot/epoch/revision、预算/目标/law/费用/基图声明摘要、当前slot/progress/tail、完整member ids/SHA、paid mask和epsilon。
evidence_kind只能为 PROVIDED_RECORDS_UNAUTHENTICATED 或 SYNTHETIC_ORDINARY；两者均不证明原件的外部真实性，结果永远不提供owner/dispatch许可。后者仅允许明确的单元验证语境。
必须逐件比较预期member SHA与实际原字。来源声明可验证格式和内部绑定，不能以一个SHA或PreparedFamily标志证明真实模型/owner执行。
准备结果的构造器不公开；只由全准入流程创建，绑定同一个Work对象与有限原件日志，不接受外部Gram或已准备缓存。它不是权限凭证。
完整真实生命周期仍缺版本化owner/生产银行准入。本包没有可以因“prepared=True”而调用旧控制器的路径。

权重使用tuple[Fraction]，每项numerator/denominator<=128bit，先逐项位宽门再算LCM；共同分母Q<=128bit，sum恰1且每项非负。
保留全部K坐标：unpaid必须为0；paid可以为0但不能删除；paid非空。epsilon为规范非负Fraction（每项<=512bit）且epsilon<=1/|F|；paid权重>=epsilon。
slot为0..35；progress四轴原界内；原完整success图和同一真实剩余n=36-slot。TAIL可有sum(progress)<slot，未TAIL要求相等。
fixed profile沿原P256字：Delta1、rho/4=lambda精确binary64、beta0.1字、M4、fee cap1/32。费用只用原报价和原精确rho计算；没有新模型/预处理成本免费入原物理账的声明。

## 2. 可运行的纯整数数学层

prepare以原F32字精确2^149缩放；不使用浮点解码，不调用模型。各模态target与分量output完整保存。
从相同目标构造signed Gram。image分母D_I=784*2^298；speech D_S=4*n*2^298<=2^312。
每个Gram分子绝对值<=D_m。保留负交叉项；不能把仅有两个scalar loss的旧记录当K分量交叉信息。
完整topology由原四轴进度和原ndu_legal_actions生成，37层、2478节点、7844服务边、2415个非末TAIL，固定成功模型；不借旧graph/owner原字校验来认证新终值。
holding drop用原P256精确rho作ceil和原256 margin，纯整数等于旧Fraction.from_float(rho)定义。保留所有WAIT槽、原报价与非负fee gate。
原固定偏好仍为0.3/0.4。各点完整raw terminal是原completion/cleanup再加两项质量损失；text/video不新增质量语义。

每点先完整权重准入，然后两次整数二次型、四个I/S完成掩码。仅汇总完整质量费用后一次ceil；原整数D0无需再次舍入。
各点生成新namespace整图，使用原numeric.sweep的仿射P256包络。该内部函数只供已准入数值图；不调用旧evaluate_graph/controller/owner。
全图政策版本绑定新family/point/graph摘要。保存全部节点/所有合法动作原区间与完整选中政策，另保存当前真实剩余槽路径。
末返回前保留provisional和原Work；异常/晚deadline保存原对象与traceback，未标returned。该数学政策仍不是实际owner准入或一般真实最优性证明。

## 3. 位宽门

* F32差量<=151bit，元素乘积<=302bit；Gram累计规范分子/分母<=313bit。
* Q<2^128、W_i>=0、sumW_i=Q；任意二次型部分和绝对值<=Q^2 D_m<2^568。
* 用同一Q^2与D_I D_S，不分别进行任意Fraction加乘：完整raw分子/分母及未约分计算<1024bit；P256转换<1280bit。新私有配方硬门2048bit。
* epsilon比较<=640bit，不放宽旧权重128bit共同分母。
* cover端点各Fraction<=512bit，逐坐标distance denominator<=640bit，四坐标radius denominator<=2560bit；全部比较和未约分累加先受4096bit门。
* 原P256 C^n上端P_hi<=2^256。统一使用一次1/T偏差：
  U_raw=min(0,u_tick.hi+ceil(P_hi*(7*T*r_num+10*r_den)/(10*T*r_den)))。
  最大乘法<2864bit；最终P256上端使用整数，不凭float估计C或半径。
* 不接受caller给定C^n、Lipschitz或点upper。它们分别来自本次原table、固定已证L_F=7/10及本次完整求值。
* 所有中间门是拒绝，不能截断、clip反序gap或自动扩大原4096门。

## 4. 同一Work与原件

使用原 inherited_work.Work及其100000000上限、绝对deadline和persistent expired。所有public操作保留原Work身份；不在任何入口new Work/reset/退款。
每次public边界沿原entry验证和snapshot，预留65536；新Meter每个step先check/take，再调用，保存返回值后再check。有限闭集kind和步数门，原numeric完整原语计数独立保留。
各部分都是真正future源码里的charge路径，不把原物理MAC/神经费或CPU解释为逻辑单位。
输入原字、准备结果、点返回以及cover状态先保存在caller trace和有限内存日志；没有文件IO或隐式外部存储。
每件canonical编码先按其硬cap预留，再按实际原字bytes预留hash。待保存原字先进入pending_original，晚失败不会把它替换成空文件。
完整原异常对象/traceback保留；不捕获后假成功。异常日志的外部序列化容量与任意异常字符串/整个Python heap不在本包字节界内。

### 分阶段保守逻辑账

| 阶段 | 上界/实际计费约束 |
| --- | --- |
| 每个public entry | 65536；原snapshot/检查仍真实执行 |
| 每个quality重核与解析 | 4*len(raw)+32768额外预留，另原read_evidence真实4885单位 |
| quality原字hash | len(raw)，每份<=131072 |
| binding编码/hash | 各<=16384 |
| 全量Gram | 4880个dimension step，每步128；每步最多5次F32解码、4差量、10乘积/累计及固定域门 |
| 进度枚举/排序 | 固定2673候选，65536预留；完整2478校验 |
| topology row | 每行2048预留，涵盖原legal/有限quote/cumulative与全部<=4边；费用向P256转化另外按原8/项计费 |
| prepared完整记录 | encode上限1MiB+actual hash<=1MiB |
| 每点weights/quad/masks | 每坐标64、每矩阵项16、每完成掩码256及有限边界预留；无额外候选点 |
| 每点terminal conversion | 原rational8/节点+本地提交32/节点 |
| 原full numeric sweep | 原完整3,131,560上界；按原函数实际step/primitive计费，不直接扣合计 |
| 当前TAIL与版本 | 原84+1024及有限字段门 |
| 完整剩余路径 | 最多36槽，每槽2048含原legal与原子价格比较 |
| 每点terminal record | encode<=262144 + actual hash<=262144 |
| 每点完整numeric record | encode<=12MiB + actual hash<=12MiB |
| 每点result/path | encode<=65536 + actual hash<=65536 |
| 单次cover变更 | 原entry+有限轴/单元门+encode<=131072+actual hash<=131072；设计总界393216 |
| 所有末return | 单列128并保存provisional后check |

上述式给出prepare<12M、单完整point<31M的保守设计界；最终源码账表须逐步重核而不把本句当已测量。
最多4个point attempts（含失败）、32个terminal cells、31次split、64个cover更新。它们是形状帽，**不保证4点+64更新能在100M完成**。
预算/期限先到即原样失败；保留先前已经返回的cover状态、完整原件和所有未处理单元upper；没有自动重试或降成本。

### 原字容量

准备最多6件：binding<=16384，4份quality<=524288，prepared<=1MiB。
每point最多3件：terminal<=262144、numeric<=12MiB、result<=65536；最多4 attempts，不复用名字覆盖旧失败。
每cover更新最多1件<=131072，最多64次。全预定字节上界<64MiB，件数<=82<128；全局日志硬门64MiB/128件。
pending记录最多本次单件硬cap。所有已生成预定记录（包括失败attempt）仍属于上述有限集合。输入引用/数值Python对象不冒称由原字cap完全覆盖。
单个numeric记录按真实7844+2415 actions与2478 nodes计，不用虚假的5*2478代替实际边计数；保存所有fee/raw lower/raw upper/value端点、child版本与政策原字。
新的64MiB是此纯算术输出日志的显式上界，不是改变旧source129的32MiB或真实owner物理存储额度；真实在线owner可行性仍未知。

## 5. 有界cover原语

初始单元覆盖整个固定paid epsilon-simplex；未处理upper为0。每次sample内部实际调用同一family evaluate_point；不接受caller点值/伪造prepared或任意external cache。
每个lower必须绑定本次同一w与完整政策。raw lower直接使用tick lower；upper只加一份Cn/T和Cn*(7/10)*radius。
精确二分把父closed box替为两个闭子box；先构造/保留孩子和继承upper，再完成新不可变状态。父记录归档，不丢失覆盖。
prune只改变状态标签，仍把其upper加入全局max；预算终止/未sample单元也保留upper。上下界反序直接拒绝。
family/budget/epoch/source不相等的点不能混用。行政恢复或物理资源改变是新问题，不继承旧lower有效性的声明。
最终finite gap仅对同一固定成功graph/fee/raw family/paid face。不是跨所有面、动态w_t、全部神经参数或真实自然law的最优性。

## 6. 原普通测试计划

仅固定低层合成字节/整数/小辅助图作为算术单元验证，源码中显式SYNTHETIC_ORDINARY；不生成生产银行或替身controller。
覆盖：交叉Gram不可由scalar loss代替；signed cross term；一次ceil而非逐项ceil；paid-zero与unpaid/epsilon；宽共同分母/NaN字/不同target拒绝；实际WAIT槽；同点完整policy；split/pruned/unprocessed上界；同Work预算和最后返回后取消前缀。
实际方法/调用账将随测试源码冻结，后续Runtime唯一执行。本合同不增加既有任何actual用例或修改旧实验。

# 原379约束的 F32/F64 原字 → u2432 接口与证明

## 状态、范围与来源

这是新增的 source-only 数学/原生作者包。没有调用作者、生成新 Core、导入执行参考、读取私有数组、计算新样本、调用 SDK/VM/native 或修改任何 checkpoint。旧 Guard48 的 48 例、96 VM + 96 native 资格及保存件审计保持独立；它们不证明本包38-limb程序或实际379行已获资格。

固定 Hepta 329f2fa161091262ae6f24bff91256a66047e4f5 的 Core v9、borrowed bytes、普通 direct-linux-x86_64 路线不变。原 NDU Core blob84a2081b01a2148afb46fb0fbed3aa7e59961653 的前9函数是来源。zero_words/get32/put32原字继承；另外6函数只改名称、内部被调函数名和唯一38/76循环界。必须由未来生成阶段逐对象验证这些差异；本次只写作者，没有生成对象。

数学对应原 primary12_algebra.py blob4e4436e3fc6d43cd90cf13d5e58c44da827592e9：
12个 a_nonnegative，1个 original_parent_budget，354个原 protected 行，12个 finite_halfword_max。另参考原 finite_repair.py blobba8bea0e63cf6220ff8f4044d3e39e2a181803fb 的F32字段/原379语义；不调用它的搜索或修复逻辑。新程序没有目标函数选优。

## 1. 为什么不直接复用u512，为什么不需要任意8192位LCM

旧u512入口要求所有非零乘积及margin落在2^-432网格，且限制权重/margin/RMS幅度。这些限制不是“保存输入必然合格”的事实。原TINY=196/2^1074也不能在扩域后继续替换成整数阈值1。

原通用repair允许32768位有理输入，用LCM<=8192位、幅度2^192、行8704位护栏。那是任意受检有理行的安全上限，不是本固定物理来源必须使用的最小宽度。新路径保留原F64特征/RMS/margin字和F32权重字，直接利用IEEE格点；不把宿主先算好的P/Q或行答案当原生输入。

对任意有限F32字：
w=(-1)^s n 2^(q-149)，subnormal时n=fraction、q=0；normal时n=2^23+fraction、q=exponent-1。
因此n<2^24，0<=q<=253，|w|<2^128。对有限F64：
x=(-1)^s m 2^(r-1074)，m<2^53，0<=r<=2045，|x|<2^1024。
两个零符号只在内部整数表示中视为同值，原字从不改写。

取K=1223=149+1074。每一个F64×F32乘积以及F64 margin均在2^-K格上；没有浮点乘加、下溢或四舍五入。F64 margin在此格上的整数是m<< (r+149)。TINY的整数项是196*D*2^149，其中D=2^53-99；它严格正且精确，绝不是0或1。

## 2. 固定原保护：完整精确等价，而非舍入充分证书

固定某原行的sign s∈{-1,+1}、原48维h、原margin mu>=0。令
I=Σ h_j(w1_j-w0_j)，V=Σ |h_j|(|w0_j|+|w1_j|)。
保持原条件
sI - mu - (99/D)V - 196/2^1074 >= 0。

将96个有符号项s*h_j*w1_j与-s*h_j*w0_j在2^K格上分成非负整数P、Q，于是2^K*sI=P-Q，2^K*V=P+Q。记M=2^K*mu。条件严格等价于：
D*P >= D*(Q+M) + 99*(P+Q) + 196*D*2^149。

这是包含原TINY的精确决定，负/零计算余量、近零净和均没有容差或事后特殊分支。净和恰好0而TINY>0时不能通过。返回0只表示计算完整，最终pass仍可以0。

原特征界在F64原字上是abs-word<=0x3ff000000000232f，即exponent<1023，或exponent=1023且fraction<=9007。这与原1+2/10^12的F64可接受词集合一致；9007<2^53/10^12<9008。后24个q须数值非负，NaN/inf拒绝。mu是非负有限F64，RMS另须严格正有限F64。原协议不要求q和为1，本包也不加这个前提。

## 3. 2432位闭包

在原|h|<2且有限F32权重下，V<96*2^129<2^136。因此P,Q,P+Q在K格上均<2^1359。
M<2^(K+1024)=2^2247，Q+M<2^2248。D<2^53：
D*(Q+M)<2^2301，99*(P+Q)<2^1366，196*D*2^149<2^210。
故比较右侧及其按代码顺序的所有非负部分和<2^2302；左侧<2^1412。

原父预算对居中两行是
C=Σ R_j |(w1_j-w0_j)-(p1_j-p0_j)|
 =2Σ R_j |w1_j-p1_j|。
这里parent是原父字节，不能重基线成current。|w1-p1|<2^129，R<2^1024，每列<2^1154，48列总<2^1160。故2^K*C<2^2383，预算阈值4*2^K<2^1226。38个u64 limb有2432位，严格覆盖上述全部部分积、部分和及比较值。

解码中n/m始终u64可容纳。先构造至多77位尾数乘积、再位移；parent差先在2^-149格上形成至多278位绝对整数，再乘RMS尾数及2、再移r位。中间值不超过各最终非负项上界。没有把经过相消后的净值界错误套到绝对累加器上。

上述宽度来自固定来源公式和IEEE有限类型的解析界，不是实际数组位宽扫描结果。真正原件是否匹配这些来源、是否含非有限值、是否保持模板，要由下一独立输入绑定/资格任务检查；当前actual_input_qualified=false。

## 4. 与原379行逐项相等的条件

当前字段和candidate都必须有两行精确居中、12个paired posterior模式：
[-x,+x; +x,-x]，x>=0。a_k=2*x_k。所有96词有限；parent亦精确居中，parent后24列数值0。candidate旧24列的两行48原词必须与冻结current逐bit相同，包括负零；不要求parent旧48词等于current，因此已有old_cost完整保留。

在这些条件下：
1. 12个a_k>=0由模式成立，12个a_k<=2*maxFiniteF32由原finite词成立。
2. 354行的old b、old magnitude不变；posterior部分分别a_k(h_even-h_odd)、a_k(h_even+h_odd)。因此第2节原48维式严格等于原12维constant+coefficients·a。
3. 原父预算恰等于old_cost+Σ(R_even+R_odd)*a，既没有漏掉原父old24差，也没有把两行重复收费。
4. logical原顺序是12 nonnegative、budget、354 protected、12 finite。输出原生记录顺序是354 protected再budget；公共映射文件明确这两种顺序，不能按记录位置错接原行名。

packet_original379.py 独立重建并逐项比对全部原379个name/origin/constant/12 coefficients、a0/cost/hessian/old_cost和old48 bit表；354个原row_id/original_index/role/sign/required与原F64词逐项绑定。它不接受already_safe、可行布尔、P/Q或参考答案。该宿主步骤是新的精确有理计算，必须单独计费；它不能用自己的成功证明原件来源，必须另有Root真实字节准入。

raw F64特征/margin/RMS须从原已保存数据字节或冻结无损解码路径取得，并与原有理字段精确相等。当前包没有声称已完成这项私有输入提取；若只有舍入后的替代值或缺少来源，就拒绝，不四舍五入到新域。same12通用有理求解器的其他任意行、22-relax新臂、任意4096位有理输入、其他budget均未覆盖。

## 5. 新多limb算术与ISA

原加减以u64 wrap加减并显式检测进位/借位，返回3禁止消费溢出结果；38-limb循环的归纳和原8-limb相同。原mul_u64按base2^32逐digit，76次；尾数和D等实际因子<2^53，其低/高32部分乘积与分段进位都在u64内。最后非零carry拒绝。代码没有128位opcode。

新shl2432把shift分为whole=floor(shift/32)与bits∈[0,31]。原digit<2^32，digit<<bits<2^63，实际右移32-bits∈[1,32]。低/高digit写入单独清零register10；相邻贡献占不相交bit位，可OR合并。任何非零低/高digit落在[0,75]之外立即返回3，绝不截掉高位。只有完整循环后复制回source register。内部调用者只使用不与register10重叠的固定register3..7，最大shift2298；这不是任意地址的公共移位API。

所有动态buffer偏移、循环计数都来自固定大小或上述有限索引，并使用checked usize算术。实际新Core的类型/CFG/借用/ISA/refinement仍须正常工具确认。本包没有生成或验证新Core，也不能把旧512位模块的实际编译资格移给38-limb新模块。

## 6. 缓冲与返回合同

唯一公开业务入口guard379_field_u2432_v1(readbuf,mutbuf)->u32。
输入148864B：64B header；candidate/current/original-parent各384B；RMS384B；354个416B原行记录。
输出231296B：128B header、至4096的scratch区、355个640B比较记录。每记录保存ordinal、status、pass、kind、左/右各304B完整整数。成功最后把所有scratch清零，留下可独立逐字比较的确定输出。

shape/header错误返回1，发生在任何写入前。域/结构不支持返回2；算术溢出返回3。其余trap/ABI错误同样不是成功。非零Core返回、ABI状态非零或外部未知必须整块discard；已经写出的诊断prefix不能当部分379接受。返回0且completed=1只说明完整计算；只有math_pass=1才表示该输入对这份精确379合同全过。程序遇到数学false仍完成所有354行，保留全部比较，不挑成功子集。

readbuf与mutbuf的物理不重叠、真实有效extent和独占输出由固定官方byte-ABI及真实buffer/lease建立；没有caller布尔替代。只写新输出，不写任何输入、resident参数或checkpoint。当前reference返回完整expected bytes，不等于raw native输出保管；标准Session evaluate首先给观测/hash，必须区分对象/hash与原生真实输出字节。

## 7. 原始F64消费者和权重owner边界

本程序判定原guard所表达的精确数学条件；不能单凭它新增actual NumPy/Torch/backend资格、全ACT排除、NDU或金融收益声称。原gamma99/TINY对实际消费者的误差前提仍在原合同中。真实原379的行来源和labels/roles均冻结，不移动22个锁错点，也不新读heldout。

如未来用于事务，必须先对同一candidate/current/original-parent完整输入建立不可变绑定，读取真实输出，核owner typed head/epoch/generation/CAS，再沿原stage/inverse/AlwaysRestore。保存的早期pass不得跨新字段、换RMS或换current缓存复用；唯一允许的缓存键包括全部原输入原字SHA、Core/环境/契约身份和真实任务身份。当前包没有事务派发、lease acquire、adopt或production开关。

## 8. 成本与下一门

每字段原生逻辑项379，其中保护354、原父预算1、结构界24。完整运行仍逐行保存355个宽比较；输入数学false也完成全部保护。native路径解码/乘加并非零计算。

源码保守上界：每保护行最多98次set、100次mul_u64、98次shl、4次显式copy、100次add、1次cmp，另48列及一次456-word寄存器清零。计入各函数循环后为30714个循环体/行。父预算上界40898个循环体，355次保存比较26980个copy-loop体，全输出清零28912次及最后scratch496次，field结构60次、外层row355次；合计不超过10970457个这些有界循环体/完整字段。这不是Core动态op总数或实测wall/CPU，straight-line分支/解码/调用仍另计。生成后必须计数真实Core并检查官方VM/native预算，不能从该界承诺原分钟级门一定完成。

计划普通Session.evaluate(built,built)将同artifact用于两角色。如果新workload只有两份固定字段，则2个实际case×2角色=4 VM case调用+4 native case调用、2 VM batches+2 native batches；一个subject emit和encoding复编译共2compiler。边界qualification、host packet algebra、独立reference、输入提取及任何实际buffer读回另立计数，不塞进这4+4。采用Core/workload正式source.kind=path，不超inline65536，不改artifact_roots、profile或原SDK。

这些是未准入计划。先审author/证明/ABI，再Root授权一次生成，独读生成Core及38/76派生；再冻结实际环境和有限边界资格；实际354行+两字段的domain绑定完成后才产生明确有界科学请求。若现有profile/fuel/时间不足，保留阻断并另审明确资源，不默增预算、不偷偷去掉baseline VM或减少原行。

## 9. 固定边界资格与原父旧块不同的正例

计划为18个整字段例加3个helper溢出例，合计21。整字段10个完整返回（3全379通过、7数学拒绝）、6不支持丢弃、2格式拒绝且原输出不变。原父旧块不同正例固定current/candidate在old列0为[-1,+1]、parent为0、RMS为1、保护h0=1：精确原父成本为2，不能重基线成0，全部保护和预算通过。它覆盖finite162多余parent相等门暴露的合同差异，不代替实际原父输入核查。

三helper例为(2^2432−1)*2、(2^2432−1)+1、2^2431左移1，均预期返回3。第一例低2432位为2^2432−2，终carry1；第二例目的全0、源1不变，终carry1；第三例仅最后digit有高位落到index76，在写入前拒绝，原source和全零scratch均不变。返回3的内容都不得作为有效数学结果消费。

固定官方hia_byte_abi.py blob1c5e935b9544f824b1f589c36d34c8bf8a3aadce支持borrowed buffer加scalar参数。三个helper仅在独立资格workload中以固定extent/地址启用；实际379业务workload只启用field入口。计划同artifact两角色产生42VM+42native、2compiler，和之后实际两字段4VM+4native分账。所有fixture尚未物化，参考和Core调用均0。

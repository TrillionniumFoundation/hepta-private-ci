# 有限 N2 严格值薄层：独立全文源码与数学审阅

## 结论

**ADMIT_SOURCE_ONLY_CONDITIONAL_STRICT_VALUE_LIBRARY**。固定 MF `f3148b9cc90bdf1369cf4383bfbe1637d0dd7cea56e53c495b7b59420562e773` 的10个活跃Python模块（1025行）与 PROOF/STATIC_RESOURCE/输入映射/调用合同已完整阅读。所声明输入域、精确数字语义和caller前提内，未发现确定的包含性、费用接线或固定计数阻断；不要求改作者冻结源。

独立元数据核对45 payload、46 ZIP成员的完整原字/SHA/CRC/EOF，28个含来源的Python文件仅AST/compile、0warning。三个cf764算术模块确实只改相对import，非import AST与原件相同；7个原cf764源码成员、10份当前GC来源逐字匹配各自原MF。所有核查均未导入候选模块或调用 exp/log/cubic/evaluate/compare/模型/native/H。

本结论不是实际数值资格、区间精度或运行资源通过。库没有独立normal/保存sink/绝对截止实现，真实来源适配和首次数学执行仍由根另立外层。

## 1. 数学对象与来源边界

本库包围的是**保存数据定义的实数表达式**。有限binary64词按完整little-endian位模式精确解码；Fraction按规范约分分子/分母保存。不是把原浮点网络、native或codec当成实数程序重演。输入明确拒绝JSON浮点、非有限word、未知/重复字段、错序支持、域外费/系数。

`literal5`把每节点保存的五标量当叶子，不能声称重新认证其内层浮点terminal CE。`law5`才用每节点完整2/94条logit和五质量表重建内层归一CE。`original_hard_fractions`与`retained_numeric_atoms`不能跨语义比较；94表必须有1692个实际outcome来源，不可从原joint标量、尾界或未生成字符补齐四H。

`contract.admit`核数字结构与引用格式，不验证哈希指向的真实对象或评分来源。实际caller须独立核source/producer normal/完整reader/owner/状态/支持/target release、原硬评分与mean-min joint关系、全部费用映射。输入里存在合法64hex不是实际来源证据；作者文稿已明确该分工。

## 2. Q192基础算术与exp/log

`I(lo,hi)`表示[lo/S,hi/S]，S=2^192。加减端点、四角乘积、正分母四角除法均以整数floor/ceil向外舍入。每一步有固定端点/整数bit门；非法或空的证明范围交由I构造拒绝，不会盲clip造通过。

原exp点核先缩放t=|x|/64≤1，正Taylor保留0..128项；第一遗漏项为129阶，其后比值≤1/130，故尾和≤term129·130/129。代码使用遗漏项区间上端和向上整数除法，覆盖每步舍入累计；六次正区间平方恢复exp(|x|)，负数取正倒数。区间exp只在两端调用，利用exp严格单调性。

宽负指数先把[-1024,0]向外除64，交给原exp，再作六次正区间平方；每个平方都重新向外取整。与[0,1]相交合法，不能凭真exp>0人为把零下界抬正。LSE选择所有参数区间hi的最大值作一个精确共同anchor，所包围的任何实参数都可用该常数平移；即使anchor不等于某个真最大值也不破坏恒等式。

log按2进制归一m，再用t=(m−1)/(m+1)的正atanh级数。128项后的余量为2*t^257/[257*(1−t²)]的上界；幂、分母界和尾向上舍入覆盖所有中间截断。ln2以t=1/3同源求一次；k负时scale交换上下端。原域[2^-128,2^128]逐点检查，无法建立正下界时拒绝。没有依赖libm/Decimal误差猜测。

Word→实数与a的derived RN64都用整数算法。a只会落在[1,2]；round-even在精确余数半分情形按偶数处理。负零作为实数0不另有数学值；此语义不提供IEEE有符号零全图等价结论。

## 3. raw/normalized CE与C0

两次LSE分别为N=LSE(ell−4v)、D=LSE(ell)。源码返回raw=−N/4、normalized=−(N−D)/4、mass_offset=−D/4，未丢anchor或把保存log词假定成精确归一。归一CE与输入区间min/max相交有实数依据；raw不能使用这一range。

C0的raw q/p各自精确解释后重新归一，H的保存event-log词另用，二者不互换。两点正律Cov(x,u)/Var(x)=Δu/Δx消去的是共同概率因子，不是强制covariance=1。相同terminal费先从两child扣除；mean与risk形成rhs，再解a*y+k*y³=rhs。

`exact_one_plus_rho`与`rn64_one_plus_rho`预先分列。后者的a词是整数RN-even推得，不冒称原producer额外捕获过该word；两者都不重演原有限浮点二分程序。rho、kappa须落Q192点网格，所以root使用严格点系数。

在本库域a≥1、k≥0，F_y≥1，待解标量方程全轴严格递增且满射。children∈[-1/4,1]、A≤1/4、risk∈[0,1]，rhs∈[-1/2,1]；[-2,2]包住根。每个rhs端点均先核精确多项式括号，再作194步整数二分，初宽4S=2^194，最后宽≤1格且再次核符号；组合两端根括包住整个rhs区间。

包含性不需要C0对每个child单调。这个新数字输入库允许比实际GC标准化Bernoulli域更宽的数据；一般负child偏导可能性不能写成当前已准入八个GC调用的观测事实。原GC参数/box/actual child正性门在真正来源处仍须保存。该库不据一般域给贪心Bellman或收缩结论。

## 4. 两行九terminal的接线

每行J：Stop先扣原static15；四paid动作的两child先扣同一terminal费，C0后扣current与dynamic_root；action CE后扣critic；最后context CE。源码没有重复将terminal费从inverse外扣第二次。

J_raw的action和context均raw；J_normalized的action和context均normalized，是另列参照而非原J更名。四H的event/action/context均normalized，不进C0、不扣cash。它们使用同一18节点数据，原行/支持次序未被重排。

每个运算保包含，有限DAG组合继续保包含；中间变量的相关性丢失只可能扩宽区间。compare检查同定义族、a规则、payoff语义、packet/context/support，并要求不同候选/输入身份。严格增只由trial.lo>before.hi推出，不增只由trial.hi≤before.lo推出；其它是不确定。compare没有自动4H floor、初始下限或adoption权限，也不改变已有B/三臂的F64接受规则。

## 5. 固定计数和保全界独立复核

单端点外层CE为2个J action、32个H event、8个H action、6个context，共48。其exp为252，8个C0的tanh²再用8次，合260。law5另加18×5=90 terminal CE；每个支持k用2k exp和2 log，所以exp=260+180k，log=96+180。由此literal/2/94分别260/620/17180 exp区间，96/276/276 log；8 cubic、2×194×8=3104个二分步骤，计数门与源码循环相符。

law5共有147个数学单元，各request/return；加input、两行汇总和result共298记录。literal多18个literal返回，共136。MAX_RECORDS=300为普通失败路径留出余量；没有把硬杀后的缺记录补成完整返回。

94类CE含188个wide-exp，每个4条primitive trace，共752；两log添6、两LSE添2、range交与CE添2，共762<1024。原点exp最多394个计数操作，wide-exp最多796；log区间保守800。最大组13,675,280个exp相关计数操作加220,800 log、3104二分和有限线性项，低于20,000,000硬门。此计数不是CPU指令或实测时长。

每个primitive有独立字节门，94类单元所列1,526,016B上界连同固定包装小于2MiB；原input4MiB、最多300记录/总320MiB均显式有界。retainer须流式，不可把全320MiB留内存后称同峰值。512MiB仅未来可审AS提案，未实际验证；没有继承旧25MiB归档或600秒运行资格。

## 6. 后续实际outer的具体必要条件

1. 每次evaluate和compare各创建从sequence0开始的Recorder。before、after、comparison必须有独立保存命名空间，或由caller明确映射不同stream到全局库存；不能在相同纯序号文件名上覆盖。
2. 320MiB是**一个端点评估**的记录门。两个端点、source/input/provenance、compare和ZIP开销须分别合计；不能将单端点门称为双端点完整预算。
3. guard每128个计数操作及粗边界协作检查，不能替代不可捕获绝对hard deadline。输入解析、JSON/SHA和sink属于外层资源；硬杀只保已真实ACK前缀。
4. primitive内部Trace在单元return/failure时才整体交sink，不能称每个内部整数步骤都已实时durable。普通异常尝试保留pending；存储失败或硬杀仍可能只剩此前单元。
5. full94尾界只在相同a定义、payoff/Fraction语义、原logit/event/fee及拓扑下接入。若选derived RN64 a、F64 payoff或literal terminal，需分别处理定义差异；big-endian字字符串转little-endian必须显式保留。

这些是库已有分工的具体化，不是要求扩大当前矩阵或修改冻结源。作者的实际输入、运行、normal、interval结果仍为null。本peer全程0数学函数/候选/reader/H调用。

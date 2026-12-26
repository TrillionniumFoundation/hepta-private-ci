# Natural400 全八行常数 image792 候选

## 新算法与原身份

本片是独立算法，不修补或改判单行QP负结果。原包7cce9c455f63bc64e4e7bd708c510a749b66722d、commit bc10ecf14031e4d0fd2524f1abcdef58061f2f58保持。根已报告其八个137均变89且CE下降；本准备不重跑。新运行恢复原47 C全部17块825327词和kernel，不从QP候选起步，不替换历史B。选中image mode1/offset792，即y8,x8,channel0；必须在全部八个原输入mask中为missing。

## 质量、枚举和词改动

D=3072·255²；行i原image质量q_i、原码u_i、目标y_i、费f_i均来自第一批真实生成及后置硬评分。候选c的q_i(c)=q_i−((c−y_i)²−(u_i−y_i)²)/D；四模态联合质量为和/8+最小值/2。不得改成missing分母、只用row0、以平均质量替代CE。

原字constant_image_proposal.py准入exact8、Fraction≤256bit及合法整数SSE。先评价incumbent，再顺序c=0..255，每次8实际exp、1实际fsum，moment=fsum/8。指数入口float(-4*exact_net)不假定与原objective浮点次序相同。选择保存moment最小、码小优先；原incumbent仍保留，不能因其更好跳过第二批。257评分/2056exp/257fsum只是F64提案，非理想实数argmin；证明单列CONSTANT_CODE_THEORY_ZH.md。原行不必属于常数子类。

仅16weight改正零、bias改实际值。内部c取math.atanh(2.0*c/255.0−1.0)，端点取−4/+4；atanh实际0或1次。沿原head/core make_owner与box±4，完整词比较只准17词改变。不改seal、不伪造旧Tree。实数可实现性不能替代真实codec：第二批完整static8/32payload，逐行验chosen c、未选hard坐标/其他模态payload、完整400state/readout，并把精确SSE预测与实际image/joint/fee/net比较。

## 接受及保全

必须全部不变量、全8命中与精确预测、实际CE−第一批CE>1e−12且CE≥固定B。门使用原F64字表示的有理数，不是整个IEEE图的区间保证。原C readout/payload/gross须逐字/精确相同，CE/NDU原字相等单列，另沿原1e−12与2e−12门。无逐行Pareto要求，全部回退样本及未选owner保留。码未命中或CE不升为正常accepted=false；过程/来源/保全失败禁止采用。

Meter保存257请求/返回、选择、bias、完整新owner及两批所有物理/输出/评分。EnumerationWork每个exp/fsum/atanh返回立即typed capture后才交给selector校验；finally保存原输入/实际返回及未完成primitive请求。不能把计划次数填作实际；首失败不重试。五个共享格式模块、Meter、4096bit Fraction门原字。

外层从保存257个F64 moment独立重验最小值/tie、primitive分组/计数及全8实际code/精确质量/CE门，不重新算exp/log、模型或codec。沿原SOURCE/ADMISSION/PROCESS/环境、完整manifest/ZIP逐成员SHA与EOF CRC、真实normal terminal门。内部passed不足以授权后续owner使用。

## 不扩资源和范围

原work180秒、child wait240、outer300、operator330秒；1CPU/4GiB、child AS3GiB、nice15、四线程1。raw512MiB、单frame<64MiB、science ZIP1GiB、outer ZIP2GiB、初始free4GiB。MAX_CAPTURES32768与frames200000不改，不借joint的65536。

正常16样本、64模态head例、64payload、192decode、32memory-admit、32targetpayload，static抽象总work240。条件评分exp16、原objective附加exp16另列，枚举2056/257和bias0或1实际计数。它不计所有内部数学库指令/NumPy tanh或全部flop；恢复/hash/I/O/CPU/wall/bytes仍保全。每行static费15/2000+1/1024+visible_samples/2²⁴，离线成本不抹为零。

仅已暴露train8；恢复器可不透明hash旧eval字节，但不恢复eval语义目标。0新foundation/dynamic/C0/QVI tick/VJP/确认集。没有query、泛化或全头全局最优声明。

## v2强制前置纯资格

根在v1静态物化后要求整合原字7项synthetic8资格。其520评分请求/517返回/3拒绝、3选择请求/2返回/1拒绝均真实计费；共4136 exp、517 fsum、0 atanh，独立3072图参考73728整数平方项。P01核SSE/mask/端点/min分支，P02核常数最优仍输incumbent，P03核相邻等矩低码，R01–R04核行数/bool码/非整数SSE/不完整表拒绝。全部原返回先保存后断言，失败停止整个新版本，尚未恢复C。

同Meter/Store及同math primitives，资格namespace qualification_constant与真实constant分开；总774评分返回、6192exp、774fsum，真实bias再0或1atanh。资格不读取bank，不据合成结果声称自然效果。原pilot-only源码/AST receipt保留。CAPTURE_BOUND.json按实际调用点得9991capture、11176frame上界；共享cap和180秒工作期限原样，未执行前不承诺时限内通过。

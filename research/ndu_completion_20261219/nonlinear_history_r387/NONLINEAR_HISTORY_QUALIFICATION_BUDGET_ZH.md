# Nonlinear finite-history fixed16：独立验收与物理预算

状态：SOURCE_ONLY。本文约束 N01–N08 / X01–X08 这一固定菜单。旧 affine-history fixed20 与 general-H fixed16 已有实际不重跑；复用其原字模块不等于复跑旧菜单。新分析入口尚未执行，不把以下预声明数写入实际字段。

## 1. 同一目标、独立参考和三态

候选新五模块和 recipes 原字不改；同一 frozen full-observable-history 模型中的所有 baseline、candidate、STOP、概率/discount/cost 盒和 setup 都以完整输入树保存。模型仅为声明的 synthetic finite-history 问题，非真实 R381 机器生成过程。

独立验收的三个层次：
1. 不调用候选 LP/F/root，按 active bounds 枚举概率盒与质量1多面体顶点。校验每个候选线性目标值及完整分配前缀，另逐事件直接算均值、二阶矩和中心方差。
2. F 的独立非零平方根仅用 Fraction 二分，初区间[1,2]，192步；每步保存前区间、中点、中点平方、分支、后区间。候选4次 isqrt 的整数平方关系直接重算，参考0次 isqrt。
3. 对13个非线性 H 逆的返回两端，调用已封正项 cosh/atanh 独立参考 point()。严格接受须 H_ref(lo).hi <= rhs.lo 且 rhs.hi <= H_ref(hi).lo；仅相交不能PASS。7个零或仿射逆用有理恒等关系，不增加参考 H。

所有16例共享一个 Independent、一个 PositiveReference 和其 Directed 累计器。point() 之前逐点检查 |x|<=4；候选有些域点为-8，这些只用已证斜率在同域内给出严格内包含，而不越过参考的[-4,4]准入。独立参考不调用其 inverse()，全局 reference root_entries 必为0。

PASS表示全部正常8项严格通过、全部8项按精确错误拒绝；INCONCLUSIVE保留参考不能分开的端点及完整菜单，不计PASS；FAILED保留首错和当前前缀。意外异常可终止尚未运行的后续菜单，必须如实列出未进入，不重复运行补全。外层真实exit/持久化和源码身份仍须独立通过。

## 2. 固定菜单与独立期待

|ID|主要独立期待|H公共调用|风险isqrt|压缩记录|backup|
|---|---|---:|---:|---:|---:|
|N01|H=2u；全策略 L:A/R:F；gain=15/256；真实根gain严格小于错误affine值1/16|4|1|3|7|
|N02|beta D=1；密度下界0、certified gain0，真实固定实例仍正|4|1|3|7|
|N03|SOURCE原字实提升、同值负payoff；gain>1/128|4|0|3|3|
|N04|负b、概率与discount盒；F安全全域[-1,-1/2]，gain>1/4|4|2|3|3|
|N05|同一实际setup invoice虽在[2,3]，差分先抵消；net lower=G/a>0|8|0|6|3|
|N06|新增1/8 fee使net upper<0；不免除selector费用|8|0|6|3|
|N07|负差-2必须按m/M定向；net band[-2,-1]，真实新值严格<-1|4|0|3|2|
|N08|三互素denominator产生606bit精确mean；完整保留原值，压缩后root[-2^-129,0]|4|0|3|2|
|X01|global monotone payoff span exceeded|0|0|0|0|
|X02|H strict global positive slope|0|0|0|0|
|X03|whole-action H root domain not certified|2|0|1|0|
|X04|rhs_grid_bits: bounded integer precision|0|0|0|0|
|X05|whole-action H root domain not certified|2|0|1|0|
|X06|full history child identity mismatch|0|0|0|0|
|X07|original nonlinear H coefficient mismatch|0|0|0|0|
|X08|NonlinearProfile required|0|0|0|0|

拒绝须 type(error) is ValueError 且消息逐字匹配。X03/X05在两个H域端点和一条压缩完成后拒绝；不删掉这些已发生工作，也不声称两者0 H。

合计16候选进入、8正常返回、8拒绝；44公共H进入/返回、4风险isqrt、32压缩、30backup。公共H中的24项是外部域点、20项是逆；20逆分7个exact与13个非线性。候选概率LP记录59，独立 retained LP审查也59；每个记录保完整角点和分配审查。

## 3. 直接有限law与连续盒边界

直接moment参考21场景：
- N01、N02各baseline/candidate两场景，共4；
- N03、N05、N06各概率盒两个顶点、payoff恒-1，共6；
- N04八个概率端点×两discount端点组合，另两条p=1/2且discount相反的内部场景，共10；
- N08一个三原子精确mean场景，共1。
N07为直接STOP与setup，不造一个F law。

N04纯方差在固定两收益下为p(1-p)(y1-y2)^2，内部p=1/2达到1/16。角点加中点不是完整F连续最坏值的一般算法；本固定问题全域F范围由Y∈[-1,-1/2]、beta D<=1和常量平移/保序证明，等事件discount端点达到两端。参考场景是对这一定理和实现的有限交叉核验。

独立平方根只有65/64、67/64、17/16三种。共8次请求，3次新二分、5次缓存命中；每个不是有理平方，192步均不会EXACT提前结束，故576步。全部原分数和bisection轨迹保存。缓存不把未计算的值冒成新的参考工作。

## 4. 严格H工作上界

外部24点均p=128。degree128、log terms68；per point=26*128+30*68+256=5624，首次log2<=656，计划含64余量，共6344/点；总152256。

13非线性逆：
- SOURCE实提升固定m=a-|b|，noise=(4+8192|b|)/m+2严格位于(32,64]，工作p56。domain宽2的6次，N=50/points<=52，计划140904/次；domain宽8的4次，N=52/points<=54，计划146312/次。
- a=3/2,b=-1/4的2次：m=5/4，noise=8218/5，p61、degree62、terms35；N50/points52，计划153721/次。
- a=2,b=1的一次：noise8198，p64、degree64、terms36；N51/points53，计划161032。
合计Grid上界 152256+6*140904+4*146312+2*153721+161032=2051402。

H点上界24+6*52+4*54+2*52+53=709；中点上界6*50+4*52+2*50+51=659。exact7无H点或Grid，不添加虚构点。

独立参考H至多26个非零点。复用已审2277 Directed/point及首次log2 808：上界26*2277+808=60010。PASS时原cosh循环3328=26*128；atanh8480=160*(52+1)，全局log2最多一次。参考输入域/coef/data与原reference固定合同不变。

候选Arithmetic仍每次200000硬门，16调用最多3200000次已计有理算术上限；这不是本固定菜单预计实际数。候选4次isqrt必须实际单列，参考576次Fraction二分和LP枚举/audit/序列化另列。Grid或Arithmetic记账不等于CPU指令；资源限额不保证完成。

## 5. 完整输出位宽与规模

固定正常/预期拒绝路径：
- H公共点p128；非线性逆工作p56/61/64，中点至多52次。系数为固定binary64有理或小有理；每次提案除以固定斜率后立即dyadic向外，奇因子不会跨步累乘。所有H点/步骤/提案及log2尾在1024bit内。
- 独立参考只用p240正项算法，端点来自上述返回dyadic。z的分子/分母<250bit；正尾有理<800bit，沿用已审1024bit输出界。
- N08精确mean的分母606bit。候选beta0不计算其方差；候选的decimal rational wires至多1024bit。独立直接中心方差会产生约1212bit分母，保守取所有实际Fraction出现位置<=2048bit。该项不能沿用旧H输出1024bit假设。
- 其它mean/variance、四48bit根、setup与gain都是固定小有理或固定斜率除法；不会超过上述2048bit。输入最大202bit；X07只加2^-52。

输出保留所有候选journal、参考journal、输入原结构、拒绝/INCONCLUSIVE、每条审查predicate；不只保hash。aliases若被JSON重复输出，按重复出现计：
1. 709候选H点×14 Fraction +659中点×14 =19152；
2. 44个H外层头/plan/result/镜像及log2各预留80=3520；
3. 26参考点×49加全局log2 12=1286；
4. 576独立平方根步骤各预留8、3个根头各8=4632；
5. 16例非H候选/input/LP/策略/setup部分各512=8192；
6. 21直接moment各14、20逆验收记录各12、余下摘要预留1024=1558。
总38340，小于40000个rational出现位置。第5/6项含canonical decimal pair与重复结果字典；不是仅计Python对象身份。

输出采用compact ASCII JSON。Fraction精确编码为含numerator_hex/denominator_hex的对象；2048bit正负hex两个数连同固定键/引号/标点每节点<=1088B。既有candidate decimal pair为<=1024bit，两十进制串及标点<=640B，已被同1088B预算覆盖。于是rational载荷<=43520000B。

非rational结构另预留16MiB：
- 固定菜单audit<20000短predicate，每条<=256B，共5120000B；
- H点、步骤与44外层固定键、短状态等<1.5MiB；
- 26参考点与576有理二分记录的固定键/短字段<0.5MiB；
- 所有input/LP、16case、scope文字、状态、计数及容器标点余量<4MiB。
和<16MiB。数学报告<=60297216B；物理壳再64KiB，合60362752B<64MiB=67108864B。

入口output_shape按序列化出现位置遍历，不按别名去重；PASS要求rational总数<=40000、Fraction<=2048bit、decimal wire<=1024bit。结构遍历硬门800000节点/64深度。该检查不是删字段：超限FAILED，已有report原树保持供外层尽力保全。一般32history或任意异常文本不在固定成功路径的可完成证明内。

## 6. 独立一次物理owner

新独立run identity与create-only /tmp目录在RUN_FREEZE内绑定。固定Python3.12解释器whole pin fresh核验，不以宿主PATH替代。启动参数-I -S -B，单CPU nice>=15；CPU软120/硬150秒、AS512MiB、FSIZE64MiB、FD64、CORE0、内部alarm180秒；parent195秒加有限kill/reap清理窗。这些只是上限，不保证完成。

执行前完整source/freeze/interpreter身份；执行后逐项挂载身份，后段某项失败不抹除已观察前缀。数学异常保原first_error；close/fsync/RESULT/捕获错误另列secondary，不覆盖。所有原件create-only，exact-write、file与父目录fsync；完整双流和真实exit/terminal。取得child后所有非终态异常分支有限kill/reap；Popen未知不冒称0启动。

64MiB是单RESULT/单文件上限。双原流各64MiB保守预留，另source/START/外层结果，执行前至少256MiB磁盘可用。完整树、JSON字符串及bytes可能共驻；512MiB AS不是可完成内存证明，MemoryError/超时保前缀与有界fallback，不能重跑或删字段制造PASS。

## 7. 科学范围

这是同一声明实数F/logcosh-H的有限历史接合资格，不是原80stepfloat逆、真实生成器、machine FP/score/kernel桥或shared NN全局最优。SOURCE与PROFILE两目标原字提升保持不同；本菜单SOURCE例明确只评SOURCE。共同invoice抵消要求两个策略同一真实金额及同一rate，不是两个相同区间独立取值。额外费用的负结论保留，fallback不自动豁免新增选择/验证开销。

# P256 → MP1 Q32 完整五槽转换：实现与数学合同 V1

状态：SOURCE_ONLY_PENDING_ROOT_REVIEW。生产67行、init4行、独立普通tests173行，共244行；尚未导入、AST、编译、运行tests/候选/参考/模型/native/provider或修改Git refs。
设计原稿398e440ce3499365c17ca8500c93a2b1ec5c68dd保留；ROOT已同意其opaque scope边界。当前包仅交审源码，没有新runner。

## 1. 源与准确接口

主线读取固定363767a00e217356a70627478470730e3192a54c。原P256 interval_fixed.py=7d7bf149a0492c24849bdfc3a28a302202d7a437；原Work control.py=2f6327145a601bc3cdc58f3e7b1fd7d99ebf7830。
新bridge.py=cf7ce7a56bdd927760cba471085c13ce9d742499；test_bridge.py=cf03058e6e9874648e39a0cc515ddb30ef201fb3；init=6acc1bdab978da40f2733e6a03c62d3c0c23c2de。
唯一转换入口为convert_catalog(intervals, *, source_scope, work)，返回frozen ConvertedCatalog(source_scope, source_intervals, raw_bounds)。
intervals必须是恰好5项的原tuple，顺序Emit/Text/Audio/Image/Video。项必须为原canonical Interval具体类型或None；子类、代理、list、空目录及all-None拒绝。
原Interval虽frozen，仍重新核lo/hi严格int、原integer的4096bit上限、-9*S<=lo<=hi<=0，再做除法。拒bool/浮点/反序/越盒；不clip，不经F64，不推测另一scale。
原P256 BITS必须为严格int256，SCALE为严格int2^256。没有复制Interval或Work类；它们来自canonical categorical256_ndu_interval_v1.interval_fixed及fixed_law_multimodal_optimizer_v2.control。
相同字节以另一模块名加载所得类型不等同于原类型，本接口不靠duck typing放宽。隔离测试closure保留两个旧包全部9原源，以同一canonical名字导入。

## 2. scope与目录保留，不冒充Rust接纳

source_scope只接受1..4096B的原bytes，原样保留，不解析或认证其中的Rust snapshot、bindings、六项目标合同、区间原件身份或合法性。
它应来自外层完整原件，包含原ResearchPortfolioContextV1、目标/模型/状态编码/费用单位/net费用/生产方法声明及区间source身份。缺失或错误含义不能由本转换器发现。
source_intervals保留调用者的原tuple引用，raw_bounds恰好5槽，None位置逐项不变。None从不被造为零值，且不证明对应动作真的不合法。
真实eligible要求的Some/None，仍由已审Rust ResearchNduActionBoundsV1/ResearchNduPortfolioV1入口核验。Python没有读取owner，没有构造Rust值，没有调用MP1或派发执行。
每个有效raw_bounds项只给两个严格整数，供外层NduIntervalQ32V1::new(lower,upper)；其绝对值<=9*2^32<2^36，严格适配原i64域。
原注册成本、net utility、ack/pending、剩余物理MAC及DENY_ALL均不在本模块重写。原区间是否已包含数值、模型与费用误差仍由真实生产来源证明。
输入原件与同进程对象遵循单线程、不恶意反射改写的已有执行合同；frozen或hash不是对恶意同进程写者的原子快照证明。

## 3. 向外转换

设S=2^256，Q=2^32，D=2^224。算法为
    l32=lo//D，u32=ceildiv(hi,D)=-((-hi)//D)。
Python // 向负无穷取整，所以负端不会误用向零截断。原ceildiv在正D上正好向正无穷取整。
因此l32/Q<=lo/S<=hi/S<=u32/Q，完整原区间被包含。盒边界-9S与0均对齐D，故输出仍在[-9Q,0]；不需饱和裁剪。
每个端点的外扩在[0,1/Q)内。单区间宽度增加在[0,2/Q)，原离散P256网格的精确最大增宽为2/Q-2/S。
零、-9及原已对齐Q32端点保持精确。跨负Q32网格时返回完整区间，绝不以最近点或中点替代。

## 4. 同一完整目录的gap增宽

仅在同一非空完整合法动作集合A、同一目标/状态以及原有效区间[L_a,U_a]条件下，定义G=max_A U-max_A L。
转换后G32=max_A ceil(Q*U)/Q-max_A floor(Q*L)/Q。floor和ceil单调，均与有限max交换。
令U*=max U、L*=max L，则
    G32-G=(ceil(Q*U*)/Q-U*)+(L*-floor(Q*L*)/Q)，
从而0<=G32-G<2/Q=2*2^-32。该界不乘动作数。
即使外扩让严格较大的原下界落入同一Q32格而形成新tie，最大转换下界仍是floor(Q*L*)/Q，所以结论不变；原Rust canonical tie决定具体选择。
Rust按转换后的最大下界选择时，原返回max upper-chosen lower就是G32。额外宽度已包含在该返回gap中，不能再把2/Q作为第二份误差加一次。
真实当步损失由有效完整目录的G32包围；不能据此宣称整条包含未来replanning的pi已获得regret界。自然校准、未来条件律及未知模型误差继续保留。

## 5. 累计Work、失败和有限容量

仅借用原Work具体实例，不创建新Work，不改deadline/expired，不清零units/attempted/calls，不触碰原f.WORK或e.WORK。
预留顺序：入口take一次；每槽take一次；每个有效Interval在通过全部类型/位宽/盒检查后take端点2单位，再做两端除法。k个有效槽成功用6+2k单位，最多16单位及11次take。
这些是本层结构/整数除法预留，不包括全部Python比较、所有宿主时间、原件保存或既有NDU求值成本。它们沿旧Work跨调用累计，不因失败或选择baseline退款。
Work的原期限检查发生于每次take和最终check；原截止已过时可在take计数增加前拒绝，保持旧Work语义。不是另外伪造一笔已执行的操作。
在局部构造完整ConvertedCatalog后，调用同一个work.check才返回。末次过期抛出原OptimizationDeadline，完整5槽前缀也只在异常附件中，不成为可采用结果。
所有异常原样bare raise；best-effort附件为mp1_q32_input=(原intervals,原source_scope)、mp1_q32_partial=至多5槽已完成raw前缀、mp1_q32_work=原Work引用。附件失败不替换primary；调用者仍持有原输入。
不对无效任意对象调用repr/record/JSON，也不复制不受界的失败原件。对合法输入只新增固定5槽list/tuple及一个3字段结果，scope与原输入均按引用保留。
有效P256端点最多260bit；D为225bit正整数；转换中取负不超过260bit，输出最多36bit。超4096bit伪造输入在除法前由原integer拒绝；合法盒门再收紧到260bit。
除了固定5槽及all-None检查，没有依赖数值大小或预算的循环，无registry/文件/线程/网络调用。

## 6. 原普通unittest接线

新增10个unittest组，静态计划32次convert_catalog：7次正常返回、25次拒绝（包括1个明确的原primary故障注入）。这是未执行计划，不是actual结果。
覆盖精确网格、最差近2/Q增宽、负端方向、F64/boolean/伪造大整数与类型、全5/None/scope容量、迟到非法行、共享预算累计、零预算、最后deadline及原错误身份。
Fraction只用于普通测试的精确包含/增宽断言，不调用NDU优化器、root helper、模型或独立科学参考程序。deadline测试用标准unittest.mock固定原Work时钟，不新增运行框架。
Runtime仅需把新science_repo与原basis/science_repo作为两个明确import roots，调用原python unittest模块p256_mp1_q32_bridge_v1.test_bridge；不执行basis里的optimizer入口。
当前12件可导入源的完整字节、身份和import roots在SOURCE_GENERATION_V1.json给出。旧包会由其原init导入声明依赖，故保全完整9源而非假称只有两个文件。
本次不主张Python→Rust实际传输、完整owner接纳或模型校准已通过。它们不能由这次普通算术单测替代。

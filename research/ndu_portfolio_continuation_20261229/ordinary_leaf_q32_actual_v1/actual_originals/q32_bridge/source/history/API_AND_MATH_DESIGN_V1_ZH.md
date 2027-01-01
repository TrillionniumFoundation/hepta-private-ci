# P256 → MP1 Q32 最小转换器 API／数学设计 V1

状态：DESIGN_SOURCE_ONLY_PENDING_ROOT；尚未新增生产实现。主线只读固定为363767a00e217356a70627478470730e3192a54c；0候选、0测试、0导入/AST、0provider、0refs。

## 1. 去重与复用定位

已读取主线 research/ndu_portfolio_continuation_20261229 的108项目录，以及 fixed_law_multimodal_optimizer_v2/science_repo 下两个完整包目录。
canonical P256 interval_fixed.py 仍为7d7bf149a0492c24849bdfc3a28a302202d7a437，129行，SCALE=2^256；Interval为frozen dataclass，integer要求type(value) is int并限4096bit，ceildiv(a,b)=-((-a)//b)。
canonical Work仍为2f6327145a601bc3cdc58f3e7b1fd7d99ebf7830，87行；它具有原累加take、不可重置的expired和原deadline，适合直接借用。
两个当前包目录内无Q32转换器。全仓检索p256 q32 conversion无结果；224 ceildiv只返回旧归档/元数据。搜索索引落后当前main，因此这里不声称索引证明全仓不存在。
另全文核当前Rust wsp_fixed.rs 8de8e98730dfc9ba7a49b9d8ab9b8beba28b666d：其有向转换接F64位串，不接原P256 Interval。先经F64会增加新的舍入边界；本任务不绕行该类型。
本设计新增一个隔离小包，复用上述Interval、integer、ceildiv和Work，旧P256、optimizer、Rust MP1均不改。

## 2. 唯一公共转换入口

建议 public convert_catalog(intervals, *, source_scope: bytes, work: Work) -> ConvertedCatalog。
intervals必须是恰好5项的原tuple，顺序Emit/Text/Audio/Image/Video；项为type(x) is interval_fixed.Interval或None，至少一项Interval。不接受list、代理或Interval子类。
None位置完整保留，只表示待原owner核对的不可用槽；本转换器没有读取owner，不能证明这些位置确实不合法，更不能把缺少合法动作的None当作数值零。
每个Interval重新核两个字段均为严格int、原integer位宽、-9*SCALE<=lo<=hi<=0。拒绝bool、浮点、反序、越盒；不隐式clip或重标scale。
source_scope为调用者已有完整原件的有界不可变字节（1..4096B），原样保留，不解析或另造Python版Rust owner。它应承载完整ResearchPortfolioContextV1、六项contract声明、原区间source身份及目录顺序；这里仅保留原字节，不认证其语义。
返回frozen ConvertedCatalog，含source_scope原字节、原intervals引用及恰好5槽raw_bounds；有效槽是(lower_raw,upper_raw)两个严格int，无效槽仍None。
raw_bounds供外层逐项调用Rust NduIntervalQ32V1::new，再连原context/source构造ResearchNduActionBoundsV1。Python返回不是Rust构造结果，也不是owner接纳/校准证据。
不在转换器重做argmax、代替MP1合法性判断、扣net utility费用、推理或产生ack。Rust继续使用原完整快照/绑定/合法目录/容忍检查。

## 3. 精确转换与误差

令S=2^256、Q=2^32、D=S/Q=2^224。唯一数值操作：
    lower_raw = lo // D；
    upper_raw = ceildiv(hi,D)。
Python // 对负整数向负无穷取整；ceildiv对负数同样向正无穷取整。不能使用向零截断。
每端满足lower_raw/Q<=lo/S、hi/S<=upper_raw/Q。故完整原区间包含在输出区间内，且端点仍在[-9*Q,0]。
网格对齐的0、-9及所有Q32点严格不变。非对齐负点可能扩为一格，绝不变成最近舍入点。
每端增宽严格小于1/Q；单个区间宽度增加在[0,2/Q)内。原整数网格给更紧上限2/Q-2/S，但接口只需要保守2*2^-32。
对同一完整合法目录，原最优下端点间隙G=max U-max L，转换后G32=max ceil(Q*U)/Q-max floor(Q*L)/Q。
floor、ceil单调，故与有限max交换；即使粗网格使argmax出现新并列，也有0<=G32-G<2/Q。误差不随动作数加5倍。
MP1最终选择最大Q32下界，所以其实际返回间隙就是G32。它仍只在外部原区间有效的条件下约束当步动作损失；这2/Q不转成整条pi的regret。
已进入P256区间的数值、求根、模型或费用误差不重复计入。未知真实校准和全策略误差继续unknown。

## 4. 工作、失败与容量

仅接受原canonical Work具体类型；不新建Work，不延长deadline，不清零units/attempted/calls/expired，不触及原库WORK。
建议固定预留：一次入口take，5次槽结构take，每个有效槽再一次take(...,2)预留两端整数除法。全5有效时16个reservation units，全部沿调用者旧Work累计，拒绝不退。
这些units是明确本层结构/除法预留，不是所有Python比较、原件保存或完整宿主CPU时间。
预算、过期和输入错误抛出原primary；在异常上以引用附带原intervals/source_scope/work和至多5槽已完成raw前缀，附件失败不覆盖primary。不对无效任意对象调用repr/record或JSON序列化。
成功结果先在局部构造，再做同一Work的最终check，只有之后交付；失败不返回可当完整目录采用的半结果。
单线程、调用期间不恶意改写frozen对象/Work/模块函数是原纯Python接口的执行前提，不声称抗同进程反射篡改。
5槽固定分配；成功原端点最多260bit、输出最多36bit，输入原integer检查仍先限4096bit；scope<=4096B。无无界循环、新registry、线程或runner。

## 5. 普通测试与后续边界

新增独立unittest文件，整体生产+tests目标<=300行，交Runtime原普通测试机制，不新建资格runner。
覆盖：0/-9/已对齐点；负端朝外与跨格；全5及None槽/作用域原样；精确Fraction比较端点包含和2/Q间隙；严格类型/反序/越盒/维度/空scope拒绝；共享Work多次累计和不足预算；最终deadline拒绝保留原件；错误原primary和已花工作不退款。
测试中的Fraction是独立端点/差分断言，不调用NDU求解器、模型、native或参考优化器。实际调用全部待Runtime一次执行。
本包完成的只有数值表示边界及原scope原样传递；真实Python→Rust读取/完整owner接纳、外部包围有效性、自然校准及完整策略收益另有原义务。

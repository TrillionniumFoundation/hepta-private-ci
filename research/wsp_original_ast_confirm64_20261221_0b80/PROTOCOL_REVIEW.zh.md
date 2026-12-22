# 确认64：统一原 AST 两父基线资格，资源修订 v2

## 目的和已知范围

原 own-C 196-head v1 在父输出逐字门处停止，原记录完整保留。独立首368事件证实：同一保存 X85 上，原 NumpyPolicy 的 NumPy `@` 逐字复现全部历史 out4/out8；旧 MM 显式归约在362行不同但动作相同。该结果不能推广为后64的动作相同。

本事件固定已经曝光的确认64世界，不取熵、不生成或排除世界、不拟合、不构造候选、不运行教师 maxDP。保留前241原 `@` 缓存和后64原 checked 缓存，重新取得后64的两父原 AST 输出，供后续统一305研究。原AST为研究合同选择，固定于结果之前；不按 case 或质量选择后端。

E6 为 e6e85fcf88331ac130ac08ca2cd0afcf1482d8526abd6542664ee71360de7de4；R3 为90bfccc4a25c7facf56fa960f6cd613ee994602a7ed7cc97b3e9ec8ea80b1aff。固定64世界、28,811状态，E6/R3各一次完整 Actor，共57,622次；为保存 E6 X85，另调用原 public_features 28,811次。完整Actor自身的 public 特征计算包含在其成本中。没有单独重复头部、核心或 Actor。

## 原 AST 和数值环境

只从原 joint_deploy.py 抽取 prior_mass、NumpyPolicy、SCHEMA、THRESHOLDS，配同源 joint_task/legacy_task 的 public_features。保留所有函数体、staticmethod、MatMult 和 NumPy运算，不施加 MM、优化、容差、F32转换或 AST算术重写。保存类与选定模块 AST 摘要；predict 中两个 MatMult 必须仍存在。禁止调用 planning、truth 或任何完整上下文加载器。

ROG /usr/bin/python3 的原 NumPy/BLAS profile在Actor前后严格匹配184e362b2f4514bbf97f27f2ca5b90d91ed812b68c5f2e65012201d5be8beba8，包括实际OpenBLAS单线程、Python/NumPy核心/库字节和F64代表性条件。额外记录当前CPU features、NumPy错误策略；旧完整dispatch/FPE字段未记录，保留未知，不宣称普遍内核等价。选择ROG是为了维持已逐字资格的原producer；本次不分配GPU或附着他人云会话。

## 严格顺序和输入域

准备阶段只复制固定allowed world、检查点、源码和旧manifest元数据。旧64 forward/action/value/PMF payload不在准备阶段打开。独立两阶段执行：

1. Actor进程仅允许读取源、allowed模型/世界和记录profile。每行保存forward50=Q6,belief,logit,mass33,bank9；保存两父动作与E6 X85。所有64完整、前后profile与输入身份通过后，封存全部输出manifest及SEALED_ORIGINAL_ACTORS.json。
2. 比较进程首先全字核对新Actor输出、计数、模型/世界/profile身份和封存。此后才打开原checked输出、动作、两law原图、旧值和PMF。旧评价真正使用的candidate目录中两父动作也必须与旧Actor动作逐字相同；128条原manifest身份相等只用于预绑定，不能代替本阶段实际字节核对。

Python文件访问审计并非OS沙箱。它在Actor阶段排除全部旧数值输出与评估原图，在比较阶段只授权冻结路径与输出目录。所有文件通过完整SHA/大小绑定；旧源和输出不改写。

## 固定的复用和重算规则

每个世界同时比较E6/R3新旧完整动作，使用同一完整状态、合法掩码、固定raw law和支付。forward50按F64原字比较，含signed zero，记录每列/每行差异、首不等字及最大数值差；不以容差替代身份。旧、新动作都从各自Q和同一mask用first-legal严格大于规则独立解码校验。

若两父动作均逐字相同，则它们的状态值、root收益分布、占用/调用/费用和CVaR在同一law下相同。两父均相同也保持旧R3相对E6的changed/firsthit定义，不能仅因R3未变就忽略E6改变。此时复制已固定旧legacy/canonical值和完整二元PMF，保留每个原字及来源。

若任一父动作改变，整个世界的两父、两law均重新做完整legacy DP、posterior-canonical DP和完整二元支付PMF，不混入旧值。旧结果只作差异对照。最多256个legacy DP、256个canonical DP、256个完整PMF；各项实际计数为4×发生动作变化的世界数。严格保留零/正/负全状态变化与root变化，不能以同一源码或微小浮点误差推断价值未变。

解析和求值使用既有固定value_core.py/exact_graph.py：将保存F64续接概率行精确归一化为Fraction；legacy终点奖励字不变；canonical终点用后验的精确1−2p与2p−1。每个新PMF检查总质量1、均值等于canonical root值、调用/Continuation与backward一致、相对E6 firsthit一致。原PMF也核对质量、均值、占用/调用与CVaR身份，单列为旧证据校验，不记成新policy DP。

输出QUALIFIED_BASELINE_INPUTS.json绑定原AST forward/action/X85及当前完整两父基线值/PMF/summary，供196v2的新协议使用。当前事件不重算前241、不重新最大化teacher、不作权重编辑、不作生产采用。动作或价值改变本身是基线资格观察，不是模型能力提升。

## 资源、失败和时间范围

一次H key，ROG单CPU、nice15、H MemoryMax 2GiB覆盖controller与两个已预创建的子进程。每child CPU soft240/hard250、430 wall秒、96MiB Writer分区和8MiB单文件；controller在两个child等待stdin门时将自身降为CPU soft30/hard32。两个child仅依次放行，第二个必须等Actor完整seal。额定CPU hard总532秒；controller元数据16MiB含锁、四个child日志各8MiB，额定输出总240MiB。事件接受门仍600 CPU秒、900 wall秒、256MiB，H外监督930秒。详见RESOURCE_DIFF.zh.md的继承规则、pre-fork致命soft30与OS记账粒度说明。Writer在写前预留全额，失败写入不退回；最终收据以固定点长度计入自身，写后扫描与post-fsync stdout共同验证。controller终末CPU为自身加已回收两child，只计一次；RUSAGE_CHILDREN.ru_maxrss明确是累计子进程峰值，子阶段另记RUSAGE_SELF。等待比较进程的wall单列且仍包含在整体wall。准备、传输、审阅和归档另列，不冒充0成本。

任何身份、profile、维度、合法动作、数值、资源或序列化失败均保留并停止，无重跑、无改容差、无更换后端。中途失败保存已完成世界以及当前世界能取得的原输出前缀；controller仅能终止自己创建且尚在运行的两pid，不取消其他H任务。最终须联合EVENT_RESULT、阶段seal和TERMINAL_RESOURCE_CHECK判断资格；exit0不足以构成质量接纳。

这是新的独立数值事件。即便记录profile与前241一致，也不将不同时间的Actor执行称为同一进程或同一原始epoch。后续“统一305原AST”表示固定原始算术实现合同及各组明确来源；完整历史dispatch/FPE未记录的部分保持未知。外部资源价格、整个搜索成本及生产NDU目标仍未闭合，本事件不声称全净收益优化完成。

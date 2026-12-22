# 旧七臂风险／支撑审计 v2：完整源码同行审阅

本次完整静读冻结 v1 的九个源/说明文件和协议，接着逐项核 v2 最小差分，并逐字核 v2 REVIEW_INDEX 中全部文件的长度/SHA。v2 协议为 `89e7c0e3102db736bca8ed3a768784ad1ce758db70a65a33e03a9b4b1607978f`。没有导入目标、运行合成夹具、打开真实动作／own／risk载荷或执行任何 BFS/DP/LP/模型。未发现本稿执行前阻断。

## 数学和轴

A 为原父 continuation 期望优势，B 为同一保存规范 fee-state 图、共同固定 η 下的最坏前缀 hinge 优势。candidate 自身正支撑上的 A≥0、B≤0 足以经逐步望远镜给 own mean 非降及固定 η hinge 非升；结合原177均匀混合父最优 η，得到该原177混合 CVaR95 非升。候选支撑与父支撑分开，pipeline 的充分资格确实取前者。没有将它升级为逐world CVaR、strict gain、independent law 或实际经济 NDU。

κ门 A−20κB≥0 的系数/位序与 tail=1/20 一致，κ=0 位取A门。累计拒绝计数不加概率，因而只作充分门全通过判据，不伪装收益大小。first-bad BFS 语义是存在一条此前全安全的正质量前缀；合流图仍正确，不代表所有路径共同第一次坏点。保存 witness 对每条候选边再核，并固定最小状态序例，无按最坏收益选择。

三个177轴、全部76984状态、七臂加父的1416动作表及同一 reward manifest/共同 η 均绑定；输出[7,n] flags和[16,n] support长度与顺序明确。每world 16次BFS，共2832；不存在额外隐含DP：真实合法动作计数289166、continuation58214行/83478边和零质量数0都是完成门，任何轴漂移即失败。全局完成还要求unsupported=0、父零优势锚76984；通用parent-only fallback不会在该固定完整成功事件里被误作额外负优势。

本事件重新核保存标量符号、bitset与行归一化，但不重证旧B最大化或父η最优性；这些由原固定来源/已完成记录提供。这个依赖应保留在报告。

## 输入、资格和资源

v2先用限定规范整数/分数词法拒绝指数形式，再调用Fraction与4096bit门；避免短字符串指数在结果界前膨胀。新增指数非法夹具使拒绝8例，原8 DAG/32 BFS、25标量对和2正支撑行不变。行加法前16384bit界、结果8192bit界、严格bool/int bitset门及原H timed_out/cancelled/log_synced/bytes_hex核均已收口。

合成资格在实际输入whitelist为空时运行，之后只开放15固定metadata与经manifest绑定的1770载荷。payload的SHA、gzip单成员/展开界、完整读字节16522703均门控。own JSON的其他字符串会被物理解码，文稿如实披露而没有称不曾读取；这些字段不进行PMF或价值求值。

CPU soft/hard30/31、AS512MiB、单核nice15、45秒alarm、50秒GNU KILL、60秒H外层与640MiB请求分层清楚。工作28CPU/42wall检查给终末留空间，Writer每次预扣32MiB总量（含lock）、4MiB单文件、550工件和1MiB末尾预留。异常可留STOPPED；硬杀或失败写盘未必有该文件，应以真实H终态及已留下原字为准。文件fsync不冒称目录crash durability。

成功只在RESULT/开放日志/manifest写盘与stdout flush后再过终末预算；alarm最后取消，解释器teardown仍靠外层durable exit0核，不能把CPU_after_fsync快照称整个外层CPU。0新参数、模型、argmax、概率占用、独立law或provider调用。

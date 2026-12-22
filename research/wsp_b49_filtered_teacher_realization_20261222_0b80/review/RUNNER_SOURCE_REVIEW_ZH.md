# 单次 runner 源码审阅

仅写源码、读取源字节并做 `ast.parse`；没有导入目标模块、调用资格、读取708载荷或派发H。ROOT独立审本runner；Neuron负责pipeline、输入闭包和最终协议。身份见 `RUNNER_SOURCE_STATIC_PINS.json`。原已读18198B runner保留于 `runner_source_review_v1/`，最小尾部容量差异另存。

## 入口与读取顺序

root固定 `/home/qian-qi/wsp0b80-b49-fixed-teacher-g-precheck-v1`，key固定 `wsp0b80-b49-fixed-teacher-g-precheck-once-v1`。仅接协议SHA，读取 `PRECHECK_PROTOCOL_FROZEN.json`，要求 `FROZEN_REVIEWED_ONCE` / execution_authorized=true。输入清单运输名为 `INPUT_INDEX_FROZEN.json`，其原字和SHA不变。

8模块加runner/shell共10源逐字核SHA，再依固定顺序从已核bytes加载；不二次从磁盘导入项目模块。runner/shell仅核。create-only输出目录及ONCE锁阻止复用；锁入输出账，输出目录及父目录fsync。

资格时ClosedScope只容许本次已写工件，不含原metadata或payload。纯内存 `qualification.run(budget)` 必须完整PASS，随后pipeline.bind才核三原事件终态、manifest、全过滤seal并开放708载荷。runner额外核177世界/76984状态/177BFS及支持数177..21417、0新FF/LP/DP/PMF。

## 资源与尾部容量

原1CPU/nice15、CPU软20/硬21、alarm30、GNU KILL35、H45、AS512MiB/H640MiB、单文件8MiB不变。内部活跃CPU18/wall27给终末留2CPU/3wall，ExactBudget只取剩余活跃时间。H内存是外层合同，不冒称runner测过cgroup。

40MiB输入含协议、10源、清单、metadata和708载荷。预扣字节与完整核验字节分列，失败不把charged称为全部读完；解压实际字节沿16MiB/256MiB及1字节越界探测原界。

32MiB输出先划256KiB供两日志；Python日志写前合并预扣。Writer在剩余额中再留256KiB终末。完整aggregate含177case、全部group refs与binding，在活跃阶段按普通Writer帽存 `ANALYSIS_AGGREGATE.private.json`；RESULT保留summary和该工件完整bytes/SHA，未截轴或删证据。

四项终末上限为压缩I/O账64KiB、RESULT48KiB、manifest128KiB、terminal16KiB，合计256KiB。manifest前至多177case+168group+锁/START/QUALIFICATION/完整aggregate/IO/RESULT=351件，固定basename均≤48字符。写前还核完整manifest128KiB。ROOT另以既存元数据核345个科学输出refs最坏83990B；没有读取数组来估容量。

I/O open快照截止终末写入前；之后写入由manifest/terminal计账。terminal通过自长固定点包含自身字节。全部工件fsync后记录资源，最后stdout flush后再次检查CPU/wall/输出，才返回0。验收还要求原H durable0、完整日志与全部工件SHA。单有RESULT.complete不够。SIGKILL或主机中断可能只留下原失败/部分工件，不回填成功。

## 失败和结论

数学冲突可以是完整分析；输入错误、身份失败、超界或不完整返回不能判无冲突或不可实现。ExactBudget仅统计守卫方法调用；g区间与比较计数由pipeline另列，不把它称作所有Fraction运算。

## 对ROOT资格的独立静审

已逐字读6620B `qualification.py`，SHA `12868361eefd911f75ede65c2a0451c2d13baf16c00b47ccdf94bc5dfc965ecf`。8fixture31手定探针覆盖早序平局、c=0闭点、c>=1终点排除、单终点合法及终点平局；开放/闭合交集、同/异teacher和8非法输入方向正确。oracle直接比较六分数并严格大于更新，不借区间构造决定winner。函数0IO。本结论为纯源码审阅，没有单独运行资格。

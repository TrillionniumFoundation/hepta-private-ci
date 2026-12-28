# 固定 240 行 actor：三臂算术检查合同

状态：仅源码/固定输入/请求；本检查 actual=null。父 owner v2 实际已独立接合，见 f01b398e19b3099eb8310f11b9606f54a87d78e4。旧 H1、旧输出、模型及共享安装不改。

## v1保留与最小后继

v1材料化H0：rog/1a2ba17cbcd-49c7-20d9，digest e775ca2169328d3b2225743a5afbef6fca765ba72d2ad264ac8c28165d465704；完整stdout28,392B、两原H_READ页、空stderr已保留。v1 benchmark从未dispatch，实际计时/Reader/native调用均未开始。Root源码审阅发现写入BENCHMARK_JOURNAL但三个继承created/close位置仍用NATIVE_JOURNAL。v2仅将这三处统一为BENCHMARK_JOURNAL，另作fresh root/key/freeze绑定及增加12旧源完整首末读取。数值、全部测量源码除root文字外、12pass顺序、样本/参数/ELF、时间与资源帽均不变。已封v1源码和原H不覆盖。

## 固定对象与三臂

新 root：/home/qian-qi/.cache/ndu-hia-actor-three-arm-240-282018-v2。
沿用同一个 guarded 3204-word 参数、generic ELF、11 个完整原输入、原 Python 及六个逐字未改 helper。11 输入含 PUBLIC_240、CRITIC_Q24、8 HEAD、READOUT_240。期待值仅用于预先来源/内部一致性核与计时后断言，不进入算术函数/native 缓冲。

R：原 critic_projections → critic_scores，每行实际八个原 head；不删原循环、校验和计数。
P：Python 精确整数 fused，每侧完整384点积+RNE；control+bias同第三RNE；原mixed门、clip±Q/16、×16384、合法唯一max否则3。
H：原 generic HIA ELF，同6-word pointer/length ABI，每行一次真实ctypes调用。旧K256的181查询不适用。

R→P 包含消除已知零query/key和重复value/local投影，也包含已披露Python校验/计数/对象开销差异；不能把全部比值归因一条指令。P→H比较同fused数学函数的执行API，包含ctypes及各自表示/门的开销，不是纯机器指令吞吐。

## 固定顺序

每臂warmup一次240行，measured三次240行：warmup R/P/H；测量轮0 R/P/H，轮1 P/H/R，轮2 H/R/P。总12 pass，每臂960行、全部2880行。不丢慢轮、不增轮、不改顺序、不重试。轮换只是缓和位置效应，不构成显著性/跨机器保证。
warmup只不进入三轮比值，仍保留全部输出、时间和实际工作量。没有速度通过门，只有数值及闭包门。

## 计时与费用边界

同一进程，ELF加载一次。每pass保留perf_counter_ns wall和process_time_ns CPU、实际clock信息/nice/affinity；不修改affinity，不称机器无其他负载。
输入全读、注册/packing、ELF检查加载、guarded分配、每native pass reset、attempt日志、compute、decode/逐行核对、持久化和return日志分开保留。
compute是完整240循环且无文件写入，包括Python调度/计数、原Reader自身门及ctypes。HIA输出预分配且decode在compute后；Python构造其返回值属于其API。b.tick亦在三个循环内。
不扣计时器开销；准备、decode、日志仍是真成本，不能从完整调用中消失。RESULT另记全过程elapsed_before_result及IO，最终收尾由H证据补足。分量不是完整wall的无遗漏分割，不重复相加有覆盖的启动时段。
比值仅保存整数分子/分母和defined；分母0不制造商。所有原轮值保留，不因观察结果挑轮。

## 精确计划工作量（均含warmup）

| 项 | R | P | H |
|---|---:|---:|---:|
| 行数 | 960 | 960 | 960 |
| 实际原critic HEAD | 7680 | 0 | 0 |
| 侧点积乘项 | 11796480 | 2949120 | 2949120（源码语义） |
| control点积乘项 | 122880 | 122880 | 122880（源码语义） |
| 实际native调用 | 0 | 0 | 960 |

每臂task HEAD/owner/encoder/fit/flow均0。H源码乘项不是实测机器指令。bias×Q、attention、域门/selector不包含在点积列，却仍执行。
R每pass独立原账：1920 HEAD、2949120 projection products、1920 attention、30720 control products、960 control returns。每账在原caps内，四pass合计明确另列。
P每pass：737280侧乘项、1920侧RNE、30720control乘项、960control RNE。全部12pass各四分数和selector都精确join原READOUT；R/P的八projection也全同。H不伪造projection输出。

所有word/shape/typed身份、q=k=0、value=local、side bias=0由未改register_parameters核；原master来源接父验收，不从整数范数猜来源。side L1≤3Q/word≤Q，control L1≤Q/2、|bias|≤Q/8及原53Q/8mixed门全部保留。

## 材料化、资源和原件

材料化H60s/512MiB/CPU100/nice15，work50s，CPU30，FD64；单文件16MiB，总read64MiB/write2MiB，stdin≤1MiB。12新文件=9Py+binding+原ELF+freeze，create-only、全部两次全读、compile9且不import/执行。61原文件（原49件加已实际物化且未执行的benchmark v1全部12源）首末全字节/metadata相同，run_v1仍不存在。

计算H120s/1GiB/CPU100/nice15；共享work90/final110s，CPU100/110s，FD64；单文件16MiB，总read512MiB/write64MiB。预算足够与否以唯一真实H为准，触顶保留失败，不增帽/缩行/重试。

完整成功恰22输出：12 PASS、SOURCE_BEFORE/AFTER、INPUT_BEFORE/AFTER、RUNTIME_BEFORE/AFTER、REGISTRATION、BENCHMARK_JOURNAL、RESULT、OUTPUT_MANIFEST。
journal成功27条（load2+pass24+complete1），上限32条/每条4096B且每条fsync。每pass前持久化attempt，计算结束后保存全pass、完整回读并写return。完整原始时间、返回值、输出pin都保留。

43 selector实际全未设，不修改环境伪造。原runtime snapshot全modules/maps/files before/after门逐字复用，不导入model/array包。原ELF复制到私有source并持fd全读核对，前后源码、22输入、参数buffer、row/output guards全部闭合。参考源码存在teacher/fit定义，但没有调用。

## 失败与验收

前一材料化H0/full/durable/双EOF及receipt全接合才开始唯一计算。未知响应只观察同key/同完整request，不新key重派。
非零native status立即终止本pass，已返回状态/raw output前缀保留。Python异常保存已完成的当前pass前缀/时间/计数。target崩溃或外层H kill可能留下尚未持久化的当前pass：journal保留此前已完成的精确数量，并明示该pass最多240个未报告调用；不得补造逐行返回或假称22件齐全。
普通失败、数值不等、过帽或after不同都不通过，无Reader/native fallback。保留first_error、late_error、原H和全部已有产物。

最终必须核两原request/H、全22输出/MF、61原物化身份、源/22输入/runtime前后、固定12pass/计数、960 native与7680真Reader HEAD、所有scores/slots及R/P projections。机器码仅获得此次有限差分；不继承旧181、不声称通用backend refinement。
正确性和时间记录不自动改owner nominal 8HEAD+4control账或1-unit clock，不是新物理费用准入。此前owner的896只是逻辑HEAD预算；本次7680才是新检查计划的实际Reader HEAD。
当前actual均null；普通refs仅Root发布。

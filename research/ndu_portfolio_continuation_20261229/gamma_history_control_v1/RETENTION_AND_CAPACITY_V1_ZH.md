# 原件、容量与首次运行绑定

候选和参考均保存原始数值返回及分层完成状态；ordinary是有限既定方法，不是新通用执行框架。本包只有源码，实际RAM、CPU、耗时及RUN终态未知。

## 正常和失败原件

OUTPUT_LIMITS列17个正常文件、19个允许文件；每个path仅create-only一次，含输入477B、候选/参考正文和typed trace、两seal、关系报告及拒绝/合成边界诊断。
所有原返回State的204个F64字及ticks完整保存，原summarize各字段按F64字保存。原NumPy nb_kernel内部暂存数组不冒称已恢复。
候选trace保留原Model/State/Interval的有限显式投影；不序列化整个模块、函数或任意对象，不重新求值。bytes保留hex+SHA，重复对象保留有强引用的别名，避免id复用误删原件。
参考trace保留exact-state prefix、完整Q、最后count整数累积器、最后series/h/root bracket、预留和local tick计数。别名指向同一已写投影，不丢掉必需字段。
每个文档status仍是provisional；成功返回还要求对应trace.returned、源码/输入identity、末deadline、真实exit和完整transport原件。
未完成/拒绝时不补零或预期计数。first primary和原tb优先保存，secondary诊断可失败但不能改抛原异常。缺失必留原件是retention failure。
ordinary的create-only写入保留write/close首错，trace写失败注记原primary；Runtime必须保留原stdout/stderr与partial文件，不能只收正常扩展名。

## JSON上界

canonical数字最多原整数位宽的十进制长度，ASCII键和有界字符串按最坏转义计。复制不消除原字身份，header和结构开销也计入。
候选主文：91 state各≤4096B；73 summary各≤1024B；109概率行各≤24576B；182动作各≤8192B；347调用行各≤128B；73值行各≤192B；静态余项≤65536B；两个Work snapshot各≤262144B。合计5265472B<6MiB，硬门仍8MiB。
概率行的10个最坏3072位ratio对、所有证据来源/轴/索引均包含在24576B内；动作行的原rhs/inverse/outer/stage、TV精确ratio和全部孩子/政策字段包含在8192B内。
两个Work快照的界包括最多256个128 ASCII键（允许JSON最坏转义）、16个library键和16条128字符secondary，不依赖它们恰好短小。
参考主文：91 exact state各≤16384B；每个cell的规范分子/分母≤176位，而不是粗暴把100个cell都按512位上限收费。
218 backup各≤4096B，覆盖两个endpoint的最后h_mid/bracket/迭代/完成字段、全部P512端点、probability/fee/child/raw数据；两个值表共≤65536B。
再加两个最大Work snapshot共524288B以及65536B其他metadata，总3039232B<3MiB；最终源码硬门4MiB，仍用原8MiB记录reservation。
参考与候选的原文JSON均在候选函数内保存至trace后才检查容量/末时钟，失败仍可收原已生成bytes；不以截断方式过门。

## Typed结构访问界

typed projection最多100000次访问、深32、单list/tuple4096、dict1024；强引用别名只减少重复展开，不能按对象id重用猜相等。
按源码结构，候选完整call row及其两种返回视图最多50访问/行；action row≤96；probability row≤64；state索引≤20；summary索引≤32；history≤10。
加上bounds/selected≤6·73、6条source row≤32各、4组Work/metadata≤4096、secondary≤112、余量512，合计52034<65536<100000。
该访问账为347·50+182·96+109·64+91·20+73·32+73·10+73·6+6·32+4096+112+512；原State等typed叶不递归遍历其Python内部内存。
参考exact state row≤384访问（100个ratio cell包含在内），backup row≤96；值表/索引1024、partial256、Work4096、其余metadata512、诊断512，总62272<65536<100000。
普通只投影自身生成、通过原有限字段门的trace；非法Work对象和其恶意snapshot不进入投影。它不是任意调用方对象图的序列化器。

## Trace字节界

候选document按生成界6MiB估计hex≤12MiB；其余数值图≤8MiB、原State/Model有限视图≤1MiB、source raw与路径≤512KiB、Work/metadata≤2MiB、17个最大tb及异常字段≤5MiB，总<31MiB。
参考document按生成界3MiB估计hex≤6MiB；exact cells/Q/字典图≤6MiB、metadata及partial≤2MiB、原异常/tb≤5MiB，总<24MiB。每件硬写入帽32MiB不变。
trace中的bytes与已有document引用关系保留；不得再按每个cell/Q文件写出导致文件数膨胀。
固定前数值拒绝trace各≤1MiB；合成late-return记录原返回/异常/tb/Work，不调用任何Gamma或参考数值核。
正常所有按path硬帽相加88130490B<85MiB；reference阶段最后写入失败时额外32MiB reference_failure，总121684922B<117MiB。
candidate阶段出现candidate_failure就不会进入reference，因此两个大failure文件不能在本新fresh一次调用中同时产生。完整ordinary总帽128MiB，不能简单相加互斥分支后说需要扩帽。
未列举的系统性内存/磁盘/诊断故障仍可能令完整保留失败。该状态必须真实报告；不能因纸面界而假称每种OS故障都可完整恢复。

## 期限与执行绑定

完整candidate的原Work300秒、reference另一个预声明Work300秒，reader60秒；ordinary过程720秒，cleanup30秒，outer780秒。
外层必须另给实际绝对期限与可中断监督，原Work是合作检查，原NumPy/C代码没有即时抢占保证。时间或容量失败按原件返回，不追加调用。
普通7个candidate入口只有1个完整数值尝试；其余6个拒绝不构造Model。2个reference入口只有1个完整数值尝试；另一项在count前拒绝非法ID。
这不是用fresh Work恢复科学失败：完整候选一旦失败，不会运行完整reference；不得重试原方法、换cap/精度或删原件后再跑。
每个方法只写既定有限输出；collector还需保留Runtime自己的source/env/stdout/stderr/退出回执，它们的容量和路径必须在concrete RUN中单独绑定。
本包不创建provider或控制器，不发消息、不调owner，也不装依赖。作者只进行文本与Git不可变原件核验。

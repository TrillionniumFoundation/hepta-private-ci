# 有限读取、算术与输出预算

本表是预声明界，未填任何新实际费用。三个阶段各独立计账；old与sharp相互不重用新结果。字节均指实际返回或明确预约的口径；Python导入、分配、GCD、gzip内部临时字节不是已登记标量操作，墙钟/内存另约束。

## 1. 读取与解压

ReadSet从19个原word输入扩到36个固定输入（增加T实际17原件），正常36首读+36末读=72文件调用，139974768返回字节。硬帽192MiB、单文件32MiB、最多72次，失败的返回字节也入账；不得将gzip压缩字节与展开字节混合。

原numeric额外3元数据939142B在Book读，首末1878284B。Book保持原512MiB/4000文件调用；Runtime从同额度预留两次maps各1MiB+1请求字节，且实际maps返回各<=1MiB。bootstrap单独5778B。全显式返回硬门705MiB=512+192+1MiB，包含API读回/末次输出读及maps，不只是输入数据。

同进程最多16条gzip解码流：numeric products1流、原矩阵3seed×3次=9流、T顶点3seed×2次=6流。前10流各128MiB数据，T各32MiB数据，另每流独立最多1B EOF探针；正常结构上界1472MiB+16B。通用失败硬界16×(128MiB+1B)。矩阵line<=1MiB；T line<=64KiB、每流512行。Gzip内部缓存/压缩比不冒充已返回字节；内存2GiB/H约束另保留。

source_pass每侧最多96业务/依赖文件、合计2MiB，首末4MiB上界；只读取明确声明路径，不打开工具控制侧件。原158 runtime文件单遍30395828B、两遍60791656B，真实模块和maps另核，不声称初末module集合必须同一。

本新资格8原件单遍总<=8MiB，首末<=16MiB。每个保存API JSON<=8MiB，所有API JSON预约合计<=96MiB（含失败保存）；初次全读回总<=96MiB，独立读取已保存ray/form是其中子集再读<=96MiB。最终所有输出一次全hash<=192MiB，MF读回另保守预留1MiB。

因此Book正常保守上界：source4+runtime58+启动杂项0.5+资格16+numeric2+API96+独立96+最终193 <466MiB；加两次maps仍<512MiB。原Book帽不扩大。正常文件调用按最多96个source算<=700，硬帽仍4000（Runtime预留2）。超限为incomplete，不延长/重试。

## 2. 输出

原stdlib Output压缩/JSON写总184MiB，entry Metadata另8MiB，总192MiB；单API8MiB且总预约96MiB，普通stream raw32MiB，证明products raw256MiB，单压缩文件64MiB。全部输出flat，库存硬帽96普通单链接文件。

资格成功8件：AUTH、SOURCE首末、RUNTIME首末、ORACLES、RESULT、MANIFEST。实际最大73件：7元数据+63API JSON+EVENTS/RESERVATIONS/CHECK_PRODUCTS三流。alpha/来源未获证使API少于63，按实际分支完整库存核验；失败可能另有FAILED/TERMINAL_ERROR，不能称成功库存。每API初次保存、独立重读、最终SHA三种用途分别计费，不把第二次数学折叠当字节复读。

主RESULT保存全部API compact观察、完整新60Work账、T准备、numeric lineage账、各失败和source/runtime/read/write事件。时间值使用Python整数原样序列化，不通过JS Number转抄原结果。末次stdout<=64KiB；RESULT后追加失败仍真实exit非零。

## 3. 算术

原ray core固定新Account帽：scalar60000000、新iop16000000、integer_checks40000000、fraction_checks100000000；最多64Work，正常最大60。每一attempt先登记，返回成功才returned，32769bit拒绝保留而非成功返回。原32768返回帽、matrix raw4096、根共同分母16384、z0分母1074指数均不放宽。

旧profile正常保守界分别<54M、13.5M、38.1M、81M。sharp对六份512×96 T逐项多3次iop与3次integer检查，共884736；所以分别<54M、14.384736M、38.984736M、81M，仍低于原帽。T整数输入<=2220bit，q+3最多2221bit，远低于原返回门。ceil改变记录在T准备观察中，原T字节/pin始终不变。

每个ray或word非matrix API仍核registered scalar<1000000。完整2048原行的160bit directed product/shift/divmod保留在原Bounds账，不冒充新iop账；原pure-interior检查、6矩阵准备和numeric lineage的Work单独保存，未混入新60Work限额。

资格core24用独立帽scalar20000/iop20000/integer_checks250000/Fractionchecks100000；profile2另用四类各100。后者正常只有Q01八次quarter产生24iop和24整数检查，Q02格式拒绝发生在算术前。共有28+2Work，不宣称生产数据或完整sharp循环已测试。

## 4. 固定期限与可实现范围

qualification H60/work45/final55秒、512MiB；每个old/sharp H900/work840/final880秒、2GiB；CPU均100%。final只首末核/close/保存，不能吞工作截止继续算法。全部来源、输出和未知δ/B保持；没有NPZ、Torch、NumPy、模型、AD、LP、exp/log或网络调用。

这些帽证明工作被明确限制，不保证任何机器都能在期限内完成。未在期限/位数/读取帽内取得完整输出就保留incomplete及原费用，Root独占是否安排显式新后继。不会把超过预算、无正alpha或舍入后拒绝包装成方法成功。

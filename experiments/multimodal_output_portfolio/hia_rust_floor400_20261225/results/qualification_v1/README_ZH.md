# Floor400 首次资格：HIA 标量 actor 与 Rust 全400状态

冻结源码 `ff2a3a1c5882a8f931863ec4c6b67c8b066b6f0b`、manifest `e02e89a99278e0b4a48a7dea3dcc88108180f62791adb291222507312ab3f274` 已完成唯一首次资格。指定的9个新增测试全部通过；另365个已有测试由selector排除，本轮没有执行。release二进制为3,594,848字节，SHA `c0f588d456dd8c4b438b37406af6cd468235e35efd5d8a35c8d9a5d73222de92`。

## 实际执行

180个固定请求含172个正例和8个拒绝/故障注入例。保留HIA ELF的真实函数进入并返回352次；Rust完成2832个实际QVI tick。原数组的146424个主比较坐标最大缩放误差为1.3877787807814457e-16。每上下文86条正例；深度0/1/2分别14/56/16条。保存F64权重的math.fsum均为1.0，按其计算的平均work为6.53125；独立有理数对账发现这些已保存F64质量的精确总和为1−2^-62，不能把舍入结果写成实数恒等式证明。

HIA执行固定的 `floor_actor(u8)->u32` 标量控制核。encoder、一次初始化、当前状态innovation law、每段16个物理tick及一次paired head由实际Rust执行；同一请求保持同一完整400状态owner。Python仅作stdlib装载、IPC、保全及保留数组比较，本轮没有NumPy物理forward。

范围限于两份原合成观察和既有floor actor。新训练、learned policy、confirmation、全HIA F64 lowering和硬件加速均不在本轮结论中。FFI单次时间原样保留，不作为全模型加速证据。

## 新cap40与拒绝前缀

新profile费用为初始化1、每次controller1、innovation1、每tick1及paired head2。成功深度0/1/2的费用为4/22/40，独立于旧cap38/39。正例3856、负例28，总work3884。paired head包含原数值读出及u8转换，不含PNG；这些费用单位不是硬件时延。

8个负例覆盖cap38、NaN variate、cross-model、unknown context、invalid return、stale reply、transport EOF及wrong artifact。前三项准入拒绝费用0；unknown、invalid return、EOF和wrong artifact各保留已付2；stale reply保留16个已提交tick和20费用。完整前缀在原档中。这些是输入拒绝或故障注入fixture，本轮ELF自身运行故障为0。

首次资格记录176个互异的被challenge session。第9个新增测试覆盖相同模型与请求字节、不同owner之间的回复拒绝。session范围为exec创建且初始化后不fork的进程。Rust对回包身份进行检查；真实ELF执行由bridge的entered/returned原记录单独绑定，回包自身不构成独立硬件执行认证。

## 来源与原件

宿主保留快照Git head为 `52063872cec9859760daf03ab85f346adea15d19`，本地物化baseline head为 `dfe9f771c1688aa74c53a2c656ef2a4a9aa98658`。它们与发布pin分别记录。原件包括完整实际工作树manifest、受测源码/依赖、256,409,600字节基线TAR、构建日志和二进制、固定包输入，以及180请求原始通信、数组和比较记录。

完整母档136,200,114字节，SHA `d029734fc32b212e5eda1e8f6d623f90fdef120d0e35d78f94bebe843f4d764f`。其中1488个payload对应1488条manifest entries，另加MANIFEST自身，共1489个ZIP成员。原档含私有操作路径，保存于Library；Git保留匿名结果及原摘要定位。

独立小原件对账核验全部172+8摘要、352个保存返回及测试日志，不重新比较大数组，也不冒称该对账已重新建立176 session身份。原首次科学比较、此后只读对账及归档成员完整性是三个分开的证据范围。

## 规定收尾与首次编排失败

scoped `just fix -p codex-hepta-neuron` 和 `just fmt` 均exit0，实际耗时分别12.110755秒与0.168117秒。最终8源码另存；Cargo/Bazel锁及受测release二进制不变。没有重编、重测或重复矩阵。独审逐字重建1179行patch：除排版、use及module排序，只在一个立即返回的terminal错误分支把冗余state.clone()改为move，保留相同F64状态与已付账本。最终源码不能替换原e02身份，也不能标为已再次执行。

收尾编排v1因把manifest行对象误作字典key，在fix/fmt前发生TypeError；原stderr与收据保留。编排改为读取row.path后才首次执行两项命令，科学源未改。公开日志只改写操作宿主路径和Nextest运行ID；具体改写数量、原SHA及派生SHA见LOG_SANITIZATION。原始警告没有隐去，也没有放宽lint规则。

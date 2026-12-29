# Natural400 聚合追加帧：保存成本修复候选

## 原因与本片边界

本片针对真实首轮的保存瓶颈。父代理已直接报告原 fullchain 在 1200s cooperative 门失败：18 个完整 dynamic tree、8 个 FD、1 个完整 VJP、5905 次 q_step；第19树未完成，下一 step 在调用前拒绝。PROCESS wall约1228.016s，user+system CPU约44.148s。另一个中途观察中，单 q_step 计算约0.000516s，而 return capture 约0.013807s、其中CPU约0.001148s。本源码准备没有重读或重算那些运行原件；正式失败身份由父代理保留。

不改原 v1 文件、正在运行进程或数学核。39动态+3静态、19FD、全部阈值和1200s work预算不变。新格式与 Meter 只改变保存表示和重复事件：不通过计划数量补填真实调用，不删除实际请求、返回数组或失败前缀。新8组纯存储资格尚未执行。

## 单一文件与完整帧

每个 Store 只新建 `RETURNS.frames`，文件魔数 HN4AF02+LF。之后仅顺序追加：

1. 固定帧头：FRAME_MAGIC、EVENT/CAPTURE种类、真实帧序号、begin长度和SHA、上一个完整帧SHA。
2. begin原文：capture含name/capture_sequence/实际completed_call元数据；event含event_sequence/tag/data。begin先写，但不单独同步。
3. 零个或多个独立内容记录：kind、长度、SHA256、原字。类型为npy/node/graph/immutable bytes。每个新记录顺序落盘，序列化途中出现错误仍保留实际已写的原始前缀。
4. commit记录：完整或明确failed状态、原帧前缀长度/SHA、实际新记录数，以及完整return manifest。commit自身也有长度/SHA。
5. 整帧一次fsync，然后用同一fd的pread逐块核当前帧SHA和文件extent；只有全部通过后capture才能成功返回到调用方。

没有pickle、动态类导入或压缩器。每个capture仍重新从当前ndarray调用np.save(allow_pickle=False)并对所得原字算SHA；bytes也重新算SHA。仅在相同kind/原字内容SHA和长度匹配时复用已经写入的不可变内容。不会跨capture按Python对象id跳过取字。对象id只用于同一次对象图的alias/cycle表示。

帧头初次建立会有一次文件同步；正常每个event或capture一帧一次同步。内容记录和typed node本身不独立fsync，不再创建每次RETURNED.json、PAYLOAD.pack、RETURN.json和return_retained事件文件。不存在“若0新内容则省略实际返回记录”的优化。

## Meter接线

共享Meter由runtime提供，当前候选blob d76c5452d368c512bc47371ff945767ab2342ab4：

- q_step将原tick_request的全部word hashes、parent_rollout和call_intent合成一个实际调用前event并同步。所有请求字仍由原rollout请求/此前step返回完整绑定。
- 一般调用保留原完整request capture和call_intent，不擅自降低其语义。
- 实际函数返回后，returned计数先真实增加；completed_call和完整值进入return capture。
- capture成功返回后才增加独立retained_by_role，旧calls的5字段不改。取消重复call_returned事件同步。
- snapshot/request capture、函数returned、Store物理保全和调用方acknowledged retained是不同计数，不互相冒充。

因此正常q_step是一次前置意图同步和一次返回同步。此为源接线计数，不是未运行的速度保证。读回/总wall/CPU仍会实际计费。

## 三种失败与acknowledgement

1. 逻辑序列化失败：若写通道健康，关闭一个明确failed帧，保留已经写入的原字内容、返回元数据和错误。不会生成完整graph或增加captures_retained。
2. 短写、写入异常或fsync/readback失败：保留原文件尾，不重试科学函数，不将半帧修补成成功。另尽力create-only写STORAGE_FAILURE.json；写失败本身也保留在调用者/外层错误中。
3. 完整return已写/同步，但其后raw cap或调用者路径失败：Store内部可记录一个物理保全完成，调用方retained_by_role仍可能未增加。单帧status=complete只证明其结构声明；外层actual exit、PROCESS、manifest、无失败/无finalization error及最后实际计数仍是成功门。

硬杀发生于序列化或同步窗口时，尚未写出的内存值不可凭空恢复。原文件中的完整/部分尾均保留，不能把调用意图算成实际完成，更不能把结构完整的未确认帧冒充整个任务成功。没有自动截尾、修补、重跑或prefix升级为完整输入。

## Reader合同

read_capture(root,name) 与 read_captures(root,names)仍给出 manifest/value/array_bytes/byte_values。manifest保留name和capture_sequence，并增加frame/begin定位、实际completed_call；旧每capture的pack路径不再存在。read_events(root)提供新event原文。

Reader一次扫描**整个当时观察到的文件**：魔数、完整帧序号和SHA链、每个原字记录SHA/长度、commit前缀身份、capture链、记录/文件上限全部核对。未知种类、重复新内容、部分尾、failed帧或STORAGE_FAILURE标记均拒绝正常成功读取。图的每个引用只能指向同一或更早帧，不允许早期返回借用未来内容。每次展开又用同一个只读fd重新读取所需原字并复核SHA；不导入保留类、不重放模型。

alias/cycle用明确object_id/object_ref保留；字典键/值及顺序、tuple/list区别、class字段、F64原字、NumPy dtype/shape与完整NPY、immutable bytes都保留。NPY header使用受限literal_eval而非pickle，并检查完整body长度及无object dtype。Fraction见下一节。

read_captures的扫描结束后，调用方可以追加新的合法读回event；新追加内容不属于已验证的该次文件快照。返回内容原字仍按记录定位重新检查。失败审计可用scan_log(allow_failed=True)核完整failed帧，但部分尾仍拒绝；这不是成功准入API。

## Fraction的统一表示

n4_fraction.encode要求type(value)恰为Fraction，拒绝子类。保存两项canonical ASCII decimal字符串：

- fraction_numerator_decimal：0或可带负号的非零整数，无+号/前导0/负0；
- fraction_denominator_decimal：严格正，无符号/前导0。

分子绝对值与分母各≤4096bit，gcd=1，零唯一0/1。decode先按长度/正则门，再转整数、核bit/gcd/零形式，并以encode逐字复核。返回typed graph和metadata都使用同一helper；没有浮点转换或JSON stringify代替精确数值。Structured/object NumPy scalar明确拒绝；原科学普通numeric scalar/NPY布局不变。

## 资源边界与接口

Store(root,seconds,raw_cap)原接口、root/bytes/capture_sequence/last_return_sha256不变，新增close和captures_retained。runner finally必须在meter.finish之后独立尝试close；close不重复fsync，因为每个已完成帧已经同步，关闭失败仍是finalization error。

- cooperative原raw cap不变，最大3GiB；一个已开始的完整返回允许原64MiB−1帧上限的保全越界后拒绝下一计算；
- 文件读上限为3GiB+64MiB+1MiB；post-cap administrative event有独立1MiB总reserve。该reserve不保证已超cap后还能写完整大索引；原outer PROCESS/counts/archive仍需独立保全；
- capture begin/commit各≤1MiB；event begin≤8MiB以容纳真实complete_return_index，不能把完整约17000次调用索引限制为1MiB而必然失败；
- 单帧≤64MiB−1；每图≤250000节点、全部原字记录≤2000000、captures≤32768、frames≤200000；
- raw字节限制不是进程峰值内存保证。实际原进程AS/CPU/FSIZE/wall门保持由各profile runner施加。

当前5模块无AST/import/资格/模型执行。实际第一次8组门通过后，根才能按各原科学合同授权运行；本片不启动它们。

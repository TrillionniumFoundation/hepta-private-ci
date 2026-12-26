# Gram v4：完整原字节的独立帧存储合同

本片仅修复 QP 事件/返回记录的存储表示。当前是源码候选，未执行新的 codec 资格、QP 或模型。原 v3 训练实际 exit1 保持不变。它完成 query16 与 static8，随后在 static 请求索引08的消费者中碰到原268435456字节总门；不能把这个前缀称为32更新完成或作最终七候选选择。

## 1. 原失败与本次改变

原 source c8c4fbbc、executor39988531，完整提交4d54b136cc18f5cb17b0e6e71c340c6526577e04。真实失败ZIP48018793字节，SHA39d70d4acd73e161616a8b1a670a998a410a8b09e196b6ff9ca5c8e11e80ac53。原FAILURE和最终QP计数身份、1050生产列/25生产头、24消费头、7367264算术尝试记录在PRIOR_V3_FAILURE.json。全部原件不覆盖、不删记录、不改成PASS。

v3限制的是未压缩完整原字节总量256MiB。v4明确采用**新的逻辑总量1GiB**合同；存储在磁盘上的完整QP帧，包括头部和payload，仍共同受**物理总门256MiB**限制。每请求的逻辑/物理门均64MiB，每记录原字节门64MiB；最多32请求加一个role频道、最多1048576记录。不能把这说成原raw256MiB门没有改变。模型自身返回原件的64MiB门、各阶段CPU/AS/Work、所有数学和科学次数保持原合同。

无跨记录字典，无采样、截尾、只存摘要或省略重复事件。codec level1，不能缩小时存原字节。压缩是存储表示，不是删除已经发生的成本。

## 2. 一条完整记录

唯一输入是既有、未改的qp_store.encoded返回的bytes，包括其JSON表示、Fraction numerator_hex/denominator_hex、字段顺序和结尾换行。新编码不会重算QP/浮点数组，也不改变plain转换。

每条记录一帧。固定104字节头使用<8sB3xIQQQ32s32s，包含magic/codec、metadata长度、全role序号、原长度、payload长度、原SHA256与metadata SHA256；metadata额外保存channel、event或artifact、逻辑文件名、本频道记录序号、event序号。metadata最多2048字节。所有计数必须是规定范围的整数，bool不是整数接口。padding和metadata必须是规定的canonical格式。

每帧独立zlib stream或raw。写前由独立解码器完整还原并逐字比较；写时循环处理short write，zero/None/越界返回显式失败；fsync后用受限pread逐字核对物理帧，随后才推进完整记录/逻辑原件完成计数。长度和摘要用于原件身份，不宣称抵抗任意恶意进程或验证了QP数学来源。

存储库同时接受收紧的测试门和固定生产门。真实QP入口不接任意codec参数，直接使用预注册默认值。所有生产与消费者仍共享原来同一个Work；压缩不创建新Work，不重置计数，不给失败退款。

## 3. 独立解码与边界

gt_frame_decode.py不调用encoder、solver或model。先读固定头，检查原长度不超过64MiB、payload不超过原长度、整帧不超物理剩余额度，再读取payload。解压唯一调用的max_length是raw_len+1；多出的一个字节用于发现超长，不能无界flush，不接受第二条zlib stream或尾随payload。必须同时满足eof、没有unused_data/unconsumed_tail、准确长度与SHA。

扫描核每频道local序号、journal序号、唯一不冲突artifact名以及全role序号。raw和compressed均保持完整原字节；可create-only还原journal.jsonl和每个逻辑artifact。全role扫描跨频道校对全局序号，但不把不同频道物理文件顺序当作实际事件顺序。

一个已解码的完整前缀不等于完整成功执行：尾部截断/坏帧必须返回显式错误。fsync失败时文件可能恰好含完整可解码字节，仍是原写操作失败。读取器从来不能用文件可解码代替actual exit0、预算满足、完整计数或原模型成功。独立还原可能输出比物理输入更大的文件，输出仍受本合同逻辑总门1GiB/频道64MiB限制；实际CPU/AS预算须由调用方施加，本片不宣称任意文件解码是硬实时。

## 4. 计数和失败前缀

日志返回同时保留：

- logical_bytes_generated：已生成的完整原bytes，包括随后被拒的尝试；
- logical_bytes_admitted：逻辑配额已预留，不退款；
- logical_bytes_completed：write-all、fsync和物理读回全部完成；
- physical_bytes_generated：已构建的整个frame；
- physical_bytes_reserved：首次write前整帧预留，后续短写/异常不退款；
- write_bytes_returned：真实os.write成功返回的字节数；
- actual_file_bytes_observed：fstat观察值，观察失败另列，绝不以预算数冒充实际文件字节；
- physical_bytes_verified：读回相等的完整frame长度；
- 真实write/pread/fsync/close调用、codec尝试和完成数、首个错误、最后一条尝试的原长度/SHA/阶段。

配额拒绝或I/O失败后不再append，独立尝试关闭当前请求与role频道，保留已写帧和实际尾部。无法写入的原字节不会被称为已持久化，也不能绕过物理门另存巨大原件。失败记录保存其原长度/摘要和实际首错；原始操作已付费用仍在Work/physical ledger。正常Work拒绝的immutable原事件先在内存截取，再尝试完整frame记录，若记录成功必须继续抛出原Limited；若日志本身失败则诚实报告日志实际异常及拒绝尝试，不能伪造Limited已抛出。

没有操作系统I/O总能成功的保证。关闭/PROCESS/manifest/ZIP的独立保全路径沿用已审实现；任何缺失、异常、资源门或非零actual exit都拒绝成功。

## 5. 为什么保持原数学/事件语义

对每个成功记录r，encoder给有限frame f，独立decoder验证decode(f)=r，落盘读回又验证f与实际存储字节相等。连接成功event记录，依其原sequence排列得到原journal字节；artifact依据原名字逐字恢复。global_sequence明确不同频道之间的发生顺序。此结论只关于已经完成的原件保全，不是QP或模型正确性的额外证明。

代码不改86个上游成员；gt_bridge、gt_training、gt_study、初始head/anchor、42列排列、sameWork、消费者KKT、三个alpha、CE/NDU门、固定B19、价格、预算与数据均不变。新存储耗费CPU/内存/I/O，不进入既有QP算术计数，另保留实际时间与usage。更小磁盘字节不等于推理收费变小，也不承诺新训练能在原CPU门内结束。

## 6. 明确继承与新资格

INHERITED_V3.json同时绑定旧六项和84项的outer与science清单：
serialization为outer7271b6…/science361c55…；assembly为outer8c1e97…/sciencecf5234…。早期交接把内层SHA叫outer的文字错误在本片来源中纠正；旧文件不变。继承程序核全部旧outer原字节、其完整source/executor、ADMISSION/PROCESS/EXECUTION、同环境和95个当前不变数学/报告依赖，再消费原六项/84固定结果。没有旧算子或资格重演。

旧日志I/O测试不构成新codec的资格。本片先固定22纯codec/I/O案例，包含独立stream还原、原记录不变、频道顺序、坏头/坏payload/夸大长度/解压炸弹、逻辑/物理/记录/次数门、short/zero/raised write、独立关闭和正常Work拒绝。所有fixture原输入先落盘；完整返回/异常、实际帧/尾部和计数在断言前保存。仅一项产生1次纯Work拒绝计数，拒绝发生在算术前；0QP solve/0model/0旧输入/0训练。

codec新预算20/25CPU、512MiBAS、35秒协作、40秒child wait、45秒父deadline、90秒操作器。其失败不能触发训练。原训练540/550CPU、2GiBAS、560协作/570child/600父/900操作器、20M算术、32更新96候选和512MiB归档门完全保留。新codec版本与实际zlib动态模块SHA/版本在资格中观察，训练必须相同；不冒称标准库跨环境压缩字节天然相同。

若另获授权，v4从原anchor完整执行原query16/static16，明确是新版本新尝试，并非旧24步断点续跑。原v3全部成本与部分结果另存。取得完整新结果之前没有新32完成、选择或收益声明。

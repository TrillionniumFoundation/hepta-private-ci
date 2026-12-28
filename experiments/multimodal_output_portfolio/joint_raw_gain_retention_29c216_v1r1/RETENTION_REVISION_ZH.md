# JointRawGain V1R1：完整标量 tuple 的无损表示修订

状态为 **SOURCE_ONLY，未运行候选、编码器资格或新数学**。V1 的源码、唯一失败 normal 与全部已封前缀均保留。这里不把失败重标为有限差分失败，不把本修订当作原运行完成，也不自动启动第二次运行。

## 1. 已知故障与尚未知的库存

原 manifest 为 `9159d14f07ed49e988f6ae9b8c3a684fe4da53c3e07be16b95aae18858f6d5ff`。原 normal `1a2baed00f5-49c7-3c80` 在 `gain.target_free_probe.request` 的完整记录阶段触发 `Predeclared complete typed-node byte budget`。调用包装器先记录 request，再调用 probe，因此触发该错误的 probe 没有执行。

完整 PROCESS 原件为 493991 B，SHA256 `5223ca9f1c64c083209e09ac42704a303b3867966bf5d9c97aeae6a787016d8a`。它报告 763 个已完成逻辑记录、6 个完整 stencil 图、24 个唯一候选返回、124231688 B 的唯一未压缩 blob、72948312 B 的磁盘证据和 3870 个文件。数学阶段墙时为保存的 185.45099497609772 秒；实际 user/system CPU 为保存的 57.668017 与 1.021241 秒。完整前缀回读通过不等于资格数学完成。

INDEX 的已知身份为 1546304 B / `f3449049dee0634f36eb4ecd7ca20a865f81f72235c4af043c6fdd1d8baf1bbe`。作者尚未完整取得该原件，不能给出未经读取的逐 label 字节归因、最终完整矩阵占用或节省量。当前故障诊断是由完整 PROCESS 和源码确认的子门失败。后续完整库存审阅独立保存，不根据摘要补造旧 request。

## 2. 为什么原 CAS 不能保证重复骨架复用

旧 `Encoder` 对每个逻辑图从零编号，并把局部 node id、array pool slot 与完整 scalar tuple 放入 `nodes_jsonl`。`Store` 只对整个分片做内容去重。相同原 tuple 被嵌入不同 request、return 或完整 forward 时，所在分片的局部编号和上下文变化，不能因此复用同一分片。

本源存在长的纯标量 tuple：公开 packet 的原整数 values/missing，候选 positions/slots，flow.indices，以及 reverse 的原 F64 dot_terms。这里仅说明真实源中的重复边界；尚不将任何一项称为全部超限的唯一原因。

整体外置 packet 不是本修订：`packet.memories[m].missing` 与 numeric `flow.indices` 可以是同一 tuple。把它们分别恢复成相等但不同的对象会改变原逻辑图别名。整 flow 也与 candidate receipt 有真实跨边界引用。因此 V1R1 只压缩没有容器后代的纯标量 tuple。

## 3. 唯一新的表示规则

满足以下全部条件的原 tuple 才使用紧凑表示：

- 长度 64 至 65536；
- 元素全部是 builtin `int` 且在 signed int64 范围，或全部是 builtin `float`；
- 该 tuple 不是本完整逻辑图中任何 mapping key 的容器后代。

其它 tuple、list、dict、27 种类、NumPy 数组、bytes，以及全部原 stencil 图仍按原表示保存。不把 bool、NumPy scalar 或混合 tuple 转为其它数值类型，不裁剪整数，不量化浮点，不用文本小数重建 F64。浮点元数据即使是负零或非有限失败前缀也保存原 8 字节；它们不会成为合法科学输入的声明。

新的 `gain_dense.py` 用固定 little-endian `q` 或 `d` 保存每元素 8 字节。全原 bytes 进入原有 blob CAS，并受原 232 MiB raw 总门和 240 MiB evidence 总门约束。保存对象包含编码种类、长度、完整原字 SHA 和原 blob descriptor。source 中的 marker 只是引用，不替代原 payload。

每个逻辑图对每个原 tuple 对象分配独立 instance。相同对象的重复引用复用同一 marker；字节相等但对象不同的 tuple 得到不同 marker。catalog 内容可共享，逻辑对象不得因此合并。只包含不可变 scalar 的 tuple 没有容器后代，故这种替换没有被隐藏的跨边界容器别名。

## 4. 无损性和 ACK 义务

设原可接纳逻辑图为无环有向图。节点为原 tuple/list/dict、类、array 或 bytes；scalar 按原 codec 的值/字语义处理。对每个可压缩 tuple 节点，令其 marker 保存唯一原节点 instance，并令 catalog 保存元素类型、顺序和全部 word。

对图结构归纳：普通节点仍由原 Encoder 保存其类型、字段/元素顺序和局部引用。压缩节点的元素可由 kind/count/原字唯一恢复。原共享节点先经 `memo` 命中，因此只对应一个 marker 节点；两个不同节点不能使用同一 instance。恢复器先按 marker 身份缓存新 tuple，故共享与非共享关系均保留。全局 mapping-key 预扫描使任何原可哈希 key 不会被中途替为不可哈希 dict。原 stencil 的跨边界别名拒绝规则保留。

生产者在 ACK 前完成：原 tuple pack；原 blob 写入、fsync 和全字读回；unpack/repack 与逐元素原类型/原字比较；完整 projected typed 图写入；原 GraphView 全字段、数组字和别名比较；比较报告落盘。任何失败不返回 durable ACK。close 和独立 reader 再核 catalog 全字、每图全部 instance 闭合、完整 typed 图，并恢复原 tuple 给语义 consumer；不得把 marker 当成数学输入。

本证明是表示等价，不是新候选数学的有限差分结果；不会由旧失败中缺失的 request 构造一份假原件。

## 5. 原上限、矩阵和失败语义

480/60/540 秒、CPU500/540、AS3GiB、16MiB skeleton、32MiB stencil、232MiB unique raw、240MiB evidence 与总256MiB原件上限全部保持。16MiB 门仍计实际写入的完整 `nodes_jsonl` 原字；新增 dense payload 另计入同一原 raw/evidence 总账，不能不计费用。原 per-return durable 与单图 materialize32768 门保持。

新 codec 的长度、实例、深度与访问门都是明确拒绝条件；不会自增精度、降保全级别、批处理 ACK 或重试。每逻辑图的完整展开 scalar words 还受 16000000 门约束。保存后的实际占用才可报告，不能以预期压缩率宣称必定通过全部矩阵。

数值 primitive、probe、directions、parent、experiment 以及全部 193 继承依赖保持原字。`gain_contract.py` 只改唯一新 normal key；原科学 PROFILE 保留，明确它是同一数学矩阵的新 retention revision。所有原20 forward/80 candidate/2reverse/8candidate VJP/2readout VJP和 warmup/四固定方向不变。新 source MF、独立输出目录、root 审阅与当前 host preflight必须分别真实绑定。旧运行的已发生 CPU、I/O、候选及失败永久作为历史，不合并成一次成功。

## 6. Reader 与后续因果对照

独立 `verify_saved.py` 显式要求 V1R1 representation/schema，并先恢复所有 dense tuples，再应用原 forward/candidate/receipt/FD 保存值连接。旧 V1 reader 不能不经修订直接准入新表示。额外的 `runtime_hia_joint_raw_gain_causal_reader_v1` 若接入本版，也必须对同一惯性图流进行上述展开后再核原2 readout和center/probe/reverse连接；本包不把该尚未接线的额外 consumer 自动列为已运行。

源级正确性审阅及未来纯保存数据检查均不是新的模型、目标或质量调用。任何后续科学 START 只由 root 根据完整旧库存、源审与真实资源门决定。本修订作者没有执行 candidate、tuple codec、区间、FD、模型、H 或远端作业。

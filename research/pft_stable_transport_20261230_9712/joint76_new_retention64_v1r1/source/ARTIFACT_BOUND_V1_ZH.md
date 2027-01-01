# 完整产物上界、固定工作和仍待运输绑定

仅源码准备。以下是固定shape和输出上限的静态算式，不是实际运行计数或耗时预测。

## A. 完整原始模型输出

单条保留：

- logit：50304 × 4 = 201216 B；
- hidden：128 × 4 = 512 B；
- 包内call_id：1 × 8 = 8 B。

合计201736 B/调用，固定128调用共 **25,822,208 B**。每包32调用，原始payload **6,455,552 B**；原字节 `kl_io.py` 的三份NPY header与ZIP_STORED开销门≤698 B，所以每包≤6,456,250 B，四包≤**25,825,000 B**。四包和12个NPY全部保留，不减少词表、不用摘要代替数组。包内重复call_id以明确capture目录及全局forward记录区分。

NPY固定little-endian F32/INT64、C order、v1 header≤128 B；ZIP使用原确定性写出器，三个成员call_ids.npy/hidden.npy/logits.npy，无pickle、无Zip64、无额外字段和注释。归档器只读这些新文件的原始字节并SHA，不再次解码NPZ。

## B. 当前outer精确静态上限

| 类别 | 数量 × 每件上限 | bytes |
|---|---:|---:|
| 四完整NPZ | 4 × 6456250 | 25825000 |
| 四event日志 | 4 × 262144 | 1048576 |
| child stderr | 1 × 1048576 | 1048576 |
|完整科学RESULTS | 1 × 1048576 | 1048576 |
| LOAD_SCHEMA | 1 × 262144 | 262144 |
| EXCEPTION | 1 × 262144 | 262144 |
| INTENT | 1 × 32768 | 32768 |
| child stdout | 1 × 65536 | 65536 |
| PROCESS_LIMITS | 1 × 16384 | 16384 |
| token冻结与泄漏报告 | 2 × 65536 | 131072 |

17种raw文件合计上限 **29,740,776 B**；EXCEPTION正常成功一般不存在，但仍预留完整失败记录容量。源码/data压缩bundle≤262144 B，另附freeze≤65536 B、archive manifest≤65536 B，归档payload≤**30,133,992 B**。

ZIP_STORED外层最多32成员、各ASCII路径≤128字节，固定无extra/comment、不用Zip64。ZIP结构开销≤32×(30+46+2×128)+22=**10,646 B**。完整归档≤**30,144,638 B**，严格小于30MiB=31,457,280 B。

外部OUTER_RECEIPT≤262144 B，故本包两件收取对象上限 **30,406,782 B**，严格小于32MiB=33,554,432 B。正常运输层还可另预留≤1MiB给实际可执行源码、prefetch/外层transport原始记录和必要日志；加后≤**31,455,358 B**，仍在32MiB以内。运输层必须逐件列出并实施此1MiB门，不能因本式存在就忽略自己的产物。

sourcebundle的全部源/data解压payload≤524288 B、成员≤33，压缩后≤262144 B。这是归档source副本的门，不替代正常Colab实际 executable .py≤262144 B门；后者在未来byte-only最终构建时按实际字节核验，目前尚未构建或准入。

成功与完整负科学结果必须携带全四包。结构错误、超预算、进程被杀或未知终态不承诺完整成功包；partial raw留原地，不截断成貌似完整数组，不在失败后重做科学。受限读取/封存失败如实记录，不能宣称全部失败字节都已经跨网络收齐。

## C. 固定工作与成本口径

1. 原始分词：1次tokenizer构造、64encode、64decode，上限32token，最少8token。冻结输出与泄漏门完成以前模型初始化0。
2. 泄漏：240条旧元数据归并为76种token前缀；新64按固定顺序，仅metadata集合/前缀/8gram比较。逐对完整前缀检查最多76×64+64×63/2=6880次，代码给16000硬门；8gram每新条≤25个。拒绝路径保留真实已尝试计数。
3. 模型：1个实例、1次safetensors load、1次strict copy、1次既有候选安装、1次finally完整父head恢复。4个顺序capture hook实例，恰128forward。输入位置恰2S≤4096。
4. 精确native保持：64个完整outside字节比较、192个编辑坐标精确差、64全词表argmax比较、64原1/5000门。此处复用旧已审helper源码，未重跑旧资格。
5. 近似KL：128批50304项exp=6,438,912个标量参数、128归一化F64和、128scalar log、64完整词表KL和；underflow及负舍入统计保留。
6. 完整模型参数哈希正常5次，每次76项。checkpoint/输入/源前后全hash另计。F32同hidden/未编辑行一致性为直接逐位检查，不假设所有未来prefix都一致。
7. 四NPZ各一次write；不重新读取旧NPZ，不创建权重，不执行solver/RNE/反传/优化器，不生成自由文本。

`io` 是新I/O helper与原写出器显式记录的逻辑读写计数；源码hash辅助函数、第三方loader、mmap和原生库的所有内部系统调用并未逐字节插桩。不可把该字段称为全部物理磁盘I/O。完整owned child的CPU/user/sys/RSS由wait4给出，包含真实导入、tokenizer、模型、hash、F64统计和结果序列化；父outer成本与归档成本另外列出。

子进程CPU450soft/460hard，wall480s；AS8GiB是虚拟地址限制，RSS真实记录；1CPU/nice≥15。outerCPU500/510，550s墙钟，归档10s，owned cleanup5s。550s从outer入口起，含child/cleanup/archive；固定正常运输prefetch另≤30s，不能混说已包含在child成本。

本轮不存在实测速度改进/总体保持率/概率误差条。具体运行是否在预算内、是否完成64条保持门，均等未来唯一实际的完整记录。

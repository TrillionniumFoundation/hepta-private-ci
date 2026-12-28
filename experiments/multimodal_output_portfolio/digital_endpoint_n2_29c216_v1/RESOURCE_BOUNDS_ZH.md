# 固定工作、字节与峰值范围（尚未实测）

## 1. 数据和进程分离

生产 bridge 在已经存在的完整 N2 producer 进程中复制端点，不能用消费者512MiB上限代替原 producer 的模型/图/codec上限。它不重新分配原 owner、不并行另一个生成器。原producer须另有真实内存/磁盘/CPU/归档准入；本包没有给予生产科学执行许可。

消费者是独立 CPython stdlib 进程：1 CPU，nice≥15，RLIMIT_AS=512MiB，CPU soft200/hard230秒，work180秒+至多close60秒，整体绝对≤240秒；建议外部normal wall300秒用于进程和原工具保全。所有值是预声明上限，**不是性能预测**。

## 2. 完整原数据大小

每 bundle 输出词为16448+3072+16000+12288=47808，每词8字节。48 bundles共18,358,272字节；两份root400另6,400字节。192个payload完整保留；原已钉 codec 的每payload≤32768B，所以全部payload≤6,291,456B，386个数据文件合计≤24,656,128B。再加最多4MiB的CAPSULE，合计≤28,850,432B，固定总门32MiB。这个界来自真实固定shape/codec；没有用2GiB泛化cap掩盖实际数量。

386数据文件+CAPSULE；完整两metadata各≤4MiB；root typed收据索引≤16384、原work ledger≤4096 named calls。完整13个外部来源文件分别≤32MiB，流式核SHA/EOF，内存中不常驻其正文。它们仍作为原始依赖保存于原位置/原档，当前小结果档只再次保留两份完整输入metadata。

## 3. 精确数学固定图

成功固定9对完整调用：

|类别|数目|
|---|---:|
|来源准入|1|
|ln2初始化|1|
|完整行返回|2|
|完整上下文返回|5|
|成功 journal records|18|

每行 exp interval=5路由+4风险+5动作CE+4×9质量CE=50，log interval=5个CE×2=10，signed cubic=4。两行100/20/8。五个两点context再加10 exp、10 log。所以总110 exp interval/220 endpoint exp、30 log interval/60 endpoint log、8 signed cubic/16根端点/3104二分迭代，以及一次ln2级数。64个起止整数符号比较另外明确，不计成新实验。

exp128阶×固定六次平方；log128项；每原子primitive完整返回cap为exp endpoint2304B、exp wrapper384B、log endpoint1024B、log wrapper384B，signed cubic4096B、tanh wrapper1024B。每行trace不超过188个条目，保守序列化上界低于512KiB；两行调用返回连同字段与结构设2MiB/record。内部原Trace最大1024条，只在单行活跃，处理下一行时释放前一个完整trace；最终结果保留的是必要行结果，不复制两份trace。

Math.MAX_OPS=2,000,000是固定保护门，不代表Python指令数。整数中间4096bit、区间endpoint384bit、固定192bit尺度。超出任何门均真实拒绝，不能裁剪尾字来保存成功。

## 4. 实用峰值模型

消费者文件读块1MiB；两个原metadata最多8MiB。JSON原字/解析对象与恢复的Word/Fraction对象会暂时重叠。按完整限定的两个行、48 hard记录、八个400-state/8-feature native投影、4096 ledger条目与16384 receipt条目估计，结构性常驻由这些小对象主导；不持有192payload或192输出大数组的完整bytes。

保守规划：metadata与Python对象留192MiB，输入/ZIP读块与临时编码留32MiB，strict单行trace/整数与结果留32MiB，源码/解释器/导入余量留128MiB，合计384MiB的规划额度；512MiB为硬AS门。**这不是对任意CPython构建/分配器的形式化RSS定理，也不是一次已测峰值**。只有实际受控运行的PROCESS/normal可证该环境是否足够；本包不因此放宽源或自动加内存。

producer bridge 的最大新增单数组转换是16448个输出词的临时有限性检查和bytes（数组本体属于原图）；其full graph峰值另由原producer证明/实测。所有生成/codec的实际调用仍在原ledger，这个模型不称其运行免费。

## 5. 证据与磁盘

冻结源payload总≤2MiB、成员≤200；消费时复制全部源原字。成功18records，cap32留给失败；每record≤2MiB，但总evidence≤24MiB先于write实际检查，不能把32×2MiB当已准许64MiB。两份inputmetadata最多8MiB，完整source≤2MiB，两行完整trace保守<1MiB，contexts/INDEX/RESULT/PROCESS保守≤2MiB，给定24MiB总门有余量。

ZIP cap25MiB，输出prefix+ZIP共至少预留64MiB空闲。ZIP每成员完整SHA/CRC/EOF和整档SHA在关闭期限内进行；cap不保证任意机器一定在期限完成。最终receipt outside archive，失败时已完整成员不删除，部分ZIP不得改标完整。

source install独立≤55秒/CPU50秒/256MiB，只做ZIP/hash/AST，0candidate函数。它不占当前消费者9调用矩阵，也不能当实际interval资格。

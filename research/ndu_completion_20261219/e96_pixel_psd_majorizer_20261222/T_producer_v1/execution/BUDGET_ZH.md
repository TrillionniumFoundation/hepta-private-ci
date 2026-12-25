# 有界 T producer 预算

本文件是源合同，不是实际费用记录。唯一拟派 produce：H 300秒、工作240秒、最终收尾280秒、2 GiB、CPU100。有限16例在同进程先完成，随后3seed；任一非预期异常停止，无重试或新key。Root填实际AUTH并独占派发。

## 原封不动复用的边界

原 e96_qual_owner_io.Book、pixel_entry_io、word_stdlib_runtime、e96_io、baseline_io、bounded_npz、pixel_npz、pixel_study.admit 全部按原字节加载。Book 原4000调用初始化门，158个运行库文件及模块/maps门保持；新 Account 所有实例先合计检查，未使用旧 successful-only 费用。

源注册表55外部文件450250 B，另本入口固定文件与自身MF；source_pass上限96件/2 MiB，两遍完整读。声明文件闭包不等于目录所有项，不读控制侧件。只有已登记15个Python模块从已读原字节加载；sys.path仅原stdlib两目录，原-B/-I/-S/-X prefix完整保留，NumPy/Torch/model导入拒绝。

显式Book读276 MiB、数据Reads读232 MiB、两次maps共最多2 MiB+2B、bootstrap至多5779 B，合计仍小于512 MiB。checkpoint另核全部实际返回和；Book包含最终所有输出全hash的读取。不是声称总OS/import/codec I/O逐字计量。各分区或总帽触发均失败，不临时调帽。

## 输入与解压

固定64输入总105735223 B，正常首末两遍211470446 B、128次数据文件读。每次预留原声明长度+1 EOF字节，全部预留211470574 B，实际EOF返回0；160调用/232 MiB帽，普通文件/无跟随/完整SHA/读取中metadata相同门保持。

64=10共同来源+3×(1完整trial+16数组卷+1STEP600)。旧72+inner表明确删每seed slot/summary/decision/reference四项，加3个原checkpoint；只保留历史2/3/2标签作baseline来源，没有重选点。每个whole NPZ完整SHA读取，解压只选 baseline六计数族+完整qplus，以及index/IDs；候选与图像/梯度的压缩字节仍包含在whole-file读取费里，未解码这些成员。

53次NPZ打开=48基线+3W+原data两次；437个成员=48×9+3+2；60/500硬帽。selected payload总22941696 B，加各成员最大2048字header+12前缀与单EOF预留后不超过23842353 B，小于32 MiB解压帽。ZIP内部CRC/解压/中央目录属于真实过程时间，所有返回解压字节均经过旧Reads预约及消耗。

checkpoint新薄适配只允许完整pin对应的原archive；全部中央目录唯一、普通top-level ASCII .npy、最多256项/总声明payload原64 MiB帽，只有固定W成员解压。不能宣称未知完整checkpoint成员表已由源码手工枚举；原archive整SHA与原21role/原E96 W身份实际绑定，非W载荷不解码。W NPY仍走原有限F64/64×32/C序头核。

## 全调用算术

原law每输入至多4240登记整数操作、4810检查，完整320叶和110质量均实际重构。额外mass求和110、T构造4644、Fold96；1536行至多13962240操作。目标512次预计算131584；3W最坏25158；1536顶点884736，3均值864。实际producer合计整数操作≤15004582，检查≤15881638；38912个IEEE字，0 Fraction数值构造。

16固定oracle另计，纸面上界整数操作825000、检查827000、Fraction600、IEEE17000；包含两个全512顶点例、511行负例、极端字及失败的16385位。合计取宽上界17m操作/18m检查/1000Fraction/100k IEEE，严格低于Account实际门20m/26m/10000/200000。全调用实例共17个；expected rejection的attempted/returned差不减掉。原exact_cost导入时1个Fraction常数另列。比较、索引、JSON、struct、SHA、Python/GCD内部计入wall/CPU，不伪装为登记算术。

## 输出与收尾

三组各pointwise512×96、vertex512×96和summary；9个数学文件+ORACLES+原7个元数据=17个正常最终文件。每系数非负hex、最多2220位；每行再次检查64 KiB；每gzip原32 MiB raw、64 MiB compressed单文件、全部数学输出184 MiB门不变。元数据预约8 MiB，最终32文件/192 MiB门不变，逐文件fullSHA后再核目录集合、RESULT/MANIFEST和元数据write pin。该有限资源合同不承诺所有抽象极端F64矩阵都能在固定输出/读取分区内完成；超帽真实失败，不截断系数。本次实际输入为固定三原archive，所有实际输出费用另保存。

普通need、IO、deadline和Work预算首错均由entry primary锁存；cleanup另列。返回的系数、已写行、当前行、所有实例费用与未完成seed保持。deadline在最终RESULT前异常也先锁存并尝试有界失败结果，之后真实非零；stdout后还有最终门，外部H仍由Root实际收齐。内部passed不代替H终态。

# English384 tmpfs 原件运输合同

## 固定输入与当前已知事实

原科学 H 固定为 rog/1a2b44c649a-d253-34b2d，request digest 073e5da834e34efaf3d86a80cb2de2a2512ca78cf8e531b8ba040961db6ec36e。已普通发表的 H_STATUS/H_READ 证明原 H0、完整终态和双 EOF；本运输不重跑它，也不从 summary 推断策略改善。

输入目录是 /dev/shm/ndu-english384-reference-282018167c22-v2/run_v1。已全读的 OUTPUT_MANIFEST.json 为232415B / b35e931a5175dbf5afd7e5ff293fc23911045c115bfd3b5bad0bb3f221f5ca42，1979 members 加 manifest 自身恰1980文件、13364883B。RESULT1954816B的pin取自该manifest；作者未读取其科学内容。

按原 OUTPUT_RETENTION 合同，另保全固定 transport_v1/AUTH.reference.json 与 MATERIALIZATION_RECEIPT.json。Root提供的完整pin已填入CONFIG；作者没有另取这两件原文。它们共23696B，运输总计1982件/13388579B，均受同一个4096件/256MiB总帽。原source_v1源码、模型和运行时目录不复制、不修改。

## 一次有限执行与写范围

唯一新目录是上述root下 retained_transport_v1，必须不存在。程序用隔离系统Python3.14.4、固定-c源码与整份CONFIG SHA运行；配置必须由Root批准并填本运输源码的普通publication。未知或终止过的请求保留原key身份，不自动换key重发。

只创建新的 ORIGINALS_0000.tar.gz 等有限分片及 MAPPING.json、RESULT.json、TRANSPORT_MANIFEST.json。目录0700、文件0600，NOFOLLOW/O_EXCL/dir_fd持有目录；不存在删文件、替换、覆盖、model/fit/Owner、subprocess、network或原科学代码import。原Python可执行文件只按旧完整pin读首末，不宣称这构成数值库epoch。

原H与当前manifest完整准入、精确原目录集合、全部原件第一次SHA/CRC/metadata读取及新空间预约均在首次写入前。所有原件只能以O_RDONLY打开。旧root成员metadata及run/aux目录身份首末不变；新子目录导致root自身mtime改变是声明的写入。不能据此宣称不存在并发外部writer。

## 无损分片与映射

采用与旧PEN包相同的确定性USTAR元数据：mode0600、uid/gid/mtime0、uname/gname空；gzip level6、mtime0、filename空。实现改为流式，不把全部原件或整个tar放进内存。

逻辑路径按字典序排序。tar内部名固定为 members/0000.bin 等，MAPPING逐项保留逻辑路径、原始完整pin、原始9字段metadata、CRC32、tar名、分片名、header/data offset，以及三遍原件观察。原始文件名不丢失；归档的归一化元数据不冒充原文件metadata。

压缩期间第二次全读每个原件，要求与第一次完整身份相等。每片写完fsync并完整读回压缩SHA，同时有界流式解压验证单gzip member、CRC/ISIZE、EOF、无尾随数据及整个解压tar的完整SHA/CRC。随后第三次全读全部原件并核原目录集合/metadata不变。原始逻辑文件按固定顺序拼接的total CRC32另记，不能用CRC代替SHA。

每片完整解压tar<=48MiB，低于Root现有gunzip的64MiB硬帽。每个原件<=16MiB，全部原件<=256MiB/4096；最多9片。当前实pin精确对应一片14735360B tar；该片gzip硬帽15783936B。不得因某一压缩失败而删掉文件或以子集冒完整。

Root返回后应逐项核：
1. 完整gzip字节pin和CRC/ISIZE；解压tar字节数/SHA/CRC。
2. USTAR合法普通file、固定次序/名称/size/零padding及两个结束block；无额外成员。
3. 依据MAPPING的offset取每个原件，逐完整bytes/SHA核对原manifest、MF自身和两auxiliary pin。
4. 全部1982个原件映射与实际目录清单覆盖；原H/新H分别闭合。metadata纳秒必须保留原JSON字节或用精确整数解析，不经JS Number重新序列化后冒原文。

## 有界预算与失败

新运输独立H180秒、工作140秒、收尾170秒、512MiB、CPU100。显式请求读2GiB、写288MiB、32768读/写calls、16384opens、64fsync、16ownedFD。原科学256MiB写帽原封不动，压缩/解压、额外全读、hash、CRC、stdio和metadata输出单独收费。stdlib隐式导入I/O、分配器与物理I/O没有由这些静态计数证明。

当前已知一片压缩预算之外，再预约8MiB mapping、4MiB result、64KiB transport manifest及16MiB空间余量。短读/短写、gzip膨胀超帽、超时或空间不足按固定界失败，不扩大。实际耗时和内存充足性仍未观测。

任何失败保留原件与已经创建的运输prefix；早期输入准入失败可不创建运输目录。失败收尾只在剩余硬帽内尝试原件复核。终端结果/manifest写于最后目录close前，因此其中passed不是充分证据。最终close/fsync/deadline/stdout错误必须使H失败。Root须同时验新H0、最终summary、全部终端文件和压缩原件；否则保持失败或未知，不覆盖原科学结论。

本包source-only；当前全部运输actual为空。tmpfs的文件在完整返回并正常Git读回前继续保留，H日志durable不等于这些文件已持久落盘。

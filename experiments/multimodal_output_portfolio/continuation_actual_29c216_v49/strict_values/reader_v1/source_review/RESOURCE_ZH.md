# 有限资源与失败前缀

reader：单 CPU，RLIMIT_AS 1.5 GiB，normal 2 GiB；CPU soft/hard 240/300 s。
从 ENTRY 开始 work 600 s，close 120 s，总绝对 720 s；normal 780 s。
工作超时/SIGXCPU 先锁存 expired，并武装 min(entry+720,timeout_time+120) 的 hard `_exit(124)`，再抛出专用 BaseException。
重复 close 不延长；所有收尾、receipt 和最终 stdout flush 使用同一个截止。硬期限只保证已经 durable 的前缀。

固定实际输入为 20,106,016 B/1024 原成员；每成员≤16 MiB，全展开≤32 MiB。包括完整原 ZIP 作为新 reader 输出成员，原始字节没有被摘要替代。
独立输出≤96文件、48 MiB 复制原件、16 MiB check stream、64 MiB stored ZIP；全读取计数≤1 GiB。
失败写入未 ACK 的文件在有限收尾内 fsync、稳定 inode、完整 SHA 后按实际 prefix 收入归档，并明确列入 unacknowledged_prefix_files；存在此项不得成功。
先保存原 request/normal/input，再做语义断言。失败 check 先逐行写入/fsync，随后抛错；根的完整 normal 继续保存真实 exit/两流。

内存依据实际结构而非模型预算：整个20 MB ZIP在内存；原8.0 MB INDEX 与703成员 pin表只解析一次；原 INDEX 限16,384 entries /16,384 CAS /8,192 dense目录。
每 selected 图≤512 nodes、8 parts、2 MiB node JSON、64 KiB array words、1,024 dense words；156 图实际总1,781 nodes/16,859 visits，实际单图最大213 nodes/896 array bytes/400 dense words。
CAS LRU≤32 MiB；原 selected decoded 值只包含 scalar/小向量，全部156个上界为79,872 typed nodes与159,744 dense words；不会载入权重/模型/目标大数组。
JSON 元数据、zip/member暂存、GraphView索引及Python对象为此预留到1.5 GiB硬限制；没有声称测得 RSS。此次源码作者不运行峰值夹具。

数学检查量上限：136原记录、156选图、1,561 primitive返回、713有限摘要、16最终root端点；check stream≤40,000条，每条≤16 KiB。
source ≤128成员/8 MiB，安装 source ZIP≤2 MiB/128成员、CPU40/50 s、AS256 MiB、绝对120 s、normal150 s/512 MiB。
安装器只AST，不 import源模块。完整封包后以最终源码字节/AST报告为准；所有运行实际仍为null。

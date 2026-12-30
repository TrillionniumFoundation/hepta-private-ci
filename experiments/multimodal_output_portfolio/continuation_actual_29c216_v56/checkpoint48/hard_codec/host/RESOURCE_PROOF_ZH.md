# 完整有限输出、时限和内存边界

## 不变的有限算术

两行×13 case=26；原 score 每案 31,360 数值项，因此 815,360 项；原 byte-DP 共832格。原独立 checker 还保留16个完整 mutated record 和拒绝谓词。所有正/负案例由原 CASE_SPEC 和原代码固定，宿主没有按结果选择子集。

输入十原件215,904 B。新增完整 source ZIP 硬帽1 MiB、全部展开4 MiB/128成员、单件1 MiB、目录64/深度8。源码总量及 AST 静态计数在交付核验中另有实际字节结果；这些计数不能代替语义审阅。入口在任何候选模块导入前核完整 source tree、manifest、ZIP 和 root review。

## 本机 science 文件账

非退款 Store 合计硬帽7 MiB、64文件，每名UTF8≤128 B/深度≤3。以下为每个成功路径角色的上界，不把共享文件漏计或假设压缩：

| 角色 | 总帽 |
|---|---:|
| 全九数学原件（含两份完整 head 和26行case） | 2.5 MiB |
| 完整新 SOURCE_ORIGINALS.zip | 1 MiB |
| SOURCE_MANIFEST.original.json | 128 KiB |
| SOURCE_BEFORE / SOURCE_AFTER | 256 KiB |
| RESOURCE_BEFORE / RESOURCE_AFTER | 256 KiB |
| ROOT_REVIEW.original.json | 128 KiB |
| PROCESS / STATE / FAILED_PREFIX（三写位，失败也不删） | 384 KiB |
| stdout.original / stderr.original | 128 KiB |
| FILE_INDEX | 128 KiB |
| **列出角色合计** | **4.875 MiB（5,111,808 B）** |

总7 MiB独立门仍逐字执行，表中剩余2.125 MiB不是任意新输出授权；实际仅上述角色。成功20正文+FILE_INDEX=21成员。失败可有FAILED_PREFIX及不完整的已写角色；输出枚举只允许原 reservations 里的文件。每个 stream 在每次写前预扣字节，部分失败不退款，不能通过重试同一路径增大总量。

ZIP 不使用压缩、不使用ZIP64、多盘、前缀或注释。每成员local固定30 B，central固定46 B，两个文件名合计≤256 B，EOCD22 B，因此即使取64成员，额外≤64×(30+46+256)+22=21,270 B。7 MiB+21,270 B=7,361,302 B，严格小于8 MiB。ZipFile 的 header 覆写和任何异常 close 都走同一个 CappedZipFile high-water≤8 MiB，不能凭失败分支突破。

raw work和whole ZIP同时保留；report/receipt各≤128 KiB且在 ZIP 外，避免循环pin，合计逻辑上界15.25 MiB。开始的64 MiB/1,024 inode gate还留有文件系统和已有源以外余量；这是保守容量采样/逻辑内容控制，不是文件系统或并发独占性保证，不预分配占用别的任务空间。

## saved 和 metadata

saved完整输入 originals总≤24 MiB，其中producer whole ZIP≤8 MiB、normal≤256 KiB、start/status/report/receipt各≤128 KiB、最多16个log原页每页≤512 KiB。Cache以原字流写到新前缀，再验证整SHA；中途读错保留已写部分。所有被消费原件只读一次，末尾核token不变。Source ZIP/MF、INPUT、所有验证输出也在同一非退款32 MiB raw/384文件门下；独立RESULT≤4 MiB。完整own ZIP≤36 MiB；同 ordinary ZIP overhead 上式，32 MiB+384×332+22=33,681,942 B<36 MiB。外部report/receipt各128 KiB。开始128 MiB/2,048 inode门，失败/中断仍只保证已持久前缀。

metadata用相同标准库有界I/O，完整读待用 descriptors、保存INPUT和完整源，raw≤4 MiB，ZIP≤5 MiB/64成员，起始32 MiB/1,024 inode。它不导入或调用独立算术检查，更不填root flags。

## 时间、内存与关闭

science/saved/metadata最早脚本语句记录STARTED并立180 s硬闹钟；之后Budget给120 s工作、至多60 s关闭，关闭deadline=min(原绝对180 s,实际关闭起点+60 s)。SIGXCPU也进入同一关闭窗口；关闭中任何再到期立即exit124，不延长绝对时限。CPU90/120，AS256 MiB，NOFILE64、CORE0，单CPU，nice≥15。

source、input、expanded ZIP及所有cases总量有上述有限帽，但 Python 对象开销不是仅用原字节数就能证明的。AS256 MiB是实际强制门，未把可完成性当成静态定理；若对象开销或硬件慢导致失败，原前缀完整保留且不得自动重跑。normal层的memory/timeout更宽以容纳服务监督，不能反过来让候选突破自身AS/时间。

安装器独立90+30/120、CPU90/120、AS256 MiB、stdin≤1 MiB，source逐件O_EXCL/AST/全字验证；参数、源码payload和完整normal都由delivery实际构建并核尺寸。不沿用原Colab runtime或任何假定的空闲资源。

# Dyadic 运输容量 V1

三种量分别记账：①worker完整原件及重复ZIP，②返回的三个用户artifacts，③collect集合加实际平台两流。科学40 MiB不表示任何一种完整运输总量，也不表示聚合内存。

| 集合 | 文件数上限 | 单文件 | 全量上限 |
|---|---:|---:|---:|
| 科学原输出 | 108（正常104） | 原逐名帽，最大2 MiB | 40 MiB |
| actual：科学+CHILD_GATE+两科学日志+运行回执/manifest/失败 | 128（正常109） | 最大2 MiB，运输控制另≤512 KiB | 48 MiB |
| 静态科学/运输/前置/RUN + PACKET与内层public source | 最终实测，原件归档总≤256 | 最大2 MiB | 2 MiB |
| 两ZIP | 2 | 各32 MiB | 按完整50 MiB原件上界及逐成员开销计 |
| delivery | 1 | 512 KiB | 512 KiB |
| 完整worker原件+重复ZIP+delivery+外层public source+host文本 | 全部实测 | 各自门 | 104 MiB |
| collect：两ZIP+delivery+平台stdout/stderr | 5 | profile单artifact32 MiB | 68 MiB |

原科学每件帽之和35,192,814 B，含4个失败额外名称，低于40 MiB。这里只用40 MiB门保守算运输，不能替代原OUTPUT_LIMITS逐名检查。

实际运输附加空间保守预留8 MiB：两条科学日志各≤2 MiB，CHILD_GATE≤2 MiB，RUN_RECEIPT、ARTIFACT_MANIFEST、OUTER_FAILURE各≤512 KiB，总≤7.5 MiB。正常107件pre-receipt、109件最终actual；失败最多108科学+6运输=114件，低于128。

静态payload本体≤786432 B，PACKET预留1 MiB，内层PUBLIC_SOURCE预留256 KiB，总≤2 MiB。builder必须实测原packet/source，public source≤262144 B、解压后packet≤1048576 B，每payload≤2 MiB、packet成员≤96；不靠压缩后的bytes掩盖展开总量。

归档共≤256个ASCII路径，每名≤240字节；ZIP_STORED固定开销以每件512+2×路径字节保守上界、每组4096 B起算。两ZIP总开销≤256×992+8192=262144 B。因此50 MiB原件加两ZIP最多50.25 MiB；两组各31 MiB body边界且单成员≤2 MiB，贪心分组最多2组。无>32 MiB临时完整ZIP，空组22 B。

worker上界：50 MiB原件 +50.25 MiB ZIP +0.5 MiB delivery +0.25 MiB外层public source +0.125 MiB host文本 =101.125 MiB，门取104 MiB。返回用户artifacts上界50.75 MiB；再加最多16 MiB平台两流为66.75 MiB，collect门取68 MiB。平台reserve不是已观察bytes。

原件任何partial/失败均保留；满盘/硬终止可能无法新增控制文件，不能承诺失败后写盘必成功。容量越界导致非零或未完整收取，不能删证据补成PASS。当前profile/环境仍须正式当前只读绑定，未执行任何科学。


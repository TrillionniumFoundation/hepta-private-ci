# F64 V2 运输容量推导

状态：SOURCE_ONLY。以下为执行前可审的上界，不是实际输出大小、当前云资源或聚合内存实测。

## 1. 分开计容

| 集合 | 文件数 | 单件上界 | 全量上界 |
|---|---:|---:|---:|
| 原科学输出 | 正常153；允许274 | 原逐名帽，最大4 MiB | 64 MiB |
| actual：科学、2日志、CHILD/RUN/manifest/失败 | 正常158；最多288 | 科学/日志4 MiB；控制512 KiB | 80 MiB |
| 静态源、前置、RUN及PACKET/public副本 | 最多96 | 每payload2 MiB；packet1 MiB；public256 KiB | 2 MiB |
| 全部待归档原件 | 最多384 | 最大4 MiB | 82 MiB |
| 四个固定ZIP_STORED | 4，空组也是合法ZIP | 预写31 MiB；返回帽32 MiB | 预写high-water总帽83 MiB |
| delivery | 1 | 512 KiB | 512 KiB |
| worker原件+ZIP+delivery+外部源/host预留 | 实际逐项检查 | 各自帽 | 168 MiB |
| collect五个用户件+实际平台两流 | 5用户件 | ZIP32 MiB | 104 MiB |

科学原153正常文件逐名最大值合计37,324,032 B；使用MNE数学上界时为32,084,482 B；首个非预期结果的保守完整留存为44,664,192 B。运输不以这些较紧数替代原64 MiB科学门，也不改任何科学逐名帽。

科学之外，两日志各4 MiB，CHILD_GATE、RUN_RECEIPT、ARTIFACT_MANIFEST、OUTER_FAILURE各512 KiB，共最多10 MiB；64+10=74 MiB，因此80 MiB保守留有余量。允许274+6=280文件，288帽仍有余量。正常153+两日志+CHILD=156；加RUN及inclusive manifest为158。

科学进程启动的bootstrap首先把FSIZE降至4 MiB，再读binding和exec。父进程归档需要32 MiB FSIZE。两日志仍须ECHILD后实测各不超过4 MiB；父进程本身的FSIZE不能冒称所有早期解释器故障日志都已获4 MiB强保证。任何日志超帽保留原件并使收取不通过，不截断旧日志。

## 2. 展开后的静态量

构建器须逐件实测完整57科学源、全部运输源、五份前置+运输freeze和RUN。payload本体总和≤786,432 B、成员≤94；另预留PACKET 1,048,576 B和内层PUBLIC_SOURCE 262,144 B。因此静态≤2,097,152 B，文件≤96。压缩后的public源码≤262,144 B不能替代展开量校验；外层同源码副本另在worker预留256 KiB。

V2完整PACKET/RUN已由只处理文本/JSON/SHA的作者元数据流程冻结；具体压缩后source.py及其容量仍待Runtime受审renderer物化，当前没有执行该renderer或科学。原静态帽保持，作者包另附精确静态字节检查。

## 3. 四组的严格贪心上界

每条ASCII路径≤240 B。给原件i权重 w_i=bytes_i+512+2*len(path_i)，其中ZIP_STORED固定local/central headers、CRC/size字段及目录结构开销由512常量保守包住；每组另起4096 B。实际标准库输出为固定时间、无额外字段、无ZIP64、无压缩，无中间全量ZIP。

总原件≤82 MiB，最多384条；故四组总计划权重≤82 MiB+384*992+4*4096=86,380,544 B，严格小于83 MiB=87,031,808 B。单条最大权重≤4 MiB+992。按逐名顺序next-fit，在计划值超过31 MiB前切组。若需要第五组，则前四组每组都大于31 MiB-(4 MiB+992)，它们合计已经大于107 MiB；与全部≤83 MiB矛盾。因此最多四组，不假定一定仅两组或三组。未使用组仍写22 B合法空ZIP。

BoundedStream在每次真实write前，以文件high-water增长预扣该组计划帽与共享83 MiB总帽；seek覆盖已有字节不退款，失败/短写后也不退已扣额度。每个容器≤31 MiB<32 MiB。所有已存在partial ZIP均另读实际bytes/SHA；读不到时observed=NULL，但计容仍用此前非退款high-water，不把partial遗漏为0或声称ZIP有效。

## 4. 包含重复和日志的总界

保守worker≤82 MiB原件+83 MiB归档+0.5 MiB delivery+0.25 MiB外层源+0.125 MiB host文本=165.875 MiB<168 MiB。

collect≤83 MiB归档+0.5 MiB delivery+16 MiB平台stdout/stderr预留=99.5 MiB<104 MiB。预留16 MiB不等于已观察平台日志量或平台限制；最终reader必须读取实际两流大小。host两流合计另核128 KiB。每个实际控制文件、delivery自身和manifest自身均计入，不在完成manifest后再补未计数worker文件。

失败仍保留原科学、日志、partial容器；硬终止、满盘或不可写文件可能使新控制记录未落，不能保证所有失败都形成完整交付。超帽/缺件必须失败，不删除证据补成PASS。此包不声称获得aggregate memory限制证明。

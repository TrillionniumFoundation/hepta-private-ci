# P v11 原字节接收导出器与约20项复核
版本：prepared v1。只保存候选源码与纯数据核对；本作者没有执行导出器、H、科学源码或修改 Git ref。
## 冻结入口
源码 Git 13cb066d12ac8d520c4671c995b81c7ea61b5093，11504 B，SHA256 16bed2ebae2a40cbaa232fc3f831cacccc842a88cff6a4a30c26d75f3f7a4b1f。
输入 Git 9fab0ed01647c01030b74635b6f4c0f3b4caafc8；正常 PROCESS b9af2a5872ba332d7138458cb65baeadd68d28f9；create-only CREATE 5e8c01fbd261eb39ead0de835fdbc877bf1c75c0。
剩66原清单 9081f831aff4f73aca9aa214b391c1f15c6da926：每条与实际 P result 相符，总1081176 B。此前86件由ROOT接收；本作者不冒领其payload已核。
SELF=/home/qian-qi/HeptaRuntimeTasks/ndu-verified-byte-export-20261218-v1.py；只允许v11/media_01或v11/bank_01作为输入root。
本次新输出=/home/qian-qi/HeptaRuntimeTasks/ndu-byte-export-p11-remaining66-20261218-v1；不写入输入root。复用源接E时必须另冻实际E清单、fresh输出和唯一PROCESS。
## 数据管理预算及输出
普通/usr/bin/python3 -I -S -B -u；60s外层、256MiB MemoryMax、CPUQuota100%、nice5。源码只设50s自身alarm/checkpoint，不修改RLIMIT/路由/权限/控制器容量；无网络、子进程、模型、numpy、PyAV、ffmpeg或候选模块加载。
完整stdin≤262144 B，精确SHA前置；1..512唯一relative names；总输入≤8388608 B，单文件≤1048576 B。源码自身也按外部bytes/SHA核对。
输入root各层以O_DIRECTORY|O_NOFOLLOW打开；文件O_NOFOLLOW、普通文件、nlink1；lstat/open/fstat/末lstat七字段相等且全量SHA/size相等后，才将其原字节分段base64。
版本词为dev:ino:size:mtime_ns:ctime_ns:mode:nlink的十进制字符串，防JS损失纳秒整数；它是明确POSIX观察词，不伪称H opaque version、不要求复制后的inode相同。
JSONL每行恰file_index/offset/bytes/data_base64；不含媒体变换。单part≤49152 B，最多256part；独立完整readback核part字节。manifest≤262144 B；parts+manifest以及失败partial的写入预留总额≤12582912 B。
每次写入前预占整个预期长度，失败partial不释放预留；新目录/文件create-only。失败可留下partial或complete=false manifest；硬取消/出版失败可没有可接受manifest。没有fsync/掉电耐久保证。
成功terminal summary给manifest bytes/SHA；接收端必须同时核正常数据job succeeded/0与summary.complete、manifest.complete及全部part。error/publication failure不可从留下的complete字段单独接受。
单个源文件读时前后稳定不等于全152或295原子快照；manifest明确physical_extra_file_absence_verified=null和readonly_lease_established=false。
## P纯数据复核清单（无需加载任何科学源）
01. 原件身份：完整normal terminal f60944aa8d75a08f1de273195e17d58738f03d12对应P job1a28cbe464c-774e-773b；result 426be53f88f6fddd68de196095832cdc64c5a37b为25986 B/SHA183505307d517a381032a1665358de8598506c5216d2c07ecdef6848ba5c6d8b；manifest 3d9d8d2cbba7e0d78a37137432fea477756fc232为23320 B/SHA17f1c78bb36e3ab4c7853b14030e470425956acdc88264ee9a4f1ea2a77b4ef8。
02. 先按raw UTF8 bytes核size/SHA/Git，再parse；拒绝重复JSON keys和非有限数，计数用真安全整数。原H/旧receipt含宽stat数字时保原文本或lossless tokens，不JSON.stringify重造原件。
03. H terminal须succeeded/exit0/not timed_out/output_complete/output_durable/terminal_publication_confirmed；P stdout是1544 B摘要，不是25986 B result。完整日志身份另核，不把result当H认证。
04. result实际schema仍epic16-natural-media-preparation-v10（P源码未改）；要求complete=true/exit0/decoded_contexts16/encoder_forwards0/pending_context,pending_original_hash,pending_output均null，source_unchanged/originals_unchanged=true。
05. completed_files恰151唯一项、每项严格name/bytes/sha256，sum=2091399；result不自列，外部加入其25986后恰152/2117385 B≤4194304。每个小件cap和result≤262144独立核。
06. 151名称白名单必须精确等于6个evidence、128个packets/ii/{inputs|targets}.{text|image|audio|video}.{txt|png|wav|avi}、16个provenance/ii.json、MEDIA_MANIFEST；ii=00..15，mode/扩展按原固定配对，provenance不在packets/ii下。规范化名不得绝对路径、空组件、点/点点、反斜杠或重复。白名单只证明声明集合，不证明物理目录无extra。
07. 每个已接文件完整原字length/SHA等该151条或外部result针；receipt自报、工具只给info、base64日志预览都不能代替完整payload。任何重复接收必须字节相同；冲突保全并拒绝。
08. result.media_manifest与completed_files中的MEDIA_MANIFEST项必须同tuple，且匹配实际manifest原字；manifest.complete/schema/candidate/runtime/closure/assembly hashes逐字段与result和冻结来源相符。
09. 六evidence是candidates.original.json、assembly_receipt.original.json、assembly_status.original.json、assembly_input_identities.json、runtime_lock.original.json、source_manifest.original.json；原件副本应逐字核等独立Git源，identity index只核新生成内容与其身份，不称它重建全部原metadata正文。
10. packets恰16且顺序等P03_26,P26_30,P28_23,P32_07,P02_13,P11_21,P04_26,P07_18,P06_02,P09_01,P14_03,P08_25,P15_11,P16_02,P12_05,P22_105；candidate_index、video_id、00..15目录/provenance一一对应，不排序掩盖错位。
11. participant_id与冻结candidate相等且等ID的P前缀；前8 eval、后8 train，participant sets严格不交且16人唯一。此证明固定cohort隔离，不能外推总体独立或自然泛化。
12. 每packet.inputs/targets分别4项，顺序text/image/audio/video，扩展txt/png/wav/avi，路径严格packets/ii/{role}.{mode}.{ext}；mask=[1,1,1,1]。每条tuple须同时等result清单和provenance中该role列表，避免input/target置换。
13. text target原字可按candidate.target_utf8_hex/叙述UTF8逐字核；输入与目标以独立角色路径/身份区分，不强求SHA互异（退化媒体可能同值）。既定media.extract先固定corruption再pack，E forward只取packet.inputs；本数据检查不重新运行损坏算法或encoder。
14. provenance的candidate_index/video_id/window、4video queries+image、audio插值/覆盖字段与冻结schema/candidate一致；只验完整JSON与精确有理token关系。没有原解码帧/PCM数组，不把trace hash当重新解码/重采样证据。
15. packet.original tuple与result originals_before/after逐项同，16原件顺序/总1956384776 B、publisher MD5与candidate相符；此仅交叉验证已有hash记录，不声称本次又读取1.96GB原视频。
16. source_manifest原字必须是eb64b5551820aa2f75b2cd2e0e02f98cc16d02e2/SHA5801486f0a43fc245ce9667ff7bb04eba383a4e953e2df38dea0f0ef1cd887b5；5科学源tuple不变，media针为4cb5612。runtime_lock d428…/实际ABI与恢复来源分开记录。
17. 本次实际result的metadata_input_receipt是445 distinct/5730161 B≤8388608，含重复与末重读的总量14223531 B/1001 calls；旧说明的5728332不是本次v11实际值，历史保留但不得作本次通过值。index保其来源边界，selected708 part正文P未独立读、failed-parent正文按原合同；失败/unknown不改成功。accepted/semantic_quality_established/readonly_lease仍false，不能由本接收判大模型或训练通过。
18. 导出阶段另核INPUT66与9081清单、SOURCE/PROCESS和正常终态；manifest.source/input/roots/expected counts一致，files次序与INPUT一致且每个前后版本相同。manifest自身独立SHA以及part名称唯一/连续、每partsize/SHA、总≤12MiB/≤256与实际接收全原字核。
19. 按part_index顺序逐行parse严格4键；验证file_index、非负安全offset/bytes、规范base64、decoded长度、无缺口/重叠/多余记录，累计各file bytes并重算原SHA。将66重建件与ROOT已有86件按完整152白名单合并；本阶段不运行任何producer/codec/模型。
20. 最终只宣布expected152原字收齐/身份与JSON契约通过；physical extra-files absence、跨文件原子snapshot/未来immutable lease仍unknown/false。给E仅绑定真实P manifest/result/closure与正常来源；E未运行前64-forward/bank及训练准入仍pending。
## 异步容量与正常批读
当前tool schema明确operation_start默认owner immutable key retention128/global512；完成和operation_result分页不删除/过期身份。没有公开“取完释放key”契约；cancel也不保证释放。ROOT实际占用/容量未知，不从约41推精确余额，不改容量、owner、权限或重启腾位。
旧逐件97+E176至少273新请求身份，尚未计文件多chunk与info/status；并发变小不能解决retention上限。既有operation_id继续分页不产生新native operation。
导出JSONL是合法ASCII/UTF8。对正常新output每4part一批，read_multiple_files(max_file_bytes=49152,max_response_bytes=262144)，raw上限196608；仍须把JSON escaping/外层元数据计入256KiB，工具失败整批无partial，错误不算原字。
约30part只是本66的静态量级估计，以实际manifest为准；batch数=ceil(actual_parts/4)，manifest大于64KiB时另正常binary分页，使用同文件version。operation_result对每批仅独立16KiB原SDK payload页，需先完整核其hash/类型，再提取4part原字。
原生同步批读或binary_read不创建operation_start key；若SSH不稳需要异步，仅为这些有限batch建新key。所有已用operation identity/错误均保留；remaining容量不够即报告实际拒绝，不绕过。后续E exporter必须独立原始INPUT/PROCESS/输出，不自动启动。

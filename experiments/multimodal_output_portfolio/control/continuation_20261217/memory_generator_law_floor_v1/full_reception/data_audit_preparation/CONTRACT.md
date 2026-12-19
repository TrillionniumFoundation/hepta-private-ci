# Memory101 独立保存数据验收合同 v1

1. 本源是数据接收验收器；没有科学模块 import、AST、compiler、encoder、actor、decoder、codec、optimizer、exp/log 或区间引擎执行。原科学 job 1a28ff2e54b-774e-9a10 的结果及失败质量门保留。
2. 当前 local executor websocket 返回 HTTP 502。ROOT 明确授权准备独立 normal desktop process 进行同一保存数据验收；本作者只准备，不启动。
3. 固定输入是 XZ 5,060,864 B，SHA d89d8e20457dfe4a9710e250fc3a3f56ef9262e0aec101cc0593d9361cabf49e；path/version 在 INPUT 原字内，使用 O_NOFOLLOW、regular/nlink1、固定五字段 version 和七字段前后 stat 核对。纳秒字段以字符串/整数保存，不经 JS Number 改写。
4. LZMA FORMAT_XZ、64 MiB memlimit、单次最多 36,323,603 B 输出、CRC64、eof、unused_data 为空；原 ZIP 必须精确 36,323,602 B / SHA b236b7ae88aedde615a52a9cb1ef60362d55c341714ccaf1c514c85e2b216c7c。拒绝额外流及尾字节。
5. ZIP exact 101 名称来自固定96 child caps＋5父路径，全部 STORED，原总字节36,307,634；无目录/特殊文件/加密/extra/comment，逐 member 原字读取触发 CRC，并核完整 SHA。文件只在内存读取，不执行或提取原源码。
6. 外 manifest 是100+self；child manifest 是95+self；verification prefix 是94。逐件完整比对尺寸、SHA 和 namespace；父、决策、开发、proposal、质量、距离及3 interval 原件再与独立 normal 小件读取哈希对齐。
7. 固定 RUN 和 BANK 原字嵌入 INPUT，完整 SHA 独立核；continuation 精确使用无LF canonical b631，而 functional tuple 仍使用带LF framing，保持真实来源角色。
8. 40个保存树记录＝16旧引用＋24新树；每树9节点、76 canonical payload、73全路径。对所有保存 policy F32 分数按精确有理数重新作合法菜单 Hamilton counts，保留零 count 和 STOP/失败。
9. 只对24新bundle的1,824段核连续 offset、长度、单段 SHA、bundle完整 SHA、19×4模态及目标身份；16旧树的bundle只作为旧引用元数据，不虚构为本ZIP内原媒体。
10. 从保存的有理 component-quality 重组每条 joint quality、完整fee、reward及ties-even Q32、1024/8192完整概率；不把这些元数据重组称为从媒体重新评分。三个新及两个旧 strict input 原字必须由全部正概率原子精确重建。
11. 三份新严格区间仅核原字身份、输入对应、保存端点和精确差，不重算 exp/log。32 candidate-own-law 质量与冻结门以 Fraction 精确比较；原 strict CE 与32项非退的交集决定 HOLD，旧 uniform strict-B 保持单独 false。
12. 三份完整3308492 B checkpoint核 SHA、F32有限盒、布局，固定策略切片[57088,57548)460 B逐字不变；HOLD保原 class/weights/functional tuple。完整位移用整数2^-149表达重组，不把总位移新增为验收半径。
13. 新proposal的14块 gradient SHA 与已完整接收的 prior validation 原字映射相接；新101自身没有 full-gradient arrays、soft checkpoint、全部private feature/logit。保存repair字段可核，不宣称独立重放其margin或post-soft R8。
14. baseline train与原reference逐字段等（仅bundle路径名差允许）；HOLD retained dev与原reference同值。开发顺序由已审W和保存flag支持，不冒称有另一独立时钟轨迹。
15. INPUT 102300 B，source 37744 B；固定磁盘读取 XZ 5060864 B＋source本身；stdin另计。派生ZIP36323602 B和成员36307634 B在内存，RSS实际待测。只两个成功输出 REPORT.json与FINAL.json，各≤1MiB，总≤2MiB；没有新原件复制。
16. 独立数据预算：normal120s、MemoryMax512MiB、CPUQuota100、nice15；源100s cooperative、110s alarm、CPU100/101、AS512MiB、FSIZE2MiB。不是对原科学600/576/1GiB/96MiB预算的修改。
17. fresh output_01 create-only；失败保留下来的REPORT/prefix及可写FINAL，硬kill/OOM/存储错误可能阻断最终记录。不重试、删除、覆盖或新开科学作业。
18. executable及-I/-S/-B/-u沿已实际成功的XZ normal PROCESS ccbefdaa1e04e5e6758503af0c5cd83ce68179f8。CREATE 使用当前真实字段 data_base64，不沿历史 content_base64误键。
19. ROOT 需要先用正常工具建任务父目录、create-only发布此完整source并核SHA，再按冻结PROCESS执行一次；本作者没有调用binary_write/process_start。
20. 当前程序未执行；完整101独立验收结果与资源实测均为null，不能从已有小件220检查或原父passed推导本程序通过。

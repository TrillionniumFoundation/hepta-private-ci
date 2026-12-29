# 静态资源与真实限制

这些是预声明硬上限与shape账，不是实测峰值或完成承诺。新的normal只能在根实际资源准入后执行；当前Colab readiness不能替代本包固定ROG环境/native原件。

## 生产者

work3600s、closing900s、entry总4500s、normal4800s；CPU4200/4500s、AS3GiB、单CPU。原native子进程额外CPU20/25s、AS128MiB、单command5s/累计I/O60s。聚合normal3GiB可比单进程AS更早失败，不声称二者之和获分配。

第一次work结束或到期时只设一次 `min(entry+4500,math_end_or_expiry+900)`。工作超时先武装此绝对硬截止再抛WorkDeadline；所有关闭/保全/ZIP/receipt/flush共用同一期限；到期杀本run拥有的native并 `_exit(124)`，无重I/O宽限。

原件unique raw23GiB、evidence24GiB、run metadata128MiB、ZIP_STORED25GiB、现场free64GiB；logical16384、evidence文件200000。每文件64MiB，source64MiB，archive report128MiB，receipt2MiB。capsule两份合计不超64MiB，独立于Store但计入完整run总门。当前run archive使用 evidence+128MiB总门，各分项取交集。

## 完整shape与存储账

真实每node四输出长度和47808 F64，raw另同长度，physical state400词。36节点独立复制的raw+output为27,537,408B，state115,200B；144payload各≤32768B即4,718,592B。合计原数字文件≤32,371,200B，加每端CAPSULE≤4MiB仍小于40MiB；每端288数据文件+1CAPSULE，两端578。没有用压缩率抵消原件门。

SSE proposal18次，每次最多5列×(两类47808输出/raw+400状态)×8B，终端种子数组总字节上界69,131,520B（不是同时常驻峰值）。只有before16个liveactive context，after不保留反向。原模型参数共享，原物理trace及原typed capture逐图封存；reader只持小关系投影≤64MiB，逐图关闭，不累积全档raw。

每图nodes2MiB、parts8、pool32MiB、dense实例128/总词1Mi、stencil实例16；全node16GiB、stencil128MiB。旧原27类门不放宽；所有超门均失败保留，不截断或只存摘要。源码调用矩阵限定真实工作数量，文件/字节/AS门限定保全路径；无法仅从shape证明Python对象峰值或I/O时长，实际若超门应报告资源失败，不据本声明追认完成。

ZIP_STORED包预算：最多200768个受限短路径member，原件总≤24GiB+128MiB，local/central headers+ZIP64及索引开销保守留256MiB，和仍<25GiB。现场64GiB足供同一原目录+完整ZIP及控制，不能免疫共享磁盘被其它任务消耗。

## 独立reader与安装

saved reader另一次normal：wall3600s（normal3900）、CPU3300/3500s、AS3GiB；完整checks64MiB、输出256MiB、ZIP272MiB。无候选/模型/codec/native/梯度/区间求值。超时不重跑科学；另版恢复或分片须新的明确授权与协议。

安装/预飞各60s/CPU40,45/AS256MiB，normal80s；只stdlib。source安装完整ZIPcreate-only、SHA/CRC/EOF、AST/compile-only，原文件chmod只读。预飞24旧公共/runtime原件逐字核，target export仅stat，直到实际新72seal才允许其正文。

不能将本完整all-path+全图资格当低开销训练。后续独立训练模式可保留可复现输入/参数/完整终端与梯度/约束和真实计数，定期冻结严验证；必须另名，不删本资格原件或冒称每步完成全alias审计。

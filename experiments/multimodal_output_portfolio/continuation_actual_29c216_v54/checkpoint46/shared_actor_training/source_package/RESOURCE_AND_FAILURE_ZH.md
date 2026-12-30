# 新训练与独立保存验收的有限资源/失败协议

## 1. 源与数学工作量

源树最多256 payload、展开32MiB；完整 7787 依赖逐字保留。无动态下载、模块注入、H/service/lease/native/codec调用。两入口只用 Python 标准库，启动 `-I -B`，不产生 pyc。

训练固定16轮、每轮最多2候选、至多32候选；另一次 initial self-evaluation，总计最多33完整评价。每次复用原构造器至多81 risk enclosure、162 scalar point/isqrt、2508 centered variance 项；合计2673、5346、82764。每个评价调用一次原无 isqrt gate。保存 reader 至多另调用33次原 gate，只检查保存平方见证，不重新求根或求策略。每 gate 独立硬帽162risk points、19440pairwise variance 项；真实 relations 等计数逐份保留。

每阶段最多82次 actor prediction pass、3280 dot product、29520 scalar product。16轮 heuristic 排序和每候选18次两行整数赋值是新增有限算术；最多576次赋值，非零项另计，32个完整矩阵最多1440个参数词。每个完整参数矩阵、排序表和候选都留存。只有接受时 current matrix 更新，最多16次。原 Work 的 parameter_updates=0 只描述风险构造器自身，真实 head 更新数另列 accepted_updates，不混淆两者。

## 2. 绝对时间和 CPU/内存

| 项 | 训练 parent | 保存 parent | 每个原 gate child |
|---|---:|---:|---:|
| work wall | 1800s | 1800s | 120s |
| close | 120s | 120s | 至启动后150s |
| parent 绝对截止 | 1920s | 1920s | parent 另在155s强制关闭 |
| 正式 normal | 1950s | 1950s | 不独立发H，由parent单个拥有 |
| CPU soft/hard | 600/660s | 600/660s | 90/120s |
| address space | 768MiB | 768MiB | 512MiB |
| file size hard | 32MiB | 32MiB | 16MiB |
| open descriptors | 64 | 64 | 32 |

parent 和 child 继承同一个单核 affinity，normal 限 cpu100%。最多一个 child 存活，父子 AS 之和1280MiB，小于正常1.5GiB门。CPU 是每进程限制；不把 parent600 秒冒称所有 child 合计限制。保守逐进程上界为660+33×120=4620 CPU秒，同时单核和1920秒绝对窗口进一步限制实际可用时间。逐个 child 最坏155秒之和并不保证33个都能在1800秒内完成；触帽必须 FAILED，不能省略候选、延长旧时钟或假填完整训练。

work SIGALRM/SIGXCPU 引发显式失败；进入 close 后的 alarm 必须 kill 当前拥有的进程组并 os._exit(124)，不能被普通 except 吞掉。`ACTIVE` 只登记本次 Popen(new_session) 的单一 child。超时只杀自己拥有的进程组，不碰其他任务。

## 3. 存储和原件闭合

训练输出最多4GiB/1024文件，入场额外可用门8GiB；saved输出最多2GiB/512文件，入场3GiB。8GiB 是本任务未来训练/读回的保守逻辑预留，不替代原 DS 目录的容量证明，也不是文件系统全部元数据占用的无条件定理。

每次 child 在 launch 之前不可退款预留3×16MiB，覆盖完整 stdout、stderr 和 RESULT 或 FAILED_PREFIX；33次共1584MiB。其他写入同样先预留 bytes/attempt，再 O_EXCL、full write、file fsync、逐目录 fsync、完整readback。失败不会退款。所有路径 UTF8≤512字节、深度≤8。每个新文件≤32MiB；source/input/normal/report另有更小读取帽。实际数据超任何帽则失败，不截正文。

训练复制完整 extraction≤128MiB；不复制原 DS 51GiB logical ZIP，也不创建第三整档。各候选风险输入≤32MiB，actor/参数作为 gate 原件必须各≤16MiB。输出总体4GiB门对成功和异常写入共同生效；单项上界不保证全部最坏组合必成功，预算不足必须保留失败，不能把未写候选称HOLD。saved reader流式逐文件核完整训练目录，最多一次读取32MiB原文件，不把4GiB全部载入内存。

receipt绑定OUTPUT_MANIFEST和本包source MF；manifest绑定所有当次文件。SOURCE_BEFORE/AFTER 完整重读相等，所有已经读到的输入fd/path token在结束再核。saved reader检查manifest/receipt自身也在4GiB和1024文件预算内。正常stdout完整打印receipt，必须通过H的完整日志EOF/未截断/耐久门。

## 4. Failure、HOLD 与资格

HOLD是完成评价后的合法结果，包括区间未严格分离、另一候选有更大lower或并列被first规则选走、或本轮没有正teacher violation。它不能隐藏已评估的负面结果。

FAILED是来源、算术、gate、资源、输出或关闭问题。每轮先保存PLAN（含两个待选参数），每个candidate先保存REGISTERED；失败时写candidate FAILED和全局FAILED_PREFIX，在绝对close内保留已有durable prefix。尚未执行项只是未完成，不能记作HOLD或成功。任何硬 kill、磁盘/stream超帽或源变化都可能只留下此前耐久原件；合同不保证失败时生成完整归档或receipt。不能复用失败key自动重试。

独立 saved reader只准入成功退出、完整normal/stdout/receipt、完整文件、source稳定及全部16轮完成的训练。原失败不通过更换标签变成PASS。没有实测CPU/速度/存储改善结论。

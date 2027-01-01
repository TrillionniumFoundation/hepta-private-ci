# 保存中心残差桥：native 资源与完整保全合同

状态：SOURCE_ONLY。这里的预算是新任务的准入上限，不是实测运行时间、产物大小或完成保证。原 Colab CPU600 / 96 MiB 合同和原作业均不改变。

## 1. 固定工作与原件

数学源仍为原 30 件包 `7f748fd72fb0c4851b3ec1198ea4df0e6ae58cd9` 内的七个 runtime 文件，逐字不改。新入口仅把原三轨迹包装器改为同一 `OriginalPointModel` 加三次原 `center_bridge_case` 调用，以便每个 case 完整落盘后释放；点模型和 case 函数本身没有后继版本。

| 工作 | 成功菜单要求 |
|---|---:|
| 新点模型构造 | 1 |
| 原 case 函数 | T0 / T1 / T2 各 1 |
| raw32 步数 | 25 / 128 / 2 |
| 状态点 / layer0 输出点 / decoder 点 | 310 / 155 / 3 |
| 数学源点 | 468 |
| 整数平方根 | 620 |
| 仿射行 | 38,928 |
| 权重坐标 | 1,551,360 |
| 仿射端点乘积 | 3,102,720 |
| 单独 root-free LOCAL 输入适配 | 9 调用 / 465 行 |
| 新 LOCAL 最终输出界求解 | 0 |

`cases_started` 和 `adapters_started` 在对应函数即将调用时增加；返回计数只在实际返回后增加。START 文件只是调用前计划，不替代 entered/returned 事实。旧四半径 0、2^-24、2^-32、2^-40，以及全部 T0/T1/T2 均保留。

输入共 22 件、8,680,336 B，最大件 3,974,784 B。它们是原已验 RAW/META、完整索引/owner/worker/源码身份、四份已保存 norms 和原 GLOBAL TRACE。运行重新接合其字节及结构，不重新提取 norms，也不调用旧 GLOBAL core。原 191,173 检查是前置历史事实，不计作本次新执行。

## 2. 每类逻辑输出的源级包络

完整 JSON 使用固定 hex-rational 编码，不经过大整数十进制转换。每个 Grid case 的运算数上限 30,000,000，原语条目上限 250,000，监测 Fraction 位宽上限 16,384；这些原门保持不变。新序列化器另限深度 80、每流 30,000,000 个节点、整数/Fraction 每端 65,536 位、文本叶 1 MiB。

下表是按实际源的字段和有限循环计算的保守成功日志包络；异常会在更早前缀终止。硬 2 GiB 逻辑门始终是独立最终限制，不因预测而跳过。

| 归属 | 最大条数 | 每条预留 B | 总 B |
|---|---:|---:|---:|
| EXP_MINUS_POINT | 167,136 | 4,096 | 684,589,056 |
| PHI_POINT | 39,680 | 2,048 | 81,264,640 |
| 整数根条目 | 620 | 16,384 | 10,158,080 |
| 状态坐标记录 | 9,920 | 16,384 | 162,529,280 |
| 仿射及相关保留向量 | 38,928 | 8,192 | 318,898,176 |
| near-pair 坐标记录 | 4,960 | 65,536 | 325,058,560 |
| 其余 JSON、适配声明、结构记录 | 1 | 134,217,728 | 134,217,728 |
| 合计 | | | 1,716,715,520 |

计数来自如下调用图：

- 310 个状态点各 32 坐标，共 9,920。每坐标的 channels、duration、两衰减最多 14 次 exp 点包围；两个 far 分支最多 4 次 phi 点包围。
- layer0 gate 最多 155×32×2=9,920 次 exp；三个 decoder 的 64 hidden 各至多两端，共 384；784+4096+4096 个输出各至多两端，共 17,952。故 exp 总数至多 167,136。
- near-pair 只在 layer1，每步 32 坐标，即 155×32=4,960。
- 原语只保留最终 31/32 阶包围和计数，不把每个 Taylor 中间项列表追加到日志。
- 状态坐标项已包含其 drive/time、call/put/hit、duration/gap 和两状态的区间；仿射项还预留 gate/mix/out/decoder 中对同区间的重复 JSON 表示，不能按 Python 引用去重假定只写一次。
- 完整有限 binary64 实数提升的绝对值小于 2^1024、分母不超过 2^1074。归一向量交于 [-6,6]。有限密集层输出和残差前值的量级小于保守 2^2058；向外 dyadic p≤192 的分子因此不超过约 2252 位。非 tail exp 的约简输入不超过 192，成功记录的 4 KiB 预留包含所有重复区间；tail 路径只保留大 magnitude 和短结果。phi 输入在 [-1,1]，2 KiB 预留足够覆盖其定长字段。
- 根条目允许平方能量的约 4202 位分子、2153 位分母，以及左移、根整数和全部端点，16 KiB 另留余量。状态/仿射行的上述 dyadic 量级明显低于其 16 / 8 KiB 预留。
- 通过原 near helper 的输入每端至多 256 位；在进入 helper 前失败的外层 h/t 记录仍受源级 dyadic / norm 范围约束。64 KiB 预留覆盖外层记录、重复 result 和内部固定次数幂式；不放宽原 256 位拒绝门。
- 其余 128 MiB 预留包括每步至多 24 个一般 Fraction、每适配行至多 18 个一般 Fraction、三次 48×3 norm 字段，及归一向量、能量、identity、原始 anchor 十六进制和错误元数据。单个 16,384 位双端 Fraction 的编码小于 8,256 B；这些一般字段占用小于 104 MiB，余量覆盖上述短结构与已界定 dyadic 向量。终态小报告另计物理文件预算。

合计距 2 GiB 逻辑门尚有 430,768,128 B。若实际序列化、位宽、时间或内存触门，必须原样报失败/拒绝；预算不是绕过原门、裁剪中间证据或删掉宽界的理由。

## 3. 单份物理表示和分片上界

`bridge_native_stream.py` 直接写一个 gzip member 的连续分片；没有先生成 whole ZIP / whole gzip 再复制分片。

每流固定 10 B gzip header；每个非空 stored DEFLATE block 最大 65,535 B，附 5 B header；最后另写 5 B 空 final block 和 8 B CRC32 / ISIZE。没有可选 header 字段。长度 L（包括 JSON 末尾换行）恰为：

```
physical(L) = L + 5 ceil(L / 65535) + 23
```

L=0 时也是 23 B。CRC 是规范的完整未压缩字节 CRC32，ISIZE 为字节数 mod 2^32。header 的时间为 0、OS 字段为 255；数学值由完整字节 pin 绑定，不依赖 gzip 工具重新编码后的字节相等。

最多 16 流，因此总额外开销不超过
`5 ceil(2 GiB/65535)+16×28 = 164293 B < 256 KiB`。
程序独立硬限物理总额 `2 GiB+256 KiB=2147745792 B`，每片最多 4 MiB。利用各流 ceil 的附加量，片数不超过
`ceil(2147745792/4194304)+15 = 528`。

正常成功恰好 14 流，严格顺序为 INPUT_JOIN，然后每个 T0/T1/T2 的 CASE 和三条 LOCAL_INPUT，最后 SOURCE_MODEL。owner 核全部名称、完整 part 清单、各 part 原字 SHA、每流拼接后的物理 SHA、逻辑/物理总额、实际 part 数。owner 不重新执行数学，也不将自己没有重新解码的 logical SHA 冒称独立重算。

格式依据：[RFC 1951 §§3.2.3–3.2.4](https://www.rfc-editor.org/rfc/rfc1951) 的 stored-block framing；[RFC 1952 §2.3](https://www.rfc-editor.org/rfc/rfc1952) 的 member header、CRC32、ISIZE。这里是这些格式的直接定长实例，不是通用压缩器性能声明。

## 4. 整个目录的物理准入

即使按比当前实际清单更大的通用源门计算：

| 组成 | 字节上限 |
|---|---:|
| 全部分片 | 2,147,745,792 |
| 32 输入×8 MiB×前后各一份 | 536,870,912 |
| 48 源×1 MiB×前后各一份 | 100,663,296 |
| freeze、小报告、worker 两流 | 68,157,440 |
| 合计文件 payload | 2,853,437,440 |
| 新 run-root 最小可用空间 | 3,221,225,472 |

最后一行与 payload 相差 367,788,032 B，供目录、文件分配粒度和外围原件使用；不是磁盘预留或排除并发占用的保证。65 MiB 小文件项包含 1 MiB freeze、8 件 owner JSON 各 4 MiB、2 件 worker OS 流各 4 MiB、6 件 worker 小 JSON 各 4 MiB。外层 H 的完整 owner stdout/stderr 是独立正常持久流；本 owner 正常 stdout≤64 KiB，其原件必须另保。

文件一律 create-only；自有目录 0700、自有文件 0600。成功写入要求 exact-write、file fsync、所在目录 fsync；创建目录同时同步父目录。关闭错误保留原 primary 并追加 secondary。没有删除失败文件、覆盖旧源/结果、移动旧 cache 或写 ledger 的入口。

## 5. CPU、内存和时间边界

worker 固定 -I -S -B；CPU soft/hard=1800/1920 秒、AS=3 GiB、FSIZE=4 MiB、FD=64、CORE=0、单 CPU affinity、nice≥15。owner 自身 CPU soft=120 秒（hard=1920），AS soft=512 MiB（hard=3 GiB），其余小资源门同上，以允许对子进程设置原固定上限。两者是逐进程限制，不是“总 RSS≤3 GiB”的源码证明。

正常 H 请求另外申请 CPUQuota=100%、MemoryMax=3 GiB、nice=15、外墙 2100 秒。实际是否准入须由正常工具真实回执绑定；source-only 文件不伪造该回执。外层 MemoryMax 若实际有效，是更强的聚合限制，可能早于 worker AS 拒绝，不能反向声称本菜单必能完成。

相对 owner 开始时间：1800 秒不再等待普通工作；仍存活则发送 SIGTERM，留到 1940 秒做有限合作保全；之后 SIGKILL，至 1955 秒尝试 reap；owner 终态检查 1980 秒。没有 blocking sleep。超时/清理窗只保证程序的有限尝试，不保证不可中断内核等待的硬实时终止。

内存中只驻留一个完整 case journal、一个适配 journal 和一次原点模型的 active 参数；每个已保存 case / adapter 在后续用途结束后释放。序列化按 fragment→65,535 B block→4 MiB part 推进，不把完整 JSON/gzip 重新构造成 bytes。单 case 仍可能耗尽内存；AS 是 fail-closed 上限，不是 Python 对象开销的完成保证。

## 6. 信号、父子生命周期与可声称证据

RETAINING / FINALIZING 中的 SIGTERM、SIGXCPU、SIGXFSZ 只记 pending stop，允许当前有限保全继续；回到 WORKING 后，在每个新 point-model/case/adapter 调用前检查 pending。已返回的调用和已 COMPLETE 的流不倒改。最终 return 再看 pending，故即使 PASS 文件先于末端信号落盘，真实 exit 也拒绝 0。

Linux 单线程 owner 在 fork 前冻结自身 PID。preexec 设置 PR_SET_PDEATHSIG(SIGKILL) 后验证父 PID；worker exec 后以 PR_GET_PDEATHSIG 和原父 PID 再验收。数值参数按机器 unsigned-long 宽度传入。普通无凭据变更 Python exec 保留该机制；实际核验失败即停止。此机制不是对子孙、任意线程、同步 reap 或恶意宿主的证明。

依据：[PR_SET_PDEATHSIG](https://man7.org/linux/man-pages/man2/PR_SET_PDEATHSIG.2const.html)、[PR_GET_PDEATHSIG](https://man7.org/linux/man-pages/man2/PR_GET_PDEATHSIG.2const.html)、[prctl 参数宽度](https://man7.org/linux/man-pages/man2/prctl.2.html)。本固定 worker 不派生子进程。

Popen 已尝试但未返回 PID 时保留 EFFECT_UNKNOWN，不计作 0 启动、不重试、不读取可能仍活跃的日志作完整产物。只有观察到终态才完整读回/核验 worker 流和产物。原始 first_error 保持 primary，保全、关闭和后置身份错误单列。

hard kill、OOM、宿主死亡或写入失败可能只留下已关闭分片及调用前 START：在内存中的当前算术前缀不保证可回收。FAILED stream 记录的 logical prefix 包括已被序列化器接受但尚未全部写出的数据；physical prefix 只按实际 os.write 成功字节计。部分 DEFLATE header/payload 不能冒充可解压完整流。完整原件的声明仅适用于成功 close/fsync 和后置全字节接合全部通过的路径。

# 固定 owner 两批实际评估：资源与计数

本计划仅源准备；下面全部是预先固定的规模或工程预算，不是新运行结果。

## 实际图和路径 tariff

1 个 static N8 树只有根；1 个 dynamic N8 树完整保留 21 个节点、20 条边、每边 16 tick。
两批合计 176 个 terminal row、704 次四模态 payload 产出。真实 actor 在全部 22 个批节点调用，包括静态根和动态 16 个 depth2 强制 Emit 节点。
动态 controller 的原 profile 与 actor floor 不变，不为了节省计数省算原函数。

| 被观察函数/成本 | 固定成功数量 |
|---|---:|
| tree_forward / input_forward / q_initial | 各 2 批、16 examples |
| composed_forward / readout_forward / actor | 各 22 批、176 examples |
| kernel_forward | 10 批、80 examples |
| q_rollout | 20 批 |
| q_step | 320 批、2560 examples |
| emit_all | 2 |
| compose / score_leaf / conditional_actual | 各 176 |
| serialize | 704 |
| decode | 1472 |
| C0 forward | 10 批、80 scalar |
| C0 reverse / physical reverse / training | 0 |
| train target payload reads | 32，一次完整 train8 |
| 原字恢复 input/head/core owner 工厂 | 各 2，分别原 C 与所选 owner |

1472 = 32 观测 decode + 32 target decode + 704 生成 compose decode + 704 score decode。
完整收费的 static 路径为 15，dynamic 路径按深度为 16/34/52，另有原 setup/copy fee。上述离线全枚举真实成本独立列示；不得把 704 次产出说成一次在线路径。

科学 phase 全部显式函数调用为 3181，原字恢复/adapter 构造 phase 为 7；所有 requested、attempted、returned、failed、refused-before-call、capture acknowledgement 来自原 Meter。算子数不是所有 FLOP、libm、验证哈希或 Python 构造器的指令统计。

## 存储容量

采用原已资格 aggregate-frame 五模块，全部原字，不引入新 codec。每返回在调用者断言前完整 write/fsync，内容复用基于完整原 bytes 的 SHA 和长度，非 Python id 跳过读字。失败不补造已完成计数。

预先固定 raw cap 1 GiB；单 frame 原上限 64 MiB−1，失败后只允许原 1 MiB tail event reserve。reader 原 MAX_LOG 仍超过 3 GiB，覆盖本 raw cap 加单末帧和 tail；不会为了本任务扩 reader 门。原 MAX_CAPTURES 32768、MAX_META 8 MiB、MAX_CAPTURE_META 1 MiB 均不变。

一批 head raw+output 的数值体量仅为一个可核子项：
22 × 2 × 8 × (16448+3072+16000+12288) × 8 = 134627328 bytes。
两套 825327 参数全字为 13205232 bytes。两项不包括 NPY headers、row views、实际媒体、QVI traces、typed graph 元数据或全部请求，因此**不是 aggregate raw 上界证明**。

每次完整返回的 metadata/事件包含原 phase×role 计数，不能只根据 capture 数宣称 byte 足够。1 GiB 是有限工程准入预算：比该实际 single-j 原 frames 56618896 B 留出约 18.96 倍空间；本任务少了 95 提案/26 区间，但多了完整动态树，不能据此比例保证完成。若任一门耗尽，保留完整失败与已发生费用，不自动增加预算。

对 fixed call-index 封口的单独静态 sizing：3188 个调用，每项以 six-digit ID、最长本片 case、真实 role/phase 构造保守 JSON 表，长度 506590 B；另给 64 KiB 用于最终 counts/失败摘要，合计小于原 1 MiB tail reserve。该计算仅界定固定本片索引正常结构，不能保证 OS 写入或任意异常消息成功；所有封口独立尝试，任何错误均使整体失败。

## 完整归档、磁盘和内存

child ZIP cap 2 GiB、outer ZIP cap 4 GiB，都是完整原档的**后验门**；超 cap 不删文件或截短包。child RLIMIT_FSIZE 为 2 GiB，与其 ZIP cap 以及 raw 完成末帧一致。
free-space 入场门 8 GiB，独立 output/source snapshot，不复制原大 ZIP。原 C/accepted 文件只读，完整 SHA/CRC 已由其冻结 root 原件证明，本入口再核完整 source/executor/science member SHA，但不伪称重复读取旧整 ZIP。

磁盘同时存在 raw science、child ZIP 和包含 child ZIP 的 outer ZIP。按 raw 1 GiB + 最后一帧/tail/64 MiB 控制预留计，约 1.13 GiB science、同量 child ZIP、约 2.27 GiB outer ZIP，共约 4.54 GiB；8 GiB 门留余量。64 MiB 控制预留是本有限 JSON/索引布局的 sizing，不是额外允许保存无限控制输出。全档任何超过最终 cap 的情况必须失败保全。

child address-space 3 GiB，normal operator memory 4 GiB；没有申请 GPU。work 300s、child wait 420s、outer admission/wait deadline 480s、normal operator 510s，单 CPU、nice15、四线程变量为1。CPU soft/hard 360/390s。实际 memory/CPU/wall/bytes 均写原记录；同步父 I/O 和调度不是硬实时上界。

## 失败与成功

新程序没有训练、选择或接受另一个 owner 的分支。dynamic CE/NDU 可以下降、低于 B 或低于 static，仍完整返回这些事实；只有源/owner/目标时序/数值准入/原 static 再现/计数/保全错误才是执行失败。部署仍须另一个明确授权，不由本评估自动产生。

此前 single-j 已成功的原源、actual result 与 archive 不变。本任务不是重跑 37/7/18/47 等资格，也不是重做 single-j 选择。只追加一次同 owner 的两个完整新生成。

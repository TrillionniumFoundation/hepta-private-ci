# 新 KL 比较实验：外层原回执独立只读审阅 V1

## 结论与证据范围

指定的 OPERATOR_RESULT.json 已经一次 file_info 绑定不可变读取版本，再一次 binary_read 全量取得，严格 UTF-8 解码后独立核对 37,824 字节及 SHA256：

`d04f93e91cb406d2e3b3a8b13682062b22816d863129624a6346ef13b3c86def`

回执报告 `completed_passed`、科学工作完成且科学门通过；本次读取能独立核实这份回执的身份、内部来源和计数一致性、正常终态及成本口径。未读取任何 ZIP、NPZ、模型参数或科学结果 JSON，未执行模型、求解器、测试、进程或云任务。

这份外层回执不包含逐目标 margin、32 条拟合保护的逐条偏差、32 条新留出前缀的两候选指标、四条生成序列或 EOS 停止记录。因此本报告不把外层布尔门升级为独立数组验收，也不声称新 KL 候选优于旧 V3、精确 KL 最优或具有多 checkpoint 泛化能力。完整科学结果已被本回执绑定为 509,760 字节、SHA256 `6738b18e664cedeba03f5e790290252b7b7285f0a0d25593ec251042203f3f2e`，其内容尚未由本审阅读取。

## 1. 冻结来源与一次性执行记录

实际入口前后均为 156,157 字节、SHA256 `3b987362a191bdf6d7a9b6d41798177592d376f9d192eff8d5e487ba2cfc0097`。source ZIP 为 97,910 字节、SHA256 `113560bf34034ef8242f02c2de6d0740296f5729d741cb1f7aa703c678fe9237`；freeze 为 3,096 字节、SHA256 `641a4ae2712e0d3ee15cebd33ea4c63a2ee7dfa8c9a97a741444b8ae5203cbf1`。这些与此前已审 C2 来源一致。

本回执的 22 项来源名单完整前后相等，包括 freeze、协议、固定 capsule、32 文本、软件锁、bootstrap、fetch、数学与科学模块。此结论是原回执中的前后身份比较；本轮没有重新读取这些源文件，也未假称独立再次散列远端所有源。

固定 R2 精确投影核心仍为 `6137dcc3acf47f1b6b0f61216df9d514983375ac435178671b04a132d0c8c67b`。capsule 元数据仍为 92,818 字节 / `6b6521724f1cad28789ba4e4a43894345287fd4e627b006f8db697b69054d923`，数据块为 26,296 字节 / `de23f8c17c26b7106183dba4110c37f463654532dacfbc55ded68e7cfb8ccdce`。没有把这次比较记作原 capsule 或旧 112 次模型调用的重放。

fetch 与 science 各记录一次启动尝试、一次取得句柄，均得到明确 exit 0；两阶段均未超时，清理完成，未发送 kill，未留下 terminal_unknown。外层 errors、artifact_errors 及两阶段 errors/cleanup_errors 都为空。automatic_retry=false。

标准服务的 COLLECTED/release 状态不由这个回执自行证明；其字段明确要求正常 execute/collect 权威回执。本报告不将主线程已告知的服务终态冒充本子任务已直接读过的服务原件。

## 2. 科学调用账本

| 阶段 | 尝试 | 实际调用 | 返回 | 校验完成 |
|---|---:|---:|---:|---:|
| parent_new32 | 32 | 32 | 32 | 32 |
| v3_new32 | 32 | 32 | 32 | 32 |
| kl_teacher | 12 | 12 | 12 | 12 |
| kl_protect | 32 | 32 | 32 | 32 |
| kl_free | 12 | 12 | 12 | 12 |
| kl_new32 | 32 | 32 | 32 | 32 |
| 合计 | 152 | 152 | 152 | 152 |

处理 token 位置为 1,140，与本次位置上限相同，没有未返回或未校验的已计数调用。按已冻结完整生成路径的公式 `450 + 3S`，1,140 对应 S=230；这是账本一致性推导，尚未替代对实际 RETENTION_INPUTS 中 32 个 token 序列和去重条件的读取核验。

config、model_init、转 CPU/F32、safetensors_load、strict_state_load 都为 1 次尝试和 1 次完成。tokenizer 为初始化 1/1/1，encode 32/32/32，decode 32/32/32。没有从 guard 的文件打开次数反推出模型实例或 tensor 装载次数。

科学报告状态与外层门均为 completed_passed/true，science_failure_if_reported=null，science_partial_work_may_be_unknown=false。然而外层只保留摘要，并未复制生成内容与逐项门值；本审阅不据此填写未见的 4/4、目标最小 margin、保护最大偏差或留出优劣数值。

## 3. 方法边界与仍需核验的科学内容

冻结方法是单一固定 Pythia parent、固定目标与拟合保护、仅三输出行可编辑、lambda_prob=0 的 forward-KL 概率投影，再经固定特征的 Euclidean 最小范数 lift 和 F32 存储。概率层的零正则参数不等于后续 lift 没有强凸目标。

投影中的 log/exp 及锚定、SVD/lift 使用的有限精度运算，不使本次原生 F32 候选自动成为精确 KL 最优解。原生 margin≥1 与拟合保护差≤1/5000 仍是独立验收要求。32 个新前缀是构造前冻结的合成保持测量集，不能当成一般知识评测；也不能用其观测结果回调方法、阈值或 lambda。

本次 OP 不能单独闭合以下内容：

1. 教师与自由生成完整词表 margin，四条目标链及 EOS/停止条件。
2. 32 条拟合保护的逐条 full-logit 精确差、argmax ties 与 hidden/未编辑行一致性。
3. parent、旧 V3 和新 KL 在新 32 前缀上的方向一致的 KL、argmax、变化量及两候选比较。
4. 候选冻结与读回早于新 32 的首个模型调用、最终恢复及非 head 状态的具体记录。
5. 新补丁逐 F32 位值和真实更新范数、各数组 dtype/shape/call-ID、元数据与数组的逐一绑定。

这些是后续现存产物的只读审计项目，不是重新运行模型的理由。目标、保护与留出内容缺失于 OP 不构成本次科学失败；它限定这份独立报告的结论范围。

## 4. 获取、环境与隔离范围

三份公开资产各一次 acquisition，共 6 次 HTTP open、3 次已准入跳转，应用层正文合计 30,262,796 字节：模型 28,143,920、tokenizer.json 2,114,042、tokenizer_config.json 4,834。固定模型完整 SHA256 为 `116a02532db461f91386a5b20f942ff2c8d4de7341e21b55caafc3d7b25f49a1`。小 config 698 字节从已嵌入源复制，四资产最终合计 30,263,494 字节，全部报告完整重哈希匹配。

这些数字是程序取得的最终响应正文和本地文件账本，不是包括 HTTP headers、TLS、DNS、重传或服务内部请求在内的物理网络流量。physical_network_bytes 与货币/provider 成本均为 null。旧 fetch 保持 UNKNOWN，possible_duplicate_old_acquisition_cost=true；新成功获取没有替代旧未知状态或免除其可能成本。

预检报告 Python 3.13.18、NumPy 2.4.6、Torch 2.14.1+cpu、Transformers 5.24.1、tokenizers 0.23.3、safetensors 0.8.0，与本次冻结环境相符。预检本身只做元数据/源读取；在科学中还重新核实际解析类。

两子进程均单 affinity。fetch 的 RLIMIT_AS 为 512 MiB、CPU soft/hard 20/25 秒、墙钟 60 秒；science 的 RLIMIT_AS 为 8 GiB、CPU 450/460 秒、墙钟 480 秒。RLIMIT_AS 不是 RSS 配额；cgroup_enforced=false，不把逻辑单核约束说成完整 cgroup 隔离。

科学 audit guard 记录 input_write/network/subprocess/unexpected_weight_open 尝试均为 0；允许 checkpoint open 2 次、capsule open 3 次。该 guard 的明示范围是 Python audit events 加已审固定源，不等于原生库或操作系统安全边界。不得扩大其覆盖声明。

## 5. 产物与字节上界

回执列出 25 个实际文件，全部 included=true、无重复名称、observed_bytes 与身份字节数一致。加外层 inventory 共 26 个 ZIP_STORED 成员：

- 6 阶段 NPZ 共 30,667,196 字节；
- KL_PATCH.npz 为 3,658 字节；
- NPZ 合计 30,670,854 字节；
- 非 NPZ 原文件合计 768,018 字节；
- 新增 inventory 6,537 字节后，元数据合计 774,555 字节；
- ZIP 结构开销 3,520 字节；
- 最终 archive 为 31,448,929 字节 / SHA256 `5ccc579ee8c3f1600025108fe8cd1739d1971b5d7203a48047c1420b42f6ed2b`。

上述加法精确一致，未依赖压缩率。archive 距 32 MiB 尚余 2,105,503 字节；加本次 OP 37,824 字节后，两项共 31,486,753 字节，距 32 MiB 余 2,067,679 字节。元数据距 1.5 MiB 门余 798,309 字节。

stdout/stderr 文件共 6,921 字节，事件文件共 120,497 字节，均在元数据和打包名单内。science stderr 实际为 85 字节，本轮没有读内容；不能称完全无 stderr，也不能猜它是错误或警告。archive 内不含 checkpoint。

本审阅只核上述目录账本加法和身份引用；未取 archive，因此没有独立证明 ZIP 中每个成员的实际 CRC、payload 或数组内容。原 outer 自报 packing 与完整证据门通过，与此限制同时保留。

## 6. 成本口径

| 成本范围 | CPU 秒 | 墙钟秒 | 峰值 RSS KiB |
|---|---:|---:|---:|
| 完整 fetch 子进程 wait4 | 0.507824 | 1.487325505 | 26,772 |
| 完整 science 子进程 wait4 | 20.634503 | 24.312263244 | 605,964 |
| 外层自身，最终回执写出前 | 1.037843634 | 26.404511739 | 114,460 |

两完整子进程 CPU 合计 21.142327 秒；加已计量外层自身 CPU 为 22.180170634 秒。该合计仍截止于外层最终序列化/退出之前，不是完整 provider 账单。外层墙钟包含等待子进程，不能再加两阶段墙钟；各进程 RSS 不能相加冒充同时峰值。

bootstrap、fetch 内部计时与 pre_fetch_environment 的 CPU 是上述范围的子集，不再相加。显式 file_io、255 次 directory scan、3,322 次 lstat 是被登记的逻辑操作，非全部 Python、库、OS 物理 I/O。之前 V3、失败尝试、资格、capsule 准备、正常路由预检/plan、collect/传输和本次独立读回都不包含在科学子进程成本内；未计量项目不记为 0。

本审阅仅发出 1 次 file_info 和 1 次 binary_read，读取正文 37,824 字节。file_info 的服务内部散列 I/O、服务 CPU 与本地元数据分析总 CPU 未独立计量。没有把这次只读元数据核对包装成新的模型实验或资格套件。

## 7. 判定

在 OP 原字节身份与本轮读取范围内，来源、调用数、已知终态、资源口径、工件账本及大小门一致，未发现新的具体外层阻断。科学内容层保持“原运行报告通过，独立内容/数组核验尚未完成”。完整报告、输入身份和元数据一致性结果可公开；原 H 响应、远端版本/路径及私有原件仅留私有证据，不放公开 Git 树。

# 同一 HIA ELF 的真实两宿主 Q24 原生分片：实际结果

## 结论与边界

本轮已完成固定 ROG/ai395 两宿主的原生分片：ROG 的 300 次左片 partial、ai395 的 300 次右片 partial，以及 ROG 对两个实际收据执行的 300 次 wide finalize，合计 **900 次实际完成调用 / 900 次计划调用**。三个原科学进程均 succeeded、exit 0，输出 complete/durable；没有重投科学任务。600 个原始 partial 与保存的 Python 基线一致，260 个 action 与 40 个辅助输出与保存的原 native oracle 一致；13 项变异收据逻辑负例均拒绝。

这关闭了原两宿主资格中“MAC 仍由 Python 计算”的具体实现缺口。每个 partial 的 256 项乘法及 checked 累加均在同一份 HIA 机器码内执行；Python 负责缓冲区持有、序列化、哈希、调用、收据校验和记录。新结果不等于完整大模型训练已 HIA 化、已获得训练加速、已实现独立运营者网络，或已解决任意初末边界的权重可辨识性问题。

源代码、输入、部署包与独立静态审阅在第一次科学执行前已发布：

- 发布提交：[cf5a581817104b1ed2c8d86b0f8f9816d7a196a4](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/cf5a581817104b1ed2c8d86b0f8f9816d7a196a4)。
- 科学 freeze：a3cd756418fdf2485d2cddfb8dfe976ec2c281ecc4d67e1a9fc310013b3d2072。
- 部署 freeze：994a272629adbaeea56c536710bd70b78c05b6a59f9106fd70d411f9519e13ab。
- 37 件科学冻结文件和 10 件部署、准备材料，加 map 与独立审阅，共 49 件在先发布材料。
- 详见 [预注册协议](frozen_v2/PROTOCOL.zh-CN.md)、[科学 freeze](frozen_v2/freeze.json)、[部署 freeze](DEPLOYMENT_FREEZE.json)。

## 1. 实际执行身份与数量

| 阶段 | 配置宿主 | 原科学 job | 实际原生调用 | 工作 |
|---|---|---|---:|---|
| 左片 | ROG | 1a27415f3e8-10ced-18289 | 300 | 每行列 [0,256)，76800 项整数乘积 |
| 右片 | ai395 | 1a274160bc0-10ced-1828c | 300 | 每行列 [256,512)，76800 项整数乘积 |
| 聚合 | ROG | 1a2741b00ae-10ced-18320 | 300 | 使用两份实际 raw，bias 一次、最终截断一次 |

每个子进程都保留 300 条完整调用观察与一个 summary，共 301 行；stream 中的 300 条记录与最终 receipt 中的 observations 逐条一致。三个 collector 的实际返回码、完整 stdout/stderr、intent、started、result、journal 与 campaign 均已取回。计划调用数与实际记录数分开记录，未把错误读取当成额外科学运行。

新实验仍使用 b8cc0561807c4c3e4e98cadd1871edd2a89d6843 的五个冻结 fixture、20 个 case 和 300 个输出行。完整矩阵后接 bias 向量；没有误用每行尾列 bias 布局。两个 worker 的输入包只带各自特征列、权重列及上下文哈希，不带 bias 数值、expected raw 或 score。宿主不是操作系统层隔离的盲测环境，本轮未作这种声明。

原始逐行文件：

- [ROG 左片 stdout](evidence/originals/rog/left/run/collected/left/stdout.bin) 与 [左片 receipt](evidence/originals/rog/left/run/receipt_left.json)。
- [ai395 右片 stdout](evidence/originals/ai395/right/run/collected/right/stdout.bin) 与 [右片 receipt](evidence/originals/ai395/right/run/receipt_right.json)。
- [ROG 聚合 stdout](evidence/originals/rog/aggregate/run/collected/aggregate/stdout.bin) 与 [聚合 receipt](evidence/originals/rog/aggregate/run/aggregate.json)。
- [原进程及工具状态目录](evidence/operator/)。

## 2. 同一 ELF、真实传输和完整性

三个执行目录都使用相同 17952 字节 ELF：

**7757261f0ddaaf2b78c11ec26b3a44c9250436d8878c216e2bc9342f65ae9f2d**

部署前、实际加载前和执行后均有对应身份检查；最终收集程序重新验证三个 phase 的 27 个冻结文件，全部匹配。实际 ELF 原件分别保存在两个宿主的证据包中。没有在 ROG/ai395 重新编译、替换实现，或者用旧单机 1039 项结果计作本次执行。

ai395 的原始右收据为 **288539 字节**。它先按原文件版本、偏移和 chunk hash 读回控制器，再把这份原始字节实际写入 ROG。原源文件、控制器传回文件及 ROG 独立 readback 的 SHA256 都是：

**d2bebe88f11f4cc09fb68beffe9fc99e67c194a2c865b7cc3e43feb9a949e0bc**

ROG 聚合器的 CLI 同时绑定左收据 ec31c284efb1cdff2e019ad5077088eee2718467c97003be710ea8e217a3940d 和右收据的全文件 SHA。其保存的 received_receipt_file_sha256 与实际输入相符。没有由 coordinator 重算右片，也没有把旧 oracle 当远端收据。

[ROG 实际收到的右收据](evidence/originals/rog/aggregate/incoming_receipt_right.json) 与 [ai395 原始右收据](evidence/originals/ai395/right/run/receipt_right.json) 为相同字节；该事实和实际读写 RPC 是不同层面的证据，二者均保留。

整个读取过程共取得 42 件原件（含两份 manifest）。两个压缩包及所有 manifest 所列文件的完整 SHA 均已核对：

| 包 | 原始字节数 | SHA256 |
|---|---:|---|
| ROG：左片及聚合 | 92900 | b7865a2d6d5259f5564ecf964214fa0f2211564ad40f4d0ba139f999280f877d |
| ai395：右片 | 43238 | a135c0d7948a37eec1e0ebf1fc733fb49f55c99767ebd9d60842b4310c6baf89 |

见 [ROG manifest](evidence/originals/rog/EVIDENCE_MANIFEST.json)、[ai395 manifest](evidence/originals/ai395/EVIDENCE_MANIFEST.json) 和 [本地收件检查](evidence/LOCAL_COLLECTION_CHECK.json)。收件检查负责字节、记录和身份对账，不冒称独立数学重建；root 的独立数值审查另行保存。

## 3. 整数、缓冲区和负例口径

合法输入与权重满足绝对值不超过 8Q，Q=2^24。单项绝对值不超过 2^54，任意 256 项以内前缀不超过 2^62，因此 native partial 的 checked i64 MAC 不需要溢出的中间值。跨片总和可能达到正 2^63；原生 wide finalizer 使用既有商余数修正，保留“bias 一次、向零截断一次”的精确语义。

600 条 native partial 观察保留原始 u64 返回值、高低状态、输出字节、输入前后哈希与 canary。输入和 canary 均保持，状态为成功；全部 raw 与旧 Python 收据相符。它们不是由 Python 先逐项相乘，再调用 HIA 标量加法生成。已知 fixture 的比较属于资格验证，不是对恶意未知节点的通用执行证明。

聚合器在 native finalizer 之前对实际收据副本进行 13 项逻辑复演：错误 source、request、freeze、ELF、columns、worker source、head、feature、worker bias、重复片、缺片、隐藏 raw bias 与 coordinator bias。全部按预注册错误码拒绝。这些负例不计 native 调用，不冒充远端恶意节点。隐藏 raw bias 的检测明确依赖保存的 fixture oracle。

同一操作者的 SHA 封装不能替代签名、身份准入、远程执行证明或 Byzantine 容错。不同 configured host 与不同 machine-id 哈希证明本轮操作使用了不同宿主身份；没有把它上升为独立运营者或物理硬件认证。借用缓冲区的生存期和无并发写由冻结 host bridge 提供，数值 guard 本身不证明任意外部指针来源。

## 4. 实际时间和通信成本

| 阶段 | ctypes 调用时间之和 | driver 导入后的测量窗口 |
|---|---:|---:|
| ROG 左片 | 2.560308 ms | 72.445596 ms |
| ai395 右片 | 2.617629 ms | 120.849079 ms |
| ROG finalizer | 0.151185 ms | 118.795889 ms |
| 三阶段求和 | **5.329122 ms** | **312.090564 ms** |

ctypes 时间包含 FFI；driver 窗口还包括子进程、校验、序列化和 evidence 工作，但不包括 driver 自身 Python import 前的启动、最后汇总写入/退出、上传及远程工具调用。跨机各时钟的纳秒量只分别累计，没有直接相减来声称并发 makespan 或端到端加速。

从首次部署上传开始到最后一个原证据观察结束，控制器实测跨度为 **794.003 秒**。其中：

- 发布后 47 次 HeptaRuntime RPC 的观察时长之和为 **282.367 秒**，包含队列、SSH 和工具处理。
- 剩余 **511.636 秒**属于代理编排、本地整理及采样/提交间隔，不归为网络时间或 native 计算。
- 从首个科学提交开始到聚合成功终态及摘要读回为 **362.939 秒**。
- 另有发布前 12 次宿主预检 RPC，已记录时长之和 **26.685 秒**；其中全部绝对观察时间点并未保存，不补造。
- 确认的 binary 文件载荷读取 **424677 字节**、写入 **553289 字节**，合计 **977966 字节**。这是返回/写入成功的文件载荷，包含压缩包与收据，不是 TCP/TLS/SSH/JSON/base64 的线速字节数。
- 另返回进程日志 **9850 字节**。失败读取过程中未观察到的远端线速字节保持 unknown，没有记零后宣称带宽。

[完整逐次 RPC 记录](evidence/transport/RPC_LOG.json) 与 [统计及原身份摘要](evidence/transport/SUMMARY.json) 给出每次起止、持续时间、路径、版本、hash、实际 job 与结果。公开记录排除了私有 SSH 路由/账户元数据；科学文件与 stdout/stderr 的原始字节没有因此修改。

这组微型任务的控制面成本显著大于原生算术时间。本轮没有预设速度门，也没有得到训练加速结论。常驻 worker、批量调度和真实模型端到端成本仍需另外冻结协议和测量，不能用 5.329 ms 替代本轮实际编排成本。

## 5. 明确保留的失败和未知

在科学执行前，两机 /tmp 与 /dev/shm 的四项 4096 字节写入分别报 EDQUOT；后续各自 /run/user/1000 新目录的写/fsync/readback 通过。原预检状态与错误未覆盖。初次本地准备还因 native.py/native.so 同名，扩展加载器选择 ELF 后报缺少 PyInit_native；历史注明发生 loader 尝试，不能写作“ELF 从未加载”。后继 native_bridge.py 更名、原日志与完整源哈希均在冻结材料中保留。

科学执行后有三次只读观察失败：

1. ai395 右收据偏移 147456 的读取发生 SSH connection closed。
2. 同一原文件偏移 245760 的读取发生相同错误。
3. ai395 原包装 job 的一次 status 读取发生相同错误。

随后均只观察原身份/原文件版本；没有替换 science request、换 key 或补算。最终两个包装原 job 也确认 succeeded/exit 0，所有收据及日志已完整取得。因此本轮三个科学 job 没有遗留 unknown。失败时传输层实际已发送多少线速字节仍未知，相关成本边界原样保留。

## 6. 本轮闭合与仍需研究的部分

已闭合的是：同一已资格验证的 HIA ELF，在本固定 20-case、512-column、同操作者管理的两个宿主目标上实际计算分片 MAC，完成真实原始收据传输，再用同一 ELF 精确合并；完整原件可供独立重建。

未由本轮证明的是：完整旧 Hepta 路由系统等价、未知新输入的模型质量、参数场逆问题的全局唯一性、浮点训练求解器的 native 等价、独立运营者的可验证训练、故障恢复成本界，以及大模型端到端速度或能耗收益。这些结论须由各自对应的数据和协议支持。

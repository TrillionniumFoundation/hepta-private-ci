# 固定 177 世界三臂诊断：ai395 迁移独立静审

日期：2026-12-20。结论：迁移静审通过，未发现 venue / path / digest 或资源封套阻塞。本审阅不是科学执行准入，也不是实际模型质量结果。最终唯一执行由 root 决定，Neuron 为唯一执行者。

## 审阅范围

通过正常 h.read_multiple_files 读取最终 READY、VENUE_AMENDMENT、完整 PATH_MAP_AND_JSON_DELTAS、SOURCE_ONLY_VENUE_DIFF、唯一 h process 请求，以及实际新 protocol、envelope、parent、entry、readiness、依赖准备回执和 requirements.lock。

沿用已经完整审阅的固定177科学定义与此前 14dd1a / e06484 的输入来源检查。本次没有重新展开 414 输入成员或 98 NPZ，没有重新读取数值数组，没有导入科学源码，没有调用 Actor、DP、argmax、模型、训练、求解器或启动目标进程。七份科学源码在新协议 / READY 中的大小与 SHA 与旧冻结逐项相同；本次不把元数据比较宣称为重新运行七份源码。

## 独立重建结果

审阅者保留有此前实际读取的完整旧 protocol、envelope、parent 和 entry。对新文件作了以下纯文本 / JSON 检查：

1. 将完整声明 protocol_json_delta 逐条应用于旧协议，所有 before 值相符，所得结构与实际新协议精确相同，没有额外字段变化。
2. 对 envelope_json_delta 做同样操作，所得结构与实际新封套精确相同。
3. 旧 parent 只替换 physical_venue 的显示 literal，全文精确等于新 parent。
4. 旧 entry 只替换嵌入的 protocol SHA，全文精确等于新 entry。
5. 七个科学源声明大小 / SHA、三固定模型、177世界支持、全部工作量、child limits、collection caps 保持原合同。
6. 唯一 h 请求的 executable / argv / cwd / 新 envelope SHA 与实际准备一致；没有同时启动旧场地的第二份请求。

新的 binding 变化按完整迁移记录仅为 bundle.path。新的科学协议只是绝对路径和由该路径变化引起的 binding 摘要。保留的原 source、三模型、完整输入 ZIP 与原拒绝结果身份不变；没有将单轮 native 臂换成累计八轮端点。

## 最终实际读取的 pins

| 文件 | 字节数 | SHA-256 |
|---|---:|---|
| READY_FOR_ROOT_REVIEW.json | 19573 | ff235670d881be310de7f3ab060ba1652171e60bc45c7c9027383ba742ce3787 |
| VENUE_AMENDMENT.json | 9598 | b88aca9028b0e7f4a114ad64c7fffbd43db2b17927fbe3ad090a0706598a7129 |
| PATH_MAP_AND_JSON_DELTAS.json | 18096 | bb7c5c731769ea33900695bc3ed648c9ed5c849a0eaeea10863f934aeb3f8925 |
| SOURCE_ONLY_VENUE_DIFF.patch | 1285 | 0b735157cf9d6f342ab76d3cdf4d274cd715584485da13c2cf305c7639ce33fa |
| UNIQUE_H_PROCESS_REQUEST.json | 786 | 97539a48c1d8fb1c50bc36186518e36f27ff9f0dedf4b076751ebd63c2944974 |
| PROTOCOL_FROZEN.json | 10645 | 5df444a848fe55d16e02af9dc27ac19367afada5114f221b3b599d86e608b48d |
| EXECUTION_ENVELOPE_FROZEN.json | 7839 | f53cd8d926c598d0ce3ffc761d79d427e4e41aa6477f742e7af11b10bf1a45e2 |
| run_once.py | 14853 | d4247a919c6781c72adca33345d072e786e6b136d2388293205332c593caa823 |
| scientific_entry.py | 3231 | 0d67a45595200ee98ea9084a0e48e9c98366245279d669591e7035eacb8a7506 |
| READINESS_METADATA.json | 1990 | c9d46a04b35d84fdcdb3b2d0534ec074719a280e5dc9ce955621f383233f3ef2 |
| DEPENDENCY_PREPARATION_RESULT.json | 4660 | 276686f7af5835e913c4aad22f092d1013c858106d9c9ad6b51ac35891f4f791 |
| requirements.lock | 192 | 6a5efd83e047c9dde14dc4731958506948135e035fe7645a476ce4cb2e75f295 |

科学 key 保持 wsp601614-q147-native-adam-value-fixed177-20261220-v1。新 controller 的独立 idempotency key 不改变科学 key，也不允许新场地与旧场地各执行一次。

## 解释器与资源语义

新任务使用隔离 Python 3.14 副本，7477160 B / 52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41。NumPy 2.4.6 cp314 wheel 与 threadpoolctl 3.6.0 wheel 按固定 whole SHA 通过 require-hashes / no-deps 下载，再从本地 wheel 离线安装；完整安装阶段与 exit0 回执保存。依赖准备明确没有 import 这些依赖或科学模块，不能将安装成功当作实际 forward 通过。

三臂将共用实际新 ai395 Python / NumPy / BLAS profile，并由原未改 guard 在开始与结束记录。没有假定与旧 Python 3.12 / NumPy 平台逐位相同。历史输出差异仍按原 diagnostic 字段报告；新三臂的固定非 Q 字比较仍须实际通过。

h 外层为 100% CPU quota、3 GiB memory、480 秒 timeout、nice15。100% 是 CPU 配额，不是 100 秒科学 CPU 预算。原子进程 299/300 秒 CPU、360 秒 wall、2 GiB AS、单核、16 MiB 单文件限制不变；原父 wait4、超时回收、失败前缀和 collection 控制流不变。

新的外层 wall 包含父 preflight 与收集，父内部 wall 的起点仍在 child launch 之后。实际系统压力或导入失败仍可能使运行提前停止；这不构成扩大预算、自动重试或换候选的许可。新封套保留同一 claim / execution 原件的只读对账要求。

## 唯一性与适用范围

新 readiness 报告新场地 claim / execution 尚不存在。旧 current-session 场地在离线时没有被假称重新检查；原科学从未启动这一点由 coordinator 既有事实承接，最终 root 选择唯一场地。恢复旧执行器本身不产生另一份科学准入。

该迁移是原新诊断的场地选择，没有重投任何旧 cloud unknown 任务，也没有改动原 native / Adam 的结构拒绝。所有 root、状态、负结果、两类固定 law、原曝光范围和 Fresh6 不读合同继续有效。

本独立检查只使用保存文本、JSON 与正常只读文件接口。新增科学调用、目标导入、进程启动、依赖测试和原输入科学重算均为 0。
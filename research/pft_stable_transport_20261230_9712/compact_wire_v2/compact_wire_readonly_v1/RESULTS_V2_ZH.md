# 紧凑 wire 只读封装：V2 来源、资格与交付

## 已完成及边界

新增只读封装完成一次 **16/16 binding/orchestration 合成资格**。
根代理独立审阅随后发现 V1 operator 异常退出路径缺少有界 reap；
已新增 V2 与一次 **6/6 cleanup 补充资格**。原 V1 源、16 项结果和 freeze
均保持原字节，没有重新运行旧 16、codec 14 或 ledger 10。

本交付截点：真实私有消息读取、新 wire actual、NPZ 读取、模型 forward、
候选构造、优化及物理网络实验均为 **0**。profile 制备和合成资格有真实成本；
这些 0 不能表述为“零计算”。本包完成实际执行前的代码与证据，
实际封存消息的唯一转换由根代理完成全文审阅后执行。

实际入口必须使用 **run_wire_operator_v2.py**。
run_wire_operator.py 和 V1 actual freeze 仅保留为历史及继承资格证据；
原 16 项没有覆盖该 cleanup 缺口，不能单独用它批准 V1 实际执行。

## 最终冻结身份

WIRE_READONLY_SOURCE_INPUT_CONTEXT_FREEZE_V2.json：

- 19868 B。
- SHA256：178d12270a2ad48537a6e101bb77572e69a454eb212db70825bee7ff49d9ffec。
- 63 项 frozen file entries。
- 完整 runner 绑定：75 keys / 71 个不同 pathname，4 组 aliases。
- actual_entrypoint 明确固定 V2 operator 的 path/bytes/SHA。
- 资格同时绑定旧 16 与新增 6，actual_started = false。

先前 V1 freeze 为 15799 B，
c1c34511640e1e14b24201ec0f62033394f4ae8a9100314dfba545353c753ce9，
52 frozen file entries / 64 keys / 60 paths。两版身份与计数不得混用。
原 ledger actual 的 117 keys / 114 paths 另由其成功结果与规范 map 摘要继承；
本次不重新打开旧 map 中的 NPZ。

WIRE_INPUT_BINDINGS_V1.json 为 10655 B，
f5aa91b35d85dae6cbbd5e4e6891c11b9dac82b1d61b7a7c095ed434535ce424。
它绑定原 public 16abd9a0168df005284d9f1bd95811dde16fb61bacbb8a7b8f90ac4cd803a66c、
seal/operator、原 readonly freeze b393d473...、
Context、input profile 和 compact codec 的原已通过 freeze。
Context 固定原 parent/basis/gauge 来源、storage semantics、budget、域 [0,1]，
以及选行 4..767 和原 42 条约束的四个逻辑分片。

## 源码接口

| 文件 | 作用 |
| --- | --- |
| wire_bindings.py | NPZ path gate、alias 单路径计账、前后 SHA、封存 provenance 与消息/状态契约 |
| wire_operations.py | 5 个 message restores/encodes/decodes，缓存 decoded 对象，12 次 apply 与 13 比较 |
| run_wire_instance.py | actual profile/geometry gate、metadata 先行、私有 JSON 后读、partial trace 和最终来源检查 |
| run_wire_operator_v2.py | 唯一 bounded child、normal completion gate、完整 operator 成本与 no-overwrite |
| wire_process_cleanup_v2.py | 所有退出路径的 finally cleanup、wait4 有界 reap、未知成本 null 与观测值分离 |
| build_wire_profile_v1.py | 只读公共 metadata 生成身份；制备时不打开私有消息 |

V2 operator 为 10029 B，
5905cbef0ae884234161605f7fc829ed26b0e4fbe33066d4a99524eacd2302c8。
cleanup helper 为 5292 B，
68fb08f90bb11ba305aaaa8fdbe5a97405c7e351a927f03cb706cb5b55dcf8c2。

## 原 16 项资格

| 证据 | Bytes | SHA256 |
| --- | ---: | --- |
| WIRE_BINDING_QUALIFICATION_FREEZE_V1.json | 8167 | b97be3424a901417f6acb4db53ab2388026afab2a21c6f419f3a7beb4d6fc46a |
| qualification_v1/synthetic/RESULTS.json | 61825 | ed3519ec470e0e644d66755afcd3969d3aaa1b278748914cf72e41ccec17af7d |
| qualification_v1/OPERATOR_RECEIPT.json | 10683 | 7fb889d7d442253eb7b7b623fe970ae7c6204ac804a6ddba54401e1e18d62cbf |

一次执行 16/16 PASS，30 份绑定文件前后 SHA/bytes 相同，freeze 未变。
控制覆盖 source hash、seal/operator/Context/geometry、sealed replay/state、
NPZ path、aliases、symlink、partial trace、两个晚期 source 缺失、
文件/目录 no-overwrite、固定编排和 actual 入口 gate。
其中 3 个真实 CLI 均为预期拒绝，错误 freeze 的 operator 没有启动内部 child。

固定编排控制中的 5 encode / 5 decode / 12 apply 是明确 mock，
只验证新调度和计数，不能计为真实 codec 数据或性能样本。
旧数学/core 资格保留原身份，未在此轮执行。

该测试子进程树包含测试进程与 3 个拒绝 CLI：

- Whole-child wall：0.6726499540018267 s。
- wait4 CPU：0.660139 s。
- wait4 peak RSS：23848 KiB。
- Exit 0，terminal received = true。

## V2 cleanup 六项补充资格

根审阅指出，V1 except 只尝试 SIGKILL，没有有界收取终态；wall 分支遇到
ProcessLookupError 同样可能丢失 terminal。V2 统一从 finally 观察 owned child，
若未见 terminal，则尝试一次 SIGKILL，再在 5 秒 / 1000 poll 上限内 wait4。
ProcessLookupError 不被当作完成，仍须 reap。normal loop 已收取时不重复 kill/reap。

child_wait_completed_normally 只在正常监控 loop 实际收到 terminal 时置 true。
cleanup 得到 exit 0 不能设置它，也不能使异常后的 operator 报告科学成功。
非阻塞 wait4 的调用/返回次数与真正 terminal reap 分别计数。

终态未知时完整 CPU/RSS 为 JSON null；RUSAGE_CHILDREN 的已观测差量及累计
RSS 单列保留。它们不能填充未知完整成本，也不能当作 0。
whole-child wall 包含 finally cleanup。

| 补项证据 | Bytes | SHA256 |
| --- | ---: | --- |
| WIRE_OPERATOR_CLEANUP_QUALIFICATION_FREEZE_V2.json | 15768 | ad5f583dadbe3a378e03a0cc2f1d65b9cb1cf7884e4921974307d5e083e2dfbd |
| cleanup_qualification_v2/synthetic/CONTROLS.json | 35278 | 2f0f26f71599a3b932efd3935e133cfd49360ac6831e72b2776db9c538343de6 |
| cleanup_qualification_v2/OPERATOR_RECEIPT.json | 20439 | 56d1e831eb1e99bd0fd490dcfa145ffaf9f4953d31ae99f07b73229721e12aec |

六项 full-main mocks 一次全部通过：Popen failure；正常 terminal；
monitor error 后 kill/reap live child；monitor error 后发现已退出；
wall timeout 与 ProcessLookupError race；kill refused 后仍无法 reap。
58 份绑定文件前后字节相同。没有启动真实 runner/codec/science child。

补项的真实测试子进程成本（不是 mock usage）：

- Whole-child wall：6.15554066200275 s。
- wait4 CPU：0.30150699999999997 s。
- wait4 peak RSS：22848 KiB。
- Exit 0，terminal received = true。

两轮成本独立列示。每个 case 的内部时间是其 whole-child 成本的子集，
不能重复相加。源与 Library 制备、外部 I/O 不包含在子进程数学成本里。

## 唯一实际执行计划

实际才读取四个不同 sealed 私有 JSON：原 forward/withdrawal 的输入与输出。
两份输出用于旧最终状态及输入/输出衔接验证；不读取 reverse 文档、
REFERENCE_ENVELOPES 或任何 NPZ。每个文档 JSON 解析一次，
显式字节绑定前后各复核，因此“四份文档”不等于“仅四次文件 I/O”。

只提取四 Addition 与一个 whole-batch Removal，各 encode 一次、decode 一次，
保留每次 Fraction canonical envelope rebuild 的 trace 和耗时。
decoded immutable messages 缓存供固定操作序列使用，避免重复 decode：

| 序列 | 索引 | 操作数 |
| --- | --- | ---: |
| 正序 | 0,1,2,3,2 | 5 |
| 逆序 | 3,2,1,0 | 4 |
| 撤销 | 4,1,4 | 3 |

共 13 比较：5 项 message wire+object、6 项旧 sealed state SHA、
1 项新正/逆序 object 相等、1 项初态保持。永久 tag tombstone、整 batch 撤销、
raw digest/tag/origin、Context 和原 finite budget 全部保留。
不同 parent/basis/u-domain/storage context 不可直接合并。

报告四 addition packets、removal、五 packets 总和、一次 canonical Context
bootstrap，以及加 Context 后 total。旧四 canonical JSON 613283 B
与原 C/D array payload 513408 B 分别列示；后者不是原网络发送量。
不能只凭 wire 体积宣称端到端加速，接收重建和 apply 的 CPU/wall/RSS 要单列。
这是本机逻辑分片实例，不是物理网络去中心化实验或全模型训练。

## 制备及资源口径

metadata-only profile builder 读取 7 份已封存公共 metadata；
随后一次 metadata contract preflight 又读 7 份，167172 instrumented bytes。
私有文件身份从原 seal 取得，未读取私有内容。

builder child wall 0.0675969059993804 s / CPU 0.06553199999999999 s /
RSS 11008 KiB；整个制备脚本 wall 0.11862842899972748 s，
self CPU 0.052135908999999994 s，child CPU 另列。
原记录为 PROFILE_PREPARATION_RECEIPT.json。

实际/资格资源：512 MiB、1 CPU affinity、数值线程 1、nice 增量 15、
CPU soft 180 s/hard 181 s、wall 180 s、单文件 8 MiB。
目录 0700、文件 0600、exclusive create，拒绝覆盖，不自动重跑未知终态任务。
显式 byte read 计数不包括 Python imports/OS cache；物理 I/O 字节未单独测量。

## 交付与执行入口

最终 Library ZIP 与 DELIVERY_MANIFEST_V2.json 保留所有公开源码、资格、
协议及来源 metadata 的原字节。qualification 目录中的 .private.json/.private.hac
均为合成/mock 夹具；不含原 actual 的四个私有消息文档或 NPZ。
V1 全部历史保留，V2 按新 freeze 运行。

根代理调用 run_wire_operator_v2.py，使用 --freeze、--freeze-sha256、--out，
freeze 指向本报告的 V2 身份。out 必须是新的绝对目录，父目录预先存在。
根代理审阅后唯一执行并持久化 public/seal/operator 与私有 packet/state；
本交付不将未来实际数据结果预写为成功。

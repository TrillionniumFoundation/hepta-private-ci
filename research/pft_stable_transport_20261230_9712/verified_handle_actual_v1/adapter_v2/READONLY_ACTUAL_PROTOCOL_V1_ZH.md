# 原封存消息的单次 handle 只读实测协议 V1

## 当前源冻结前的状态

本协议落实 root 已接受的 HANDLE_ACTUAL_PROTOCOL_DRAFT_V1_ZH.md。恢复仅复制原字节并核 SHA；四份私有 JSON 未解析，Arena/ledger API 未执行。新适配器的 AST 解析不是资格或科学运行。旧 wire、旧 12 项 wrapper 资格和旧四核全部不重跑；当前资格 0、actual 0。

新源只在 adapter_v1；原 qualified_wrapper 是 19 份原字节副本，其中 16 源、旧 source snapshot、旧 CONTROLS 和旧 operator。恢复来源为 90 成员 ZIP，SHA6f361ed0c4c438beeb6bb14e357b026974e8b847894a8c405f23873520b1fa90。后续实际只读明确绑定的文件，不重新打开 archive 或任何 NPZ。

## 一次准入，固定十二次转移

固定 Arena.open 1、message admission 5、initial State admission 1、apply 12、export 10、usage 1、close 1，共 31 次公开 API 尝试的成功目标。前四 message 是原 logical-shard-0..3 Addition；第五为原 shard1 Removal。无 empty_state、新 batch、binary codec 或内部 handle/registry 访问。

| 分支 | 起点 | 消息序号 |
| --- | --- | --- |
| forward | 同一原初态句柄 | 0,1,2,3,2 |
| reverse | 同一原初态句柄 | 3,2,1,0 |
| withdrawal | 本次 forward 末态 | 4,1,4 |

本实例预期 9 次改变和 3 次重复，实际必须逐次从返回句柄与 trace 核对。重复的严格目标是 same-parent identity 且 legacy_calls 为空；改变须有一次完成的原 assemble。9 次 assemble 是真实数学重建成本，绝不计为零包络计算。

10 次 export：初态前后各 1；forward 第 4/5 步、reverse 第 4 步、withdrawal 三步共 6；最后另导出 forward/withdrawal 两份完整私有输出。末尾 usage 预期 states10/additions4/removals1；这是须实测的检查，当前无通过结果。

## 十三个比较对象

M0..M3 取公开 full State 的完整 retained Addition payload，加公开 Context，构成 message wire 后逐字节比较；M4 从公开 withdrawn State 的唯一 tombstone 与 Context 构成原 Removal。观察方法为 state_projection，不称 binary 解码或 hidden object equality。

S0..S5 比较上述六 checkpoint 的完整 canonical State bytes 与 SHA，目标分别是旧 full/full/full/withdrawn/withdrawn/withdrawn。S1/S5 同时核对最后两次 export 仍等于对应 checkpoint，避免另增加命名比较。C0 比较本次 forward/reverse canonical bytes，C1 比较初态前后及已准入原初态 canonical bytes。13 项为命名语义比较；来源/schema/容量/计数等验证门另列，不隐瞒这些附加工作。

四份原私有 JSON 各只解析一次。最终两个新公开 State export 各解析一次，用于投影观察；其余 export 只作字节比较。Arena 内部自身的 JSON 解码及严格 restore 是真实准入工作，不能把“4 个外层私有文件 parse”称为整个进程只有 4 次 JSON 解码。

## 来源与失败处理

actual profile 固定四私有文件 SHA、七历史公共 metadata、三旧资格记录；同 Context 的十项身份、parent/basis/gauge、行4..767、[0,1]、storage/u semantics 和预算不变。canonical Context 为4264 B/SHA77576561209f36f253376443fc6c0a832013119c7ca3aa104db60080fa39073d；带换行文件4265 B/SHA10cce968608ca1507e18ea82f5a38a8ce8d643634c2eff5037e9156eb5911f72。

metadata 和所有当前源码先通过 byte identity /历史链接门，才读取私有文件；失败时不借 final 扫描打开先前未读取的私有输入。末次扫描每键独立收集错误，结果同时列 binding keys、不同 pathname 和别名，不能把 key 数当文件数。历史旧 freeze 中 actual_started=false 是原前置快照，不改写它；完成证据来自原 sealed public/operator。

所有来源/输入读取 cap+1，单文件最多8MiB，原长度更小时以原长度作 cap；失败探测字节也计入。明确 instrumented read bytes 不包括 Python 隐式 import I/O 和实际物理存储流量。API/阶段 CPU-wall、绑定扫描、导出/投影/比较、工件写入分别保留；不把嵌套阶段重复相加为总 CPU。

调用前挂 attempt/trace，失败保留已观察工作，不增加完成。finally 尝试关闭 Arena，但不覆写原异常；后置源变化可使运行终态失败，同时如实保留已经完成的序列。所有输出 create-only，失败目录保留，不扩容量、不自动重试。

## 容量、进程与成本

Arena 原默认容量保持：State16、Addition16、Removal32、payload16MiB、State收费64MiB、输入8MiB、每 API wrapper units100000；原 Context state4MiB、message2MiB、work5000000 保持不变。13 个最坏 State 记录的逻辑收费至多52MiB，但不声称 allocator/RSS 保证。wrapper 和旧 strict API 的预算拒绝行为并不等价；本实例分别保留其原 gate。

唯一实际 child：1 CPU、512MiB AS、CPU180/181 秒、wall180 秒、nice 增量15、每文件8MiB。helper只加载原SHA68fb08…字节，统一 finally kill-if-live 和最多5秒收取。只有正常已知 exit0、未耗尽 wall、源/输入后验一致、全部结果/seal门通过才标 passed。未知终态完整 child CPU/RSS 为 null，观察到的 reaped 信息分列。

whole_child_tree CPU/wall/RSS 包含本次进程全部准入、读取、重建、导出、比较和写入；内部阶段只是子集。科学 child 不派生其他进程。旧 12 apply CPU10.461276729秒只作历史参考，不重跑旧比较组、不声称稳定速度优势，不把旧 binary 通信压缩算作本次收益。

## 后续执行门和封存

先审本包，再唯一执行新8组资格。通过后 root 的 ROOT_ACTUAL_REVIEW_V1.json 绑定 source-review SHA 与该新资格结果 SHA；metadata-only prepare_handle_actual_freeze.py 可生成实际 freeze。source-review 文件自身无法让实际 CLI通过。新资格及actual都由 root 另行安排，当前不执行。

实际产物预定 HANDLE_PUBLIC_RESULTS.json、HANDLE_AUDIT.private.json、两份 State.private.json、HANDLE_SEAL.json、两 child log、HANDLE_OPERATOR_RECEIPT.json。原输入、State、完整trace进入私有 Library；公开 Git 仅用明确白名单。源准备、文件复制/哈希/归档有真实工作，本协议的零项仅指尚未启动的资格/实际及模型、NPZ、优化等指定类别。


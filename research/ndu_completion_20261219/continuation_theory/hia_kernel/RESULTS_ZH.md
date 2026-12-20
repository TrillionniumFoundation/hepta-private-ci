# HIA 终端核：原生执行与证据回收状态

两个独立上下文的 Core admission、direct emit、encoding check 和 evaluate 均已取得 completed 终态。两次发射得到相同 SHA256 的 13,728-byte x86-64 原生文件；两次评测都报告固定工作负载完整完成、终止已确认、outcome 为 unchanged、未 adopt。本轮不是性能优化，也没有替换公共 runtime。

完整证据回收仍有明确阻断：part1 首个 measurements 页面、part1 首个 cost ledger 页面、part0 measurements 第 4 页和 part0 cost ledger 第 2 页的原始只读请求均为 UNKNOWN。part0 measurements 已回收 90,112 bytes，cost ledger 已回收 73,728 bytes，均未到达整份 artifact 的末页。因此不能把下列阶段混成“512 例全部独立复核且总成本已闭合”。

| 项目 | part0 | part1 |
|---|---|---|
| 固定行范围 | `[0,256)` | `[256,512)` |
| 编译/评测终态 | completed / completed | completed / completed |
| 评测声明的工作负载 | 完成 256 行 | 完成 256 行 |
| 原生返回值独立核对 | 256/256；baseline 和 candidate 各核对一次 | 尚待 measurements 回收 |
| 整份 measurements SHA 本地核验 | 未完成 | 未完成 |
| 完整 VM 逐行核对 | 未完成 | 未完成 |
| 完整成本账本回收 | 前 73,728 bytes 已回收；第 2 页原请求 UNKNOWN | 首页原请求 UNKNOWN |

## 1. 已核验的功能结果

`audit_evidence.py` 使用 Python 任意精度整数独立重算原 512 行 expected；所有参数保持原 u64 整数，没有经过 JavaScript number 转写。工作负载包含 509 个不同参数四元组，32 种五位失败标志均在固定集合中出现。两个分区拼接后精确重建原始工作负载字节，原有 expected 没有修改。

part0 的首批页面已包含完整的 `native_runs` 顶层对象；该对象本身是完整 JSON，后续不完整的是另一顶层字段中的 VM 账本。审计器只解析已经完整结束的字段，不补括号或修复截断 JSON。baseline 和 candidate 各有 256 个实际 returned observation，所有数值与固定 expected 完全一致，mismatch 均为 false。

这两次原生调用的记录时间分别合计 590,443 ns 和 640,064 ns，均包含 ctypes FFI 开销、无 warmup、每行一次。这只是 part0 调用观测，不是编译加评测的全成本，不支持速度提升或性能稳定性结论。两个候选本来就是同一个文件。

part0 成本账本的前缀包含 333 个已完整结束的历史条目。审计器逐项检查严格递增的 sequence 和无符号十进制 wall_ns，保留重复 request_id 对应的不同条目，并按精确 context_id 分账。当前这些已完整回收条目的 context_id 都不是本次 context；前缀中相应分账为零只表示尚未回收到这些条目，不能当作本次执行成本为零。账本头部报告的 `context_tool_wall_ns_before_evaluation=678679554` 也仍待完整条目核对。外部模型与发现成本在原 cost policy 中明确为未知，未被补成零。

## 2. 身份和执行边界

源码 SHA256：`e1204353cc5afd132b595ffa7f33632dce9315dc0ba4207f2e2c2b2281201ea2`。
两上下文得到的 canonical Core SHA256：`aab57883c9ce6b891652117409bb4d4a5d7e952410d2d72432a3c2875d34592b`。
原生文件 SHA256：`b61cdc6a7f6826a7d1904dfd7ae35730383dc42dbb61518c8bf85d2d5dcedfdd`。

| 身份 | part0 | part1 |
|---|---|---|
| context | `ctx-4523b148fa014b84805d53bd9d082581` | `ctx-178f138dbbad475185e26ce7cd652641` |
| context SHA256 | `3be7b8db1478c9dd9c8f15e3716ff7e435f12129c1096bc98beb182f673b91af` | `14f905ef39af21b729bea15a4d837ca23c728b65e919ffaaa3158c4a9d2c2f84` |
| build receipt SHA256 | `445f6b85a36b42d58bd2ddba82eb72741573cc3fc069afa85caeb85c989b23ef` | `92236c8856b9d7eda96279e644fa75bf8416ffd374c38338930bfa7a562a644e` |
| evaluation receipt SHA256 | `38e4d558b070574614aa5b121af4a519426751ffcc657103073b957fed736742` | `cf9a0f0b58bdb0848c5430a8a3c49cb20b921370ce0a06fbc2d72c08ca5f7198` |

`emit` 明确为 hia-direct、未用 LLVM codegen、未用外部 assembler，使用 linker。最初 147,762-byte inline workload 被已披露的 65,536 字符限制拒绝，拒绝原件保留。随后在任何原生执行之前固定两份 256 行 artifact/context；这不是原超限单上下文成功，也没有省略测试。两个上下文产生的编译和评测成本必须都计入，未回收账本时不写零值或猜测总数。

Core admission 只证明当前检查器接受这些精确 Core 字节。encoding_check 只证明同一发射/链接实现重算出一致字节。它们都不构成独立机器语义精化证明。本核需要的 shifts 不在当前已披露独立 native-refinement 检查器操作域中；因此没有把有限功能观测改称为对所有输入的机器证明。

## 3. 有用的边界与仍未实现的部分

实际编译的是 `DESIGN_ZH.md` 定义的 unit-u16/65535 四模态终端效用和质量/预算失败位内核。其输入可以由外部校准器和控制器生成，输出可用于有限状态终端检查、动作合法性和质量下限诊断。连续质量向下、连续下限向上编码的前置条件已经明确；本核本身不会校准语义质量。

它没有实现 encoder、decoder、矩阵训练、凸读出求解、指数对数或完整递归 NDU。单一标量核的实际可执行性不能当成这些能力已经存在。相同文件的 artifact_bytes 比较只是接口所要求的评测目标，不能据此宣称比 Python、CUDA 或其他后端更快。

## 4. UNKNOWN 的处理和可复算证据

新的 UNKNOWN 均属于原始只读回收请求。已经完成的 compile/evaluate 不会因回收断线而被重新执行；未知请求只观察同一 tool/arguments/身份。旧 `x230/1a28d8f5230-774e-7fa8` 没有被这个新任务重启或替代。

`READ_REQUESTS.json` 保留当前回收请求与原 job 身份；`EVIDENCE_AUDIT.json` 明确标记 `full_evidence_closed=false`。可在新增已完成页面落盘后重跑 `python -B audit_evidence.py`：它不产生远程调用，会重新检查原件、分区和每个已完整回收的字段。只有全部页面拼接 SHA 与服务器保留 artifact 一致后，才标记整份 measurement 已闭合；成本回收也必须另行核验。完整本地 SHA 闭合与服务器的 completed 终态是两个不同事实，当前都予以保留。

v2 审计器同时处理 measurements 与 cost ledger 的分页，拒绝相互冲突的重复页、末页之后的多余页和整份 SHA 不匹配；缺少中间页时，只保留连续前缀。被截断的数字和缺少合法分隔符的数组元素不计为完整值。11 个本地完整性用例已经通过，覆盖这些拒绝条件、精确整数成本、重复请求和跨 context 分账。这些用例只测试本地证据读取器，不会执行 HIA 内核或重复原生包测试。原 v1 审计源码和报告保存在 `audit_history/v1/`，新观察没有重写旧 UNKNOWN 结果。

`process_status_observations_v1.json` 是此前对不适用 HIA job namespace 的 process-status 查询的原始失败记录；其中的 file missing 或 SSH 错误不构成 HIA 请求已终止的证据。后续只按 `READ_REQUESTS.json` 中的原始 h_hia_read 参数观察，没有替换 workload、context 或原计算。

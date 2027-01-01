# Q16 固定 64 词 HIA 链 V1：Core 准入通过，生成阶段因原上下文期限拒绝

## 实际结论

本轮提交了计划十步中的八个唯一 mutation 请求。四份输入登记、一个 context、一个 candidate 和 core_admission 均完成；第八步 emit 返回 E_HIA_BUDGET，原文为 “context total wall budget has expired”，phase=context。encoding_check 和 evaluate 没有提交。没有得到 native artifact，没有参考 VM 或 native 样本执行，没有 adopt、model 或旧锚点数组读取。不能将本轮写为“64 词通过”或“native 验证完成”。

H 的八个 durable job 均有 succeeded、exit 0、output_complete/durable 的终态；这是运行器完整发布了 HIA 结果。第八个 HIA 结果明确 rejected，两层状态不能混同。原 context、key、300000 ms、10000 ms、268435456 B 预算保持，停止后没有重发 emit、延长预算或新建 context。

| 序号 | 阶段 | HIA 语义终态 | 原 x230 job |
|---:|---|---|---|
| 1 | core_artifact | completed | 1a2cf7039fd-17916-c5 |
| 2 | workload_artifact | completed | 1a2cf7275e8-17916-d1 |
| 3 | objective_artifact | completed | 1a2cf73219a-17916-d4 |
| 4 | cost_artifact | completed | 1a2cf736a29-17916-d6 |
| 5 | context | completed | 1a2cf73e661-17916-db |
| 6 | candidate | completed | 1a2cf756c6d-17916-e2 |
| 7 | verify_core | completed | 1a2cf781c9f-17916-ff |
| 8 | emit | rejected | 1a2cf78a6c0-17916-103 |

## 身份与字段错误的完整历史

原 Core 是 5120 B、SHA256 1f16db92b53c6229d996513abd1d06cfb6b71298f4b80f43811114580aac594e。实际服务 retained canonical Core 为 5119 B、SHA256 a0ba00a6552c48e8c1a47903f359e8765711eb9ac6fa33bcf5fe3fec6fc42f04。两份完整原件均已从 issued artifact 读回；直接比较表明原件仅多最后一个 LF，parsed Core 完全相同。

V1 准备稿错误地要求 candidate diagnostics.input_sha256 等于原始文本 SHA。实际默认路径先 decode_json(raw)，再调用 verify_program；diagnostics 的 input_sha256 与 core_sha256 都是该规范 Core 的身份。这个预期差异在 candidate 后被发现，后续 mutation 暂停；冻结原件与失败检查保留。Root 独立核对相同字节关系后，显式批准仅补记字段语义，继续原 context 和原剩余 key。DIAGNOSTICS_SEMANTIC_AMENDMENT_V1.json 在 verify_core 派发前保存，未修改源码、word、profile、claims、预算或服务返回引用。原 raw 身份继续由 artifact 注册、context.baseline_program 与 candidate import 实参绑定；canonical 身份由 context.baseline_core_sha256、candidate、diagnostics 和 verification receipt 绑定。

另一个客户端读取接线缺口也保留：第一个 hia_read 返回 accepted，初版只读收取 helper 将非 completed 误作门失败。沿该原 read job 的终态和相同读取参数恢复后取得同一完整 manifest；没有重启科学。后续 helper 显式区分 accepted。这两项客户端问题和人工核对均消耗真实 context 寿命，不能从失败成本中删除。

## 实际 Core 验证的范围

core_admission 的完整原 verification receipt、evidence、assumptions 已逐 SHA 收齐。它由 hepta.hia_program.verify_program 在实际报告的 CPython 3.12.3 中接受精确 canonical Core。profile 为 hia-validation-v1 / df7493b2abc2601a5dd591f975298b41dff80eb74a97b610109b5be30cd59a8b。检查回执的 candidate/context/target/installation 全部与原请求对齐；native_selection_sha256 为 1162fcfbafda6b1633d6b732fa8a33c0f8e3c17fb046c4b730457cab69224959。

该 claim 是整个 Core 的准入谓词，不是独立 lowering_refinement、语言健全性、ABI 或机器全输入定理。unsigned scalar-call 独立 checker 的 checked-shift 子集缺口仍然存在。本轮不存在 SAT/UNSAT 研究或 SMT 执行。V1 协议末尾关于机器范围的表述在此明确为：固定样本之外的机器执行及一般机器正确性不在结论中；而本轮连原计划的固定 native 样本也尚未执行。

## 预算与成本

context 初始请求至 emit 初始请求的客户端时间差为 313545 ms；字段补记时的同口径经过时间为 272792 ms。客户端时间不是服务的 context created_ns，不能以它替代服务期限；权威拒绝是原 E_HIA_BUDGET。固定服务源码 _budget/_remaining_ms 将 context 创建后的绝对经过时间计入 300 秒，包含网络与客户端审阅间隙，不能仅按编译或 native 时间估计是否足够。

本轮共记录 62 个实际 H 工具调用：8 个唯一 mutation、8 个相同参数的原身份 reconciliation、8 个原 mutation 状态读取、8 个原 worker stdout/stderr 读取，以及 10 份 artifact 的首次读取、原 read 状态读取、相同参数 reconciliation 各 10 个。所有相同 key 的 reconciliation 均在原 durable job 终态后读取原绑定结果，不是重新运行。被 before-dispatch 中止的工具封装不计为 H 调用。

COST_SCOPE_V1.json 逐调用保留客户端等待耗时。各组已知耗时之和分别是：mutation 69170 ms、原 mutation reconciliation 54495 ms、原 mutation 状态 46627 ms（第一项状态调用未登记计时，明确缺失1项）、worker 日志收取 130663 ms、artifact 首读 81107 ms、artifact 状态 122919 ms、artifact reconciliation 102101 ms。并行收取会重叠，这些相加不是端到端 wall，更不是 CPU。H 服务 CPU/RSS、代理计算与 Git 工具成本未由该接口提供，均不填零。

第一 emit 在 context 门拒绝，没有成功构建；第二 encoding 构建从未请求。不能把两者写成两次构建实测。evaluate 未请求，因此没有颁发本轮 measurements 或 evaluation cost-ledger artifact。准备阶段 25 个 discovery 只读调用在原包另存，不混入这里的62次。

## 完整留存与下一项

十份已颁发 artifact 共35903 B，八份原 worker stdout 共12502 B；stderr 全为空。全部原始 payload 共48405 B、18个逻辑读取页，低于16 MiB/512页；完整 SHA、请求/返回/终态以及安装四摘要均验证。emit 的 MCP 适配层额外添加 error_code=INVALID_ARGUMENT，原 worker response 不带此字段；两种原件全部保留，除这一明确的运输层附加字段外语义 response 全值相同。未把 adapter 的字段加入伪造 worker 原文。

本轮的阻断是客户端准备/字段核对耗尽 context 寿命。它不说明 Q16 数学不成立，也不说明 direct backend 不支持该 Core。后续如批准独立 V2，应沿用这四份已完整读回的 immutable artifact，预先冻结 canonical/raw 字段和所有检查器，在新 context 内连续、有界地执行原正常链。V1 原件与失败必须永久保留；V2 不得借此重启 V1、放宽 profile、改变数值门或自动获得执行授权。

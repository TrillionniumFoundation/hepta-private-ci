# Q3 affine HIA workload arity 修正合同

## 固定修正

Core 保持 43bb6ff5b2cb49fa4f6348d141b04a8a8c694b95；原两 scalar exports、整数域、checked 算术和 U/Z 数学界保持 432933ed8a6e8f818c54da60a821a30149a343e7 的范围。

新 WORKLOAD_512.json 为 4a80267d6dc0bb921206f5a71798ec9a4bb87bd8（65,220 B / SHA256 9c163b7d6db2aeeff68c1c4124440bf06295dd9cac332b2ee3cdaad82e84a119）。
新 SELECTION_AND_ORACLE.json 为 a032a63ace9b61f3491a0500db0bb2354d053776（386,676 B / SHA256 838b65e507dd022e8848c3a61bc5faf35e0b6ea688463f033a9c3084b0fb2954）。

唯一语义输入修正是零基 452/453 的 xp_below U 案例：在 upper bool 前补缺失的 profile 整数 0。每个 U 调用须有五个 i64 加一个 bool；原两个调用仅四个 i64 加一个 bool，不能到达 Core 中预期的 bounds trap。expected 仍 trapped，不把参数边界拒绝重新解释成程序 trap。顺序、全部 512 cases、其余 510 行、repetitions=1、warmup_iterations=0 均原字不动。

selection 对应两个参数表也仅补十进制字符串 "0"；其余 trace、96 rows、384 trace endpoints、解析式、原 helper 文本不动。该 helper 是旧有理计算的来源记录，不能替代新增的严格 entry arity/type 审计。两个文档各两唯一字面替换，正反恢复旧 705465c5faf54c4958562835b425197c3a851314 / c0218b3a8de8dd851b78008014a93d7bb71ba737。

## 原负历史

原作者及 ROOT 对有理期待值的检查没有覆盖 entry arity，因而漏报两个非 well-typed invocation。原稿、80 检查、512 数值核及普通 HIA 原失败均保留，不改判。repo_audit_v2 首次独立发现该缺口；本次作者随后逐一核全 512 arity/type、完整映射和 BigInt 算术，不执行 HIA interpreter。

原 normal 评测 outer 成功不等于程序成功：ROOT 已报告 baseline reference exit 1、空 stdout、report null，stderr SHA256 0406b3134c60450b9536479c37e8f65aab9bc3ef5f12b2bd2ff2076b46cb3dcb；native cases=0，VM 已执行 cases 数未知。源中参数数目错误会先抛 HIAProgramRejected，服务不捕获为 trap，且 reference 只在全批结束后出版；这给出与故障相容的确定输入阻断。没有原 stderr 字节时，不把它写成已直接观察的 traceback，也不排除其它未观测失败。

## 冻结验收

新静态逐行字面解析保留所有整数 lexeme；12 个 i64 极值 token 原字同。512 全部符合 Core 参数数量及精确 i64/bool 类型，472 预期 returned、40 预期 Core bounds trapped；384 实际端点选择没有根据结果改变。expected 仍由独立 BigInt 有理公式给出，不由 HIA VM 回填。

ROOT 将以新 workload 原字身份建立新正常 context，理由仅为已确定的输入形状修正。每 context 原资源不变：max_candidates=1、max_model_tokens=0、max_total_wall_ms=900000、max_native_wall_ms=120000、max_memory_bytes=268435456；repetitions=1、warmup_iterations=0。原 Core 同源 candidate、identity behavior、encoding 与完整 512 VM/native 工作量保持；没有 adopt、优化或普遍机器正确性承诺。新实际结果全部待观察。

若再次 unknown 或 fault，保留该次身份和原结果，不更换期待值或放大资源。这份准备包只作 Git 数据写入/原字核；没有执行 Core、native、模型、AST、H process、CI 或 ref。

## 读取范围

只读 Git 的当前 Hepta 与 ROOT 给的旧 runner/VM 原件；经 ROOT 明确授权，只读已知 x230 release 的 service/contract/native 源及限定 identity metadata。该 release 的 worker/backend 完整闭包尚未核同：209 个 Python 路径搜索完成，仅读第一页；20 个 backend 源中的 17 个有 metadata，3 个网络读取失败，无补跑。没有据磁盘局部原件宣称 live import 身份相等。

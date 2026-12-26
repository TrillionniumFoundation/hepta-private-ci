# q1/q2 原始材料的只读复核路线

目标是独立核验已有结果，不执行模型、HIA kernel、训练或新候选。原包 `SEMANTIC_Q1_Q2_PRIVATE_RAW.zip` 的固定身份在 `PUBLIC_RESULT.json`。必须先验证整个 ZIP SHA，然后验证 `ORIGINAL_FILE_MANIFEST.json` 的 574 个原始 payload；不得将任何失败或未知结果改写为成功。

## 1. 原始身份

`q2/PROTOCOL.json` 为实际执行协议；`q2/RUN_LOOP.py`、`q2/SEMANTIC_HEAD.py`、bootstrap、prepare、两阶段结果均使用原 bytes。`q2/FREEZE.json` 记录执行前的 source/protocol pins，0 执行计数是历史状态。后续可信终态在 `host_jobs/` 的原 request/exit/witness，以及 `local_observations/q2_local/results_collected/DURABLE_TERMINAL.json`。

`runtime_source/` 保存本次用到的 16 个关键固定 Rust/Python 源和 Cargo.lock；原实际 binary 在另包 `RUNTIME_73E_RELEASE_AND_MCP_FINAL.zip`，16,463,228 字节，SHA `93f60df6350d7fd8cc37bbf1c83c4ba8ee84052bd6e46f469a69514a6d94593b`。本次 native image 与 HIA 输入在 `q2/run_q2/services/`。不得把最新 documentary commit 替换成实际 binary 的编译身份。

## 2. q1 失败没有执行模型

读取 `q1/run_q1/RESULT.private.json`，应保留 `ModuleNotFoundError: jsonschema` 和 `passed=false`。查看 q1 host job `1a2ae9e1a98-d253-28f73` 的原 exit/witness，为可信 failed/exit 1。

对 q1 SQLite 的私有只读副本进行 `integrity_check` 和表查询：contexts、requests、costs、execution_budgets、slots、leases 都应为空；`compile_admission.jsonl` 为 0 字节，未创建 worker session。41 个 artifacts、8 个 profiles 是服务初始化结果，不代表 HIA 模型调用。q2 的 preparation receipt 还记录原 q1 DB 的 before/after 字节 SHA 相等。

## 3. 实际 F32 buffer 链

从 `q2/run_q2/source.private.safetensors`、stage、restored 三文件验证全 SHA 和 extent。原 8 字节 length 指向 464 字节 JSON header；payload 从偏移 472 开始，长度 9,516。

从原 header 读 `model.act_head.2.B` 的 dtype F32、shape `[2,1]`、offset `[256,264]`。逐 4 字节比较原 payload 和 stage，差异应仅为索引 64、65，stage 中这 8 字节为零；header 和另外 2,377 个字完全相同。restored 必须与原完整 9,988 字节相同。

不能仅核 coordinator 自写的 adapter。还须从 `semantic-controller.jsonl` 核实际 Rust `binary_read` 返回的 base64 页，拼回每个 stage/inverse buffer，检查 version、offset、next_offset、chunk SHA、完整 SHA 与 artifact 元数据。每个 9,516 字节 payload 三页，每个 36 字节 patch 一页，共 8 页。将 stage 实际返回 bytes 与 inverse 的 `REQUEST.private.json` 中输入 hex 比较；inverse 必须消费这份实际返回值。

## 4. 直接从输出重算门

基线 logits 位于 `semantic_inputs/baseline_logits/`，两阶段 logits 分别为 `q2/run_q2/{stage,restored}_evaluation/ACT2_LOGITS.private.f32le`，每份为 72×2×4=576 字节。以 little-endian F32 解析，并核每行 8 字节 SHA 与 evaluator 的 `rows` 记录一致。

对每行计算原 raw action `int(z0 < z1)`；相等时为 0。用 `semantic_inputs/labels/` 中原 `parent_correct`，只在行 32..71 的 ACT40 上计正确数，target 为 `int(not parent_correct)`。PRICE32 没有转作 ACT 标签。

检查每条原 v2 inference 返回绑定相同 profile、原温度、research-only permission；准许的 OOD 返回是冻结函数的 `[None]`，不能把任意 whole `None` 视作同一合同。普通概率必须有限且在 `[0,1]`；原 recommendation 阈值为 `5/6`，OOD 条件为 `abs(z0-z1) > 10T`。非 `None` 概率行数是本次 coverage。

按原 recommendation 诊断成本，ACT 若正确代价 0、错误代价 3；ESCALATE 代价 0.5。四门分别由实际 bytes、标签和 inference 输出计算，不信任 evaluator 的 `passed` 字段。stage 应仅违反 PRICE32 keep 门；restored 四门均通过，所有 72 行 logits bytes 及 `v2_observations` 对象与原 baseline 全等。

Brier 与 NLL 可从已有返回值作描述性复核，但不是本次接受门；不要根据结果重新选择阈值或候选。

## 5. Owned ledger、replay 与清理

对 `q2/run_q2/services/patch/state.sqlite3` 的私有只读副本检查 integrity，再读取 owned calls / acquisitions / owners / leases 及原 requests。应有两次完成的 owned invoke，对应 stage 与 inverse；quality/affine 不应出现模型调用。确认初始 3 个 role acquisition 均与原 plan 的 artifact、generation、slot、request 绑定，最终 active leases 为 0。

controller wire 中的同 key 重取应回到同一 job 与原 response；不能只看 summary 的 `duplicate_extra_native_invocations=0`。本次没有 controller restart 的新观测，不应替换旧 F32 restart 证据。

`session/` 保存原 close intent、worker response 与恢复 journal。核 close receipt 的 cleanup 与 worker termination 分别成立，再核原 worker job `1a2aeadb23d-2437a0-1` 的可信 succeeded/exit 0。outer job `1a2aead9cec-d253-29155` 的终态独立核验。ACK、取消请求、日志出现 success 字样均不能单独替代可信终态。

## 6. 成本与范围

对照两个 evaluator process receipt 和完整 `RESULT.json`，candidate/restored 各 72 head 返回、72 base-hook 返回、72 v2 inference；总 head 为 144，hook 在这些前向内部，不相加成 288。full encoder、backward、optimizer、broker 均为 0。

编译/admission 的零记录 workload 独立于两次 owned call；检查 `compile_admission.jsonl` 和对应 artifacts，不能从 owned call 总数推断所有底层 native 入口仅执行两次。4 GiB/200%/600 秒为外层资源上限，300 秒只是 main-body alarm；最终 cleanup 在 alarm 取消后单独计时。源审与前期环境/缓存成本不属于本轮 17.287 秒。

这个只读审计只能强化本次固定失败控制的证据，不构成新科学实验、质量提高、泛化保证、实时交易收益或完整 native ACT2 evaluator 证明。

# PEN trace 隔离资格入口

## 执行接线

新 root 固定为 /home/qian-qi/.cache/ndu-pen-trace-isolated-282018167c22-v1。source_v1 的八个 payload 与 SOURCE_FREEZE.json 共九文件、2,134,230 B。AUTH 是单独第十个物化文件。run_v1 尚不存在，由 runner create-only 建立；workspace、vendor、cargo_home、target、tmp 和输出均在该新目录内。旧 Native35 与 Golden 源、缓存、target 不写。

Root 先正常发布并按 MATERIALIZATION_MAP 创建九源，全字节读回；AUTH.template.json 只把 approved 改 true，source_publication 填实际源码提交，其他字段和键集合不动。Root 再将实际 AUTH 全文 SHA 填入 REQUEST.root.json 的占位参数。模板本身不可派发，所有实际结果仍 null。

原请求为 /usr/bin/python3.14 -I -S -B 下的固定 run_pen_trace.py，cwd=source_v1，H600 s / 8 GiB / CPU200。同一唯一 key 是 ndu-pen-trace-isolated-282018167c22-v1。仅 Root 派发；未知 launch 保留原请求与 key，通过原服务查原身份，不另造 key 或重放 terminal。

## 固定源码与编译

四个 bundle 携带三个原 crate 的全部 178 文件 / 1,930,018 B，包括 176 UTF-8 文件和两个二进制 fixture。完整路径、mode、bytes、SHA 集合在任何源码写入前核同。不使用假 Digest、shim 或网络下载。

31 个固定外部输入包括原四个 Python 模块、TOOL_PLAN、完整 compiler profile、空 Git config 和 24 个已缓存 archive。全部输入前后完整读取并核 pin/metadata。原 build_profile 的完整 before/after 快照均保存并要求等于固定 64,682 B profile；历史版本文字不是当前编译器身份。

24 个 archive 共 2,210,471 B，经原 tar 安全规则安装到新私有 vendor。根 manifest 仅三个成员，原默认 features、ci-test 和优化/debug 配置保持。Cargo.lock 是原 registry 集合的显式三 crate 投影；尚未实际 Cargo 验证。必须 --locked --offline，失败不能改锁或静默重新生成。

## 五次原 Owner 命令

| 步骤 | 限时 | 实际门 |
|---|---:|---|
| cargo test --offline --locked -p codex-hepta-neuron --test hcsn_pen_trace --no-run --profile ci-test --target x86_64-unknown-linux-gnu -j 1 --message-format=json | 420 s | 唯一成功 build-finished、精确 integration target 与新 binary |
| binary --list | 10 s | 精确三个测试名，无空过滤或多项 |
| real_eight_rows_preserve_native_words_and_complete_state --exact --nocapture --test-threads=1 | 30 s | 一测试通过、完整八行 trace |
| invalid_input_preserves_original_error_and_zero_model_work --exact --nocapture --test-threads=1 | 30 s | 一测试通过、前置拒绝与零模型工作，无 trace |
| failed_decoder_keeps_completed_cells_and_attempted_logits --exact --nocapture --test-threads=1 | 30 s | 一测试通过、原 Arithmetic 拒绝与已完成状态 trace |

五个命令均受 work540 s 的统一剩余期限；收尾至580 s，外层 H600 s。复用原 v16 worker_checks/owned_command 字节，保留 kill/drain/wait/ECHILD/process-group-absence/双 EOF 与 receipt 原字节门。Rust 断言 ok 或 exit0 单独不构成完整资格通过。

## 记录和失败

原 argv/stdin/stdout/stderr/receipt、COMPILER_BEFORE/AFTER、PREPARATION、TRACES、RESULT、OUTPUT_MANIFEST 全留存。真实 Cargo row 选择新 target 的 integration binary，保存其 path/full pin/metadata，收尾再全 hash。完整三 case / 五 Owner / 九轨迹以及所有首末门同时满足，才可记录本轮成功；Root 还需完整 H 终态及无 FINALIZATION_FAILED。

trace parser 只去掉经身份、形状、顺序、F32 words 与费用核验的 JSON 字节，再核 Rust harness。JSON 可位于 harness 同一行前缀后；原前缀保留，原 stdout 永不替换。九条轨迹为八成功和一指定 decoder 失败，最多23,228个F32导出word。

若原 Owner 关闭失败，函数尚未返回的 stdout 可能未解析进 TRACES。原 raw stdout/receipt 仍留存，不把 parsed prefix 宣称全部生成轨迹。任何首错停止后续正常步骤；部分写、已完成 case 和所有流不删除、不回滚、不重放。晚期证据写入或关闭失败会尝试写 FINALIZATION_FAILED，不能把较早 RESULT 当最终成功。

## 费用与结论范围

完整预算在 BUDGET.json。九源2,134,230 B与AUTH单列；2 GiB meter只覆盖新run_v1全树。完整扫描最多96次，每次60,000普通文件/20,000目录，仅active target非strict瞬时消失允许，首末strict。不是全机独占空间保证。

读帽8 GiB/200,000 calls，Python写1 GiB，受控metadata8 MiB。五Owner预留5,570,560 B，余2,818,048 B给其他metadata。证据64文件/64 MiB；编译每流16 MiB，list/exact每流1 MiB。超帽保留失败，不更改数值上限。

源码工作计划为3测试、18次完整forward尝试、6次早期输入拒绝、3次model load、16成功logits和2指定decoder错误，含原traced/untraced对照。实际只记录可观察工作，未导出的失败内部工作不预填。新Vec/JSON/trace导出是额外成本。

尚无本轮编译/测试结果。GoldenRust2两例与Native29不计入本轮。trace仅观察，不实现中断/恢复、提前停止或计算节省，不认证物理价格、真实延时收益或部署权重语义。

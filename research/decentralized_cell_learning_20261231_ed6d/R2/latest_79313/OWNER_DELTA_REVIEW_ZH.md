# 79313c58 固定切面的目录覆盖与 ordinary worker 接线复核

## 身份与方法

本次只读复核固定在 `79313c58a6dddcc25b03d75fa4f9ce24b2ecb639`，根树为 `b58eb14d1a66c7bbf61c1a2731632eb800c87c6c`。Git 提交时间为 2026-12-31 19:33:17 UTC。它是本次审计切面，不称为此后不断前进的 main 的最新状态。

完整目录通过 328 个 `truncated=false` 的 Git tree 响应分层覆盖；过大的 research/ndu_portfolio_continuation_20261229 采用非递归父树加 97 个子树。共有 **46,947 个条目，其中 40,426 个 Blob、6,521 个非根目录树，Blob 声明字节合计 970,633,330**。独立脚本从全部直接子节点重组 Git 树原始字节，标准 SHA-1 身份核验的 **6,522 个树（含根）全部相符**。这证明路径/对象身份清单完整，不等于逐行审计 40,426 个文件、下载全部 Blob 或执行其全部资格。

相对固定 `d532d363df85d02505830fe5dc215fbbf6f97ca9`，两个完整 codex-rs 子树（均未截断）比较得到 **10 个变更 Blob：8 个修改、2 个新增，无删除**。本比较没有借用只返回前 300 个路径的 compare 响应。两个新增文件为 ordinary worker 的 shared-learning CLI 实现及其文件读取测试；其余包括 Agentd 的停止信号入口、CLI、依赖锁和既有 durable capture 的 Debug 派生。

## 可支持的新关闭范围

原先“没有 ordinary worker 调用方”的结论需要更新：本切面已有真实可编译的 opt-in CLI 生产调用路径，并非只导出无人调用的 API。

1. `hepta-infer-worker` 解析成对的 `--shared-learning-config` / `--shared-learning-config-digest`。缺省行为保留；只有完整 intelligence handoff、绝对路径和非零 pin 才可选择 shared-learning。
2. `shared::Prepared::open` 读取严格 JSON，核对原 descriptor、owner descriptor 和完整原始 Decision 的字节 pin；输入必须为 canonical、regular、无 hard-link alias 的现存文件，读取上限 1 MiB。它核对 agent/generation/control socket 和 Decision episode；不创建 admission、签名或 Outcome。
3. `Prepared::run` 直接组合实际 `run_until_shutdown` Agentd。等待同一 owner 的 activation 和 health，再等待控制器已建立的、revision/context/envelope 精确相同的 `ContextAttached` 任务。恢复 durable owner 本身不恢复任务授权。
4. 通过该 runtime handle 的 `HistoricalDecision` 查询完整原始 Generator Decision；只有确切的 `WitnessAcknowledged` 历史才继续。此历史只验证原件，不赋予新权限。
5. 同一 handle 构成 `NativeDurableTerminalLearningV1`，实际调用 `run_intelligence_with_durable_learning`。原模型任务至多执行一次，后续走既有 durable capture：先记 request，再联系独立 Observer，保存完整响应后由原 shared owner 处理提交。物理任务结果与 capture 状态仍分开。
6. 工作结束取消 owner stop token，等待原 Agentd drain；daemon 提前结束则取消并等待 worker。新的 `run_until_shutdown` 仅参数化原停止信号，没有更换既有 owner supervision/drain 逻辑。

既有 `shared_terminal_*` owner 实现、参数桥以及 registry 历史原语在本次 d532→79313 的 codex-rs 增量中没有变更。生产路径的新进展是 **ordinary CLI 到既有 durable owner/capture 的组合**。

## 上游资格与本次验证的区分

原件：
- `research/hcsn_live_ledger_20261231/SHARED_WORKER_PROCESS.md`
- `research/hcsn_live_ledger_20261231/SHARED_WORKER_PROCESS_QUALIFICATION.json`

本次直接取回 10 个被资格清单列出的精确源码 Blob，逐一核 Git Blob 身份、长度与 SHA-256；该核验以 `OWNER_SOURCE_VERIFICATION.json` 为准。本次没有重跑上游测试。

上游如实保存三段结果：TEST03 为 480 passed / 64 failed / 6 skipped，并记录 1 flaky；TEST04 为 **540 passed / 4 failed / 6 skipped**；原字节未改、补齐受支持 fixture/真实 CLI 输入后，TEST05 仅重跑四项残留，**4 passed / 546 skipped**。这是两次运行的合并覆盖，不能改写成一次“544/544 全过”。上游还记录 scoped fix、fmt 和 Bazel lock 检查，以及完整新 CLI 成功任务尚未执行的限制。

本次 fixed-source/目录核验也不能提升为独立 native qualification。我们的历史参数查询 candidate004 固定在 8bf+004，它的 registry 11/11、owner 58/58 是另一项明确源身份的执行；两者不得互借资格。

## 仍未关闭的边界

- **新组合 CLI 的一次完整成功任务尚未实跑。** 目前新增配置/文件 pin 测试与既有 real driver/daemon 集成覆盖，不是该 CLI 自 admission 到独立 Outcome 的完整成功实例。
- **真实 admission 和独立终态证据仍需外部 owner 提供。** 新配置文件不能补造控制器授权或 Observer 事实；历史 Decision 的成功查询不等于当前采用授权。
- **新的 HCSN Model/Parameters 选择和消费没有由这次 CLI 接线实现。** 它调用既有模型 worker 并提供 durable capture，不选择本轮研究权重，不证明下一次任务消费了新权重，更不证明 changed-model adoption 或实际效用增加。
- shared parameter producer、DatasetIndependent 模型载入、真实权重消费和独立任务收益仍应分阶段验证。不能从 backpropagation-only publication helper 推断手构造/解析编辑参数的训练来源。
- 轨迹 capture 不是反事实全动作标签。已存在 selected-action 常数均值能力；本轮另一个 masked kernel 候选补一般特征下的逐动作 G/b/c/n，但本切面并未因此获得该候选的 native 资格。
- 参数 proposal 历史查询仍与 Decision/Outcome 历史不同。我们的 8bf+004 切片读取原 proposal/append，不产生成功 proposal 或采用；本切面没有出现同名 `durable_registry_history` / `plasticity_shared_parameter_history_tests` 新实现。

因此可以把 ordinary caller 的“源码接线缺失”改为“已接入并有部分 native 资格，完整新 CLI 成功任务待验证”；仍应保留模型采用与真实效用缺口。该更新归属于并发上游实现，不计作本代理新写的生产代码。

## 证据路径

ROG 根目录：`/home/qian-qi/work/hepta-latest-cut-79313-ed6d/`。

- `HEPTA_REPOSITORY_INVENTORY_79313c58.json.gz`：完整条目、328 个查询 URL/SHA/模式/未截断回执及树重组结论。
- `INVENTORY_METADATA.json`、`inventory_parts/`：组装输入原件。
- `ASSEMBLE_VERIFY_INVENTORY.py`：树身份独立核验源码；原运行 job 为 `1a2cda613a0-13a23-57dd`。
- `INVENTORY_RECEIPT.json`：字节数、SHA-256 与分块清单。
- `OWNER_SOURCE_PAYLOAD.json`、`source-79313/`、`OWNER_SOURCE_VERIFICATION.json`：本次实际读取的源码与资格身份。
- 双主机副本以 Mac `BACKUP_RECEIPT.json` 的实际回执为准。

全目录 gzip 为 1,737,642 字节，SHA-256 `88289882516187554fd7c7eb9723936e046fb91fdcc53457a548203a49523a7f`。解压 JSON 为 9,312,553 字节，SHA-256 `8b5de12709f058fe2a0902924355b8911bf8966fa57a39f10d9917a07ea3445f`。

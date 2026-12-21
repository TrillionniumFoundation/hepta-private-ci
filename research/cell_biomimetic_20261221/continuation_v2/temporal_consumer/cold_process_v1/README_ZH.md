# A5c：独立进程恢复原候选并消费新任务

本目录目前是 **已实现、待冻结审阅与执行** 的研究资格源。没有新的 Rust 或 native 测试结果；既有 A5c 的 25 项 targeted tests 不为本轮作证。目标是把原先同进程 close/reopen 的证明边界推进到三个真实、互不相同的测试进程，并保留完整原始输入和过程。

## 可审阅的实现

| 文件 | 作用与边界 |
| --- | --- |
| `cold_tests.rs`、`warm.rs` | 新建独立 warm fixture：真实 temporal 更新、Artifact Owner 发布、训练后创建 holdout、有限质量、原 selector 签名、真实 activation lease；保留原目录并退出 |
| `wire_manifest.rs`、`wire_owner.rs` | 原 manifest、公共 owner trust、原签名、原 issued request 与 withdrawal snapshot 的有界精确恢复；通过现有验证器，不新签名或重新发布 |
| `wire_handoff.rs`、`wire_policy.rs`、`wire_selection.rs` | 保留原构造点的 handoff、完整批次、公共 selection trust、原 selection signature 和原质量 profile；不以 Debug 文本恢复结构 |
| `wire_bundle.rs` | 保存原 CAS 记录及每个原 receipt 不可变字段；由受信任宿主重建原内存视图并逐项比较 sequence、operation、predecessor/head、scope 与原 material 的 bundle owner head |
| `cold_authority.rs`、`cold_source.rs` | 只读原 source grant，model-update 接口拒绝；打开原 Completed journal、HEPTACH1、真实父模型、native artifact、原 ACK，再经私有构造的 `load_published` 恢复 |
| `cold_activation.rs` | 原 frontier/state 的 `open`，不调用 create/put_lease；缺失 frontier 在独立副本上明确拒绝 |
| `cold_authbus.rs`、`cold.rs` | 原 Fleet/Agentd 身份和原 AuthBus 存储恢复；原模型权限下处理新 signed task、真实 score，并走正常角色证据和 durable policy commit |
| `process_seal.rs`、`PROCESS_EVIDENCE.py` | warm 完全退出后外层封存、冷端逐文件比对；完整暖输入字节另存，原 owner 内容、元数据和允许变化的 task runtime 分开记录 |
| `PREPARE.py`、`RUN.py` | 隔离 full Agentd 挂载及三个 `just test` 进程；默认仅准备/列计划，显式 `--run` 才执行，无自动重试 |

全部新 Rust 模块当前均小于 500 行。它们是拆分的资格模块，生产 API 与 canonical Cargo 依赖不修改。后续 `just fix` / `just fmt` 的差异必须另存，不能把 as-tested 身份替换成最终格式化后的身份。

## 三段执行及成功条件

1. `temporal_consumer_process_warm_export`：真实正 credit 更新在一个新目录中完成；新 holdout 创建于训练与发布之后。只有原有限 gate PASS，独立本地 selector 才签名，原 AuthorityLeaseRegistry 才写入 activation。旧测试末尾撤销过的 good 目录不再使用，旧撤销不恢复。
2. `temporal_consumer_process_missing_frontier_refuses`：另一个进程复制 activation state/frontier，把副本中的原 frontier 移到证据文件，原目录不改。真实 `open` 必须拒绝，不创建 genesis、不发新 lease、不恢复模型、不计算 task。该段先于成功冷消费执行，使成功段仍可使用原 warm 封存。
3. `temporal_consumer_process_cold_adoption`：第三进程重新验证原 source、原 Artifact ACK、原 selection/public trust、原 activation frontier/lease。然后以同一注册身份收到新的 `run.capture.3`，真实计算一次，并产出正常 `prepare_v3` / `commit_v3` 的 durable receipt。

每段只允许 JUnit 中有一个精确目标成功，三个实际 Rust 测试 PID 必须不同。`just`/nextest 父 PID 也另存，但不把 dispatcher PID 当作 Rust 测试 PID。任何阶段失败即保留当前事实并退出，不自动重试、不擦除已发布或已执行的事实。

## 权限与计数

Cold wire 没有 selector 私钥类型或字段，额外私钥字段会被 schema 拒绝。Warm 的 selector 私钥来自该进程内部随机生成，只保存原公共 key 与原 signature。冷端只恢复 verifier，并核实普通开发 AuthBus ingress key 与原 selector 的公共 key 不同。独立进程、实际导出 schema 与受审调用路径共同支持本次有限检查；文件 SHA 本身不是权限，也不证明任意宿主不存在秘密。

Cold 的 `prepare_action_publication` 会调用原配对评价路径，重算 **1 行：baseline 1 次、candidate 1 次**。这属于恢复开销，既不是再次训练，也不是新的独立 holdout。其后新 task 的 source scorer 是另外 **1 次**。成功条件还要求实际 model-update authority 入口为 0，Artifact Owner 的成功发布、拒绝发布和 terminal replay 计数全部为 0；冷路径没有 selector 签名或 lease 发放调用，且原 frontier/lease 不变。

Warm `real_training_entries=1` 指原 model-update consumer 入口，`actual_quality_scorer_calls=1` 指本候选有限 holdout 的 source scorer；这些不是整个 warm 中所有数值操作的总数。原构造器还会执行描述性 paired preparation 和 baseline 评价，不能把它们藏进“零计算”。

`CellParameterBundleOwnerV1` 仍是内存 CAS owner。这里明确采用受信任宿主对原公开记录的精确重建，没有把它称作新生产 durable owner。Model/activation 使用既有受控逻辑时钟 `NOW=20` 秒；AuthBus 新任务使用其正常时间检查。没有验证跨真实有效期的生产租约运行。

## 文件变化与恢复

warm 进程退出后，`WARM_SEAL.json` 钉住原 `good`、原 training/witness、task-inputs、Artifact Owner、selection、activation 以及完整 AuthBus runtime 的逐文件 size/SHA。原始内容另存于执行目录的 `warm_inputs/*.bin`，由 `WARM_SNAPSHOTS.json` 对应原路径。Cold 读取的预期 seal SHA 来自外层 runner，而不是从可疑副本重新计算为许可。

允许新任务改变的原 runtime 文件，在 Cold 启动前写入 `DECLARED_MUTATIONS.json`：已存在且确有 SQLite header 的原数据库、其固定 sidecar 路径、原 AuthBus replay checkpoint。其他原内容变化使资格失败，并保留实际 delta。每次变化记录路径、size/SHA、mode、dev、inode 和 mtime；恢复 open 的合法同步或元数据更新不会被笼统写成“整个目录不变”。Unix socket 仅作为瞬态路径记录，不作为可复用持久来源。

新输出包括 `COLD_STARTED/RESTORED/NEXT_TASK_ADMISSION/NUMERICAL/SCORED_REQUEST/RESULT`、新的 task-inputs、正常 policy ledger/witness/receipt，以及独立 refusal 副本。这里没有外部 effect dispatch。一个 Artifact ACK、一个恢复对象或一次 score 均不单独称为 adoption；本切片只有原质量→原 selection→原 activation→新进程新任务实际正常消费同时成立，才能报告有限功能采用。

## 固定准备与运行接口

先由 root 把本目录和源清单映射到一个**新的完整隔离 checkout**。`SOURCE_FREEZE.json` 包含本轮源和实际旧 fixture/研究 crate/关键产品接口的原字节身份。root 仍须封存完整实际 workspace 与工具链；本清单不冒充全仓完整身份。

```text
python3 PREPARE.py --workspace NEW_FULL_CHECKOUT --evidence NEW_PREPARATION_DIR --source-freeze-sha256 FROZEN_SHA
python3 RUN.py --prepared NEW_PREPARATION_DIR/PREPARED.json --prepared-sha256 PREPARED_SHA --runtime NEW_RUNTIME_DIR --evidence NEW_EXECUTION_DIR --junit ACTUAL_LOCAL_PROFILE_JUNIT_PATH
```

第二条默认只核对源并打印三个 argv。审阅后加 `--run` 才执行。第一段 `just test` 允许离线解析新隔离 workspace 的 **三个现有本地 dev-only crate**，并保存实际 Cargo.lock，只允许这三个本地包及 Agentd 的对应依赖边变化；外部包必须逐项相同。后两段加 `--locked --offline`。所有阶段使用 `--retries 0`、单测试线程、精确 nextest expression；旧 25 项不运行。

外层只以 argv 调用 `just`，不用 shell，不安装依赖、不 fetch，不直接 `cargo test`，也不会按 PID 杀掉 Rust 构建。Cargo offline 不等于操作系统网络隔离。正常编译仍由现有完整 Agentd crate 完成，不能换成同名 stub。

本轮只能在三个新目标完成后，由 root 顺序 `just fix`、`just fmt` 并封存差异；不事后复测。普通部署配置、其他平台/全仓 CI、开放任务统计收益、跨代改进与 RSI 仍需独立证据。

## 本地写入故障记录

编写期间 `/workspace` ENOSPC 曾使首次 `cold.rs` 写入失败并留下 0B 文件；没有 Rust/native 科学执行。新源转移到 `/tmp/hepta-temporal-cold-8250-source-v1` 继续完成，原失败身份保存在 `AUTHORING_ENOSPC.json`，0B 字节另存于 `authoring_failures/cold_rs.ENOSPC.zero`。这是交付/写盘故障，不是模型结果；最终源必须核对完整非零内容后才进入冻结清单。

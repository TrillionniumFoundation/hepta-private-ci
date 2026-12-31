# Durable State V1 后继增量审计

审计日期：2026-12-29。固定范围：`08224d23147d45716c604c9da0f314483bba46b7` → `061c067e410add429f9757a20eb596a606d8d28f`。本报告不追随后一提交之后的变化。

## 1. 结论及与先前视频报告的关系

该增量实现了 **Python 标准库 / SQLite 研究 owner 的实际字节持久化、原子完成事务、持久 outbox，以及真实 OS 子进程崩溃后的读取恢复资格**。原始 Colab 执行的 17 个案例全部通过。这是明确的实现与运行进展，不能继续笼统写成“项目只有同进程恢复”。[S1][S2][S3]

但本次状态是固定的 opaque byte fixture，**实际神经模型调用 0、训练步数 0**，没有接入 V2 HCSN/Torch 模型的 tensor、权重、随机数生成器或视频上下文 codec。因此，先前固定 `f778b75abdfa0d370d7958394f1b8ece5211d77e` 视频证据中“真实 HCSN 模型只验证了同一 OS 进程内新对象恢复”的限定仍成立；本次不能把它关闭，也没有关闭 Rust Cell owner / Agentd 生产接线。[S2][S3][S4][S9]

| 命题 | 本次固定增量的判断 |
|---|---|
| 研究 owner 保存真实 payload bytes，恢复不靠手工重新提交 snapshot | 已实现，并有一个全新恢复进程的原运行证据 |
| payload、frontier、operation outcome、outbox 原子提交 | 已实现；三个指定崩溃窗口及四轮并发准入得到资格证据 |
| 真实 HCSN/Torch 模型跨 OS 进程恢复后等价续算 | 仍开放；本次未运行模型 |
| Rust Cell / Agentd 调用该 owner，统一真实计算与持久状态事务 | 仍开放；新增文件和调用链均属于独立 Python 研究目录 |
| 完整云资源生命周期结束 | 未关闭；最终 `RELEASE_PENDING / FIXED_RUNTIME_NOT_FOUND` |
| RSI、跨任务收益或成本净收益成立 | 本次没有这类实验，不能由持久化资格推得 |

## 2. 固定范围与独立核验身份

[固定比较][S0]共 **8 个提交、57 个新增路径**，全部位于 `research/ndu_portfolio_continuation_20261229/natural_inputs/durable_state_v1/`；没有本范围内其他目录的修改。

本次审计没有 fetch、rebase、Git 写入或执行上游脚本。由于固定 head 对象最初不在本地，通过 GitHub 精确 ref 只读取得 57/57 文件。对获取的 UTF-8 字节独立计算长度、SHA-256 和 Git blob SHA-1；`PUBLICATION_MANIFEST.json` 的 **56 个成员、214,271 bytes** 均匹配，8 个 `SOURCE_FREEZE.json` 成员也匹配。清点覆盖不等于重新执行原实验。

精读范围包括 owner / budget / qualification / helper 调用链、协议与源码冻结、transport、artifact reviewer、final receipt builder、六阶段路由记录及最终结果；另将 `CASES.partial.jsonl` 的 17 个对象与 `QUALIFICATION.json.cases` 逐对象核对，完全一致，案例名无重复且全部 `passed=true`。没有下载私有 SQLite、私有 fixture ZIP 或重跑科学资格。[S1][S2][S3][S5]

| 冻结对象 | SHA-256 |
|---|---|
| `SOURCE_FREEZE.json` | `0c42ccc620e3146ee9ae16e51ce0b7dd426ec458c906d4888ac08d2cf57e7d2c` |
| `actual/results/QUALIFICATION.json` | `babb3de8cc21266ea62ba05847365e30531c40995871e0e44d00df28d1fa1373` |
| `actual/FINAL_EXECUTION_RECEIPT.json` | `ae1a403cb0bc571ba3fd81735f886e369624dd59103d2ad558709a49268c1a31` |
| `PUBLICATION_MANIFEST.json` | `c88f563784c9646a76345412102340571e5efcd9ed3ee6f39258c57695a7c699` |

这里引用的秒数、进程退出和 provider 运行身份，均来自仓库保留的**原执行记录**；不是本审计新启动的运行。

## 3. 实现实际提供的事务边界

`DurableOwner` 新增 `hepta.durable-forward-state.v1` profile、snapshot BLOB、outbox BLOB 及逻辑保留字节表，拒绝旧数据库/旧 `register`、`complete`、`restore` 入口。SQLite 连接使用 `synchronous=FULL`；写事务使用 `BEGIN IMMEDIATE`，异常时回滚。[S1][S6]

1. `register_state` 原子注册 binding、初始实际 payload 及预算；payload 要求非空 immutable bytes。
2. `admit` 先核验当前 frontier、操作唯一性及预算，再保留成本、增加 revision、标记 pending。后续失败不退回计算预算。
3. `complete_state` 在同一事务中替换 payload、写唯一 operation outbox、更新 state digest/outcome、清除 pending 并记事件，提交完成后才返回。
4. `restore_state` 只接受已提交的 active 状态，先核验 binding、revision 和实际 payload 完整性，再增加 epoch、返回数据库中的 bytes；不能把 pending/failed 状态当作免费重试入口。
5. `read_committed` 可读已成功或 stopped operation 的持久输出，不重新计算；`acknowledge` 对同一身份只释放一次逻辑 outbox bytes，重复确认返回 false，不补回计算预算。[S1][S6]

这里的持久性前提是**同一受信任主机、数据库没有被整体回滚/外部恶意改写、SQLite 与文件系统遵守事务语义**。资格覆盖进程退出，没有真实断电、磁盘失效或多机共识测试。outbox 的本地确认也不证明外部服务已经收到输出，不能升级为端到端 exactly-once delivery。[S4]

每个 payload/outbox blob 上限 4 MiB；每 run 默认保留 64 MiB、允许上限 512 MiB。保留字节是最新 snapshot 加未确认 emission 的逻辑长度，不等于数据库、journal、RSS 或全部工作目录的物理占用。完成事务因存储不足失败时，旧保留预算仍在，pending 保持，不能据此免费重算。[S1][S3][S4]

## 4. 原始运行与案例覆盖

| 项目 | 原记录 |
|---|---|
| request | `ndu-ca8ebade3ce1-durable-20261229-v1` |
| provider / account / profile | Colab / `sunfo` / `public-ml-600s-work1g-art32m-v1` |
| adapter job | `518cbcf2-f4f0-4434-aa98-fede7abfaf74` |
| runtime / kernel / science submit attempts | 各 1 次；科学执行 1 次 |
| 科学子进程时间 | 4.306286727 s；内部资格计时 4.141688857 s |
| transport 打包前时间 | 4.315207311 s |
| 执行环境 | Python 3.13.18，CPU affinity `[0]` |
| 内存记录 | 每进程 `RLIMIT_AS=268435456` bytes；记录的子进程 peak RSS 26,744 KiB |
| 科学结果 | exit 0；未超时；17/17 passed；source bytes unchanged |
| 实际模型调用 / 训练 | 0 / 0 |

上述资源数据没有给出进程集合 cgroup 峰值；不能将每进程限制或单项 peak RSS 当作整组进程的聚合内存保证。[S3][S5][S7]

| 案例组 | 数量 | 实际覆盖 |
|---|---:|---|
| 基本事务、身份、存储与多版本 | 10 | 原子恢复；旧入口/旧 epoch/重复 ticket/错误 binding 拒绝；确认幂等；terminal 输出；存储回滚；共享 op 上限；非法 blob；payload/outbox 改动检测；两个 revision 的独立未确认输出 |
| after admit 崩溃 | 1 | 子进程 `os._exit(43)`；已扣预算保留、旧 snapshot 保留、新 outbox 不存在 |
| completion 提交前崩溃 | 1 | 在事务内部事件写入后 `os._exit(41)`；未提交的新 payload/outbox 回滚，既有 reservation 保留 |
| completion 提交后崩溃与恢复 | 1 | `complete_state` 返回后 `os._exit(42)`；另启恢复进程 exit 0，读取已提交 payload/outbox，epoch 从 0 到 1，`manual_snapshot_files_read=0` |
| 相同 frontier 的双进程竞争 | 4 | 每轮两个 spawn OS 进程；恰一方 admit/commit，另一方 stale frontier 拒绝；共 8 个并发子进程 |

崩溃子进程共 3 个、全新恢复进程 1 个。每轮竞争胜者记录 `simulated_calls=1`，双方 `neural_model_calls=0`。fixture 的 `Cost(7,1,1,3)` 中 `neural_calls=1` 是**声明的预算保留额**，不是神经网络已调用一次的测量；状态中的 `rng_word` 也只是固定 JSON 字节字段，不是实际 Torch RNG 恢复。[S2][S3]

这些案例支持指定协议及窗口下的功能资格；四轮竞争和三个确定性崩溃点没有穷举所有调度、存储故障或模型语义。提交后窗口发生在方法返回之后，也没有单独实验穷尽“COMMIT 成功但调用方尚未观察到返回”的所有时序；该窗口的设计依据仍是同事务提交及持久 outbox。[S1][S2][S4]

## 5. 云生命周期仍未闭合

原始 science 与 artifact review 成功，但最后记录在 **2026-12-29 14:17:38 UTC** 仍为 `resource_released_confirmed=false`、`complete_lifecycle=false`。路由链依次保留 `BOOTSTRAP_OPERATION_FAILED`、`COLAB_RELEASE_UNCONFIRMED`，最后为 `FIXED_RUNTIME_NOT_FOUND`；官方 manager 对原 request 的 release 返回 blocked / exit 2，最终 collect 仍为 `RELEASE_PENDING`。[S7][S8]

`FIXED_RUNTIME_NOT_FOUND` 是这次 provider 请求的拒绝结果，不能独立证明 runtime 已删除。记录显示 runtime/kernel/science 提交各一次，后续工作是收集与原 key 的释放核查，没有再次提交科学计算。原始生命周期不确定性应保留，不能把 `scientific_passed=true` 写成整个云任务已完全结束。[S7][S8]

## 6. 对当前架构审计应作的精确更新

将“没有跨 OS 进程持久化 owner”更新为：**已有独立 Python/SQLite opaque-state owner 的真实进程崩溃及恢复资格**。将“视频 HCSN 只验证了同进程新模型对象恢复”继续限定到 `f778...` 的真实模型证据；这项模型语义缺口并未被零模型调用的 durable fixture 替代。[S2][S3][S4][S9]

下一项关联闭合证据应是固定 HCSN checkpoint 与真实 state codec 接入本 owner 后，在全新 OS 进程从 owner 数据库恢复并等价续算，同时核验 tensor 形状/dtype、模型与目标 binding、真实 RNG、成本、未确认输出及预算不重复消耗；随后再独立验证 Rust Cell / Agentd 接线。这是尚缺的资格范围，本增量没有提供其结果，也没有提供 RSI 改进器递归升级的证据。

## 固定来源

[S0]: https://github.com/TrillionniumFoundation/hepta-private-ci/compare/08224d23147d45716c604c9da0f314483bba46b7...061c067e410add429f9757a20eb596a606d8d28f
[S1]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/061c067e410add429f9757a20eb596a606d8d28f/research/ndu_portfolio_continuation_20261229/natural_inputs/durable_state_v1/durable_owner.py
[S2]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/061c067e410add429f9757a20eb596a606d8d28f/research/ndu_portfolio_continuation_20261229/natural_inputs/durable_state_v1/qualification_helpers.py
[S3]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/061c067e410add429f9757a20eb596a606d8d28f/research/ndu_portfolio_continuation_20261229/natural_inputs/durable_state_v1/actual/results/QUALIFICATION.json
[S4]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/061c067e410add429f9757a20eb596a606d8d28f/research/ndu_portfolio_continuation_20261229/natural_inputs/durable_state_v1/DURABLE_PROTOCOL_ZH.md
[S5]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/061c067e410add429f9757a20eb596a606d8d28f/research/ndu_portfolio_continuation_20261229/natural_inputs/durable_state_v1/PUBLICATION_MANIFEST.json
[S6]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/061c067e410add429f9757a20eb596a606d8d28f/research/ndu_portfolio_continuation_20261229/natural_inputs/durable_state_v1/shared_budget.py
[S7]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/061c067e410add429f9757a20eb596a606d8d28f/research/ndu_portfolio_continuation_20261229/natural_inputs/durable_state_v1/actual/FINAL_EXECUTION_RECEIPT.json
[S8]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/061c067e410add429f9757a20eb596a606d8d28f/research/ndu_portfolio_continuation_20261229/natural_inputs/durable_state_v1/routing/collect_reconcile_v3/stdout.json
[S9]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f778b75abdfa0d370d7958394f1b8ece5211d77e/research/ndu_portfolio_continuation_20261229/natural_inputs/video_prediction_v2/review/INDEPENDENT_REVIEW.json

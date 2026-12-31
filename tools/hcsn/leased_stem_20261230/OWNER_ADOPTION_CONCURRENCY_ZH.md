# Owner 采用的短事务与并发复核

## 修复的问题

原 `Owner.adopt` 在一个 `BEGIN IMMEDIATE` 事务内调用可信 evaluator。评价耗时全部占据 SQLite 写入资格，同一数据库中的其他 Cell 即使互不相关，也不能正常提交事件。一个使用两个真实 Owner 连接的有限控制已经复现：评价尚未释放时，另一个 Cell 的写入在 100 ms busy timeout 下返回 `database is locked`。

本次源码基线为 `50e89500d0c1b33963646dd19b5f794614865ff4`。其 `owner.py` 与执行回归时固定的 `46d6e0d5ef0d36689d3b014daa58ee415be698bb` 完全相同；所需模型、任务与迁移依赖也未变。此修复只改变 `adopt` 的事务安排，新增并发回归文件，不改变任务损失、保留误差、独立案例数或旧租约的接受规则。

## 事务合同

1. 第一个短事务读取完整 active 记录以及父模型，核对调用者的 epoch 和候选的 parent。
2. 事务结束后调用 evaluator，并使用原来的 `Evaluation` 接受条件。
3. 第二个事务重读完整 active 记录，要求 epoch、model、role 均与评价前一致；随后重新加载父模型以检查撤销状态，登记候选，原子更新 Cell 并插入 lineage。

同一个 Cell 的两个候选可以重叠评价，但同一父代上最多一个提交成功。另一个候选在第二个事务中收到 stale 错误。不同 Cell 的评价可以重叠，其写入仍由 SQLite 串行提交。采用前已有的租约继续使用原版，采用后开启的新租约选择新版。

epoch 纳入比较，因此 model 指针从父版切出再回到相同父版，也不会把旧评价误认为仍适用。只比较模型身份不足以处理这一变化。父模型在评价期间被撤销、候选已有撤销记录、评价抛错，均在原子发布前拒绝。

## 已执行的回归

固定源码包实际运行了 27 个不同的候选用例：已有 owner 10 项、migration 10 项，以及新增并发 7 项。该次候选阶段退出 0，耗时 12.234839063 秒。已有 20 项保留真实数值模型路径；新增 7 项使用明确标记的 `Evaluation` 事务夹具，其作用是控制并发时序，不是证明模型质量提升。

新增七项覆盖：

- 评价期间其他 Cell 的事件可写入。
- 同一父代的两个候选重叠评价，仅一个原子采用。
- 不同 Cell 的两个候选可重叠评价并分别采用。
- epoch 的 ABA 变化拒绝旧候选。
- 父版和候选撤销状态在发布前复核。
- evaluator 异常不发布新版本。
- 新旧租约和重新打开数据库后的消费保持各自版本。

将测试文件改为标准 unittest discovery 和自动临时目录清理后，单独执行同一七项，退出 0，耗时 0.970826909 秒。此次只核对测试包装方式，不将重复七项计为新增案例。因此记录为 27 项唯一候选案例，另有七次重复包装验收和一次原版阻塞控制。

生产候选 `owner.py`：15,654 字节，SHA256 `1d43593a24f8407a62e83377a2beb8b99482cb16f6019b9828f5437403315e73`。

标准测试文件：10,958 字节，SHA256 `0c84455a708b5ddbf6f670dcb9f171eacaee07f092674066c274a758963b8441`。

候选原始 RESULT：8,045 字节，SHA256 `e55d9b47c76910f35b23a7166670b53aab7504002a3fb5898836dcd5596a7e79`。全部源码、实际 stdout/stderr、阶段记录和独立审阅保存在 `Hepta_Owner_Adopt_Concurrency_Source_And_Actual_20261229_a053_V2.zip`：1,136,741 字节，SHA256 `f7d794ffd1d6c2e51f5077096edb253417c4c585d5b9b74f8570d55735da4b4e`。

## 格式入口的实际覆盖

按根 AGENTS 要求执行了 `just fmt`。执行使用上述基线中未修改的 `justfile`、`scripts/format.py` 和 `scripts/just-shell.py`，在独立 Git 文件投影的 `codex-rs` 工作目录运行。真实 changed-path 清单恰为本次两个 Python 文件；这个投影的本地 Git 提交只是格式路径发现的夹具，不是上游提交或完整 checkout。

当前 `scripts/format.py` 没有为 `tools/hcsn` 的 Python 文件配置 formatter group，因此实际输出为 `No changed files need formatting. Use --all for a full repository check.`，退出 0，两个候选正文均未改变。这是现有格式入口的有限执行结果，不是全仓格式检查，也不是这两个 Python 文件已经由 Ruff 格式化的声明。

首次包装器在创建夹具提交后未回收一个已正常退出的 Git 后代，整阶段明确记为失败，尚未执行 `just fmt`。修订只增加对已终止、正常退出后代的实际 `waitpid`，保留原清理记录并拒绝仍存活或非零后代。第二次整阶段退出 0，完整输出 282 字节，耗时 0.158233554 秒；六条命令退出均为 0、无剩余子进程。实际记录 `RESULT.json` 为 10,927 字节，SHA256 `f376f5088971843bb9c80145b540623258c02279c3d4e12398bcada59566da40`。

## 使用与边界

从仓库根目录运行限定回归：

```bash
OPENBLAS_NUM_THREADS=1 python3 -m unittest \
  tools.hcsn.leased_stem_20261230.test_owner \
  tools.hcsn.leased_stem_20261230.test_migration \
  tools.hcsn.leased_stem_20261230.test_adoption_concurrency -v
```

本修复解除 evaluator 对写事务的长期占用。模型加载、序列化和登记仍在短事务中；大 NPZ 的锁占用仍需进一步改为内容寻址分片。SQLite 仍只有一个写者，这不是无锁数据库或分布式共识。

evaluator 仍是可信代码，模型数组依赖既有不可变约定。该接口不隔离恶意评价器，不授予设备权限，也不证明 `Evaluation` 描述的任务分布、独立性或效用真实性。冲突败者可能已经支付评价成本；这里没有给出网络 TPS、端到端训练吞吐、通用旧技能保持或持续 RSI 的性能结论。

后续接入 PoN 时，网络最终确认、模型数据可用性、被评估版本与实际消费者的相同身份，以及真实 provider 的持久发布状态，必须另行满足各自合同。

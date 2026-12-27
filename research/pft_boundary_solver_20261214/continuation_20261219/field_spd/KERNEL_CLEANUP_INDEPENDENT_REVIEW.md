# Owned kernel 清理器独立审阅

日期：2026-12-19（America/New_York）。

**结论：完成源码审阅及本地 mock 验证，修复两项回执状态边界，并收紧两项身份校验；修改后 22/22 项测试通过。云端资源清理仍未执行，也未因本审阅获得执行资格。** 既有只读证据中的 kernel client connection 为 1，这个环境阻塞仍保留。本次没有重新访问云端，因此没有新的实时连接数观察。

## 1. 审阅范围与实际修改

审阅了 `owned_kernel_cleanup.py`、`test_owned_kernel_cleanup.py`，并只读检查已经保留的 account backend 源码，以确认回执写入、锁、Jupyter 请求和 assignment 读取的调用契约。没有导入或执行生产账号 backend，没有调用云端 DELETE，没有修改共享 runtime、已安装 manager、配置、发布选择、原始账本或原计划文件。

### 1.1 已完成的零次变更任务必须保持关闭

旧流程允许首次观察到 kernel 已不存在时记录 `mutation_attempts=0` 的成功回执。如果后来相同 ID 再次出现在 inventory 中，下一次 execute 仍满足 `attempts == 0`，可能重新进入 DELETE 分支。已经完成的业务操作不应因后续身份再现而重新获得变更权限。

新增单调的 `mutation_closed` 状态：任何已经持久化的 absence 成功都会关闭后续变更，包括从未需要 DELETE 的情况。后续 inventory 再看到该 ID，只能返回 `kernel_still_present_no_resubmit`。旧 v1 回执可从已有完成状态、absence 字段和历史观察推导该状态。该状态独立于最多保留 16 条的观察列表，历史窗口滚动不会重新开放变更。

新增回归以零次 DELETE 的完成状态开始，随后重新出现相同 ID，并执行超过观察窗口长度的重复调用；DELETE 次数始终为零。

### 1.2 不完整或互相矛盾的旧回执必须提前拒绝

旧代码只检查回执 identity 和 `mutation_attempts in (0, 1)`；这也会接受 Python 中等同于 0 的布尔值，并未核验回执 schema、操作类型、观察结构或持久化变更标记之间的一致性。部分不完整回执可能在 DELETE 之后才因缺少字段报错。

现在在任何远端 inventory 读取之前核验：

- schema、原 identity、操作类型及 `whole_runtime_release_attempted=false`。
- attempt 必须是严格整数 0 或 1，不能是布尔值、浮点数或其他类型。
- 创建时间、有限长度的观察列表、明确的布尔 kernel presence、合法状态和关闭标记。
- 完成/未完成状态与最后一次观察、absence 字段、共享 runtime 存在字段一致。
- attempt=0 不得同时含有变更已持久化、变更返回或变更异常等标记。
- attempt=1 必须保留变更前的时间和“原 kernel 当时存在”的观察。

矛盾回执现在直接拒绝，不会被解释为重新执行的许可。新增测试还覆盖第一次持久化失败及 DELETE 之后第二次持久化失败：前者不提交 DELETE，后者依赖已经保留的原 attempt 进行只读恢复。

### 1.3 身份计划与记录之间显式交叉绑定

现要求计划具有正确 schema，并显式包含原 provisioning key、账号、endpoint、kernel、服务器/客户端 session、路径、名称、profile、账本目录和资源契约身份，以及完整 job/code/payload/profile 身份。缺少必要字段直接拒绝。

另增加 job 列值与 provisioning record 的 endpoint、kernel 和 client session 交叉核验，避免只分别核对两个由计划提供的子集合。已有实际 v1 私有计划已经包含这些必需字段；这项修改没有放宽原计划要求，也没有证明实际原计划曾出现错配。

### 1.4 absence 分支也保持完整 session 身份检查

原 kernel 已不在 kernel inventory 中但还留有 session 时，现同时要求原 session ID、kernel ID、path 和 name 全部一致。path 或 name 改变也会拒绝，不能仅凭两个 ID 接受剩余 session。

## 2. 关键性质逐项结论

| 性质 | 审阅结果与依据 |
|---|---|
| inspect 不执行资源变更 | `cleanup_once(..., mode="inspect")` 只调用两次 inventory GET，并在创建/更新清理回执和 DELETE 分支之前返回。mock 断言完整调用序列为 GET kernels、GET sessions，且回执保持未创建。 |
| connections 未知或非零拒绝 | 保留严格的 `type(connections) is int and connections == 0`。None、非零整数、布尔 False、浮点 0.0、字符串 "0" 均拒绝；没有为现有连接数 1 增加例外。 |
| 精确拥有的资源身份 | 原所有权、非 baseline kernel、唯一创建、bound 状态、完整 profile、唯一已完成 job、云端 stopped 回执及已保留结果摘要仍须全部通过；新增必要身份字段和跨记录一致性检查。 |
| 先持久化，再提交唯一变更 | 执行分支先把 attempt=1 和原 identity 写入独立回执；只有写入返回后才进入唯一的 `DELETE /api/kernels/{exact ID}` 调用。已读取 backend 的 `private_write` 实现包含文件 fsync、原子替换和父目录 fsync。 |
| 失败不重放 | DELETE 抛出异常时保留异常类型；未知返回不被解释为“肯定没执行”。attempt=1 的后续 execute/observe 均不会再次调用 DELETE。首次写入已完成但确认失败的情况也保守地禁止随后补发。 |
| 完成后不重新开放 | `mutation_closed` 在已核验 absence 后持续为真，即使完成时 attempt=0、后续 ID 再现或观察窗口滚动，也不再允许 DELETE。 |
| 成功由独立 absence 决定 | DELETE 返回本身不证明成功。独立 post-inventory 仍看到原 kernel 时返回 `kernel_still_present_no_resubmit`；只有独立 absence 观察及共享 runtime endpoint 存在检查通过后才保留成功回执。 |
| 原 ledger 不被替换为空库 | `mode=rw`、原文件 descriptor/owner/mode/inode 核验、`BEGIN IMMEDIATE` 和原 provisioning lock 保持原逻辑。测试覆盖缺失数据库拒绝及其他 SQLite writer 被排除。 |
| 不执行 whole-runtime release | 本 helper 没有 `unassign` 调用；源码中唯一云端变更分支仍是精确 kernel DELETE。 |

“inspect 只读”在这里指云端资源及业务状态：不提交云端变更，不写清理回执，不对原 job 表执行 DML。生产入口会持有本地 journal 锁及 SQLite 锁，锁文件或 SQLite 内部辅助元数据并不是严格的整个进程零文件写入契约。

## 3. 异常与恢复推理

在原 plan/receipt 路径持续保留、调用方持续持有原两个锁、既有私有写入实现履约的条件下：

1. 初次持久化返回失败时，代码尚未到达 DELETE。
2. 初次持久化已经生效但调用方没有获得确认时，后续读取会看到 attempt=1，保守地不补发 DELETE。
3. DELETE 的返回、超时或异常均发生在 attempt=1 持久化之后。随后任何 post-read 或回执写入失败，都不会把该 attempt 改回 0。
4. 之后读取原 identity 的回执，只能执行读取和本地对账记录；不能进入第二次 DELETE。
5. 已完成的零次变更任务由独立的关闭标记覆盖，避免“attempt=0 仍可执行”的终态漏洞。

这些性质限定在原耐久回执未被外部删除、替换或改绑的工作流内。它们不赋予新建另一份计划或另选回执路径的自动重放权限。

## 4. 本地验证

执行命令：

```text
PYTHONDONTWRITEBYTECODE=1 python -m unittest -v test_owned_kernel_cleanup
```

运行位置为本目录；所有 backend 均为本地 fake，SQLite 测试使用临时目录。原始 14/14 测试先通过。修改后最终运行 **22/22 通过，0 failures、0 errors**，Python 3.12.16，unittest 报告时间 0.212 秒。

八项新增测试覆盖：完成后 ID 再现仍关闭、矛盾回执在远端读取前拒绝、首次持久化失败、变更后的持久化失败、返回成功但 absence 不成立、已 absence 的残留 session 身份改变、必要计划 pin 缺失、job 与 record 分别绑定但相互不一致。原连接数测试另补充了布尔、浮点和字符串情况。

本 checkout 没有 `codex-rs` 目录，修改范围为 Python helper、其 Python mock 测试及本文；未执行不适用的 Rust 格式化或 Rust 测试。

## 5. 来源身份与历史记录处理

| 对象 | SHA256 |
|---|---|
| 审阅前 helper，绑定既有只读 live 记录 | `a19135f2671d5834d4c2bc7c0a107896d3c7e53bcdc8c10b1e7e773e610d3a27` |
| 审阅前 14 项测试源码 | `3ffe71cf5a3370de357b8e1f0fd46999ab9e12c51795514aaa47528af1498f51` |
| 修复后 helper，本次交付 | `54eba39fadc6d9dc1a6ddbb9a72dad6b16e9b3fa3da7c5627639f4961285b53a` |
| 修复后 22 项测试源码，本次交付 | `7a63e9f7e43d92298bdc3772dae053e2375d1feb820e831fafc87358351b702e` |
| 本次只读审阅的已保留 backend 源码 | `f223d0d13772e35ca50abb58db1d8aa84b51874f58ac39c25b18074070aeecb7` |
| 未修改的原 v1 私有计划 | `6eae09183875fb89ddae4760df25b489e60c63873e1445cedd811e1c711e2120` |

`KERNEL_CLEANUP_REVIEW.json` 和原 v1 私有计划保持原字节，继续表达旧源码对应的历史只读证据。没有把旧源码的 live 观察转换为修复后源码的执行资格。

修复后 helper 的 SHA 已改变，因此原 v1 计划用于新 helper 会触发 `HELPER_HASH_MISMATCH`。任何后续执行都需先由集成方冻结绑定新源码的计划，同时保留旧计划和旧证据，保持相同业务资源身份和原回执追踪。本文没有生成新的 live 执行计划，也没有对现有 kernel 的连接作处理。

## 6. 仍然存在的边界

原本地两类锁能够协调这个运行时的 provisioning 和 ledger writer，但不能锁住所有外部 Jupyter 客户端。inventory 的 idle/connection=0 是观察时刻的条件；普通 REST DELETE 没有在本 helper 中形成“观察与变更原子化”的证明。其他 kernel ID 前后比较也仅是诊断，不能代替对所有外部并发活动的证明。

因此本次结论为：**这些本地生命周期边界已修复并通过相应回归；已有连接数 1 的实际清理阻塞仍未闭合，新增源码仍只有本地 mock 资格。** 不应自动解除连接 guard、重设所有权、改写旧 receipt 或把新 helper 视为已经通过云端清理验证。

# F44-01 正常验证入口与待实现回归

## 适用合同

根 `AGENTS.md` Git `faa57cc0db48123e1011f1eb47692cd3bbbcfc3a`，22,519 B，SHA256 `c3f80e8386eb170b00af1e21de40d770c4941e464915687e728e2d14a7e79480`。本次重新阅读 1–80 行；此前完整文件已经阅读。适用要求为 `just fmt`、作用 crate 的 `just fix` 与 `just test`，不能用直接 cargo test 取代。因本候选也修改 core，scoped gate 通过后还存在原合同的完整 `just test` 要求，由 ROOT 按既有用户授权和资源调度处理。本 agent 不执行这些命令。

`codex-rs/thread-store/Cargo.toml` Git `5120b1b13d0d6d4d1f7b4d57f96c417d740a8a83` 定义 crate `codex-thread-store`，Tokio/Futures 已有依赖，tests 已有 Tokio macros/rt-multi-thread；不需为了本生产补丁增加依赖。
`BUILD.bazel` Git `8fea7f274264d31431deec455f6a4965ecb6530b` 使用通用 codex_rust_crate；没有新增 include_str/include_bytes/fixture 编译时读取。本包不改 Cargo 或锁文件；若后续测试实现另外引入依赖，仍须原 `just bazel-lock-update` 与 MODULE.bazel.lock 门。

## 当前验证状态

两个生产 postimage 及 patch 已做普通文本一致性检查，尚未编译。这里提供的是回归设计，**没有新 Rust 测试源码已经通过的声明**。source-only proposal 不能计为功能 blocker 已闭合。

预期在 `codex-rs` 隔离 checkout 由 ROOT 依原顺序调度：

```text
just fmt
just fix -p codex-thread-store
just fix -p codex-core
just test -p codex-thread-store
just test -p codex-core
just test
```

不改原 timeout/retry/skip，不用筛掉现有失败来声称全门通过。保存完整结果、精确 source postimages 和退出状态。

## 普通生命周期回归设计

测试应放独立 test 模块，使用受控、合法的 ThreadStore 测试 adapter 和明确的同步信号；只在测试 adapter 的正常 pending 点观察取消，不构造攻击流程或运行网络端点。

| 场景 | 正常安排 | 验收 |
|---|---|---|
| inherited context 正常完成 | 正常 create、append、persist，然后返回 handle | 不发生 discard；原 inherited metadata/ordinal 与有效数据保留 |
| inherited context 初始化取消 | 测试 adapter 在合法 append 进入等待后报告 entered；取消外层初始化 future；Tokio 保持运行 | 观察既有 discard 请求确实被发起；仅在收到完成信号后检查 writer 已释放；不把任务 abort 本身当完成 |
| resume(None) 正常完成 | 原合法历史读回后记录 metadata | 完整 metadata/历史与旧正常路径一致，无额外 discard |
| resume(None) 初始化取消 | 合法 history 读取已进入等待后取消 | 与上同，验收 guard 的清理责任与后续正常重新打开；已持久化历史不删除 |
| backend create/resume 返回 Err | 使用原正常错误返回 | 原错误保持；未成功取得 writer 时不新增 discard |
| append/history 返回 Err | 返回固定 typed 原错误 | 原显式 discard 仍只调用一次，原错误仍返回；不新增 unknown 终态重试 |
| Core join 等待期间取消 | persistence 正常先完成，另一个初始化 future 用测试同步信号维持 pending | 已完成结果持有 InitGuard，取消后观察正常 cleanup；ephemeral 路径无 writer/cleanup |
| Core 正常提交 | 所有合法初始化正常完成 | guard 在原成功点 commit，正常 Session handle 保留，不能误 discard |
| 现有 guard 清理边界 | 保留原显式 discard 和无 runtime 的行为 | 不把本补丁验收扩大为所有取消点、进程退出或远端终态保证 |

现有真实 LocalThreadStore 正常测试可复用：

- `local/mod.rs` 1367–1407：`discard_thread_drops_unmaterialized_live_writer`，同时覆盖 Legacy/Paginated、未物化 rollout、锁路径释放及后续 append 的正确错误。
- 979–1007：继承 parent context 后 child context 更新 metadata 的正常用例；不能用 parent model 名或序列化历史代替真实 model weights。
- 1411 后已有 resume/reopen/append 的正常回归，B45 将继续完整阅读尚未计 whole-file 的该模块。不能把本次部分 context 阅读升级为本文件新全量信用。

构造测试 adapter 时保持原 ThreadStore 的 hard-delete fencing 与声明能力，不通过默认返回成功省略这些要求。fixture 只提供正常局部存储行为；测试不得触发 provider/model/H。

## 生产变更边界

本补丁不改变访问控制、时间预算、线程授权、fence、持久化格式或 UNKNOWN 状态；测试计划不执行任何凭据操作或利用复现。现有 guard 的清理是异步 best effort。所有对“writer 已释放”的实际断言必须在已观察到正常清理完成之后作出。

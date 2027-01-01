# thread/revert 与 reload 双错保留（SOURCE_ONLY）

固定研究父：`711b17178ac2beb5e5a6118c501c8f9c44666221`，仓库 TrillionniumFoundation/hepta-private-ci。本包只修改 app-server 的现有错误合并、其公开 JSON-RPC 集成回归和现有 API README；3 个旧路径，131 changed lines（125 additions / 6 deletions，按本包逐行差分）。无新增生产模块、依赖、权限、费用、阈值或重试。

## 结果与边界

原 `thread_revert_response` 已先保存 store revert 的 Result，再执行完整 `reload_paginated_thread(...).await?`，最后才检查 revert Result。若两者返回 Err，reload 的 `?` 抢先返回，原 revert 错误不再交给调用者。这是固定源码可达分支，不是本轮执行复现。

现在仍按原顺序关闭 runtime、等待 listener drain、移出 manager、取消旧 requests、执行一次 store revert、执行一次完整 reload。两个 Result 都取得以后，才匹配四种组合：

| revert | reload | 返回 |
| --- | --- | --- |
| Ok | Ok(response) | 原 response 与 thread id |
| Err(primary) | Ok | 原 primary，不跳过已经完成的 reload |
| Ok | Err(secondary) | 原 secondary |
| Err(primary) | Err(secondary) | 顶层保持 primary.code / primary.message；data.revertError 与 data.reloadError 分别保存两份完整 JSONRPCErrorError |

原 error.data 若存在，保存在对应嵌套错误内部，不做覆盖式合并。JSONRPCErrorError 本来就是 code/message/可选 serde_json::Value data；其序列化会按原规则省略 None。这里保留的是到达这个边界的两份 RPC 错误值；此前 ThreadStoreError→RPC 的既有格式化转换不变，不冒称恢复了底层 io::Error 对象或新的 Error::source 链。

不能将 `revert_result?` 提前。reload 会重建 runtime、恢复 settings/client 信息、安装 listener、更新 thread watch/status、获取 pagination cursors。原失败仍可能需要这次恢复，成功 reload 的状态更新也不能因先返回 revert 错误被跳过。完整 reload 方法及其后的原文件全文均与前像同字。

## 实际回归源码

现有 `tests/suite/v2/thread_revert.rs` 的两条集成测试都保留。第一条本来验证成功 revert 的持久前缀、旧路径拒绝、非法 missing-turn 后还能继续第三轮；本次只将 missing-turn 的 message 比较加强为完整 JSONRPCError（id/code/message/data=None）比较。第二条 active-turn interrupt、settings 恢复、后续可运行及全部 helper 原字不变。

新增一条公开 API 回归：标准 TestAppServer/自动 environment + loopback mock Responses 完成一轮，读取真实已物化 rollout 的首个 SessionMeta，改其 history_mode 为未知值，然后通过公开 thread/revert JSON-RPC 请求。正常 shutdown 仍追加/flush，未知 mode 在首个头部被严格拒绝，故不依赖后续是否还有 pending event。真实 LocalThreadStore 的 revert read 与后续 read_thread reload 各自返回错误；回归比较完整 JSONRPCError、两份完整阶段错误以及请求 id。

这是一处损坏头部造成的两个阶段失败，不是两个独立物理故障。测试直接取得实际头部解码错误作为最底层文本，再按照已核的两个不同公开错误转换链构造全对象期望。没有生产故障注入开关、mock Result 合并器、任意 sleep 或文件权限绕过。旧实现只返回 reload error，因此新全对象比较能辨别旧行为。所有 Rust 测试仍 UNRUN。

## 保留的原语义

成功 response/thread/reverted 仍只在两个阶段均成功后发送。单错返回形状不变。shutdown/drain 的现有 10 秒期限、list permit、监听器/订阅、一次 revert 与一次 reload 均未改。取消或进程停止发生在原 await 内仍可能使调用不能返回；本包不解决其持久恢复、崩溃原子性或所有取消生命周期，也不自动重新执行任何 revert。

未新增成功 revert + reload-only failure 的独立物理故障 fixture；该单错分支在穷尽 match 中直接返回原错误。既有两个集成测试与新增双错定义均必须走正常 app-server 门，源码检查不代替编译/运行。

## 正常门与交付

NORMAL_GATE_PLAN.json 保留 `just test -p codex-app-server → just fix -p codex-app-server → just fmt`，前门失败即保全并停止依赖链，FIX/FMT 后不重测。若 Root 合并其它源码批次，应先完成该快照的所有 TEST，再进入 FIX/FMT；不继承旧 checkout 或历史门的结论。

完整 before/final、COMPLETE.patch、适用 AGENTS、所有实际引用来源、精确阅读范围、原 404 规则查询、正常工具脚本与锁定文件均封于此包。候选共 3 个已存在路径；APPLICATION_GUARDS.json 要求逐字前像匹配。expected_git_blob 只是由完整字节计算的对象名，单件未 create_blob 的不冒称已存对象。

TEXT_VERIFICATION.json 包含逐个 patch 正向重建；最初文本 verifier 对 patch 使用 trimEnd，错误删掉结尾空白 context 行，报 hunk count mismatch。仅修正这个证据工具为去掉一个终止 LF，候选/patch 不为此改变；失败与工具前后像保留。此文本校验不运行 Rust，也不算回归 PASS。

本轮无 H / Rust / AST / 模型调用 / 普通 ref 写入。当前 executor offline，未尝试本地执行或虚构 Library 上传；先以普通 Git immutable blob 全字回读保全，后续本地/Library 由可用环境接收。正式 canonical 仍为 2031/3898，remaining1867，本包新增覆盖信用 0。

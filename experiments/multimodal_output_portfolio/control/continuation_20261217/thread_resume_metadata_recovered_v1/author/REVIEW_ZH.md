# F61-01：冷恢复元数据错误传播最小修复

## 问题与结果

固定源 `codex-rs/app-server/src/request_processors/thread_processor.rs`（原 Git `2f83785c7482139a77e9b8de823e41d8357ecceb`）4459–4465把数据库 `get_thread` 的 Result 经 `.ok().flatten()` 变为 Option。因此真实读取错误与正常缺行被混同。4099–4105不接收错误，随后4110起加载配置、4172起进入真实 ThreadManager resume。静态事实是错误被消除和持久元数据合并可能被跳过；并不声称每种输入都必然换模型。

本候选让这一步返回现有 JSONRPC 内部错误，沿既有 Result 出口返回，在本次冷恢复的配置构造和 ThreadManager resume 前停止。只修改该私有读/合并调用链，其他 best-effort 展示刷新不变。

## 两个目标

生产后像 `9c1abbf5c5c1c5ebe50f12c3989641a50c41e642`，256518 B：31行新增/14行删除。新增 sibling tests `e5b50a5e184f403b0b685c1926e7ec56e35d6699`，5504 B/162行/4个声明测试函数。完整差分 `4506009b500b16daa5a0af3d84e46d292eca330d`，7 hunks。

私有 `read_persisted_resume_metadata` 接受原有 `Option<&StateDbHandle>`，调用现有 StateRuntime API。None仍是Ok(None)，正常缺行仍是Ok(None)，Some记录不改。真实Err映射为已有 `internal_error`，消息包含thread_id和原错误Display；JSONRPC协议不保存anyhow源对象或完整cause链，本文不声称做到这一点。

`load_and_apply_persisted_resume_metadata` 改为Result，非Resumed仍返回正常空tuple，成功tuple原值保留。caller新增 `.await?`。正常Some下显式模型/推理配置继续优先。若数据库真实报错，即使有显式模型覆盖也会返回错误；没有引入绕过读取的新策略，因为原路径原本就执行该读取。

## 保留的行为

原persisted settings权限/profile/workspace解析、parent-owned V2分支、hard-delete fence、shared list permit、原merge函数和所有旧测试原字保留。错误之前对override的修改仅涉及本次请求局部变量；返回Err后丢弃，没有新增外部rollback或持久写。数据库句柄从原clone改为只借用，原StateDbHandle仍为Arc<StateRuntime>，异步方法持有self借用，不更改关闭权限或生命周期策略。

root AGENTS `faa57cc0db48123e1011f1eb47692cd3bbbcfc3a` 要求测试在 sibling 文件、限制公共API、原just门及小范围修改。新读取函数是被生产及四个真实store回归共同使用的私有边界，不是公共测试专用API。保留现有大协调模块、只净增17行，是为避免移动权限/owner恢复逻辑的无关重构；测试独立162行。本次无manifest、lock、schema、权限或sandbox改动。

## 有意义的正常回归

四函数分别覆盖可选DB未配置、正常缺行、真实持久记录及显式覆盖、正常关闭DB后读错误。第三项遍历Some(High)/None reasoning，比较完整返回ThreadMetadata与真实数据库行，再核原merge结果和覆盖优先级。第四项调用公开正常 `StateRuntime::close()`，随后通过同一私有生产读边界取得错误，核JSONRPC全部字段及原Display。没有删除/破坏数据库，没有网络故障注入、权限改动或模型运行。

测试API已按固定源核实：rollout/state_db.rs `321096849e99c94a3d7c72d304fefb217f26b7b2`:27定义Arc alias；state/runtime.rs `1bd697a15fcdbf3dd01e30e293c06368d502ced8`:109与316–323定义init/close；runtime/threads.rs `4ed89c1e84c79fae6c10d0a1cd095d6d995fdc53`:8–62/596定义get/upsert；state/sqlite.rs `5c879dc660f2470c0dd6d0e24bc38ebde4e2e6aa`:135定义new_for_testing。

这个closed-pool case限定于私有读取边界。公共thread/resume可能先在原hard-delete fence查询失败，不能把它写成“已动态覆盖公共冷恢复的同一窗口”或“测试证明没有创建runtime”。静态caller位置给出提前返回关系，完整public回归与原crate门仍需ROOT实际执行。没有新增同步钩子或测试专用授权通道。

## 执行状态

本文只有静态源码和文本差分验收。Rust/SQLite/测试/H/模型/ref/工作树写入全部为零；原源码、批次与UNKNOWN不改。T已收到窄peer请求但当前未承接，独立peer仍pending。ROOT是唯一apply、真实gate与发布者。应用必须精确前像匹配且新路径不存在，不假定当前main相同。

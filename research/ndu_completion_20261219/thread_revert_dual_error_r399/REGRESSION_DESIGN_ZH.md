# 回归定义与反例范围

基线 711b17178ac2beb5e5a6118c501c8f9c44666221。正常范围 codex-app-server；下列均为 SOURCE_ONLY 定义，0 次执行。

## 新测试：thread_revert_preserves_mutation_error_when_reload_also_fails

1. 按现有 TestAppServer::builder().with_codex_home(...).build() 与 initialize_experimental 初始化；start_thread 内部使用 send_thread_start_request_with_auto_env，不另选低权限/低功能后端。
2. 使用既有 loopback mock Responses，完成一轮并取得真实 turn id；读取 thread.path 对应首行，并确认 type=session_meta、history_mode=paginated。
3. 只把临时 rollout 首行的 history_mode 改为 invalid-revert-test，保存完整修改后的 JSON 行。首次实际读应给出 invalid session metadata history_mode 错误。此确定拒绝发生在头部，不会因 shutdown 追加后续事件而变成 EOF 文本。
4. 通过 send_raw_request("thread/revert",...) 请求真实公共 API，沿原 shutdown/listener/remove/cancel/store/reload 入口。请求完成等待仍使用文件原 DEFAULT_READ_TIMEOUT（10秒），未延长 normal nextest 时限。
5. 完整 JSONRPCError 比较：原请求 id；顶层 revert code/message；data 中 revertError 与 reloadError 各自完整值。前者来自 revert_thread.rs 读取 current paginated rollout 的错误包装，后者来自 read_thread.rs 两层 session metadata 包装再经 thread_store_resume_read_error。
6. 完成后在同一既有 timeout 内请求正常测试进程 shutdown。测试的临时 home 和文件归该 fixture；无 host 环境变量改动、生产 failpoint 或访问控制变化。

反例旧行为：原 reload.await? 在两个阶段都出错时直接返回 reload error（data=None）；即使 test 只检查顶层完整 error message 就会与新期望不同，完整 data 比较进一步约束两份完整阶段值。这里只是源码辨别力论证，不是已运行的 fail-before/pass-after。

共同前因：一处非法 metadata 对同一真实文件的两个阶段读取都产生错误。不得表述为两个独立磁盘故障、已观察数据损坏或所有故障排列覆盖。

## 原测试强化：thread_revert_replaces_paginated_history_before_turn

保留原成功 revert、旧路径拒绝、分页前缀和第三轮完整断言；对 missing-turn 错误由原 message 比较改为完整 id/code=-32600/message/data=None。该路径中 revert 失败但 reload 成功，随后第三轮正常 generation 的原检查会拒绝“把 revert_result? 提前”的错误修法。原回归未运行，本包不继承历史 PASS。

## 原测试完全保留：thread_revert_interrupts_active_turn_and_keeps_thread_loaded

完整函数和其后 helpers 原字相同：活跃轮被中断，原 settings 恢复，仍可继续第三轮。本包不加新 model/cost/fee 语义。

## 未覆盖而明确保留

无独立成功 revert 后故意制造 reload-only 错误的物理夹具；该 match 分支直接返回原 reload 错误。无取消恢复、掉电、跨进程故障、任意 store 实现、所有 errno、错误 data 非空的独立运行资格。原映射当前生成 data=None，生产代码仍通过序列化完整对象保留未来/其它来源的 data，不静默覆盖。

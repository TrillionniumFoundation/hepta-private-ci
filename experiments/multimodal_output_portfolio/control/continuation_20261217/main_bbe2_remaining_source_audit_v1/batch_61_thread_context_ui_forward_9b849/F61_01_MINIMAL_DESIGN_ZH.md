# F61-01：冷恢复元数据的错误与不存在必须分开

## 确切事实

生产源codex-rs/app-server/src/request_processors/thread_processor.rs，Git 2f83785c7482139a77e9b8de823e41d8357ecceb；完整6535行已读。4406–4476的私有load_and_apply_persisted_resume_metadata在4459–4465把state_db.get_thread(...).await通过.ok().flatten()变为Option。数据库运行错误、Ok(None)、以及未配置可选state DB均在后续表现为None。

358–375只有Some metadata才合并model/provider/reasoning；4097–4105调用方不接收错误，之后4110起构造config，并在4172–4182调用真实ThreadManager.resume_thread_with_history_and_environments。4162–4167对持久reasoning_effort=None的清空也依赖Some metadata。

因此已确认的是操作错误被消除、持久元数据合并被跳过、恢复可继续。此静态证据不证明每一种history/backend最终都会换模型，也未实际制造数据库错误。不能把该分支与4932起只影响展示的best-effort refresh混成同一问题。

## 最小候选

将该私有helper返回值改为Result<(Option<ThreadMetadata>,Option<PersistedResumeEnvironment>),现有错误类型>，在原request错误出口处理Err，停止于ThreadManager resume前。保留None state DB、Ok(None)、正常Some和显式model override的既有意义；保留权限先解析、profile一致性复核、hard-delete seal、父子owner与现有期限。

这里原helper在读DB前仅更改请求局部override变量；Err时丢弃该请求局部变量即可，不需要新增外部rollback。不得以无元数据默认路径“恢复”失败读。若产品明确选择best-effort元数据，则应写出这个策略并产生可观察诊断，不能把失败与缺失悄然等同。

现测试thread_processor_tests.rs（5c060234aadd78876fdda30305b9d6e0fe0f9b76）797–1055覆盖正常merge和override优先级，输入均是已构造metadata。最小正常回归应在私有类型结果或既有store adapter处验证Err保留原错误且不创建replacement runtime；正常Some/None/可选DB缺失和显式覆盖继续走原行为。不要新增公共测试API、改变权限、降低recovery资格或通过放宽deadline使测试通过。

F59-02属于同类错误处理问题，但目标为rollout state projection的upsert；其修复不会自动改变本app-server调用点。本批只提交设计，生产postimage=0，tests/H/编译/ref=0。实际实现及just fmt、原scoped门、just test仍由ROOT安排。

# 已发布任务的终态、训练拒绝和期限竞争

[上一版签名准入](SIGNED_RUN.md) · [原始运行清单](terminal_run.json) · [核对程序](terminal_run_check.py)

**这棵树把同一次 ObjectiveStart 推到了真实训练入口。** 观察到结果的回合进入训练，严格拟合因缺少弃权样本失败。缺失标签的回合在绑定前被拒绝。两条执行史都没有训练成功回执、评价或 NoUpdate。保留这个失败是后续改造的对照。

## 从签名到重新打开

- [新增的读取方法](../../codex-rs/hepta-agentd/src/native_terminal_capture.rs)用调用者保留的原始准备结果、Generator 凭据、运行编号和前序摘要，在持有写入者的宿主上检查历史回执及当前有效性。提交之前、错误前序、变动的签名和不同回合均被拒绝。该接口不重新签发决策。
- [准入测试](../../codex-rs/hepta-agentd/src/objective_published_commit_tests.rs)经已发布材料、被选的持久 Sparse Cell 和正式控制通道，在实际账本写入一个 Decision。[终态测试](../../codex-rs/hepta-agentd/src/objective_published_terminal_tests.rs)继续使用同一回合的派发、完成、Memory 授权、Observer 签署的结果及关系，核对两个事件和外部见证。物理行为、评分器、身份和观测值由测试提供。没有把测试凭据或原始标签发送给外部模型。
- [训练测试](../../codex-rs/hepta-agentd/src/objective_published_learning_tests.rs)对有值路径确认 Experience 和 Dataset 两项回执、冻结的两条来源记录、训练受理后缺少 abstain 的确切错误。写入者退出后启动另一进程核对正确与错误的前沿、任务和账本。未完成训练只允许查回，不能重复发行。无标签路径在恢复后仍没有回执、没有候选。持久化未知值与把未知当作零分会产生不同后果。

## 为什么累积同类回合无效

[策略边界](../../codex-rs/hepta-agentd/src/intuition_policy.rs)中，只有 Selected 才能构造该通道的生产 Decision。策略请求不允许使用保留的 abstain 标识。候选集合在写入前额外加入它以保证账本完整性。[校准器](../../codex-rs/hepta-intuition/src/calibrated.rs)从原请求的合格候选中选择，[准入](../../codex-rs/hepta-agentd/src/intuition_policy_serving.rs)还拒绝非选择处置附带决策。因而任意数量的这种记录中，选中 abstain 的次数恒为零。[严格表格训练](../../codex-rs/hepta-bellman-operator/src/owner_terminal.rs)要求每项最少一次且只以已选动作为样本。对只含该通道的未改写记录，两者不能同时满足。其他采集协议允许明确执行名为 abstain 的动作，须另行验证。估计已执行动作的条件结果与估计未执行动作价值要分开。

定向开发中先修正类型和追加边界，随后依次检验实际完整候选集、不同代号、缺少整个表格单元的错误类型和子进程候选文件不存在的情况。保留 D 至 G 的未通过次数。H 的 6 项准入及终态测试全部通过。

## 原条件两次失败

同一个 CLI 和修订前的子树 `be17cf440c907b8e53e0d5003460c4132ecf1af2`，两次整包结果都是 463 通过、1 失败、13 跳过。失败项目均为 signed_objective_provider_timeout_retains_publication_without_admitting_late_work。实际耗时 2.045 和 2.050 秒。看到了控制客户端读取超时，未看到断言所期待的服务端 TimedOut。保留两份首轮日志、JUnit 摘要和失败用例名。未据此推断服务端一定在何时完成或存在迟到准入。

[客户端](../../codex-rs/hepta-agentd/src/client.rs)从等待读取开始计两秒。[服务预算](../../codex-rs/hepta-agentd/src/intelligence_invocation_budget.rs)受签名绝对期限约束。设提交签署在 t，客户端开始读取在 r，服务端到期后的调度和回传耗时为 d。等长计时下若要先收到服务端超时，需要 t+2+d < r+2，即 d < r−t。实现没有这个上界。两个错误都可能先被观察到。

仅改[测试](../../codex-rs/hepta-agentd/src/objective_provider_budget_tests.rs)，生产行为和读时限均未改变。原名用例改为签名一秒，要求先收到服务端到期且不得提前。签名三秒另测客户端先到期。等长两秒单列，只允许两种明确的超时。三组都要求单次调用、独立工作线程、没有迟到准入、发布记录不变。原来等长两秒只允许服务端错误的假设不再作为产品保证。

## 证据范围

最终子树 `5abfb8fdd036b59ab11f4632ef4b934ab3f51d1b` 共 10624 条路径和 10495 个不同对象。包级 check 通过，修订后 9 项定向通过，CLI 摘要不变。最终完整 Agentd 包在 ROG 执行 37.593 秒，466 通过、13 跳过，重试数为零。保留此前 462 个通过名称并增加四个，前述超时用例同名但条件改变。独立副本中 fix 和 fmt 返回 0。未把范围外的 compaction_checkpoint_host.rs 整理建议或测试支持函数的冗余 Send 调整计为本树。该结果无法替代[原标准服务门](STANDARD_GATE.md)。

在仓库中用首次加入本文件的提交复核。原机额外传入 --logs 和 --cli 可核对原日志、两次失败、全部通过用例集合、XML 和 CLI。构建配置与 [SIGNED_RUN.md](SIGNED_RUN.md) 相同。

~~~bash
python3 -B terminal_run_check.py "$COMMIT"
cd ../../codex-rs
cargo check -p codex-hepta-agentd --locked --offline --tests
cargo build --profile signedcheck --locked --offline -p codex-cli --bin codex
HEPTA_COGNITIVE_TEST_CODEX_EXE="${CARGO_TARGET_DIR:-$PWD/target}/signedcheck/codex" just test -p codex-hepta-agentd --cargo-profile signedcheck --locked --offline --test-threads 4 --retries 0
~~~

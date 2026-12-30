# Intelligence 原子装配后继：实现与验证范围

日期：2026-12-30（America/New_York）。

## 已完成源码

本分支 `feature/intelligence-atomic-bootstrap-20261230-b949` 从统一固定源 `b05b25b1fd5481637bcc5d2122c0f88c82228bd7` 派生。只读生产装配审计先以 `c4407d44c0e257379455fcd596bf2492b854bd7f` 持久化，随后分两个可审查阶段提交：

| 阶段 | 固定提交 | 范围 |
| --- | --- | --- |
| 生产接线 | `9fe327c7d443a0d49475f18d70866d6e91b4047d` | 三个生产文件，新增原子配置入口 |
| 配置回归 | `d2b217f5595ed0df1d099459260a245768808063` | 独立测试/支持文件及原测试模块的三行注册 |

生产实现复用 RSI `4c70ce172c273b4acd582653c9253a76ae28609f` 已有代码。`intelligence_bootstrap.rs` 完整 blob 为 `2ec89a7c8427fd1301dbf0c6ec5fafea82d26d97`；私有 config 安装方法也按该来源完整移植。原统一源的预算、owner fence、共享 Fixture 短路径和选后评价接线保持在继承树中。

## 实际行为

新增公开 `AgentdIntelligenceBootstrapV1` 和 `bootstrap_agentd_intelligence_v1(&mut AgentdConfig, ...)`。调用者必须提供真实宿主已经拥有的 provider Arc、authority file/verifier、ActivatedLearningTrustV1、policy pins、同一个 IntuitionPolicyLearningSink Arc，以及 SharedTerminalRuntimeBootstrapV1。

入口先检查现有槽，再构建既有 product policy host 和带独立 evaluation trust 的 runner。它校验 terminal 的 agent、generation、workspace consumer 和精确 learning sink Arc。最后在同一个 LedgerWriter 锁内核对当前 verifier trust digest 和 activated distribution digest，并调用 config 的私有原子安装方法。该方法在所有可失败检查之后一次写入 runner/provider/policy/terminal 四个槽。

错误时保留原配置和现有 Fleet writer lock，拒绝的临时 owner 按正常所有权释放。调用期间不执行 provider、不启动 actor、不追加学习记录、不产生 Replay、FinalUse、评价或模型采用权限。它是部署宿主显式调用的配置入口，CLI 没有默认激活变化。

这段代码解决部分装配、相同信任值但不同 writer、错误 trust distribution 的配置问题；具体生产 provider 和 action-head 训练/采用装配仍未完成。配置构造器持有同步 writer mutex，未声明可硬抢占或新的运行 deadline；真实请求继续使用原有统一预算和逐次权限校验。

## 回归源码

测试模块为 `intelligence_product::tests::atomic_bootstrap`，源码共九个测试函数，当前全部等待统一原生队列执行：

| 测试 | 验证的真实行为 |
| --- | --- |
| bootstrap_installs_existing_signed_runner_and_same_ledger_owner | 安装保留原 provider Arc 和同一 writer；现有独立签名七 owner runner 实际计算并进入 ContextAttached |
| bootstrap_rejects_equal_trust_but_distinct_ledger_owner | 两个 trust 值相同的真实 writer 不能替代同一 Arc owner |
| bootstrap_rejects_terminal_agent_and_generation_mismatches | 错 agent/错 generation 均不改变配置或 writer ownership |
| bootstrap_rejects_policy_and_activated_evaluation_trust_mismatch | 不同真实 verifier trust 的学习 owner 被拒绝 |
| bootstrap_late_failure_preserves_config_and_drops_rejected_owners | host 准备后发生 authority 路径失败，四槽仍空，外部 owner 和 Fleet lock 保留 |
| bootstrap_duplicate_install_preserves_existing_owners_and_rejects_new_ones | 重复安装不覆盖任何已装 Arc，拒绝方 channel 关闭 |
| bootstrap_cancelled_waiter_and_config_drop_release_owned_resources | 尚未启动 actor 的等待请求可取消；drop 正确释放 owner 和 Fleet lock |
| bootstrap_rejects_same_verifier_under_a_different_activated_distribution | verifier 相同但 root 激活的 distribution 不同，拒绝且 ledger witness frontier 不变 |
| bootstrap_rejects_partial_installation_without_replacing_existing_owner | 已单独安装 runner 或 provider 时拒绝隐式补齐，原 Arc 和 identity 完整保留 |

八个已有 RSI 回归的测试主体完整保留；第九个补充单槽部分配置。支持代码放在 `intelligence_bootstrap_test_support.rs`，复用现有签名 runner 和 `native_terminal_owners_test_support.rs`，创建真实临时 Fleet、Memory、durable ledger/witness 和 artifact owner。测试中的 provider probe 每次调用都返回错误，计数必须为零；它不能产生成功 invocation 或 Ready。正例的 Ready 来自既有算法、独立签名证据和真实 coordinator，不构成已部署 production provider 的证据。

测试不启动 Agentd/control socket，不依赖新的长路径 socket，不修改进程环境，不新增依赖、不更改 Cargo.lock。没有新增生产 test helper。

## 已做与未做的验证

已完成固定源逐文件阅读、最小 diff 复核、八个原测试主体一致性核对、模块可见性和所有权静态审查，以及 Git 正常提交/远端全文回读。生产阶段新增 140 行；测试阶段新增 741 行，分开保存便于审查。

本地未运行 Cargo、rustfmt、clippy 或 Rust 测试。静态检查不是编译成功，更不是训练收益。统一 Mac 队列负责对最终固定 SHA 运行仓库要求的 `just fmt` 和 `just test -p codex-hepta-agentd`，准确结果另存原生日志。本说明不提前填 passed。

四 seed 原冻结云任务没有重投；未知状态没有转成成功。后续工作继续核对 action-head source/semantic resolver：具体是缺少实际来源资源，还是已有 owner 之间尚未实现的胶水，结论须引用真实 API 与当前授权边界。

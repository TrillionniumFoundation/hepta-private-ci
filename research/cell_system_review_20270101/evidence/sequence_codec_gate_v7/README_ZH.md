# 四 crate 组合 gate v7：1,632 通过，一项原恢复组合超时

固定有效产品基线仍为 `888694faf9757320134dd456e501762b01d1dd91`，原 Git 对象基底为 `079a89e8b0dc18b7b3ac67614453c6badc859322`。本轮共有 27 个产品／资格候选路径、143 个逐路径源覆盖条目。它包含此前 17 路径、五路径参数物化 adapter 和五路径固定 Prompt 准备拆分。固定 ff52 的 retained-context 新候选不在这轮源中。

运行时作业 `1a2d22c0da6-5600-1521` 已独立确认 failed、exit 100、非 supervisor timeout、完整日志落盘。初始 `just fmt` exit 0；按原 binary recipe 构建匹配 CLI exit 0；原四包 `just test --locked` exit 100，615.279 秒。请求仍用原两秒窗口，测试仍用四线程和原 nextest 重试策略。

## 实际结果

JUnit 保存 1,633 个独立案例，1,632 通过、一项失败。v6 的 1,618 个原案例均仍存在；新增 15 项全部通过，分别为 11 个参数物化 integration tests 和四个固定 Prompt 准备边界 tests。v6 原十二项失败中的十一项已经通过。完整名称和逐项对应见 [ROOT_JUNIT_REVIEW.json](ROOT_JUNIT_REVIEW.json)。

参数物化测试实际覆盖原 V3 generator 的 Q24 格点候选到 canonical 参数字节、全 head norm 重算、完整 V2 body 与 V1 projection、精确候选身份、不可表示的半格点拒绝、NoChange 的原字节／digest／generation，以及超界输入在 clone 前拒绝。原 generator 的签名 Q24 profile 和 fractional-scale 两个组合均已执行。

唯一失败是 `pending_cold_intent_rechecks_key_authority_grant_and_runtime_cancellation`。原执行与原重试分别在 60.049／60.040 秒被 nextest 判为 test timeout，未保存 panic 或失败断言。此原用例为 Observer key、Objective authority、Replay grant 和 runtime cancellation 写了四个循环分支。但当前实际源码的 `PROMPT_RUNTIME_RETAIN_OUTPUT_HISTORY_V1=false`，四轮都先走 Phase A 后继续循环；当前通过结果只覆盖真实 provider output 下 capture 拒绝、MissingIntent 和 Ledger 不追加 Outcome，不覆盖这四种历史恢复故障。888 与 ff52 的该常量文件逐字相同，源码注释要求在固定 rollback build 保持 false。两次执行各保存前三个情景的三条成功准备记录；这条观察还不能确定第三轮 Phase A 停在哪个后续步骤；取消分支实际没有执行。后续修复保留原分支代码、全部断言和请求窗口，通过阶段日志记录当前实际分支与完整 setup／检查／stop 成本。真正 retained-history 故障资格仍需独立的后续启用和验证。见 [默认回退开关身份](ROLLBACK_PHASE_A_SOURCE_REVIEW.json)。

## 成本与源码身份

完整成功输出捕获 17 条真实固定 Prompt 准备记录。每条均完成真实 cold tokenizer prepare、固定资产注册、checked close，且 `current_objective_compiled=false`。含 blocking queue 的总准备时间为 1.096090253–1.242439719 秒，17 条合计 20.200856094 秒。这是资格准备成本观测；请求中的四次真实计数、完整物理资产核验和当前 Objective 编译继续执行。

原 stderr 为 909,323 字节，SHA256 `168132361407280ccec6b81eb08a530804147e6e7ca4b6b0684b48ff8c4779e2`；JUnit 为 400,437 字节，SHA256 `62858362571368127ecd2a3de65fe6b0a1b893478b0ff2e6824fd11395cbe3ec`。实际测试源 manifest SHA256 为 `d52bba7e63c9b6f4ac6c8fdf0f5dc772839776d3047637869e8eec59bd3212dc`。CLI SHA256 仍为 `c0f090e46e1fd93cfdc49b27836868aaaefa4fde9b488f6e3936130a9fa3f448`；原构建 recipe 实际重新执行并检查源未改变。

初始格式化改变六份候选文件，已逐字同步回 root 候选并检查原 preimage。测试期间完整 tracked／unignored 源的字节、模式和路径集合没有变化。因测试未全通过，此轮未运行 scoped fix 或最终 fmt。

安装器曾在已完成源写入后因 manifest JSON key 排序导致的字节摘要差异退出 1。根任务重新检查完整预期源集合、Git index 的 mode／blob／path 语义和全部原备份，只修正相同 manifest 的序列化身份；没有改源或删除 guard。原失败和恢复字段完整记录于 [PREPARATION_RECEIPT.json](PREPARATION_RECEIPT.json)。

本轮已经给新增数值 adapter 和固定准备边界提供真实 Rust 资格，完整四包门禁仍保留一项失败。参数提案后续采用、独立选择和下一次实际消费继续有各自的组合义务。

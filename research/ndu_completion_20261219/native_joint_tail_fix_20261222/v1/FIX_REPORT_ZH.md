# main 8ff：联合 CE 结果收尾控制修复

## 单一功能改动

固定基线为 8ff72549f6972c29fa4466e1b77be918ad353b83。仅修改 joint_entropic.rs 与 sibling joint_entropic_tests.rs：38 行新增、2 行删除。

旧代码在构造 JointEntropicEstimateV1 之前执行最后 checkpoint，随后仍进行 target ID clone 与输出 digest 构造。新私有 finish_estimate 在完整对象构造之后检查同一个 WorkControl，再允许返回结果。取消、deadline 与操作预算仍由原 checkpoint 处理，结构计数保持 3N；公共 API、digest 内容、数值算法、认证与依赖不变。

新增确定性回归在结果收尾回调中同步触发 cancellation，要求丢弃已构造对象并返回 Cancelled。没有 sleep 或调时钟。原完整 estimate 相等、数值与预算测试保留。

这是 cooperative 最后检查，不是强制抢占阻塞计算，也不能消除检查之后的外部状态变化。消费者仍须在最终使用时检查自己的控制条件。

## 实际验证

| 阶段 | 实际 H job | 结果 |
| --- | --- | --- |
| just fmt | 1a2a4845085-d253-157ac | exit 0；双流均 0 B、双 EOF |
| just test --locked -p codex-hepta-bellman-operator | 1a2a485d3a0-d253-157d3 | exit 0；66 passed、0 skipped；stdout 0 B、stderr 12,970 B、双 EOF |
| just fix --locked -p codex-hepta-bellman-operator | 1a2a4869641-d253-157ea | exit 0；stdout 0 B、stderr 2,438 B、双 EOF |
| 完整源码首末核对 | 1a2a48797b2-d253-15814 | exit 0；10,430 文件与测试输入全同 |

三项命令的真实终态均 complete/durable/terminal-confirmed，无 timeout/cancel。测试只执行一次；fix 后不重跑测试，实际首末核验确认源码没有变化。ACTUAL_VALIDATION.json 是原 H 回包的明确投影；完整原始双流在 gzip 文件中。

本轮 profile 是 ROG、Rust 1.96.0、owned just 1.51.0、nextest 0.9.103。Cargo 使用从原已验证缓存复制的独立缓存和新 target，CARGO_NET_OFFLINE=true；保留原 just/nextest recipe、local profile、测试目标与重试设置。它不是 main 文稿中 nextest 0.9.154 的旧运行。测试日志保留 10 条 warning，fix 保留 1 条 warning；未屏蔽或删改。日志分别报告 compile 11.47 s、nextest 0.096 s、Clippy 5.79 s，这些窗口不作为模型性能或总体墙钟结论。

## 来源及完整失败历史

恢复的是完整 codex-rs 与七项根构建输入，共 10,430 文件、109,967,296 B。全部 baseline Git blob 匹配固定 main；候选只改上述两个文件。用于 just fmt 的 local Git commit 是该部分仓库快照，不冒充完整 upstream commit。完整 SOURCE_CLOSURE、前后身份和实际工具回包在私有封存包。

三项纯准备/收集失败保留：
- 首次 Git index 漏入受 gitignore 影响的 vendor 已跟踪 Cargo.lock；只精准补入该原文件。
- 首次 precheck 对比 formatter 前后文本；实际差异仅新测试调用换行。
- 首次 postcheck 使用了不存在的预检查文件名；之后按真实已写路径读取。

它们未改变科学模型、依赖版本或测试目标，不能记作 Rust 测试失败。PREPARATION_HISTORY.json 保留各实际 exit 1 及后继动作。

## 提交与集成范围

本交付没有推送或合并。研究分支在已核 head 39f7ec6e 没有这两个 joint 源；应由根代理从 main8ff 新建独立修复分支，应用 FINAL.patch、完整回读后另记实际提交 SHA，不覆盖 research 的旧 lib。

这个小修复没有完成 JointEntropicActionTableV1 到普通生成 owner 的接线。普通 owner、模型/目标版本、合法菜单、真实执行费用和输入根 CE 的后继工程见独立审计与 OWNER_ADAPTER_NEXT_STEP_ZH.md。

# Provider preflight：实际执行记录

本片在组合基线 `c2ca640cd7ddf63952439b3b9cbf8c80852a3ec7` 上验证三份冻结候选，原始来源是 `8e2af71d0399ab66a8505cb26529a4353899bae7`。两份既有生产文件在组合基线与旧基线完全相同；新测试文件在组合基线不存在。原始源码清单和执行前 tar 保持原字节。

## 定向 V1：构建中取消，未执行测试

Job `1a2a2bdd249-d253-12bed` 最终为 cancelled / exit -15，`timed_out=false`。远端有 `cancel-request.json`，内容仅含时间、job 和 nonce，没有可识别的发起者或原因。本代理和主代理均未发出取消；证据不足以归因为 OOM、超时或某个操作者。

原 stderr 为 69,143 B，SHA-256 `c2f55161b1d2301020eeef61f926f55af0a9f2b9f7036fa288ef484c375e5db0`，末行为 recipe test signal 15。尚无 nextest 测试结论，不把这次尝试计为测试通过或测试断言失败。原文件没有覆盖。

随后只读诊断 job `1a2a2cbb501-d253-12d35` 成功：unit inactive/dead、ExecMainPID 为 0、该工作树没有残留进程；三候选、支持文件、HEAD 与历史 CLI stat 均未变。诊断未发信号、未运行 Rust、未改源。

## 定向 V2：5 / 5 PASS

主代理确认没有停止指令后，以同源、同命令、同环境、同资源限制续建。执行器只将定向输出和 gate 标签改为 `TARGETED_V2`，两个准确 diff 均保留；原 V1 执行器不改写。架构代理复核这项标签差异后维持静态 GO。

Job `1a2a2ccda1a-d253-12d43` authoritative succeeded / exit 0；命令耗时 278.385611894 秒，包括接续编译。五个精确真实 `run` 测试名均通过。报告中的 344 skipped 包含过滤掉的非目标测试和原有忽略项，不能称为 344 项固有跳过。

## 完整 Agentd：343 / 343 PASS，6 个既有跳过

Job `1a2a2d1d467-d253-12dcb` authoritative succeeded / exit 0；命令耗时 25.979615783 秒。前置 V2 gate、原始 source manifest、组合 HEAD、精确五个目标名、实际总计 343 / 343 与 6 个既有跳过、测试前后源码/支持文件/CLI 身份检查全部通过。

上述为 Pocket 实际 affected-crate 测试结果，不等同 GitHub 全仓 CI。后续 fix/fmt 和最终来源审查单独保留，不将格式后的文件冒称重新运行过测试。

## Scoped fix、范围拒绝与最终格式化

Job `1a2a2d284b2-d253-12ddc` 中，`just fix -p codex-hepta-agentd --locked` 本身退出 0，515.083011586 秒。三份候选字节未变；Clippy 另外修改了两个既有非目标文件：`compaction_checkpoint_host.rs` 两处闭包改为 `PoisonError::into_inner`，及 `objective_runtime.rs` 删除一个未用的测试 re-export。因此外层范围门如实退出 1。原失败、全 diff 与两文件的 after/base 原件均保留，不能将该原 job 改称成功。

逐字核对确认只有上述变换后，仅把这两个文件恢复为组合 HEAD 的原字节，没有修改三候选。接续 job `1a2a2db4ec8-d253-12eb6` 成功：`just fmt` 退出 0（0.150246325 秒），`git diff --check` 退出 0（0.006455235 秒），最终路径范围与支持文件/CLI stat 检查均通过。没有重跑 fix 或测试。最终再读取完整 CLI SHA、大小、stat，均与前值相同。

两份生产文件最终与已测字节完全相同；新测试文件仅经 Rustfmt 排版。完整差异已逐段人工审阅，另做了忽略空白与分隔符前尾逗号的轻量 token 对照；该对照只是补充，不宣称通用 Rust AST 等价证明。最终源及其完整 diff 单独封存，由主代理再审后发布。

## 历史 CLI 夹具边界

这轮复用的 `debug/codex` 是既有 P1 V3 夹具，1,456,851,760 B，SHA-256 `e5fef817e6a4e65aeaa8134a706d78d5fc980c549ba98241b6ebd8d1812a96aa`。来源基线 `b6113f52681674272d70dad36bacda76f2aa50ab`，原 Cargo.lock SHA-256 `7fb40fdd6a468b3fde0dd359b1740ffa945fcc8f2f5149e045102ed8cae2119a`，Matrix SDK 0.19.1。它不是当前组合 head / 新锁构建的 CLI。当前 crate 则使用组合 head 的锁文件执行。

## 结果含义

新增检查拒绝不完整的 canonical runner/provider 配置，位置在 `run` 的运行时 owner 操作之前。完整 pair、完全无 pair 和独立 policy host 的正向测试通过这道检查，随后有意到达既有的 AuthBus 配置拒绝门；它们没有证明 daemon 完整启动成功或默认生产 provider 已安装。`AgentdConfig::load` 本身已有 I/O 与 writer lock，不能把这组观察称为整个配置加载零 I/O。

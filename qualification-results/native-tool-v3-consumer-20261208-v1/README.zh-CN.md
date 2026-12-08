# 完整 v3 Tool Memory 的新消费入口

本改动读取原生发布的完整 gen2 原件：22,405 B，SHA256
`9a2429551c286d96555b804bd6059b994591e591f3e28d7ea15f1f3cd639a773`。
原件包含 14 个来源、2 个 stage 窗口、6 条功能事实；其中4条probe、2条stage。
完整状态仍为24个兼容双射，stage事实没有额外减少该数量。

## 已实际完成的机制检查

`stage_planner.py` 完整重算 v3 checkpoint，验证所有来源与窗口及派生内容。
全局任一上下文矛盾都保持 HOLD；当前上下文必须相容。历史来源或请求
不能替代当前任务步骤；stage/commit ACK 不能替代后续实际读回。
这复用了旧 reducer 的同一条件规则，但旧10文件生产者代码保持逐字节
原样，以免改写已发布原件中的生产者身份。

首次命令 `python -m unittest experiments.stateful_tool_loop_v2.test_stage_planner
experiments.stateful_tool_loop_v2.test_planner -v` 的实际返回是12 PASS，
其中6个新机制检查和6个旧接口检查；原日志仅保存在会话工具返回中。

新 consumer 使用独立13文件身份，允许读取保留原生产者运行时的历史
原件，不用当前Python版本覆盖原件。旧代码摘要必须完全相符；完整
外部原件摘要、canonical bytes、v3重算和当前consumer身份都必须通过。
源身份检查不是原生产者进程的重新执行或实际owner权利。

第二命令的完整 stdout/stderr 和 RESULT 在本目录；4 PASS，其中一个
测试确实启动了新的 `-I -S -B` 公共consumer子进程，并验证只含13个
注册文件的副本。使用的是明确合成的当前任务前缀，0新工具任务、
0新训练、0独立科学样本。不能把子进程成功当成新的真实任务成功。
每次全状态恢复80次条件函数计算，非初始已达目标的规划再需8次；
记录实际CPU/wall，但子进程内部计时排除imports/stdin读取/响应编码。
SOURCE-AFTER-TEST只是测试后的源码快照，不伪称独立前后夹取证明。

## 尚未闭合

普通native Tool owner的完整publisher/cold/current lineage及后续真实
任务还在接入。当前新consumer只输出条件建议，不持有Memory、Artifact、
ModelUse或执行权限；外部owner须逐项核当前来源和前置read intent。
完整原件和生产者身份在响应中逐字节保留。仍为NO_ADOPTION，A/B/C不
因此整体通过，更没有结构发育或RSI证据。

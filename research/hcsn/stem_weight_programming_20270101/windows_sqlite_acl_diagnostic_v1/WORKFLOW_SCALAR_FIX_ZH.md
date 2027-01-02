# Windows 工具路径标量修复：待根代理单次同步

准备失败 run53270144638 的完整日志、原ZIP与全部5成员已保全在 first_preparation_failure_53270144638。
此前配置拒绝 run53269770348 的原记录继续保留；两者都不是原 Rust 测试结果。
新 runner 严格沿 Get-Command 原顺序 Select-Object -First 1 后取 Source，检查 python/bazel 均为非空字符串。
如果首项不可用则仍失败，不搜索或跳过后续候选；不改原 Python3.12、Bazel9.2实际检查。
原两工具变量变更之外，观察器、唯一原测试、计数器、权限拒绝、温启动/重试限制均不变。
本次 workflow 仅把 before 从 ae3 前一事件更新为 ae3c33d6757e115062c6fdccddef3f37efc34c3b；仍仅PR8950/synchronize/same-repo/attempt1。
来源锁仍33项，31项完全不变，只更新 runner/workflow 的字节身份及 trigger.before。
根代理审核后唯一正常CAS；此提交未触发或 rerun。
实际静态核记录于 HOSTED_SCALAR_FIX_PRECHECK.json，不包含 PowerShell、Windows probe、Bazel 或 Rust 执行。

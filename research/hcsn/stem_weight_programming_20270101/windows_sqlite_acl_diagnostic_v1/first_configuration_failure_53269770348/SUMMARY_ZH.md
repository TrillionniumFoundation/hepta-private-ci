# 首次 Windows 托管入口：配置阶段失败

固定源 05774011abcc38c9444495b1a44ba82a682c03b1，PR8950。
实际失败 run https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/53269770348 。
run_attempt=1；GitHub 记录 event=push、status=completed、conclusion=failure。
该 push 记录是配置拒绝的实际 GitHub 元数据；源码工作流没有 push 触发器。
pull_request runs 查询没有专门的 Windows descendant ACL 运行。
该失败 run 的真实 jobs=[]、artifacts=[]；没有 job log 或 artifact ZIP 可下载。
Windows API、probe、Bazel、原 Rust 用例均没有在此 run 执行；这不是一个失败的产品用例。

## 已确认的源码缺陷

job.env 的 DIAGNOSTIC_OUTPUT 与 EVENT_RECEIPT 使用了 runner.temp。
GitHub 官方 context availability 表不允许 jobs.<job_id>.env 使用 runner。
官方来源：https://docs.github.com/en/actions/reference/workflows-and-actions/contexts 。
这是入口作者遗漏的静态上下文约束；原 HOSTED_STATIC_PRECHECK 仅验证 YAML、触发器和 pins，没有验证这条 Actions 限制。
这里的缺陷判定来自固定源与官方规则；当前接口没有取得 GitHub annotation 原文，不伪造错误消息或行号。

## 最小修复边界

根代理已授权移除 job.env 的两处 runner.temp；首个 PowerShell step 从真实 RUNNER_TEMP 派生路径，写 GITHUB_ENV 供后续步骤读取。
测试、诊断源、拒绝条件、实际计数判定均不改，33 项输入中仅 workflow 字节及其锁绑定更新。
后续正常同步事件的 before 精确改为本次 057740…；原 HOSTED_PROTOCOL/READY/静态记录保留旧事件冻结语境。
此目录只保全首失败；不调用 rerun、不移动 ref、不启动新尝试。

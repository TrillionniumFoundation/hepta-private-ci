# 原 19c 源的后处理计划（未派发）

需要一个新的、仅后处理的资格对象，不能重启原 workflow 或重跑原 27 项。执行规格仍须由根审查冻结。

1. 工具 checkout 固定本后继 helper 和原件证据；单独的生产 checkout 明确检出 `19c13aa380ad337943be7a5924effd766420032a` / tree `9f3329fbd0198e4968abe551876d750880ed8b89`。后处理前核 clean、实际 source tree、两份 lock、justfile、format 和原工具版本。工具副本不写入该生产 checkout。
2. 使用固定解析器验证 `b006c52a3af3a225184d091950d6d1736c872c11` 已封存的真实原件：唯一 run 52915063172、attempt1、27 个完整名称、原 CLI build 及四次 CLI 身份后读、每个命令前后 source 相同、全部退出 0；还要保留原 workflow failure 和未启动后处理的事实。输入均按完整字节摘要绑定，任何缺失或差异拒绝。
3. 原 CLI 的可执行文件本体没有在本证据包保存。新后处理只能核对它在原测试时的完整身份回执；不能声称新环境重新加载了原 binary，也不应为了格式化再构建或运行 CLI。
4. 验收全部通过后，在 clean 的原生产 checkout 执行 `just fix --locked -p codex-hepta-neuron -p codex-hepta-agentd -p codex-hepta-infer-worker-host -p codex-app-server-client`，再执行 `just fmt --base cd2e213602ab13db218fd2ca5eb43e29c934fc1c`。任一步失败保留完整日志，不继续伪报成功。之后不运行测试。
5. 保存命令回执、原 source/locks、所有后处理差量、完整 patch 与派生文件字节身份。不得覆盖随后新增的 external capture/replay 或导出；根集成仅能基于相同原 blob 审查应用。后处理成功只说明 fix/fmt 已实际完成，不改变原 workflow 终态，也不给格式后源增加未经执行的 Rust 通过记录。

状态：仅计划，没有创建新的资格 workflow 或 activation ref，没有派发 GitHub/ROG/H 作业。具体 runtime 工具、超时、输出限额及新的 CI-only 源清单需要在实际执行前单独固定。

# 四次真实读取，三项任务正确，两次丢回执后按原操作恢复

[Rust 用例](quote_case.rs) · [测试宿主构造](quote_bind.py) · [本机提供方](quote_provider.py) · [MCP 工具](quote_tool.py) · [两轮记录](quote_live.json)

**保留推理进程的空工具表。** [正式设计](../../docs/modules/runtime.codex/TECHNICAL.md)要求单独授权工具动作。[工具规划器](../../codex-rs/core/src/tools/spec_plan.rs)对 `hepta-infer-worker` 返回空注册表，[专项测试](../../codex-rs/core/src/tools/spec_plan_tests.rs)同时要求可见和已注册工具为零。最早的联测假设有误。受控客户端直接请求本机只读工具时没有成功。标准流需要本地环境，换成本地 HTTP 后虽完成初始化和列举，直接请求或先搜索均没有工具执行。记录为失败，没有给模型增加权限。

改用 [AgentdAutomationEffectHost](../../codex-rs/hepta-agentd/src/automation_effect_host.rs) 与 [TaskFlow](../../codex-rs/hepta-automation/src/authorized_effect.rs) 的正式执行链。原测试中的注册方法、身份、最终使用许可、操作范围与验签逻辑保持。替换的是测试提供方、请求和观测。实际发起 HTTP 请求后，由回环服务将业务字节交给独立 Python 进程中的只读 MCP 工具。工具完成握手后按八行合成目录取一个价格。提供方把操作键、请求摘要和实际返回的值持久写成观察，完成回执绑定观察字节摘要。Rust 测试另持任务期望，核对确认、账本、实际值和计分。提供方与验收由同一团队控制。

| 操作 | 查询行 | 期望 | 实读 | 首次观察 | 状态查询次数 | 任务结果 |
|---|---:|---:|---:|---|---:|---|
| 0 | 0 | 13 | 13 | 成功 | 0 | 正确 |
| 1 | 3 | 43 | 43 | 未定 | 1 | 正确 |
| 2 | 3 | 13 | 43 | 成功 | 0 | 错误，故意向另一行询价 |
| 3 | 7 | 19 | 19 | 未定 | 2 | 正确，首次查询返回 503 |

每笔均在首次提交后丢弃并重开自动化存储与执行宿主。1 和 3 的服务端先执行并保存结果，再断开响应。3 的首次查询仍须未定。两笔在恢复时只查状态。在终态下重新提交同一命令，验证回执摘要、事件序号均未变，许可计数仍为一。两轮每轮的原始请求序号都是 0、1、2、3，查询是 1、3、3。提供方在真正发出请求时就计数，包括可能的重复调用。实际无重复。两轮测试段耗时 1.740、2.363 秒，连同启动和构建分别 30.948、39.020 秒。每轮只筛选本用例，其他 272 项没有运行。两轮的最终编译测试源相同。

**这一步还没有将推理和执行连成自动产品流程。** 请求由测试明示给治理宿主。未由真实模型自主提出，未把得分自动送回训练。每笔是新的运行目录。测试重开的是 Rust 对象与数据库，提供方仍然存活，其回执索引驻内存。尚未验证服务整体断电、提供方失去索引、独立机构核验、其他工具或生产环境。回环测试端按已知的四种业务请求和键格式校验，信任本机，不可直接挂到网络对外提供服务。

## 重算

[独立进程协议检查](quote_check.py)的 [20 个请求](quote_check.json)覆盖八种值、九种不合规参数、未知方法、初始化和列举。测试使用 Linux、Python 标准库、已完成依赖准备的 Rust 工作区与仓库固定工具。下例在可丢弃的工作副本执行，原始宿主文件须与脚本固定值一致。生成的测试模块只进入 Unix 单元测试。实际运行两轮均在结束后恢复计算副本，仓库正式宿主没有改动。

```bash
set -e -o pipefail
LAB="$PWD/research/seven_cell_robust_credit"
cd "$LAB"
python3 -B -S quote_check.py | cmp - quote_check.json
cd ../../codex-rs
src="$PWD/hepta-agentd/src"
work=$(mktemp -d)
test ! -e "$src/quote_effect_tests.rs"
python3 -B -S "$LAB/quote_bind.py" "$src/automation_effect_host.rs" "$LAB/quote_case.rs" "$work/test"
cp "$work/test/automation_effect_host.rs" "$src/"
cp "$work/test/quote_effect_tests.rs" "$src/"
python3 -B -S "$LAB/quote_provider.py"
```

运行器只在 127.0.0.1 的系统分配端口启动，调用 `just test -p codex-hepta-agentd --locked --lib -E 'test(quote_authorized_readback)' --retries 0`。要求实际 HTTP 次数、读取值、错误和运行退出码全部吻合。`quote_live.json` 中的两个日志摘要仅用于区分当时的运行，墙钟与构建日志不是跨机器固定值。

## 提供方索引也丢失时

后续[七进程试验](quote_reopen.py)使用完全相同的 Rust 用例和工具。把上一步最后的运行命令替换成 `python3 -B -S "$LAB/quote_reopen.py"`。监听器为每个连接启动一个新的提供方进程，只传该连接和结果目录。服务进程不接收先前进程的索引。每次读取四个以内的本地观察记录，核对基本结构，并按键重建完成回执。查状态还要核对查询方给的操作键和业务摘要。原来第 3 笔的单次 503 注入也保存到目录。

[实际记录](quote_reopen.json)的七个进程在处理请求前分别恢复了 0、1、2、2、3、4、4 条观察。四次提交，三次查询，价格顺序与原试验一致。用例通过，测试段 1.000 秒，监督命令 30.100 秒。没有重新执行丢回执的操作。这里模拟的是各连接间提供方工作进程都退出，监督监听器仍在，目录仍可读，实际工具只读。没有测试写入一半掉电、存储回退或真实外部写入后报告丢失。即使提供方恢复了可读索引，业务正确性也仍需独立判断。

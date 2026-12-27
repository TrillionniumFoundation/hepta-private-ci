# 把已批准的函数事件逐项交给 Hepta

[预先界定的范围](STREAM_PLAN.md) · [适配器](live.py) · [合成反例](test_live.py) · [真实 Runner](test_live_sdk.py)

支持单一用户输入、单一 Agent、连续多轮普通函数调用和最后一条助手答复。每一轮可有 1 到 16 个并行调用。支持流中逐项观察、只读影子建议和终态后一次本地训练。业务程序始终持有 SDK、Agent、许可和工具执行权。程序不自动登录、查找第三方会话、开启 SDK 追踪、读取原始增量或把建议送回工具。它依赖宿主只提供经过授权的可见项目。

[真实 SDK 0.28.0 验证记录](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/51609444682/job/159517772090)在 fb41ad73c13be2b1a385c07f5e58644419d25e36 上通过了 11 项测试。包括原有三个 SDK 测试、六项结构及故障测试，以及以下两项使用真实 SDK 的新增测试。该次测试使用修正并列建议之前的宿主版本。

- Runner 的离线脚本先返回两个并行调用，再给出一个调用，最后答复。所有实际执行的函数都只返回合成常量。本机先学习一次，再用独立只读许可观察。八个事件位置中只有用户输入和两批完整工具结果后得到建议，影子回放没有改变模型。撤回后两项许可都失效，统计量归零。
- 在第二个调用到达时停止观察。原 Runner 仍可完成自己的脚本，本机统计量和已见记录均为空。停止观察不会取消宿主工具，外部副作用由宿主控制。

[修复并列行为后的复验](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/51610439424/job/159521080603)在 d5a5bf1022fbac224599fbf21e2bdbfa3532af14 上重新安装同版本 SDK。原有 11 项与航空、零售两项并列测试全部通过。后两项单独检查[宿主](../test_ties.py)，遇到并列只放弃当前建议，后续观察仍能继续。两次均由本地脚本提供响应，没有调用远端付费模型。

## 接入已存在的流循环

下面片段适用于已经取得宿主和用户明确批准、关闭词项线索、明确单一 Agent 和获准函数表的本机集成。请先按[来源和用途授权](README.md)。由宿主负责启动 Runner、展示结果、处理拒绝和控制原有的网络及数据保留行为。调用 observe 会消费这一条流，应嵌入既有的唯一消费循环。被动适配器无法保证其他任务与网络不会看到数据。

```python
from agents.stream_events import AgentUpdatedStreamEvent, RawResponsesStreamEvent
from agents.stream_events import RunItemStreamEvent
from host.adapter.live import VisibleRun

async def observe(run, agent, channel, policy):
    observer = VisibleRun.for_sdk(channel, agent)
    try:
        observer.begin(accepted=policy.accept_input())
        async for event in run.stream_events():
            if isinstance(event, RawResponsesStreamEvent):
                continue
            if isinstance(event, AgentUpdatedStreamEvent) and event.new_agent is agent:
                continue
            if not isinstance(event, RunItemStreamEvent):
                raise ValueError("unsupported stream transition")
            observer.push(lambda: event, accepted=policy.accept_item(event))
        approved, succeeded = policy.verify_terminal(run)
        return observer.finish(lambda: run, accepted=approved, success=succeeded)
    finally:
        observer.abort()
```

policy 是接入方的可信审批对象。三个方法必须依据宿主许可与实际业务结果，返回明确的布尔值。channel 由 Endpoint.start 产生，组标识和试次应按原业务回合固定以便去重。上述学习示例不读取建议，影子用途需独立授权。生产宿主应当在自己的唯一循环中单独处理观察错误，在停采后继续履行所需的业务逻辑。流框架和适配器都不应有权自行判断成功。

## 先检查结构，再提交

1. 每步先在本地检查授权、版本和接收顺序，再读取宿主选择的项目。调用只保留已登记的工具名、状态、类型与按本次会话映射的调用标识。正文、函数实参和返回值不进入结构比较。遇到第一个结果时封存这一轮调用数和第一动作，所有结果均收到才允许下一轮。
2. 最终核对 SDK 明确完成、无待审批事项、同一个 Agent、new_items 结构顺序，以及 raw_responses 中逐轮的模型输出结构。隐藏类型、额外回复、未完成项目或分组不一致将丢弃本次学习。按结构一致不能证明参数、正文、结果或用户意图相同。读取原生清单时必须仍有授权，宿主需要保留这份受信任的 run 对象至核对完毕。
3. 只有显式的终态批准和成功结果才能向本地模型贡献观察。中途可能出现的建议在完成前属于临时输出，禁止作为执行或共享授权。任一已读事件都无法因日后撤回而被收回。上游 SDK、会话内存和外部日志的管理另由宿主负责。

```bash
TEST_LOCAL_AGENT_TYPES=1 OPENAI_AGENTS_DISABLE_TRACING=1 python3 -B -m unittest -v \
  host.adapter.test_adapter.AdapterTests.test_installed_sdk_types host.adapter.test_offline_runner \
  host.adapter.test_live host.adapter.test_live_sdk host.test_ties
```

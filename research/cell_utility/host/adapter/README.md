# 从宿主明确选择的可见事件到本机训练

**[逐项观察完整函数轮次](LIVE.md)** 已支持离线真实 Runner 的并行调用、下一轮与停采，终态提交前逐项核对。

**在全部 1,092 条公开模拟轨迹上，适配后 30,137 个结构事件逐项相同，2,530 个可比较的影子动作与冻结结果一致。** 这是输入转换及状态更新的等价核验，不能解释为业务成功率。未接入真实用户、外部 API、运行中的 Agent 或任何工具。

## 实际接入范围

[预案](PROTOCOL.md)选择 OpenAI Agents Python SDK 的 [RunItemStreamEvent](https://openai.github.io/openai-agents-python/ref/stream_events/) 子集。[官方流式说明](https://openai.github.io/openai-agents-python/streaming/)区分完整项目和原生增量事件。一个完整项目仍不足以判断整轮是否结束、是否通过宿主检查或业务是否成功。宿主只在确认项目对助手可见、来源和顺序明确、已获采纳时向投影器交付。不得直接把整条 SDK 流当作每轮已确认的记录。

使用官方 [v0.28.0 发行版](https://github.com/openai/openai-agents-python/releases/tag/v0.28.0) 对应提交 bc66eb31a815c818e1b5c22a712114dfd0e725a2。按[发布策略](https://openai.github.io/openai-agents-python/release/)，次版本可能破坏公共接口。实际 SDK 入口 for_sdk 只接受该补丁版本。使用[静态检查器](layout.py)读取原始源文件并校验文件摘要、语法树、事件枚举和输出关联，见[源布局记录](layout.json)。

| 核对的上游字段 | 本地接受条件 |
| --- | --- |
| [完整项目](https://github.com/openai/openai-agents-python/blob/bc66eb31a815c818e1b5c22a712114dfd0e725a2/src/agents/stream_events.py#L24-L48) | type 为 run_item_stream_event，绑定同一个显式指定的 agent 对象 |
| [消息](https://github.com/openai/openai-agents-python/blob/bc66eb31a815c818e1b5c22a712114dfd0e725a2/src/agents/items.py#L172-L178) | message_output_created 配 message_output_item，仅接受一条已完成的 assistant 消息 |
| [工具调用](https://github.com/openai/openai-agents-python/blob/bc66eb31a815c818e1b5c22a712114dfd0e725a2/src/agents/items.py#L385-L418) | tool_called 配 tool_call_item，原生项为 completed 的 function_call，工具名与本地登记的完整名称及工具解析名一致 |
| [工具返回](https://github.com/openai/openai-agents-python/blob/bc66eb31a815c818e1b5c22a712114dfd0e725a2/src/agents/items.py#L936-L941) | tool_output 配 tool_call_output_item，function_call_output 的 call_id 必须对应当前轮尚未消费的一个调用 |

不支持转交、原始增量、工具搜索、推理轨迹、命名空间或嵌套调用、审批中断后拼接、一轮混合消息与工具。宿主不能可靠辨认轮次、可见集或工具来源时，应放弃这一段。源检查没有验证 SDK 的实际发射次序或包运行。本地离线工作区未安装该包，真实类型与 Runner 已在下述独立环境运行。公开回放使用项目形状相同的结构替身，模拟助手动作视为已完成的历史项目。未将原始模拟事件声称为 SDK 流。

## 已运行的真实 SDK 路径

[GitHub Actions 运行记录](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/51604111769/job/159499841967)在提交 ea1c681e45c737977d3edafbe1cd279eacfbc163 上完成了三个测试。使用 [Python 3.12 环境](../../../../.github/workflows/cell-utility-agent-adapter.yml)，固定 openai-agents 0.28.0 与 NumPy 2.3.5。安装依赖时使用网络。测试关闭 SDK 追踪、清空环境凭证，使用脚本模型，拦截常见的网络操作。没有请求在线推理。

1. [类型核对](test_adapter.py)构造真实的 SDK 项目。
2. [Runner 测试](test_offline_runner.py)用 run_streamed 接收一次函数调用、一次返回和一条答复。SDK 调用一个只返回固定字符串的本机函数。投影端学习一次，再用只读授权返回查询和回复两步建议，版本不变。撤回后统计归零，两项许可均失效。
3. 同一 Runner 完成脚本，但省略调用的完成状态时，适配器拒绝整条轨迹。接收记录和训练统计量均为空。

该例的宿主明确知道两轮边界，并在流结束后验收项目。它验证了这条实际 SDK 事件路径。多轮实时分组、并行输出、中途审批以及其他版本仍待各自验证。

## 使用方法

在 research/cell_utility 执行本机演示。

```bash
OPENBLAS_NUM_THREADS=1 python3 -B -m host.adapter.demo
```

[演示](demo.py)在临时私有目录新建 Controller，显式授权模拟学习、提交一个成功回合，再单独授权读取建议，得到 get_flight_status 标签并撤回两项许可。没有查询航班。真实宿主应持有同样的私有目录、控制器、来源标识及许可凭证。只使用由自身审批得到的授权，不向模型提供它们。

[接收端](receiver.py)和[生产侧投影器](projection.py)的职责分开。以下函数说明宿主已完成审批、工具注册和单轮分组后，在已安装指定 SDK 的本机应用中如何交付一个包含用户输入和一组函数调用的回合。它只处理宿主主动交给它的项目。完整示例无需真实 SDK，见上方演示。

```python
from host import LEARN
from host.adapter.receiver import Endpoint
from host.adapter.projection import Exporter

def enroll(host, source, aliases, *, approved, until):
    endpoint = Endpoint(host, aliases, allow_cues=False)
    token = endpoint.grant(source, LEARN, until=until, approved=approved)
    return endpoint, token

def submit_accepted_round(endpoint, source, token, group, trial, agent,
                          accepted_calls, accepted_outputs, *, accepted, success):
    c = endpoint.start(source, group, trial, learn=token)
    stream = Exporter.for_sdk(c, agent)
    try:
        stream.user(None, accepted=accepted)
        stream.turn(accepted_calls, accepted=accepted)
        for item in accepted_outputs:
            stream.result(lambda: item, accepted=accepted)
        return stream.finish(success=success)
    finally:
        stream.abort()
```

accepted_calls 是宿主提供的无参函数，返回一次已确认模型输出中按原顺序排列的全部调用。多个回合可在同一对象上继续调用 user、turn 和 result，整段完成后只调一次 finish。影子建议另用 SHADOW 授权，开始时传 shadow 和可选 expected 版本。若应用无法证明终态，调用 abort。接收端不会从流结束、模型声称完成或工具返回推测成功。安装 SDK 或运行第三方程序均非回放前提。

## 允许的输入和授权

- 许可按来源和用途区分。学习与影子读取均无默认权限。来源和组为控制器保管的随机 32 字节十六进制标识，组内试验号为 0 到 3。启用用户线索需要创建时 allow_cues=True 和授予时 approve_cues=True。默认关闭时不接收线索生成器。线索位代表固定的 24 个已知词项，仍可能泄露行为。公开对照专门启用了该权限。
- 专用账本在原生授权事务内以仅当前连接临时安装的触发器加入记录。绑定摘要形式的许可和来源、用途、授予和截止时刻以及固定策略摘要。策略包含域、工具映射、线索开关、词表和接口版本。普通 Controller 许可缺少该项记录，不能直接用于适配器。更换映射或开启线索需重新批准。ledger 的最后一项表示对应租约是否仍然有效，撤回后保留同意记录，容量为 65,536 项。
- 生产侧读取已批准的结构元数据，以登记表精确匹配工具名。原调用 ID 仅用于当前会话的内存内关联，散列后映为组内序号。只传首工具类别和并行个数，仍逐个验证所有工具名。与原有投影一样，不区别改变次工具名称但保留首工具、并行状态及结果结构的轨迹。原文、消息内容、参数、工具结果、原工具名、平台调用 ID、原账号和凭证不写入适配器事件或同意表。
- 接收方法 Channel.accept 只接收一帧最多 512 字节的规范 ASCII JSON，无换行，键名排序且无多余空白。要求 v=1、当前 run、连续 seq、当前 turn 和 kind。run 由宿主为每条轨迹重新产生，用来拒绝串流，不能当作身份凭证。事件字段不允许授予许可、选择用途或宣布成功。

| kind | 额外字段 | 规则 |
| --- | --- | --- |
| user | mask | 无线索许可必须为 0。词表下标 i 对应第 i 位 |
| reply | 无 | 该轮只有回复 |
| calls | first、count | 数字类别必须在当次登记表中，调用数为 1 至 16 |
| result | slot | 被当前轮登记且尚未使用的零基调用槽 |

事件序号从 0 开始，最多 511 帧。轮次从 0 开始，回复或全部结果到齐后才递增。结果可乱序到达，全部返回前不释放中间影子建议。重复发送最后一个完全相同的字节帧仅在重新核验授权后返回原结果。SDK 端重新发起相同调用与重试同一字节帧不同，前者拒绝。进程中断后未完成前缀失效，有权的宿主重放整段。相同授权下同一组和试验的相同结构投影只学习一次。

## 公开模拟流实测

| 项目 | 航空 | 零售 |
| --- | ---: | ---: |
| 轨迹 / 被排除 | 332 / 0 | 760 / 0 |
| 结构帧 / 多调用轮次 | 8,814 / 138 | 21,323 / 323 |
| 有效载荷，字节 | 805,382 | 1,948,360 |
| 成功学习 / 未达成功 | 140 / 124 | 491 / 117 |
| 监督步骤 | 1,583 | 6,142 |
| 仅读影子轨迹 / 影子建议 | 68 / 717 | 152 / 2,033 |
| 可比较动作逐个一致 | 649 / 649 | 1,881 / 1,881 |
| 训练途中重开并核验整数矩 | 8 | 19 |

[回放程序](replay.py)按原 GPT 与 Claude 的训练组及 o4-mini 的仅读组运行。逐条比较转换后的结构事件，逐项比较分组统计量、冻结权重与原生历史标签。撤回第二来源后恢复首个来源的父模型，再撤回首来源后统计量为零。2,750 条建议中，220 条后续没有可比较的助手动作。单帧最大 103 字节，总计 2,753,742 字节，不含终态、进程封装、数据库与外部运行开销。两次完整回放核对[汇总记录](results.json)。

[故障测试](test_adapter.py)还覆盖授权与同意记录同时回滚、过期前不读取生成器、混合输出、错配调用、同名不同映射、错误类型、重复键、工具返回丢失、回调中途撤回、旧模型、前缀中断以及不可读取的正文诱饵。多个连接的撤回只约束此后经过宿主的事件。投影侧读取与提交之间若发生撤回，已读取的信息不能收回，最后一次提交仍会拒绝。运行中断时外部应用也必须独立处理原工具副作用。

这是同一受信任 Python 宿主中的本机协议。不得把 Controller、Channel、Exporter、数据库或直接发帧权限交给不可信程序。开发者显式提供的来源、可见性、事件分组和终态必须真实。不能保证恶意宿主不绕过控制、阻止其他 SDK 自带追踪、隐藏统计量中的历史信息或抹除磁盘副本。接入第三方应用还需独立解决语义匹配、权限来源、运行时版本验收及其自身的记录与保留策略。

## 复算

在 research/cell_utility 准备[原档案和试验目录](../README.md)。AGENTS_SDK_TREE 是指定上游提交的独立只读检出，仅需 pyproject.toml、src/agents/stream_events.py 和 src/agents/items.py。可选的类型测试只在已安装指定包且显式设置 TEST_LOCAL_AGENT_TYPES=1 时运行。要复算上述三个测试，请在隔离的已安装环境中按工作流运行以下命令。

```bash
TEST_LOCAL_AGENT_TYPES=1 OPENAI_AGENTS_DISABLE_TRACING=1 python3 -B -m unittest -v \
  host.adapter.test_adapter.AdapterTests.test_installed_sdk_types host.adapter.test_offline_runner
```

原始静态检查和大规模归档重放仍可独立执行。

```bash
export OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1
export AGENTS_SDK_TREE
python3 -B -m host.adapter.layout "$AGENTS_SDK_TREE" | cmp - host/adapter/layout.json
python3 -B -m unittest host.adapter.test_adapter
python3 -B -m host.adapter.replay "$TAU2_FINAL" "$TRIAL_DIR" | cmp - host/adapter/results.json
```

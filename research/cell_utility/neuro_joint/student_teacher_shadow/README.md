# 逐条接收本机影子事件，核对每次建议

**396 个档案试验的 5,420 次建议集合和切换理由都与原离线策略一致。** 使用原有本机授权和结构事件通道，在其中 12 个试验之间交错投递。本轮核验的是[逐户校准模型](../student_teacher_calibrated/README.md)的实现一致性。旧模型相对固定混合的净分差区间仍跨零。没有真实用户授权、外部工具请求或新增模型训练。

## 权限与输入

[接口预案](PLAN.md) · [只读会话](session.py) · [SDK 桥接](sdk.py) · [冻结表](models.json) · [聚合策略加载](bundle.py) · [真实 Runner 用例](test_bundle.py) · [模拟档案重放](replay.py)

宿主显式创建 retail Controller，为已注册的读取函数建立 [Endpoint](../../host/adapter/receiver.py)。普通 SHADOW 仅批准结构上的本机建议。本适配层另需同一次调用明确给出位置投影许可。两项都为真才会调用原有 SHADOW 授权，发一个仅在该本机实例中可用的位置许可对象。撤回、到期、关闭会话、旧宿主版本和更换本地模型时停止。普通 token、复制的许可对象和训练授权都不能单独启动位置接口。位置许可只在进程中维护，重开控制器不会自动恢复。原 Controller、数据库字段和 SDK 事件格式均未改动。

宿主在自己已有的数据边界内决定用户是否明确允许本机投影。调用方负责核实当前清单所属账户，以及每一局部位置与本轮目标的真实对应关系。适配器只能检查结构和位置范围，不能从一组整数证明宿主的业务事实。只批准位置的接口不应接收原始请求文本或用户、订单标识。

| 项目 | 可提交给本机位置模型的内容 |
|---|---|
| 用户和工具状态 | 清单长度 0 至 256、已读位置、按出现顺序的引用位置、范围状态 |
| 已结束的助手消息 | 公开操作类别、去重的已提议读取位置、清单外的请求数量 |
| 影子建议 | 零基位置元组及短前缀、回退或切换原因 |
| 终态 | 宿主明确核验完成，返回 observed |

SDK 桥接调用既有 VisibleRun，仅支持已注册的普通函数、单一代理和单一输入。只在最后一笔并行结果收到后给出下一次建议。SDK 投影由可信宿主另行提供，观察器不会从工具参数、结果或模型内部信息解析订单。首个结果封存该批动作时，宿主还要提供整批已经申请的读取位置，后续结果不再重复提交这批反馈。暂停或拒绝观察不会自动停止宿主自己发出的函数。模型不持有任何可调用订单的函数，也没有执行路径。

## 复用已有宿主

下面片段由已具备两种明确许可的本机宿主调用。source 与 group 是原 Controller 约定的不透明标识。位置读数来自宿主单独批准的回调。实际业务仍需自行管理同意、过期、终态、网络和日志。完整的合成脚本见 [test_sdk.py](test_sdk.py) 和 [test_bundle.py](test_bundle.py)。

~~~python
from neuro_joint.student_teacher_shadow.bundle import attach

local = attach(controller, {"local_sample": "get_order_details"})
permit = local.grant(source, until=expiry, approved=allow_shadow, approve_slots=allow_slots)
observer = local.start(permit, group, trial, agent=agent)
try:
    first = observer.begin(make_view, accepted=approve_input)
    # Use observer.push inside the existing single SDK event loop.
    # The synthetic Runner examples show both grouped and serial traffic.
finally:
    observer.abort()
    local.revoke(permit)
~~~

[规则文件](models.json)仅保留七种已训练来源组合的状态到动作规则，总计 8,611 字节。加载时与[原校准锁](../student_teacher_calibrated/lock.json)的模型摘要核验，再读取其中通过筛选的两个分组。运行时不需要原教师档案，仍需要该仓库的 Python 依赖和校准锁。运行过程中只更新本会话的过去行为特征，冻结规则保持不变。授权、聚合表或观察统计都不能单独保证隐私或真实任务效用。

## 两种重放各自验证了什么

1. 本机实际安装的 openai-agents 0.28.0 使用 Runner 与 ScriptedModel。脚本工具只返回测试常量，未使用远端模型、外部凭证或真实订单。两笔并行、下一笔串行和终态检查通过，第二次调用时拒绝观察也不会改变宿主脚本的完成状态。加载冻结模型的独立测试在并行返回未完成时不提示，完整返回后建议清单位置 2。测试清空环境并禁用追踪，给 DNS 解析和常用 socket 调用设置了测试断言。该断言不能替代操作系统隔离。
2. 旧公开零售模拟档案包含多轮用户消息与助手开场，故使用同一 Endpoint 的多回合结构事件通道。原档案由宿主侧单独投影，再把批准的位置与有界结构交给模型。共 11,125 次不同回调，包括 2,777 条用户消息、5,420 条助手消息和 2,928 次工具返回。额外插入 2,378 次相同最后事件的重试，均返回原建议。285 次并行结果未全部到齐，均隐藏建议。交错投递只检查会话隔离和顺序，不测机器并行吞吐。
3. 每试验一次开场预测，事件后另有 5,420 次预测，其中末轮用户发言后共 396 个位置没有下一条助手动作，不计分。全部可计分位置中，792 次因前缀过短使用固定混合，4,508 次按支持规则回退，120 次切换。共提议 585 笔、完整非空命中 386 次、额外 166 笔、漏读 555 笔，与离线控制相符。23 个模拟许可全部撤回，授权表无活动项，训练记录为零，宿主版本保持不变。见[结果](results.json)。

在仓库的 research/cell_utility 工作目录下可复核。SDK 测试使用装有固定版本依赖的 Python。MINI_TREE 指向已钉住的 τ² 仓库根目录。

~~~bash
TEST_LOCAL_AGENT_TYPES=1 OPENAI_AGENTS_DISABLE_TRACING=1 python3 -B -m unittest discover -s neuro_joint/student_teacher_shadow -t .
python3 -B -m neuro_joint.student_teacher_shadow.export "$MINI_TREE" | cmp - neuro_joint/student_teacher_shadow/models.json
python3 -B -m neuro_joint.student_teacher_shadow.replay "$MINI_TREE" | cmp - neuro_joint/student_teacher_shadow/results.json
~~~

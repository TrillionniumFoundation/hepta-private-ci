# 在一次有工具调用的 Runner 中学习两个视图

[预案](TOOL_PLAN.md) · [接入方法](tools.py) · [合成故障](test_tools.py) · [真实 SDK 离线用例](test_tools_sdk.py) · [历史覆盖](shapes.json)

主程序保留工具的调用权、确认权和回复的展示权。宿主在明确获准后执行受限的[结构事件观察](../adapter/LIVE.md)。使用与结构控制器对应的本地 Answers 实例，按同一来源单独授权可见回复。以下是宿主内的调用片段。source 是登记时的随机串。stream 是逐项接收完受支持事件的 VisibleRun。run 是运行结果。displayed 是延迟取得已获准展示文本的无副作用函数。

~~~python
from host.replies import Answers, LEARN_ANSWER
from host.replies.tools import answer_source, finish

answers = Answers()  # 每个可信工作区在登记时只创建一次
key = answer_source(source)
permit = answers.grant(key, LEARN_ANSWER, approved=can_train_text, ttl_seconds=300)
receipt = finish(stream, lambda: run, answers, displayed,
                 structure_approved=allow_structure, answer_approved=allow_this_text,
                 success=host_accepted_result, learn=permit)
~~~

若只允许结构，沿用原来的 stream.finish，无需生成任何文本许可。独立的 SCORE_ANSWER 许可才允许查看更新前分数。学习和查询必须分别获得当前内容的授权。宿主需保证结构核对期间至读取终稿时事件对象稳定。持久结构和短期文字是两个存储。需要全部撤回时分别调用 answers.withdraw(key) 和 controller.withdraw(source)，核对各自完成结果。一个工作区不要混用多个控制器。正文及其片段计数不得对外发布。

## 返回结果与中断

先让结构控制器核对轮次、参与者、配对、版本与权限。只有本次刚成功提交结构的数据才可能进入回答观察器。两类标识都取自已核对的结构运行。正文读取要求 SDK 0.28.0，终态消息、最后一轮、最终输出和展示文字必须相符。无权、拒绝、重复或只读的结构操作不会触发正文读取。结构阶段失败会传播原异常。正文分支在独立许可检查后才触发延迟读取。

| answer 状态 | 含义 |
|---|---|
| learned | 新增一次本地回复计数 |
| observed | 有权读取预更新分数，未写入 |
| skipped | 结构端未新学习或没有逐次正文批准 |
| withheld | 权限或终态等显式检查拒绝 |
| unknown | 保存结构后发生其他异常，无法确认正文状态，不返回原异常内容 |

持久化的结构记录不会因正文失败回滚。若进程在两次写入之间退出，或者退出后丢失短期表，重试会遇到结构重复，不能凭历史记录补读正文。该取舍允许丢失一次学习。它无法保证跨存储的原子更新或消息必达。

[第一次真实 SDK 测试](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/51639670518/job/159618948802)在 cfc1e921 上通过 21 项，含单条回复权限隔离。[联动验证](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/51644219927/job/159634087263)在 c09d4704 上通过 32 项。实际 Runner 使用离线脚本和两个本地函数调用。既检查一次写入两个视图，又检查纯结构许可。合成测试另查取消、时钟过期、恢复、拒绝、重放与磁盘夹具。两次作业覆盖有重叠。

## 历史材料能说明多少

[程序](shapes.py)只计公开历史中用户发言到下一次用户发言之间的角色结构。六份历史合计 1,968 次模拟，对应 164 个任务，多位助手和多次重复。没有一份完整模拟按原样就是受支持的单一 SDK 运行。下表是按角色结构筛出的候选段数，不意味着真实 SDK 版本、授权、身份或任务结果满足。每次成功的模拟内也可以含失败或不应学习的步骤。

| 原模拟 | 次数 | 含至少一段带工具候选 | 带工具候选段 | 普通单条候选段 |
|---|---:|---:|---:|---:|
| 成功 | 1,353 | 1,125 | 2,914 | 3,498 |
| 其他 | 615 | 485 | 1,301 | 1,586 |

本统计覆盖所有来源与拆分。它未用于训练或重新定义上一轮的成功训练投影。普通历史输出不能直接被当成已获许可的新 SDK 事件。

~~~bash
python3 -B -m host.replies.shapes "$TAU" | cmp - host/replies/shapes.json
python3 -B -m unittest discover -s host/replies -t .
~~~

# 显式授权的本机可见回复学习

[预案](PLAN.md) · [内存观察器](memory.py) · [可选 SDK 适配](terminal.py) · [回放](replay.py) · [结果](results.json)

只在同一个可信进程、同一获准共享的本地工作区中运行。旧的[结构事件入口](../adapter/LIVE.md)无权读取正文。宿主须独立核实来源、用途、展示内容、任务完成、用户接受与训练权利。每次只交付一条已批准的助手文本。没有自动发现会话的服务，也不收集私有推理、工具参数、用户输入或工具返回值。普通文本可能含敏感信息，宿主必须先筛除。这里对公开模拟资料使用模拟授权。

~~~python
from secrets import token_bytes
from host.replies import Answers, LEARN_ANSWER, SCORE_ANSWER

host = Answers()
source = token_bytes(32)
event = token_bytes(32)  # 保存到同一个内存事件中，重试复用
write = host.grant(source, LEARN_ANSWER, ttl_seconds=300, approved=True)
read = host.grant(source, SCORE_ANSWER, ttl_seconds=60, approved=True)
receipt = host.observe(source, event, lambda: "Approved synthetic example.",
                       learn=write, score=read, accepted=True, success=True)
assert receipt.outcome == "learned"
host.withdraw(source)
~~~

授权对象仅在本实例内有效。一次提交只给 learn 时不反馈分数，只给 score 时不学习。打分权限意味着可以查询当前整个模型，不能在未经同意的主体间复用实例。可选的 terminal.final_answer 只接收 SDK 0.28.0 单个已完成普通消息的窄路径，经宿主明确调用。多项输出、注释和有中断的轨迹均拒绝。这与公开档案回放是两种不同的输入。SDK 离线测试见 [test_sdk.py](test_sdk.py)。

## 更新与撤回的边界

* 先验证授权和事件，再调用延迟读取函数。上限 16,384 个 UTF-8 字节。写入前按原快照计算全句平均负对数似然。持锁核对版本与授权，在最终检查点采样取消标志，随后更新。调用方要保留稳定的随机事件标识。事件重放保护只覆盖本进程生命周期内已写入的标识。
* 每个字节和结束符对每个后缀阶数恰好贡献一次目标和一次分母。将相同五阶转移按整数累加，再按位截断降阶，与每个符号先截断再计数相等。各来源分别保存计数，预测时才求和。删去某来源后，所有阶的计数都等于从未加入它的重建。该结论仅对这些计数及其确定性预测成立。由此另训的网络须另行重建。
* 权限撤回或过期会移除对应学习表。过期清理只在再次调用时触发。最后一次检查后的取消不会回滚已提交事件。撤回还保留事件去重标记。内存占用随不同上下文和事件增加。局部计数可以还原文字片段，不应上传。无崩溃恢复、可信隔离、物理擦除或已释放信息撤回保证。

## 同一公开训练投影两次回放

[两种教师](../../generation/teachers/README.md)的 631 次成功模拟共写入 4,176 条回复。每个领域先写 GPT‑4.1 后写 Claude。完整整数表分别与独立离线重建逐项比对，再撤去前者并和只用后者的模型比较。评分用已训练的回复检查实现等价性，不用于估计泛化。

| 领域 | 回复 | 含结束符目标 | 撤回后剩余 | 全量及撤回后最大分差 | 每条写入 p50 / p95 毫秒 | 撤回毫秒 |
|---|---:|---:|---:|---:|---:|---:|
| 航空 | 823 | 357,608 | 196,286 | 2.22e−15 | 3.02 / 7.18 | 5.17 |
| 零售 | 3,353 | 1,395,388 | 824,288 | 3.33e−15 | 2.68 / 6.85 | 8.54 |

同一事件八线程同时通过第一次检查，只有一次提交成功，其余七次重试均被拒绝。八个不同事件同步竞争仍仅一次提交成功，按原事件标识依次重试后总量从 6 达到 48。此处为乐观并发控制，不保证公平或持续写入下的进展。两次回放除计时之外的记录相同。计时为共享 CPU 上的单次观测，包含随机事件标识分配和本地解码。

~~~bash
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python3 -B -m host.replies.replay "$TAU"
python3 -B -m unittest discover -s host/replies -t .
~~~

# 0.30.0 单流接入与可撤回影子提示

采用 [预案](PLAN.md) 固定的 openai-agents 0.30.0 和 openai 3.76.1，保留 [原入口](../adapter/LIVE.md) 对 0.28.0 的限制。新入口在宿主唯一一次 `Runner.run_streamed` 的消费循环中工作，不要求替换模型、发出新请求或安装全局回调。每次须明确选择同意观察，默认只返回本地影子标签。学习需另选用途。这里只验合成模型和纯内存工具，未接入外部 Agent 或用户。

## 复验结果

程序版本 918228326a53b39c3f893a7f08b82419a995c7d1。在两个独立临时目录执行 [同一实验](trial.py)，除时间外各项相同。[聚合表](results.json) 内各项取单轮分母，另列两次计时。每轮 10 次真实 Runner、26 个脚本模型轮、28 次本机合成函数开始且 28 次完成。10 次运行均由两个首轮协程互相等待，证明有实际重叠。全程禁追踪和模型外发。宿主自己逐项核算本次输出，接收端只核验结构。

|单轮条件|本地决定|实际作用|
|---|---|---|
|许可教学|learned|同一示范写入 3 个动作位置的统计量|
|同组同试次重跑|duplicate|仍有 3 次函数执行，模型统计和版本不变|
|同结构影子|observed|3 个提示全部与随后动作相符|
|换掉首个工具|observed|3 个提示只对 1 个，含首项错误|
|拒绝第二项、拒绝终态、停止观察|denied、denied、stopped|三次宿主均完成，统计不变|
|立即取消、回合后取消|均 cancelled|分别取到 2、4 个高层事件，均无提交|
|第二项前撤回此来源|denied|两种许可均失效，动作统计归零，保留 1 条历史去重占位|

同结构和变更首项都用手写合成任务。动作只描述下一回合首个方法或回复，预测并不覆盖整个并行列表。统计复用旧本地模型，没有更新 SDK 模型参数。提示不会回填模型或触发工具。提示相对于宿主已交付的事件前缀计分，未验证其物理时间早于 SDK 后台生成下一动作。一次同构复现和一个反例都不能估计陌生任务效用。

两次取消均在两个协程到齐后发起，排空后 `is_complete` 都为真，两个合成函数也都已完成。调度改变时立即取消可有不同完成数。应显式记录取消并停观察，仍由宿主排空流。不能仅凭完成位判定可教学，取消也不能保证工具没有执行。除了宿主必填的许可、排空、成功及未取消证明，新检查还要求 `checkpoint_reason` 为空且固定版本的私有字段 `_cancel_mode` 为 `none`。再由原接收器核对无中断、同一 Agent、逐项和逐回合清单。换版本需重新核对私有字段和事件形状。

## 分批代价

一次完整影子运行产生 7 个高层事件。对 6 个可能切点枚举全部 64 种分批，按影子和相同教学单元的重复投递各做一次。此处复用已批准的合成结构，按前缀回放，不再调用 Runner。对比逐事件路径，影子都通过终态核对，重复学习均返回 duplicate，统计、版本和去重数不变。

* 每一用途有 64 个首包和 6 × 32 个后续包。每个后续包向前重叠一项，每包原样再发一次。共 2 × 2 × (64 + 192) = 1024 包，2 × 2 × (64 × 7 + 192) = 2560 项。按各自流计首次收到 896 项，其余 1664 项只复核，不重复喂入模型。
* 影子只有起始、收齐首轮输出后的第 4 项、收齐次轮输出后的第 6 项三个位置。两个内部位置落在批末各 32 次，实际提示 64 + 32 + 32 = 128。逐事件可有 192 个位置，合并少了 64 个按事件前缀仍可提示的位置。回放枚举查的是交付逻辑，不能将其计为新用户或新的事前命中。
* 两次完整实验墙时 1.015928、1.008883 秒，进程 CPU 1.008050、0.983686 秒。计时包含创建本地库、运行、投递穷举、撤回和检查，止于生成指标前。排除发行物准备、预导入、临时目录清理和回归测试。不能由这个总时间估算生产环境单次观察的额外开销。

## 嵌入宿主已有的流循环

使用 [observer.py](observer.py) 的 attach。宿主应在明确收到本机、该次、该用途许可后，在自己控制的临时或本地私有目录创建 Controller，配置 Endpoint 只接受自己的工具映射，关闭词项线索，用 Endpoint.grant 登记有期限的 SHADOW。下面是合成宿主的调用方式。变量 `approve`、`host_verified` 等由宿主实现，不能由模型声称。流的唯一消费循环、取消和终态核验都留在宿主。已有程序应在自己的循环里加分支，不能对同一流另起第二个迭代器。

```python
from host.stream30.observer import attach

watch, hint = attach(endpoint, agent, source, group,
                     grant=shadow, input_approved=approved_input)
try:
    # One batch at a time. Each supplier returns exactly one accepted RunItemStreamEvent.
    for origin, first, selected in approved_batches:
        packet = tuple((approve(item), lambda x=item: x) for item in selected)
        hint = watch.deliver(origin, first, packet)
        # Local comparison at the batch boundary only. Do not feed the hint to a tool.
    receipt = watch.finish(lambda: run, drained=exhausted, cancelled=host_cancelled,
                           terminal_approved=approved_end, success=host_verified)
finally:
    watch.stop()
```

* 已有宿主应先取得本次观察同意。批准前不读取承载事件的惰性函数。由宿主只给出获准的单一 Agent，运行中遇到换人、拒绝或不支持的高层事件时终止观察。低层增量不进入本接口。此处的 `approved_batches` 仅代表宿主连续交付的层次，实际异步范例在 [trial.py](trial.py) 的 Study.one。宿主处理 SDK 流中断和异常，适配器异常只应中止观察。它不会接管原有的工具执行。
* 选择教学需另获批准，以 LEARN 票据和 `teach=True` 单独发起。默认不学习。用户同意的工具表不得在途中变动。每个组与试次应按原 Controller 的规则保持稳定，仅在同一次有效许可、相同组和试次且结构指纹一致时，重复教学才返回 duplicate。重发事件包本身不会调用工具。宿主若实际再次运行整个任务，工具仍会再执行。恢复已完成任务不需要也不应为了去重而重新启动工具。
* 宿主在首次准备包时从原观察对象取得 `watch.identity`，后续重试保留该 `origin`，不得换成目标流的标识。位置 `first` 是本次流第一个待递送高层事件的零基序号。每批 1 至 16 个元素，全程至多 510 项。同一次宿主对象内允许完全重试及与已收前缀重合，不接受缺口和结构冲突。重复送达时再次检查当下许可，即使上次收到亦可拒绝。原始参数、返回正文或输入改变但投影相同，适配器无法辨别。宿主必须核验实际运行和业务成功，不能把结构相同当作内容相同或授权相同。
* 每次批准的能力仅限该次本机结构观察。提示是没有参数和执行方法的标签。已交给宿主的提示、外部模型和 SDK 生命周期不受本机撤回追溯管理。此接口没有跨进程排他消费、重启后重发缓存或中途迁移，不能声称提供端到端业务恰好一次。

## 离线复现

在 `research/cell_utility` 根目录使用已有隔离解释器，Python 3.12.3、NumPy 2.3.5，依赖版本见 [预案](PLAN.md)。实测只将官方校验通过的 wheel 解压到一次性目录，将其置于解释器搜索路径首位，未改旧版安装。下列命令中的 `PY` 是解释器绝对路径，`LIB30` 是已核对并解压的 0.30.0 临时目录。固定源码依据见 [流文档](https://openai.github.io/openai-agents-python/streaming/) 和 [v0.30.0 result.py](https://github.com/openai/openai-agents-python/blob/v0.30.0/src/agents/result.py)。

```sh
env -i PATH=/usr/bin:/bin LC_ALL=C.UTF-8 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 \
  OPENAI_AGENTS_DISABLE_TRACING=1 OPENAI_AGENTS_DONT_LOG_MODEL_DATA=1 \
  OPENAI_AGENTS_DONT_LOG_TOOL_DATA=1 TEST_AGENT_STREAM30=1 \
  "$PY" -IB - "$LIB30" "$PWD" <<'PY'
import runpy, sys, unittest
sys.path[:0] = sys.argv[1:3]
runpy.run_module("host.stream30.trial", run_name="__main__")
suite = unittest.TestLoader().loadTestsFromNames(
    ["host.stream30.test_batches", "host.stream30.test_sdk30"])
r = unittest.TextTestRunner(verbosity=2).run(suite)
assert r.wasSuccessful() and r.testsRun == 7 and not r.skipped
PY
```

实测主实验和回归分别用新解释器。上述合并命令会在 SDK 测试里再运行一次矩阵。SDK 测试需显式选择，默认不启动。另可用不带 SDK 的研究环境运行 `python -B -m unittest host.stream30.test_results`，仅复核已发布数字的关系。原入口在新版进程按设计拒绝一次，另一个不加临时目录的 0.28.0 解释器复验以下 13 项，均通过且无跳过。

```sh
env -i PATH=/usr/bin:/bin LC_ALL=C.UTF-8 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 \
  OPENAI_AGENTS_DISABLE_TRACING=1 OPENAI_AGENTS_DONT_LOG_MODEL_DATA=1 \
  OPENAI_AGENTS_DONT_LOG_TOOL_DATA=1 TEST_LOCAL_AGENT_TYPES=1 \
  "$PY" -IB - "$PWD" <<'PY'
import sys, unittest
sys.path.insert(0, sys.argv[1])
suite = unittest.TestLoader().loadTestsFromNames([
    "host.adapter.test_adapter.AdapterTests.test_installed_sdk_types",
    "host.adapter.test_offline_runner", "host.adapter.test_live",
    "host.adapter.test_live_sdk", "host.test_ties"])
r = unittest.TextTestRunner(verbosity=2).run(suite)
assert r.wasSuccessful() and r.testsRun == 13 and not r.skipped
PY
```

SDK 测试禁用追踪并检查常见联网接口没有调用。这只约束本次合成进程。原始脚本、事件、函数参数、返回值和批准核实都由宿主持有。检查本地库不含选定的合成标记，也未将单项数据写入结果。撤回是本地统计停用与重算，无权清除宿主另存的输出或保证介质擦除。

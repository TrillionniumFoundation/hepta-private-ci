# 355 前向调用前的票据预留与持久回读

以下步骤重组并校验压缩包。原始说明附后。

~~~sh
sha256sum -c SHA256SUMS
cat part*.b64 | base64 -d > forward355.zip
echo "fb49951adcd40968ab60ba0d0eebdf9281b28c2be4956a4e1bdb109aca592501  forward355.zip" | sha256sum -c -
~~~

# 可选前向调用观测与持久预算回读

## 范围

[已实现] forward355.patch 只在 experiments/multimodal_output_portfolio/ 中新增 forward_meter.py 和 test_forward_meter.py。固定基准为 a8119162d689c9b5ee950ff85bad29226a501c78。未更改任一历史资格文件、模型、生产入口或预算策略。只有调用方显式创建 ForwardMeter 才收集新记录。

[已验证] 独立临时目录采用原 controller.py、budget_types.py 和 shared_budget.py 的固定字节。原逻辑控制器、InstrumentedFast 和 SQLite BudgetOwner 实际执行。两个 Python 模式各 14 项功能测试通过，附加三次派发、三个独立票据及关闭重开后的结果摘要一致。Git 增量只在含三个依赖的独立目录执行过 apply --check，完整仓库树未检出或修改。

[理论可行] 受控调用方可按后续冻结的模型身份和资源约定，将已准入操作的预留与同期调用记录并排保留。四轴实测需另有可信传感器与单位定义。

[未解决 / 纯概念] 本轮使用标准库计数桩，测试解释器没有 PyTorch。张量接口使用仅形状、类型和控制标记的测试替身。没有模型、真实推理、训练、数值结果对照、私有任务、跨机构见证或生产采用。不能将本次票据补到旧 Colab 记录，也没有把逻辑整数当成 MAC、实际调用成本、时间、能耗或字节。

## 行为和接入

1. 使用已有 fast 和 memory_factory 两个可调用对象创建一个新的、按顺序工作的 ForwardMeter。模型和控制状态由调用方持有。实现不改全局方法或既有控制器。默认不关联 owner。未给出的来源类别为 unknown，来源摘要为 null。Source 标签和可选摘要均由调用方声明，不是第三方见证。
2. 需要关联准入时，同时传入原 owner 和 Binding。现有调用方在自己的授权范围内先按已冻结的真实公式调用原生 admit。新侧路仅支持一张已准入票据对应一次 BASE 或 MEMORY 派发，票据动作须与派发逐字相同。其他协议需另行定义。缺少 owner 的模式不会接受票据。
3. 调用 step(tokens, action, state, ticket=ticket)。关联模式在进入控制器前只读一次 inspect，核对原生票据、绑定、动作、pending 和前沿。未匹配时不会触发调用。对同一观察器的一次派发尝试只记录一次票据标识。此检查不是新的操作许可，也不提供跨进程去重。调用端必须保持同一操作的独占控制，不能把本地读到的 pending 快照视为新的租约。
4. 原控制器在每一计费阶段前执行自己的扣账。前向包装器于实际进入时读取输入个数与余额，按顺序记下 baseline、optional_init、optional_forward。构造没有直接输入张量，input_count 为 null。每条派发上只保留一份预留，调用条目按所在派发关联，不重复汇总预留。返回标记说明可调用对象是否返回。返回后缓存校验仍可能失败，逻辑结果与调用返回是分开的。
5. 调用方在成功或异常后用 receipts() 取独立副本。记录不含输入内容、模型值、缓存、错误正文或原始操作名。逻辑预检拒绝时没有新逻辑事件，不会把上一次的事件带过来。基线异常按原义抛回，记忆分支回退仍按原义返回基线。observer 从不调用 admit、complete、restore，不退款、不重派发。由原调用方自行完成其本来就需要的结算和状态保存。
6. check_owner(receipt, owner, ticket, binding) 在同一或重新打开的 owner 上核对绑定与票据后，分别返回 owner 终态、原有结果摘要和本条观测摘要。原接口的结果摘要可以代表完整状态，通常不能假定等于观测摘要。样例显式把测试观测选为其结果对象，因此才比较两者。调用方必须自行保管并核对原状态。

使用库时可按以下方式在已有获准的本地动作内插入。这里不获取票据、不选择结算状态，也不为调用方构造资源公式。

```python
from experiments.multimodal_output_portfolio.forward_meter import ForwardMeter, check_owner

meter = ForwardMeter(fast, memory_factory, owner=owner, binding=binding)
try:
    result, event = meter.step(tokens, action, state, ticket=ticket)
finally:
    observations = meter.receipts()
```

观测记录在本进程内存保留。receipts 返回快照，无自动落盘，不携带权威状态。调用方需要另行保存脱敏输出。仅对新控制器、新会话和受控短流程设计。原生模块直接使用仓库原本依赖的 PyTorch，封装器没有引入替身。专用 replay.py 在一次性解释器中临时提供有限的 torch 接口，只用于非数值单测。

## 原生操作及逻辑扣费的对照

本地样例从 4 个位置、25 个逻辑单位开始。三张 SQLite 票据按测试专用合同各预留一次 events，预留不按调用分拆。该合同明确不运行模型，输出没有真实业务交付。历史四轴实耗仍不可知。每一条 observed_cost 的四个字段都是 null。

| 动作 | 真实进入的计数桩 | 每次调用进入时的逻辑余额 | 逻辑扣费 | 调用方结算后重读 |
|---|---|---|---:|---|
| MEMORY，2 个输入 | 基线、构造、可选前向 | 17、14、10 | 15 | succeeded |
| BASE，1 个输入 | 基线 | 6 | 4 | succeeded |
| MEMORY，1 个输入 | 基线抛出，未进入可选前向 | 2 | 4 | failed |

三次执行结束时调用方未显式结算前均仍为 pending。最终余额为 2。已扣的基线费在失败后保留。额外测试覆盖构造异常、可选前向异常、前向已返回但缓存不合格、额度不足、基线终止后的再次请求、动作不匹配、已预留但未通过逻辑预检、冷启动后再次使用、外部票据处置及返回对象身份不变等。

## 离线复核

在解压目录运行。可将 TMPDIR 指向专用临时目录。每次都创建新 SQLite 和局部模块，不会访问既有数据库。pinned.zb64 是三个固定依赖的 UTF-8 文本字典，经 JSON、zlib、Base64 编码。verified.json 保存逐文件 Git blob、SHA-256、长度及脱敏样例。提交者只需应用 forward355.patch 两项新增文件。其余是可独立保存的私有证据。

```sh
sha256sum -c SHA256SUMS
python3 -IB replay.py | cmp - verified.json
python3 -IBO replay.py | cmp - verified.json
```

在配置了项目依赖的原生仓库中可另选以下命令验证真实张量接口。测试仅用零张量和计数器，不接入模型。本轮未执行该入口。

```sh
python3 -m unittest experiments.multimodal_output_portfolio.test_forward_meter
```

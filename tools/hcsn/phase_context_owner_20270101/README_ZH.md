# 显式 context 的 phase consumer adapter

本目录实现进程内状态 owner，实际调用既有 `phase_type_stem_20270101/model.py` 的不可变 F32 模型。调用者显式提供 context；模型观测、law 标签与历史来源不决定路由。它是 Python 适配器，未宣称 Rust HeptaCell 原生接入或耐久分布式 owner。

## 核心用法

```python
from context_owner import ContextBinding, PhaseContextOwner, digest

# phase_module 是调用者已核验的原消费者模块；raw 是规范模型 JSON 字节。
binding = ContextBinding(
    context_id="caller_context",
    artifact_sha256=digest(raw),
    model_id=phase_module.Model.loads(raw).identity,
    runtime_id=phase_module.RUNTIME_ID,
    initial_epoch=1,
)
owner = PhaseContextOwner(phase_module, "owner_run_001", [(binding, raw)])
token = owner.open_stream("caller_context", "stream_001",
    expected_artifact_sha256=binding.artifact_sha256, epoch=1)
receipt = owner.observe(token, 1, "coarse", 0.1, operation_id="observation_001")
prediction = owner.forecast(receipt.token, 0.2)
```

工件 SHA256、权重 identity 与消费者 runtime 必须全部相符。token 绑定 owner、完整 registry、context、工件、runtime、epoch、stream、revision 与有作用域的 checkpoint digest。不要把另一模型的后验传给当前模型；换权重须 initial 后重放。没有外部 checkpoint 导入接口。

相同 operation_id 的完全相同重试返回已存回执，不能重复推进状态。若后续操作已经推进，旧回执 token 仍是旧 revision，不能用于另一个新操作。显式 epoch 增加会丢弃该 context 的旧流，另一个 context 保持不变。

registry 与 token 核对提供宿主内一致性约束。宿主仍须负责调用者权限、owner 命名唯一性和资源管理；本实现只使用进程内锁，没有网络共识、持久 journal 或跨进程恢复保证。

## 已冻结的机械重放

`freeze_context_inputs.py` 对已有研究输入核验 SHA256，各取三个分组的前两条，输出不含来源/law/终标签的窄输入。`verify_context_owner.py` 在每个 context 都重放同一历史并与直接原模型比对；`context_contract_checks.py` 验证错绑定、stale、retry 和 epoch 行为。

本次 28 项通过。12 段旧历史在两个显式 context 中重放，owner 分支执行 24 次 initial、568 次成功 observe、24 次 forecast；直接参考分支再执行同样数量，所以主重放总计 48 次 initial、1136 次成功 observe、48 次 forecast。另行契约检查执行 4 次 owner initial、1 次直接 initial、3 次 observe 尝试（其中 1 次成功、2 次非法输入被拒绝）及 1 次无新增模型调用的精确重试。evidence、模型 checkpoint 与 forecast 概率字节均一致。父与候选字节未变，原单 context `NoUpdate` 未变。新增独立任务样本为 0，机械重放不产生新的任务质量结论。

固定协议、原始结果与原生接入缺口见对应研究归档的 `CONTEXT_ADAPTER_DESIGN_ZH.md`、`frozen_v1/SOURCE_FREEZE.json` 和 `results_v1/CONTEXT_RESULT.json`。

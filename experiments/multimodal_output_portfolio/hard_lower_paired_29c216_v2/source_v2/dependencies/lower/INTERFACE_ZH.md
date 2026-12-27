# 最小实现差分与审阅定位

## 保持原字的旧链

原source root：`four_modal_training_20261227/recovery_source_v2r2/source`。

原实际joint闭包：`supervised_joint_once_20261227_9325/frozen_source`；原独立Direct：`supervised_direct_once_20261227_9325/frozen_source`。本包没有覆盖这三个目录。具体SHA、长度与完整依赖manifest原件pin在DEPENDENCIES.json。

|位置|已有语义|新片最小接线|
|---|---|---|
|joint `run_supervised_once.py` 的 `frozen_alignment.build_bindings`/`SmoothTerminal`构造|4槽DP标签、SSE/normalized softmin|改在新outer调用 `lower_binding.build_bindings`，用返回的LowerBinding和`LowerTerminal`构造新definition；原baseline release门照旧|
|joint `mm4_live_reverse._terminal`|完整return已保留再检查kind/value/4bar|本源不改它；ordinary时使用已有locally smooth ABI，boundary返回不被接受的新kind|
|joint `mm4_live_reverse.forward/pullback`|新鲜8C0、完整value+policy+context路径、每行4native VJP|本源不改；`lower_live_port.joint_one_step`直接调用|
|原 `once_support.directions_from_bars` 与 `modal_proposals.propose`|每块linf归一、一次1/16、±4/drive±16|本源直接调用，保留全部raw/projected返回、拒绝全零方向|
|Direct `direct_target_cache.load_exports`|原joint目标/terminal export的严格来源准入|保留以证明旧目标来源；新lower定义是另一个文件/identity，不声称与旧SSE定义相同|
|Direct baseline `direct.run`|128payload封口后cache reuse、完整old评分|保持原入口；此后调用`admit_direct_export`把joint冻结lower定义与这个已返回target逐项核对|
|Direct `direct_live.forward/pullback`|fixedmask15；逐row减static fee再context；8块reverse|不改；新lower terminal满足原ordinary ABI|
|本片 `require_same_preferences`|旧权重不充分|实际native before/after coefficient/weight/increment/current-fee原字必须核同，才报告固定效用|

**不能机械替换旧terminal一行就启动旧outer。** 旧终端FD矩阵、capture预算、target export terminal identity、结果schema、source MF和normal key均指向旧SSE目标。新终端增加inner durable returns，text绑定覆盖全部missing，Direct定义admission顺序也变。旧outer源码保持；未来只在独立profile重封这些包装门。这里提供具体callable接口，未伪造完整新outer的正式运行权限。

## 调用形状

在已经完整准入且有当前baseline返回的正常进程中：

```python
binding_return = lower_binding.build_bindings(
    baseline, public_binding_sha256=PUBLIC_BINDING_SHA256,
    retain=store.snapshot)
bindings = tuple(LowerBinding(**b).validate()
                 for b in binding_return["bindings"])
terminal = LowerTerminal(new_source_mf, CODEC_PINS, bindings,
                         store.snapshot).validate()
# 先完整保存 terminal.definition/identity，不能在after再建标签。
joint_update = lower_live_port.joint_one_step(
    base, owner, control, baseline["rows"], fees, native_adapter, terminal,
    kernel_identity=KERNEL_ID, proposal_source_sha256=new_source_mf,
    retain=store.live)
```

`store.snapshot/live`必须是真正durable的原typed回调，不允许stub的`{"durable":True}`。LowerTerminal内部先保存5个数学返回；原full forward又保存complete provider return，然后检查ordinary kind。一个局部失败不会被当成已经完成其后的native/VJP。

Direct在它独立baseline封口、旧target cache返回之后，从root固定pin的同一个lower definition构造：

```python
terminal_direct = lower_binding.admit_direct_export(
    fixed_lower_definition,
    expected_definition_identity=fixed_lower_identity,
    expected_source_manifest_sha256=new_source_mf,
    target_return=direct_baseline["target_cache_return"],
    packets=public["packets"], retain=direct_store.snapshot)
direct_update = lower_live_port.direct_one_step(
    base_direct, before_owner_direct, before_control_direct,
    direct_baseline["rows"], fees_direct, terminal_direct,
    kernel_identity=KERNEL_ID, proposal_source_sha256=new_source_mf,
    retain=direct_store.snapshot)
```

这段说明不读取上述文件或运行它；完整source/normal/原件准入是调用前置条件。`admit_direct_export`只消费RAM中已返回值。definition的JSON list→预声明tuple字段恢复是明确投影，不宣称JSON保存了原tuple类型。

## 源码审查的最危险边界

1. `text_geometry`必须拒绝长度/visible/alphabet错配。其顺序不能偷偷在失败后改成DP重对齐。
2. 不能把原4槽T参数扩大为全部missing参数；只有完整output bars扩大监督覆盖。
3. 不能把post-tanh numeric bar再乘一次tanh；原actuator/head承担自己的链。
4. `ordinary_derivative=False`的return可以用于诊断下界，不可进入本版普通VJP。
5. 序列化/round/argmax的导数始终没有被声称；只有证明相关的连续下界梯度。
6. 同一候选hard/lower用同law/fee/coeff才有顺序；不同候选的lower差不是hard差。
7. raw action/context log mass仍按原实现保存。reference证明没有猜context log2词，也没有把raw根差叫纯IEEE误差。
8. 本包不是自然belief估计器。原有限实际图的比较不自动提供现实POMDP状态充分性或泛化。

# 原始 JointGenerator 的共同前向完整入口

这是一个独立新 profile，直接包装冻结 `SampledJointGeneratorV3` 的真实
`encode`、`advance`、`sample` 入口与原四媒体 codec。它将 sampler 资格接到
实际生成器路径，包含 encoder、persistent Hepta 状态、四个输出头、STOP、
本地 emission RNG、PNG/WAV/APNG/text 文件及最终梯度门。没有改写旧模型源码、
旧 checkpoint 或正在执行的研究；也没有把 sampler v2 的私有观察列表替换成
伪造的完整 episode。

`generator_owner.py` 自己拥有线性 episode 与完整路径门。它只复用已经冻结的
v2 公共 `GradientRequest`、`GradientUnavailable`、`tensor_tree_digest` 类型/工具，
以及校验原源码的公开 `Backend`。两个公共源文件由 `COMMON_SOURCE.json` 固定；
原生成器完整 12 文件依赖由 `GENERATOR_SOURCES.json` 固定。

## 先产生真实输出，再决定梯度能否使用

每一阶段先运行明确的 `torch.no_grad()` 原入口，并要求 recorder 将**原返回值
全部张量和 metadata** 保存、读回。这发生在梯度表示执行之前。若此阶段是
最终 emission，原 sampled 四媒体先经过原量化器和实际四文件写出/读回，然后
才尝试梯度表示。输出没有被 surrogate 算术重建。

`GradientRequest.REQUIRE` 触发原入口在相同值、相同显式 core 创新或本地
emission seed 下重放。观测 payload 包括完整 `state.tensors()`，或所有实际
sampled 媒体与 emission RNG 终态。表示值不相等时拒绝梯度资格。完整原始
primal 和完整 gradient representation 另外分别冻结，因两者本来就具有不同的
gradient-only score/diagnostic 字段，不能要求这些字段在两个模式之间相等。
资格程序会把各自完整返回值与原模型相应模式的直接调用逐一比较。

只有精确原文件、函数、异常类型及消息属于登记数值拒绝时，才记录
`gradient_numeric_domain`。其他异常照原样传播并中止 owner。已产生的 primal
不会被删除、替换或重新抽取；梯度失败之后，可继续使用共同 primal 完成已经
声明的动作与真实媒体输出，但整个 episode 仍不能通过最终梯度门。

调用示意：

```python
owner = JointGeneratorOwner(backend, model, public,
                            request=GradientRequest.REQUIRE,
                            recorder=persist_and_read_back_complete_result)
state = owner.encode()
state = owner.advance(state, "shared", innovations=explicit_layer_innovations)
state = owner.advance(state, "stop")
emitted = owner.emit(state, seed=declared_seed, directory=new_bundle_directory)
# 目标由调用者根据完整已登记路径构造；其语义正确性不是本门自动证明的内容。
gradients = owner.checked_gradients(loss, declared_parameter_names)
```

最终门要求整个 episode 已输出、显式请求了梯度、每个阶段均有可用且未改变的
表示，并重新检查源、模型、模型/模块配置、参数和 buffer、参数 requires_grad、
training mode、拥有的 public 输入、动作绑定及预算链、全部 primal/gradient
auxiliary、最终实际媒体文件。之后检查有限 0D loss、显式唯一参数 mask、清空
的 `.grad`，才调用 `autograd.grad(allow_unused=False)` 并检查全部有限梯度。
这个接口返回完整声明 mask 的梯度，没有暗中调用 optimizer。

模型参数 mask 可以是显式子集。资格同时比较原模型全部命名参数，并原样记录
真实 `None`；不能把没有参与这个固定目标的 actor/critic 参数说成已经训练。

## 固定资格与原始证据

`PLAN.json` 固定输入、种子、创新、调用顺序和负控。主 fixture 是宽 32、深 1、
CPU float64、dual/direct、full_public 的原小模型；输入是明确的确定性张量，
没有上传私有 checkpoint 或下载外部数据。主动作是两次 shared、STOP 和 emission。

四种 ambient-grad × explicit-request 组合必须生成相同完整 primal、相同最终
RNG 和相同四文件字节。还比较原入口 no-grad 的所有返回 payload，以及原入口
grad 的全部表示和所有参数导数。固定 smooth probe 使用最终共享/槽状态、
emission pathwise 值、emission log probability 和两个 core log mass；它仅用于
验证接图，**不是递归 NDU 目标，也不是一次学习更新或效果试验**。

direct、owner 和 gate 返回的完整梯度分别写 NPZ，保存参数名、shape、dtype 与
真实 None 模式。每个原结果包含无 pickle 的 NPZ 和可恢复 metadata schema，
逐字节读回后再检查完整树身份。所有原始媒体、异常前缀和已产生结果保留；
原件总预算为 64 MiB。已在云端封存的包后续不改参数或重抽种子来追求通过。

负控覆盖极尾辅助梯度拒绝但四媒体照常交付、最后一步后权重改变、梯度辅助
字段改变、预算替换、public/动作绑定改变、别的 owner 的 state、非有限目标、
实际已交付文件改变。最后一个负控先保留原四文件副本，再写一个合法但不同的
文本输出；这项故意改变单独标记，不覆盖正常输出证据。

执行入口支持绝对路径：

```bash
python run.py --source /frozen/original-package \
  --common /frozen/v2-public-helpers --output /new-output/RESULT.json
```

完整 12+2+6 文件源码包、manifest 与可重建 wrapper 另随 HeptaRuntime 执行记录
入库。不能依赖旧临时目录仍存在。静态编译通过不算 Torch 实验通过；正式云端
原结果回收前，本说明不宣称实际资格成功。

## 结论边界

当原 forward 和持久化成功、模型及输入固定、每个动作只依赖共同已观测历史，
而同一阶段给定相同创新/seed 时，owner 的输出就是该原 forward 输出。梯度
处理在输出后发生且不改值。对有限成功步骤归纳，完整 state/media 路径保持
原 forward law。若前向本身失败，仍属于原部分定义域；本实现没有补造媒体、
吸收失败模型或全定义性证明。

数值资格导致的训练样本选择仍可能偏置梯度。原 v5 的梯度表达式不是由本门
重新推导，更没有被证明等于整个 IEEE 随机程序的导数。最终 loss 是否含全部
NDU 递归项、控制 score、cross-modal coupling、停止项和合法基线仍须训练协议
证明与实验验证；门只检查完整已登记路径和声明梯度 mask 的资格。

当前主 fixture 是静态动作程序，没有调用学习控制器作最优 portfolio choice。
它不能作为 actor/critic 效果、模型语义能力、foundation-scale 训练或新 NDU
收益的证据。将新 owner 接入下一训练 protocol 必须明确 profile，不沿用旧
checkpoint episode 身份或旧 protocol 的结论。

逻辑服务费仍使用原 `ServiceBudget`，两 shared 的主路径消耗 145/190 credits，
保留 45。梯度重放、hash、原件落盘和 codec 读回的真实 CPU/墙钟成本单独测量，
不被这 145 credits 硬界定。如果策略读取实测时间，附加计算会改变控制输入，
因此本固定序列一致性不能直接提升为任意带实测时钟策略的 episode 分布相同。
任意 monkeypatch/hook、绕过 gate 的外部更新、并发更改模型和直接重写 owner
私有字段不属于此固定源码合同。

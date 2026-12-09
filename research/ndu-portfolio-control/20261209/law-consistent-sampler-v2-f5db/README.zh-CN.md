# Hepta 共同前向输出与独立梯度资格 v2

## 已定位的问题及本次实现

固定 numerical-v5 的 `SampledHeptaCore._layer_step` 根据
`torch.is_grad_enabled()` 选择两个程序。`no_grad` 分枝调用
`sample_interval_forward`，允许诊断首达概率饱和，同时可以交付合法的
`(hit, voltage)`。grad 分枝调用 v5 `sample_interval`，在样本已经可计算后
还检查事件 score、存活输运及其数值域。辅助梯度条件可能拒绝原本可返回的输出。

本目录把冻结的 forward-only 程序设为唯一观测前向。每个 interval 或完整
core 步先在明确的 `no_grad` 区域执行，保存并读回真实结果，再使用相同输入、
相同创新尝试原 v5 梯度表示。是否请求梯度由 `GradientRequest` 显式指定。
旧 v5 源、已有权重和历史实验没有被重写。

v1 已作为独立包封存。v2 增加全部两步 core 参数梯度对照，并修复路径末步到
更新门之间的参数身份检查。冻结身份现在还包括 width、depth、mode、boundary、
sampled profile、模块 training 状态和参数 requires_grad；标量输入/创新也
重新核对。非有限的 scalar loss 不能因其导数有限而通过更新门。

## 使用接口

```python
path = CommonPrimal(backend, record_primal)
result = path.core_step(core, x, state, dt=0.5,
                        innovations=owned_innovations,
                        request=GradientRequest.REQUIRE)
value, state, auxiliary = result.for_training()
# 收集整个已登记生成路径和正确目标之后：
gradients = path.checked_gradients(loss, declared_trainable_parameters)
```

`record_primal` 必须保存并读回真实结果；它失败时资格中止。随后只对已冻结
源码中的精确函数、异常类型和完整消息进行登记数值拒绝分类。未知异常原样
传播，不能被归类为一个正常输出或普通缺失梯度。

对 scalar 的 `(hit, voltage, endpoint, conditional bridge probability)`，
或 core 的 `(output, state, innovations)`，两次执行必须逐 bit 相同。
不通过 `primal + surrogate - detach(surrogate)` 重建前向值。不同值只会
使梯度资格失败，已经记录的 primal 不会被覆盖。辅助未重置端点的用途保持
原 v5 的审计范围；它不是新的控制策略输入。

当任一步没有可用梯度时，评价可继续使用 primal 完成原定程序，但整路径
更新仍被拒绝。`optimizer_step` 在所有路径检查、模型/配置检查、有限 scalar
目标和完整有限梯度检查之后，才赋值 `.grad` 并调用 optimizer。输入框架
不能把梯度失败当作零梯度，也不能重抽直到成功。

动作必须只依赖共同 primal 历史。读取“梯度是否可用”后改变控制、停止或
筛除样本，会定义另一项研究。调用者绕过完整路径入口自行更新参数、任意
Python monkeypatch/global hook 或同时修改同一模型，不属于此冻结执行合同。

## 数学性质与实际边界

记共同前向为部分映射 `P(theta, state, innovation)`，原梯度表示为另一部分
映射 `D`。当 `P` 及其持久化成功时，新接口的观测值恒为 `P`。这个值在 `D`
开始前已经写出，`D` 的成功、数值拒绝或逐 bit 不一致都不会更改该值。因此
相同参数、输入与创新下，观测前向不依赖外层 grad 模式和显式梯度请求。

若每个控制动作只依赖共同 primal 历史，参数/配置在路径内固定，每一步使用
相同创新，则对有限成功步骤归纳，整条 recurrent 路径等于原 forward-only
路径。可用的梯度状态已经逐 bit 等于 primal；不可用时评价继续的也是 primal。
本轮资格测试真实两步 32 维 Hepta，不把有限用例说成全参数域数值验证。

这里的相同历史不包含未经匹配的实测墙钟。若控制器读取已耗 CPU/墙钟时间，
训练的附加表示计算会改变这些资源输入，从而可能改变后续动作。必须使用明确
的逻辑时钟对照，或在实际资源状态下另行评价完整策略；本轮 core 一致性
不能直接被提升为所有带实测时钟控制器的完整 episode 分布相同。

更新拒绝也来自程序次序：先核整路径所有观察，再取得完整梯度，最后才触碰
optimizer。任一步失败不能被忽略成一个正常部分梯度步骤。门只核对已登记
观察与更新资格，不替调用者证明最终 NDU loss 已含全部条件 score、正确
基线或递归项。optimizer 自身异常和外部中断仍由调用框架处理。

本模块不证明以下事项：

- 共同 primal 的数值全定义性。其前向拒绝、结构错误和平台错误仍可能中止。
- 原 ideal-law 导数等于有限 IEEE 程序的导数，或在数据依赖拒绝之后仍无偏。
- 通过重新抽样跳过梯度失败能保留原生成分布。它通常造成条件成功选择。
- 辅助梯度失败等同于生成了媒体失败原子。primal 数值失败的吸收接线仍需
  独立 primitive 合同、失败站点及媒体持久化。
- 新模型质量、自然语义能力、训练收敛或 GPU 性能。正常资格的参数更新为零。

梯度重放增加计算：成功训练调用包含一次共同前向和一次表示计算。若新程序
进入资源约束 NDU，实际重放成本需要计入，不能沿用只执行一次的费率结论。

## 固定资格

`BACKEND_SOURCES.json` 绑定七个未改动原文件。`run.py` 固定了全部用例，
包括两种 ambient 模式 × 两种显式请求、六参数 scalar 导数对照、
`Z=-40` 极尾存活和 `mu=100` 概率饱和的旧域差异、未知来源异常、表示值
改变、真实两步 core 状态与所有参数梯度、完整路径拒绝、末步权重改变、
中途 mode 改变、scalar 参数改变和非有限目标拒绝。

完整 core 梯度对照报告每个实际参数块、scalar 总数及真正的 unused 名称。
若 autograd 返回 None，就按原样登记，不把它补造为零数组。固定 smooth probe
用于接图核对，不是训练 NDU 目标或一次学习改进实验。全部已产生 primal
写成 NPZ 并逐数组逐字节读回，保留失败前缀。实际平台、依赖、源码和结果
由运行回执给出，未完成的运行不能记作通过。

```bash
python run.py --source /path/to/frozen_backend --output /new/output/RESULT.json
```

v2 的确切 source hash 与首次执行身份随 `PLAN.json` 和运行产物保存；
v1 的四源 hash 保存在 `V1_SOURCE.json`，历史结果保持原范围。

## 已完成的首次云资格

Kaggle kernel `150800598` 的首次科学执行完成并完整回收。原程序实际执行
16 个固定 case 行、25 次 primal，参数更新为 0。两步真实 core 的 17 个参数块、
8,608 个参数标量在固定 smooth probe 下均有原样 autograd 返回，unused 列表为空，
全部导数逐 bit 相等。最后一步之后参数改变、两步之间 mode 改变、scalar 参数
改变和非有限 scalar loss 均按预期被拒绝。所有 4 种模式组合的共同状态相同。

原 `RESULT.json`、25 份 NPZ 与归档/源码清单均已取回。本地独立读取核对了
332 个 primal 数组和 7 组应相等的结果。完整记录在相邻
`observable-control-f5db/compute/law-profile-v2/`，汇总及 hash 见
`observable-control-f5db/SAMPLER_CLOUD_QUALIFICATION.zh-CN.md`。

导数逐 bit 相等是冻结云程序真实执行的断言；此次未将两侧完整导数数组单独
保留，下载后核对只独立验证保存的 primal 和来源。实际 JointGenerator 后续
资格对此增加完整梯度归档，保持 v2 源文件与这次结论不变。

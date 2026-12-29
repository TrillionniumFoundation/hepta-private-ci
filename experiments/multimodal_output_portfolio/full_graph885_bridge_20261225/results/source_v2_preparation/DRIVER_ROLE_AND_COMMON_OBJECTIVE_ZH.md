# full885 的 QVI 输入执行器与固定状态相关偏好函数

绑定科学源清单 c0717866a4927851fc741f32d57443da53e2be7ef1909dbd9575c26a70c2dfd3 / 执行器 c2bcb9d7d4c208aa45f8795df4b6d9f45f44a9d2c3fe397ebecdb16208c9f848。本文仅作源码身份和数学含义核查，没有导入模块、运行图、计算新目标值或修改源与既定计划。

## 命名与真实接线

九块 885 参数中的 driver_raw 是两种物理控制各 5 维的 held-input 偏移参数，不是 NDU 偏好网络权重。准确范围是“encoder、物理 body/adapter/QVI 输入执行器、actor 与 head 的联合优化，使用同一冻结的状态相关 NDU 偏好函数评价”。不应仅根据 driver 一词把它写成可训练风险偏好参数。

weighted_control_core.forward 第80行生成 offsets[(action, sign)] = OFFSET*tanh(p["driver_raw"][action-1] + sign*DELTA)，随后在第111行左右通过 q.rollout(p["body"], encoded + offset, 16, state=state) 进入真实物理状态转移。weighted_control_adjoint 第90–91行对 driver_raw 的梯度来自 held-input 余切与上述 tanh 导数。因此这一参数块的前向、反向均对应 QVI 执行器。

NDU 的 WEIGHT、BIAS、BASE、SCALE 则是 weighted_implicit_feedback.py 的固定模块常量。HcsnWeightedAdapter.forward 读取完整状态的前八个边界，归一化为 features，调用固定 coefficients_from_features，再用这些系数解固定隐式方程；它不把 p["driver_raw"] 作为偏好权重。fg_parameters.SHAPES 中没有偏好映射的可训练权重。

每个参数快照都经 fg_engine.assess → 同一 weighted_control_objective.evaluate → 同一 HcsnWeightedAdapter.forward → 同一已绑定模块 SHA 的 coefficients_from_features。因此当前代码已有共同的固定偏好函数，不存在每个候选各自学习一套偏好权重后直接比 NDU 的问题。

## 固定函数如何依赖受控状态

令 θ 是 885 个生成与控制参数，h_θ 是真实当前状态，C₀ 是冻结的状态特征到 (rho,cubic,amplitude) 映射。当前目标写作 J(θ;C₀)，各节点的 realized 系数是 C₀(h_θ)。θ 的变化导致状态、输出、动作概率及状态相关系数变化；这不等于改动 C₀ 本身的权重。

全反向必须保留 ∂J/∂C × DC₀(h_θ) × ∂h_θ/∂θ。weighted_control_adjoint 的 preference_state 路径把这项余切加入真实 QVI 状态余切，并与后继四个状态数组的余切合并。固定权重并不意味着状态输入导数应置零；删掉这条链才会改变现有固定目标的总导数。

这与固定的状态相关运行成本随受控状态变化具有相同的控制含义。共同评价要求采用同一函数 C₀，并不要求不同控制产生相同状态或相同数值系数。将 initial driver_raw 固定只会冻结一部分物理执行器，不会“固定偏好权重”；本次不因这个命名误解新增消融或数值调用。

## 适用范围和报告要求

固定的 C₀ 是当前合成协议的一部分。它与真实用户偏好是否一致、这两个已暴露开发上下文能否代表总体、学习到的状态是否具有所需外部语义，均不由数学 VJP 或 CE 硬门证明。外部 CE 门只验证当前明确离线评分合同下相对固定 Emit3 的可行性；不等于样本外、自然多模态或现实效用改善。

本轮可报告同一 C₀ 下的初始/最终 NDU 和外部 CE、各阶段实际更新数、固定费用以及参数变化；同时说明系数函数固定而数值系数随真实状态改变。Phase I 的外部 CE 恢复与 Phase II 的固定状态相关 NDU 改善仍分别报告。不存在已计算的“所有候选强制使用初始节点数值系数”结果，也不需要这种不同目标才能说明当前共同固定函数身份。

本文不改变源 c071/c2bc、43图/36差分/3反向、至多16轮/每轮3真实提案/首次无接受停止、任何阈值或数据合同。没有新实验授权、没有新性能结论。

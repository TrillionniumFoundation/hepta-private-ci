# 将自然 decoder 接到 NDU controller 时的时钟与证据契约

本说明针对本目录已经实现、但尚须真实训练资格的原始文本分支。它解释后续接线所需的可检验条件，不把当前 teacher-forced 文本训练叫作已经完成的动态 output portfolio 优化。

## 四种量须分别记录

| 量 | 在当前文本代码中的来源 | 可直接承担的含义 |
|---|---|---|
| 生成 token 顺序 | 每次 sampled byte 与 recurrent state continuation | 离散输出进程的步数 |
| HCSN 内部持续时间 | `dt_min+(dt_max-dt_min)*sigmoid(time_pre)` | neuron/cell 相位流的内部时间 |
| 硬件 wall time | prefill、train、decode 的实测计时 | 指定环境、指定负载下的一次成本观测 |
| NDU preference time | 尚待外部任务/效用规范定义 | 折现、期限、递归效用的经济/任务时间 |

这四者不能因名字都含 time 就数值等同。内部 dt 改变 cell 状态衰减，却没有消除同一次矩阵乘法、指数或 scan 的计算；同样，logical service budget 不是已经测量的 FLOPs、延迟、能量或并发占用。

若训练同时可缩放内部 dt 和效用的时间单位，却没有固定外部时间/成本定义，优化器可能通过改变计量单位获得表面效用提升。因此应在 controller 比较前固定 preference clock 和成本协议；内部 dt 作为模型参数保留，但不能直接替代硬件资源约束。

## 从真实输入到 controller state

原始文本 x 经过实际 prefix forward 产生每层 `(boundary,ready)`；随后同一 decoder 接续运行。训练和推理资格分别要求：

1. prefix embedding 到初态、初态到未来输出的实际梯度图可核查；共享参数有梯度本身不够。
2. 初态足够长时间地携带任务所需条件信息；短 lag 的非零梯度不证明任意长上下文的语义充分性。
3. checkpoint、完整配置、source version 和 prompt/state/output 身份绑定。更改 dt 范围后，仅加载同一权重文件不足以指定同一个模型。
4. 将未来 token 固定的诊断，与自由采样输出的质量评价分别保存。前者检验条件动力学，后者才包含模型自己的错误反馈。

当前 byte-level encoder 是同一 HCSN 的可训练 embedding 与 prefix prefill，而不是一个声称能理解所有模态的外部 encoder。图像、语音、视频需要各自实际输入路径与可生成媒体的 decoder，不能由四个 head 名称或 feature readout 推出。

## 接线时的最小完整状态

对多个真实输出进程 i，controller 的状态至少包含各 decoder state、已产生且可见的输出摘要/必要历史、剩余真实资源预算、任务期限以及已揭示的环境信息。可以写成

\[
X_t=(S_t^1,\ldots,S_t^m, B_t, D_t, I_t),\qquad
dB_t=-c(X_t,a_t)\,dt.
\]

这里 c 必须来自明确成本模型或实测校准，I_t 只包含当时可观察的信息。若未来任务或偏好在后续才揭示，不能提前传入早期 allocator；本仓动态两阶段实验的 reveal 结构是一个可核查例子，不能自动推广为真实应用的信息过程。

递归效用/代价的 terminal value 与 aggregator 应由固定任务定义或另有独立验证的数据决定。当前真实文本 NLL 是一个预测损失，可以检验 decoder 是否学到序列统计，但不是已校准的用户全局效用，也不衡量图文音视频之间的一致性。

## 各种闭合证据不能互相替代

自然原文与 exact source manifest 关闭的是特定数据版本的接入；端到端训练和独立 reload 关闭的是特定模型的可执行路径；多 lag probe 说明实际条件信息通路；自然测试和任务评价说明指定分布上的质量；controller 的可行预算与独立最优参照说明声明控制问题上的求解质量。

完整四模态 NDU 目标需要这些证据一起成立，并给出模型/离散化/学习/优化误差的适用范围。任何一项单独成功，都不把其他项自动改为 closed。HIA 可以在源语义、数值容差和接口固定后承担 kernel/运行时实现或编译资格，不能替代缺失的数据、decoder、任务效用或最优性证明。

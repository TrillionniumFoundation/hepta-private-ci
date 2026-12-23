# 四模态 adapter 到 Hepta 初态的 Torch 接线

这里实现一个待资格核验的 CPU 一阶自动微分边界。目标是把既有 typed 四模态 adapter 的 16 维输出接到真实 phase，再将全局目标的导数送回 adapter 与 24 个合法 body 参数。当前文件只有候选源码；批量 VJP、Torch 运行资格和自然媒体训练必须分别取得实际结果。

## 实际调用及数值语义

`PhaseInitial` 持有 `bias_0[4]`、`U_1[4,4]`、`bias_1[4]` 三个 Torch 参数；`U_0[4,1]` 恒为零。输入为 CPU F32 或 F64 的 `[N,16]` 张量，`1≤N≤128`，每个坐标在 `[-1,1]`。第一次 encoder 映射为

\[
s_0=-0.2+0.1\operatorname{reshape}(h,N,2,4,2),\qquad
z=(\operatorname{flatten}(s_K)+0.2)/0.1.
\]

forward 把实际输入和 body 值复制成 NumPy F64，调用已经冻结的 `VectorizedPhaseBridge.run`，保存该次完整、不可变轨迹，再把 readout 转回输入的 Torch dtype。它没有经过 digits 的 encoder 或两个输出头。

backward 使用该次实际轨迹和批量 VJP：

\[
\bar s_K=\operatorname{reshape}(\bar z/0.1),\quad
(\bar s_0,\bar\psi)=\operatorname{VJP}(s_{0:K},\bar s_K),\quad
\bar h=0.1\operatorname{flatten}(\bar s_0).
\]

所有样本的共享 body 导数相加；初态导数保留样本轴。返回 Torch 的导数显式转回相应参数 dtype。这里采用普通数值自动微分的 cast 约定，没有求 IEEE 舍入映射或媒体 codec 的数学导数。F32 模式必须先按实际存储精度转换输入和参数，再构造 F64 参考，不能与未经转换的旧 F64 参数混比。

代码保存原 Torch 输入用于版本检查。若在 forward 与 backward 之间原位改写输入或参数，标准版本检查应报错；它不会悄悄用新参数对旧轨迹反传。不可变 NumPy trace 不与 Torch 的可写存储共享字节。

只实现一阶导数，并显式使用 `once_differentiable`。没有 GPU、半精度、自动混合精度、二阶导数或任意物理 profile 支持。`project_body_()` 是用户明确调用的投影更新，forward 内不做隐式投影。

## 接入既有四模态网络的准确位置

原 `NeuralMedia.initial(embedding, mask)` 先独立执行四个 `768→4` adapter，按 mask 组合成 16 维。后继可写为 `phase(h.unsqueeze(0)).squeeze(0)`，然后四个原媒体头读取新的状态。Torch 的自定义 backward 使导数穿过 NumPy phase 边界，回到 adapter 和合法 body。

原四模态 `propose()` 只遍历 `model.weights`；直接把 phase 子模块挂到模型上不会让旧函数自动更新它。新的训练程序必须显式包含 phase 参数、保存其优化器状态与检查点，分别记录固定／可训练 body，并检查实际参数增量。当前文件没有改写旧 proposal 或冒认已发生训练。

这个初始桥接保留原四模态 `advance`。带反馈的 phase 替换还需要 28 维动作／反馈／预算／mask 输入及 136 个仿射参数；本模块没有把该上下文删掉，也没有实现那个新 profile。跨动作持久状态应由另一明确状态接口传递，不能重复把 readout 当作新的有界 encoder 初值。

冻结 E64 bank 来自 `torch.inference_mode()`。用它训练只更新 adapter 及其后的网络，不能更新生成 bank 的预训练 encoder。若要联合更新那个 encoder，必须保留在线 forward 的真实计算图并重新测量模型与激活费用。

## 必须先通过的资格

下一份资格协议在任何执行前固定源码、样本、容差和环境。检查对象包括：F32/F64 的全部输出、16 个初态 cotangent 和24 个共享 body 导数；零步与多步；多样本无交叉依赖；两个 cotangent 的线性性；保存后原位修改的拒绝；明确的一阶范围；以及真实平滑轨迹上的独立方向差分。比较基准使用原 scalar PhaseNetwork，不把自定义 backward 自己的输出再当期望值。

所用候选源码为 [phase_initial.py](phase_initial.py)，物理来源及已执行 forward 资格见 [批量 phase](../ndu_hcsn_vectorized_20261223/README_ZH.md)。全局风险递归如何产生 readout、token 概率和 prior 的 cotangent，见 [NDU 联合生成器梯度](../ndu_continuation_20261223/NDU_GENERATOR_GRADIENT_ZH.md)。

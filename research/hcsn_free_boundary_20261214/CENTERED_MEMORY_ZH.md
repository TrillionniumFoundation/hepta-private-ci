# 固定物理参数推理中的 Risk 居中求值

直接权重构造使用 `epsilon=1e-6`，输出对小 Risk 差值的放大约为
`1/(rho*epsilon)≈1.13e6`。单个算子的绝对误差很小，并不足以保证整网精度。
本轮沿该误差机制做了代数改写和新数据验证。

## 改写

原特征使用 `R(x)-R(0)`。x 很小时，两个约 0.1 的数相减，相消误差可能被读出放大。
令 `M(x)=sum m_n x^n`、`m0=s`，可以直接计算

\[
\Delta R(x)=
\begin{cases}
-(s/M_\infty)\operatorname{expm1}(x),&x\le0,\\
-x(m_1+m_2x+\cdots+m_Nx^{N-1})/M_\infty,&x>0.
\end{cases}
\]

精确算术下它等于原 Risk 差，两侧值为 0、斜率为 `-s/M_infinity`。
正侧直接保留 x 因子，负侧使用 expm1，避免先计算两个接近的非零值再相减。
完整浮点误差界仍需覆盖系数、输入、状态与读出传播。

## 实验合同

`centered_memory.py` 使用已保存的程序化 FP64 checkpoint；FP32 模型是
`.float()` 后的确定性舍入副本，跨 dtype 不能称权重逐位相同。
物理参数固定在原盒中心，physical_q=0；系数由 FP64 prepare 计算，再转为运行 dtype。
递推沿用显式事件量门并直接计算 margin。当前特化省略 log(B/base_boundary)：
在精确同物理基准下该量为零，但没有认证旧完整端到端实现逐位等价。

3 个新数据种子、4 个条件，每个条件测试未居中 FP64、未居中 FP32、居中 FP32，
共 36 次批量对照；每批 512 条序列，包含 96 步、不规则间隔、较大噪声和零 dt 事件。
参照为原 FP64 输入下的居中 FP64 实现。FP32 差值包含输入、权重、系数转换与运算误差，
不是同一量化输入下的纯算术误差。

| 对照 | 对居中 FP64 的最大输出差 | 预设门槛 |
|---|---:|---:|
| 未居中 FP64 | 2.1819752e-10 | 1e-8 |
| 未居中 FP32，负对照 | 0.09704387 | 应超过 3e-6 |
| 居中 FP32 | 2.9454075e-7 | 3e-6 |

三项检查通过，0 次梯度更新。回执键 `fp64_centering_preserves_frozen_network`
实际检查新 evaluate 内两种 Risk 公式，须按上述有限合同理解。
逐种子结果及 source hashes 见 `centered_memory_v1.json`，冻结方案见
`centered_memory_protocol.json`，独立只读审查见 `event_centered_review_v1.json`。

## 范围

没有修改公共 FP64 API 的 dtype gate，也没有测试 FP32 求边界、系数准备、
物理参数训练、固定绝对 V 的链式梯度、移动边界、CUDA FP32 或整数后端。
此前通过低精度 V/B 再反求 margin 的坍缩反例仍成立。
本结果支持在训练到推理转换时携带具名状态和代数化增量，并按读出条件数分配精度；
不能扩展成整个 Hepta Network 的低精度正确性结论。

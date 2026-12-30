# 实际双输入 HCSN 最小包：执行前独立静态核验

**结论：可以按冻结协议进行一次 ROG 有界执行；未发现需要修改源码的硬阻塞。** 这不是预报实验通过。复核只读源、JSON、AST 和哈希，模型调用数为 0。

冻结包为 `research/cell_rsi_continuation_20261229/recurrent_protection_actual_alphabet_v1/`，5 文件、37,524 字节逐字匹配清单。SOURCE_FREEZE_V1.json SHA 为 `86287ced10ca9abde593ae75af506e080d5a21b5bfd99a1015fc0f38089ee931`；runner.py SHA 为 `5c8f6108c3d034788b47fcc7f325c1a3a18e48f7c4702bed4d66bd38b6766d20`。冻结 model.py 的 SHA 为 `3e9df1af745713b8f974836a91a2ef3c7a95ead66229235cc796e9143de1b8e3`。

## 已核对

- 实际创建并调用冻结 `HCSNStem`，单 block、CPU/F64、sequential。输入投影/out 为 I，gate 参数全零，drive/time/bias、rms_eps=7/16、dt_min=1/4、dt_max=1、residual_scale=1 均与协议一致；没有以 expm 或自写模拟器替代实际 forward。
- 初态由实际 a 系数的 steady/equilibrium 构造；每次 forward 都独立 clone 完整 b 和 readiness。NPZ 收集完整两类状态、hidden 和 head；只编辑 head，不修改 body。
- 旧权重 (1/8,−1/4)、bias=1/16 存为 F32；候选由 old_F64+(1/32,−1/32) 再 cast F32，随后实际差分得到 (1/32,−1/32,0)，再无损提升到 F64 执行。两套存储字节及其 SHA 被记录。
- A_u 来自实际 `affine_coefficients` 输出，含 b/readiness 和齐次常数；C_u 保留原输入残差、gate/out 与偏置。参考递推先 `state=A_u@state` 再 `feature=C_u@state`；共同特征矩阵使用 `C_u A_u Q`，没有混淆前/后状态索引。
- 四词 a64、b64、ab、ba，分别由旧/新 head 执行，共 8 次真实 forward、264 tokensteps，另有 2 次直接 affine 系数调用。attempt 与成功计数分开；异常不会把未完成 forward 计为成功。
- parity=2e-12、ba 末端有符号变化<−1e-6、ab 负控、rank/basis 相对阈值1e-12 均在执行前固定，runner 字面量与协议相符。14 个主检查加 source_unchanged 共15；成功要求数量和全部布尔检查同时满足。
- 数值 rank 明确不冒充精确 rank 证明；没有无限时浮点、HIA、任务收益或 production adoption 声明。通常异常被捕获并记录，已收集的数组仍尝试写 NPZ，源前后身份与 manifest 身份复核保留。

## 执行与报告边界

主代理须在外层落实 1 CPU、2 GiB、180 秒及唯一任务身份；线程环境需在导入 NumPy/Torch 前固定为1，runner 会检查该条件。此最小包只运行四个指定词，没有执行此前另行设想的全短词枚举或 d4 正控，不能把那些设想计入结果。

`closure_transition_images≤10` 统计的是构造队列的转移像；后续 feature、invariance residual 矩阵乘和两次 SVD 仍有实际 CPU 成本，不能将该计数说成全部参考线性代数工作。

外部超时、SIGKILL、初期文件访问或最终写入故障不能保证 result.json 已形成。主机原始 lifecycle/stdout/stderr 必须保留，并按实际终态报告，不盲目重新执行。上述边界不要求更改此次冻结源，也不影响按已授权协议执行。

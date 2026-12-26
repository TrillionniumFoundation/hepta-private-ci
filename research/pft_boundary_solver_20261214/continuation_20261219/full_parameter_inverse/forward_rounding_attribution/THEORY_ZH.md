# 固定首末点的前向路径与权重舍入归因

本实验只回答一个已经出现的数值问题：三个固定扰动尺度的旧冻结 Jacobian 纠正各走满 12 个点，实际相对残差未达到原阈值；在首点和第 12 点上，权重 RN32 安装与前向数值路径分别能解释多少观测差异。它不再迭代、不重新计算导数、不选择最好点，也不检验训练或泛化收益。旧实验和全部原始记录保持原样。

## 1. 观测来源与固定点

原完整参数实验结果的 SHA256 为
`ad2d6ba62ba031f6e453c173a59c5c66a91a7ee8adf5100bcb343652cbfb831d`；
旧纠正结果为
`fcb775933a6baaa2a8aa6201c189c5a874f2d4828b541b0d448ccc8169984eb5`，
其 core 为
`84a092c6a7609193b70073b963fed49dedddeacee5a6c98c74b74504948d922e`。
所有历史 logits NPZ、逐参数安装 JSON、父状态、旧 J 块和源文件均按既有记录逐项准入，再在结束时复核。

固定尺度为 0.001、0.01、0.05；每臂只取索引 0 与 11，顺序也预先固定。两条输入来自已经暴露的 adaptation calibration 第 0、1 行，标签为 285、190。输出是这两条上下文最后位置的目标 token 对数概率，同时保存每次完整 50,304 类 logits。目标仍是原 grad 模式父观测加 epsilon，绝不因本轮控制值变化而重新定心。

每个点使用原记录的 `section_z` 与 `dual_coefficients`。检查旧 Gram 乘记录系数与 z 的残差，但不重新解线性系统。原 J 的 76 块覆盖 14,067,712 个参数坐标；这是既有 J 的重用，不是免费导数或新的无 BP 证明。

## 2. 两个分支真正改变了什么

设原父参数词值为 theta0（F32），旧 J 对应的记录系数为 nu。逐块使用原 `block_direction` 的 F64 乘加顺序形成 delta。对每个参数坐标：

- B（`ideal_F64`）：先精确提升 theta0 至 F64，再以 F64 执行加法，得到 thetaB。
- A（`rounded_F32_lifted`）：将同一 thetaB 按原 writer 转成 F32，再把这些 F32 词值精确提升为 F64，得到 thetaA。

因此，B 仍包含 F64 乘法和加法的有限精度；“ideal”只表示省去最后一次 F32 权重存储舍入，不能解释为实数精确安装。A 重建的原 F32 词值必须逐参数匹配旧安装 SHA，组合后的原参数和缓冲状态 SHA 也必须完全匹配历史点。

A/B 使用同一个独立 clone、相同上下文、相同 inference 模式、同一源代码与线程设置。两者的浮点缓冲保持在同一个 promoted parent 状态，所有原模型参数保持原样。在每次安装之后和前向之后，完整参数/缓冲词值再次核对；clone 在 finally 中恢复，且所有原父参数/缓冲、梯度标志、模式和 clone 的直接 tensor 属性均被检查。

**同一 promoted 路径中的 A−B，是这一固定点上权重存储舍入值的干预效应。** 该差可以包含舍入与后续非线性、内部 F32 算子的相互作用，不是一个线性误差上界。

## 3. 精确向量恒等式与解释边界

对一个固定点，记：

- O：旧纠正运行保存的原 F32 输出；
- A、B：本轮同一 promoted 路径的两个输出；
- T：原实验已经固定的目标；
- H0：旧纠正保存的 inference 父输出；
- P0：本轮 promoted clone 的父输出；
- L：按旧 J 与同一 delta 形成的线性预测。

逐分量有以下代数恒等式：

```text
O − T = (B − T) + (A − B) + (O − A)
O − H0 − L = (B − P0 − L) + (A − B) + [(O − A) − (H0 − P0)]
```

报告保存全部有符号向量、各自欧氏范数以及实际 F64 复算的恒等式残差。各项范数不能相加得到左边范数，也不计算“误差占比”来掩盖方向抵消。

B−P0−L 只叫 **promoted ideal change minus old-J prediction**。旧 J 来源于原 F32 grad 路径；本实验既没有计算 promoted 路径的导数，也没有证明旧 J 就是其导数。因此不能将该项称为纯 Taylor 曲率、纯非线性余项或 Hessian 的经验上界。

O−A 比较的是旧 F32 路径与本轮 promoted 路径。A 的参数数值虽精确等于旧 F32 安装值，但参数 dtype、浮点缓冲 dtype、部分算子输入 dtype 和执行时刻不同。因此它保留“历史 F32 与 promoted-rounded 路径差”的名称，不能未经控制直接称为单一算子的因果效应。

## 4. 为什么不是 all-F64 前向

启动前读取并固定实际安装的 Transformers 4.57.3 GPTNeoX 与 RoPE 两份源码，运行中再绑定实际导入模块的文件路径和 SHA。实际 eager attention 明确将 softmax 强制到 F32，再转换到 query 的 dtype；RoPE 的频率乘法和三角函数也明确在 F32 下执行。浮点参数和已注册浮点缓冲虽然提升为 F64，不能由此推出所有内部运算是 F64。

本轮强制 `GPTNeoXForCausalLM`、eager attention、default RoPE 和实际 `GPTNeoXLayer` 路径；不走源码中另外定义的 RMSNorm decoder 类。RoPE 的 `original_inv_freq` 是直接 tensor 属性，可能仍是 F32；它单独逐词记录与恢复，不冒称全量提升。clone 最终 logits 必须实际为 F64，原模型控制 logits 必须为 F32。

因此全文使用 **promoted-parameter/logits path**，不使用“all-F64 forward”。精确源片段与限制见 `SOURCE_AUDIT_ZH.md`。

## 5. 控制、计数、失败和成本

固定前向顺序为：原 F32 父控制；promoted 父控制；六个固定点分别 A/B；promoted 父控制；原 F32 父控制。合计：

| 路径 | 前向调用 | prompt | 输入 token 访问 |
|---|---:|---:|---:|
| promoted clone | 14 | 28 | 3584 |
| 原 F32 父控制 | 2 | 4 | 512 |
| 本轮普通前向合计 | 16 | 32 | 4096 |

loader 自带的 canonical readout probes 单列记录，不隐入上述 16 次。任何分支失败立即保留现有输出和安装/恢复审计，停止后续点；不补跑、不改尺度、不改系数、不选择其他历史点。

`path_control_qualified` 要求当前 F32 父前后词值输出一致、promoted 父前后输出一致，且当前 F32 父输出与旧纠正控制逐词一致。false 不会触发重新定心或重试；协议仍可能完整完成，但历史跨运行路径解释需要保留这一限制。即使 true，也只是这些控制通过，不等于重做了六个历史候选。

所有源准入在 ML 导入前完成；历史 J、安装及输入准入在模型加载前完成。owned outer 的 900 秒墙钟包含前置检查、loader、clone、计算与记录；内层另记加载、clone 构造、每次前向、安装、完整词值检查、恢复和序列化成本。8 GiB 限制继承已审 outer 的 per-process RLIMIT_AS 和采样组 RSS 口径，不冒称硬 aggregate cgroup。

## 6. 保存范围与本地验证

新输出总上限为 64 MiB；core 至多 48 MiB，辅助/监督/失败留痕预留其余空间，启动要求至少 512 MiB 可用。每次 logits NPZ 和 JSON 在序列化后、写入前检查预算，create-only 写入并读回核验。

不保存 14 份完整候选权重。唯一旧父模型、旧 J、固定系数和冻结安装算子足以重建候选；本轮保存全部逐 tensor 的 dtype、shape、expected/actual SHA、不同词数及恢复核验记录。**这些 hash 是实际内存词值核验记录，不是已经归档了完整原始候选权重。**

本地九项检查使用小型 NumPy 数据和显式 mock Torch 接口：包括 F32 ties/subnormal/带符号零、与原 installer 的逐词一致、独立存储及 plain cache、异常恢复、六对固定调用计数、超预算和第二分支失败留痕。它们不构成真实 Torch、真实模型、实际历史 NPZ 或该 CPU 前向的数值 qualification。首次真实运行必须使用统一冻结后的源包，由主任务单次派发。


# 冻结 R3 候选的 F32 影子精度诊断

## 诊断合同

本研究只比较三 checkpoint 的 `initial_soft`、`joint_moment`、`joint_expected_net` 共九个冻结候选，在原1078个训练输入上的两个数组数值 profile。候选权重不更新、不选择、不调参，不读取 MNIST 或旧评价数组。F64参考使用收集产物中原样冻结的 `joint_model.forward_graph`；F32影子复用固定 `numpy_model.build_tree`，并显式实施下述规则。

| 部分 | 约定 |
| --- | --- |
| 输入 | 原 train 中的 float32 observed 数组，顺序不变 |
| 权重 | 每个冻结 F64 数组只作一次 float32 cast；原文件与原数组保持只读 |
| 生成器 | pinned NumPy 源的全部线性、tanh、sigmoid、softmax 按 F32 数组操作；运行中检查线性、sigmoid、softmax 输入/输出 dtype |
| Controller | token-conditioned banked einsum、bias、STOP零、margin、温度 `.05` 均显式 F32；after-T 使用新 token j 的 bank |
| Child PMF | 先在 F32 构造 `[F32(1)-gate, gate]`，再执行下一行规则 |
| 采样分布 | 六类原始条件 PMF 各自 cast F64，再以 F64 归一化；同时记录原始和偏差、规范化改变量 |
| 可见特征 | 文本概率特征保留生成器原始 F32 `p0/p_t` 数组，不能以规范化后的 F64 PMF 替换 |
| 数组形状 | 每批32行，最后一批22行；每行完整覆盖初始/root/after-T/after-I 的全部 token 前缀 |
| 费用与质量 | 同一离散路线费用相同；两边终端像素转F64，用相同 target/label 和原质量公式评分 |

这是固定形状的 NumPy **数组影子 profile**。没有实现或声称 F32 逐向量 rollout 与它逐位等价，也没有执行 HIA。batch 形状、BLAS、NumPy版本、规范化和常数精度都是诊断条件，不能将结果推广到任意 GPU 或 compiler。

## 测量与误差合成

对每行输入，直接比较六类已经规范化的条件 PMF：初始 token、root action、T后的token、after-T action、after-I action、IT后的token。每类取全部同历史前缀的最大 TV，因此已包含本 profile 中的 logits、激活和 PMF 算术差异；没有假定 softmax 残差为零。另比较原图像及全部10个 image-refiner 图像的最大像素绝对差，它们覆盖全部 STOP/T/TI/I/IT 的同路径图像。

使用 `numeric_transfer_bound.py` 的分支耦合界得到每行路径 TV 上界；用 `2eps-eps²` 得到同路径质量误差界。然后独立拼接并归一化每行全部320叶概率，计算完整指数矩及 root CE，同时直接计算两个完整离散路径律的 TV。这同时报告三种误差控制：所有输入/前缀的统一上界、固定1078输入混合律的逐行耦合界平均、直接枚举得到的混合路径 TV。后两者只适用于这个固定加权输入总体。

两个共同奖励区间分别报告：R1旧27候选研究的保守 `[-.09,1]`，以及R2/R3此前已经冻结的 dense-controller 区间 `[-.0711,.97004]`。它们只用于本诊断的误差合成，不改变任何评价门槛或联合21项比较族。root CE 始终先对全部输入的完整指数矩平均再取 log。

`complete_leaves` 不调用被冻结训练代码的目标函数来生成自己的 CE；它从六类 PMF、终端像素和独立费用向量重新组成完整 law。规范化前的叶质量偏差、F64重放与已归档训练 moment 的差异均保留。解析不等式以 `2e-12` 的有限数值容差检查；这些 F64 点结果不是向外舍入证书。

## 初始真实 profile 资格

已使用 checkpoint1103 的冻结 `initial_soft`、原 train 前32行按真实 batch32 前向，选择其中前4行对两个 profile 分别独立逐叶枚举，共2560个终端 outcome 检查。标量参考用循环和 `math.fsum` 计算质量、叶质量和指数矩，不复用向量叶组装函数。

| 核验 | 结果 |
| --- | ---: |
| F32独立叶概率最大差 | `1.11e-16` |
| F32独立质量最大差 | `1.11e-16` |
| F32独立moment最大差 | `2.22e-16` |
| F64独立moment最大差 | `2.78e-17` |
| F64规范化moment对归档训练 law 最大差 | `9.99e-16` |
| 被观测的F32生成器线性调用 | 10次/该完整批次，输入/输出全部F32 |
| 被观测的F32 softmax / sigmoid 调用 | 各4次，输入/输出全部F32 |
| F32实际margin / 温度 | `0.019999999552965164` / `0.05000000074505806` |

资格回执在独立执行产物 `SHADOW_PROFILE_QUALIFICATION.json` 中绑定源码、训练输入、原NumPy源和候选摘要。云执行会在其环境重新进行同一初始资格，再继续全部九模型；本节不提前报告全量结果。

## 复现入口与产物

入口为 `diagnose_shadow_profile.py --collections <collected-R3-root> --train <original-train.npz> --numpy-model <pinned-numpy_model.py> --phase all --output <new-directory>`。只需 NumPy 与标准库。`--phase qualify` 只执行上述初始资格。所有输入身份、参数文件及完整训练 law 摘要必须吻合，输出目录必须全新，失败写入 `FAILED_RUN.json` 并保留既有产物。

成功全量执行应产出九个 `shadow_<seed>_<model>.json`、`SHADOW_TRANSFER_ROWS.npz`、`SHADOW_TRANSFER_SUMMARY.json`、资格回执和 `FILE_MANIFEST.json`。逐行产物保留条件 TV、完整路径 TV、分支界、像素/质量误差和两种 profile 的 moment。总共比较 `9×1078` 个模型输入对，枚举 `9×2×1078×320=6209280` 个 profile 终端 outcome。

这些结果不能证明未见输入、不同 dtype 调度或新设备也满足同一误差界，不能将数组前向诊断称为实际采样或HIA部署。实际后端和整个输入域的误差包络仍需要各自的执行语义与覆盖证据。

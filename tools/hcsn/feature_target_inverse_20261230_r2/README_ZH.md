# 从未知七观测目标到实际局部参数编辑

## 已完成的范围

本单位把前一项**全盒局部逆稳定**推进为实际的目标反演入口。
求解器只接收七个观察数，先验证盒内存在性，再以固定预条件矩阵迭代。
实际 Colab 首跑中，三个无额外噪声目标和两个带噪目标全部在 **3 次更新**后达到严格残差误差门；
另两个目标分别返回“未验证存在”和“已排除盒内根”。

这一步闭合的是冻结金融特征的局部非线性反演。它没有验证语义知识写权、
大模型训练替代或任意输入域上的参数编辑。运行时不做 BP 或梯度下降；
固定矩阵 A 的构建和可用域依赖此前的解析导数及全盒验证，预计算成本并未消失。

## 1. 固定观察、单位和可用域

沿用同一 DESIGN，观察顺序为：

`[F(80), F(90), Call(100), Call(150), G(80), Call(80), F(100)]`

这里 `Call(V)=E(V)/(E(V)+b)`，物理资产 V 固定；内部的 b 随参数变化。
所有观察采用理想原始解析分支，使用严格点值区间，不以 R11/HIA 有限样本最大误差替代误差保证。

七坐标中心为：

`eta0=(.08,.02,.23,.6,.27,.01,61.68)`

坐标依次是 `(r*m, delta*m, sigma*sqrt(m), alpha, tax, liquidity*m, P)`，
本单位固定 `m=1, coupon=6.39`。标准化坐标

`z=S^{-1}(eta-eta0), S=diag(.01,.01,.1,.1,.1,.01,10)`。

使用完整闭盒 `||z||∞<=1e-5`，因此七坐标半宽依次是
`(1e-7,1e-7,1e-6,1e-6,1e-6,1e-7,1e-4)`。
P、资产 V 和 coupon 使用原设计的同一金额单位；归一化 z 和输出比较不应跨单位直接复用。
盒内参数域、停止充分条件和原式分支此前已整体验证。本单位固定其源码和结果摘要，
没有重跑 Hessian 面板，也没有扩大该盒。

## 2. 目标的存在性与终止保证

前一结果给出 `sup_Q ||I-A Df||∞ < .5`。定义：

`T_y(z)=z+A(y-f(z))`。

若区间上界证明 `||A(y-f(0))||∞ <= 5e-6`，T_y 将完整盒映回自身且收缩，
所以 y 确有唯一盒内原像。若严格下界证明该范数大于 `1.5e-5`，
则可以排除盒内根。两门之间只返回 `self_map_not_verified`，不作不存在断言。

对已准入的 y，以区间 `F(z)` 包含真值 f(z)，终止依据为：

`||z-z_y||∞ <= ||A(y-F(z))||∞/(1-.5)`。

点值误差已纳入这个式子。每步中点保留60位有限小数，同时记录到精确 T_y 的舍入误差；
超盒提议拒绝且不裁剪。24次更新只是预算，不是所有合法目标达到任意精度的保证。
完整证明见 [THEOREM_ZH.md](THEOREM_ZH.md)，冻结设计与预算见 [PROTOCOL_ZH.md](PROTOCOL_ZH.md)。

## 3. 实际执行与盲评

源提交：[d95fb6cbf7faed5cd97f593ed7d80dfc4d918e54](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/d95fb6cbf7faed5cd97f593ed7d80dfc4d918e54)。

首次数值执行身份：`hcsn-target-inverse-20261230-colab-v1`。
平台是 Colab CPU，经 hepta-compute 的
`public-ml-600s-work1g-art32m-v1` 计划、执行、收集；collection=`COLLECTED`、
release=`released`，自动释放已确认。完整科学结果见 [RESULTS.json](RESULTS.json)，
经过精简的执行记录见 [EXECUTION_RECEIPT.json](EXECUTION_RECEIPT.json)。

程序顺序是：生成并保存目标与独立真值文件 → 只加载目标 → 完成全部求解并保存
[SOLUTIONS.json](SOLUTIONS.json) → 才读取 [TRUTHS.json](TRUTHS.json) 进行盲评。
求解器接口从未接收方向、幅度、真实参数或真值初态。此处“盲评”指程序接口和执行顺序隔离，
不是人工双盲研究。目标生成使用独立100位标量原式，保存45位有限小数；
盲评用严格点值区间重新计入生成误差。

下表均使用标准化 z 的无穷范数。“目标根误差界”针对给定 y 的唯一原像；
“真参数差”另计目标噪声，不混为一项。

| 目标 | 额外观察噪声 | 一次线性编辑的目标根误差界 | 3步后的目标根误差界 | 3步后真参数差的上界 |
|---|---:|---:|---:|---:|
| clean_d1 | 0 | 2.383e-10 | 2.167e-21 | 1.084e-21 |
| clean_d2 | 0 | 2.744e-9 | 2.906e-19 | 1.453e-19 |
| clean_d3 | 0 | 1.828e-10 | 1.916e-21 | 9.579e-22 |
| noise_small_d2 | 1e-13 | 2.744e-9 | 2.906e-19 | 2.136e-9 |
| noise_large_d3 | 1e-11 | 1.832e-10 | 1.929e-21 | 2.136e-7 |

表中是便于阅读的近似显示；完整外向界以 JSON 中的区间字符串为准。
带噪两例的真参数偏移没有随拟合残差一起消失。若只知道观察误差 eps，
通用真参数偏移界还需要 eps 的真实保证；当前程序不会把任意有噪目标假设为像内。

两个负对照的预条件中心位移分别约为：

- `6.4673961e-6`：未通过自映射充分门，也未通过排除门，返回 `self_map_not_verified`。
- `2.1557987e-4`：超过外像上界，返回 `proved_no_root_in_box`。

两者均为0次新点值查询、0次更新。13项非法输入控制和0轮迭代预算控制全部通过，
并验证复数（含虚部为0的复数数组）、NaN、无穷、错误形状、bool、错误容差和越域初态的拒绝行为。

## 4. 实际成本

本次共 **21 次严格点值调用**：共享中心1次，5个目标各3次迭代查询，共15次，
事后盲评真参数5次。一次线性编辑恰好是第一步，其诊断点值查询随后被迭代复用，
没有隐藏另一次计算。每个正目标的首步诊断约0.37–0.65秒，完整3步约1.13–1.50秒。

此外，目标生成消耗6次标量模型构建、24次物理资产观察，另行记录。
科学资格程序耗时 **8.6066秒**，包含生成和盲评；完整 Python 包装耗时 **9.1363秒**。
云端计划、分配、网络收集和释放时间不在这两个程序计时中。
预算是160次严格点值调用、程序180秒、外部240秒；不是统计性能基准。

环境：Python3.13.18、NumPy2.4.6、mpmath1.3.0，BLAS/OMP线程数均为1。
科学输出保存在 [QUALIFICATION_STDOUT.txt](QUALIFICATION_STDOUT.txt)，stderr为空。
所有7项总体检查通过。

## 5. 首跑后的精确输入边界修正

归档审阅发现：`abs(Decimal(v))` 会应用当前 Decimal 精度，
使 `rho+极小正数` 被舍入成 rho。当前 `solver.py` 将这一行改成
`Decimal(v).copy_abs()`，在域比较前不再舍入；金融函数、A、迭代和误差界均未改。

修正后的独立输入回归身份为
`hcsn-target-inverse-input-contract-20261230-rog-v1`，在 ROG 执行。
[INPUT_CONTRACT_RESULTS.json](INPUT_CONTRACT_RESULTS.json) 记录6项检查全部通过：
重现旧反例，在 Decimal 精度6/28/80下拒绝两侧极近超盒点，保留精确边界与内部点，
并证明公开 solve 在接触数值 oracle 前拒绝这些超盒输入。
它还核对原21次查询和20个已存轨迹点的准入决定均不变；
这些点的最大绝对坐标约2.714e-6，严格在原盒内。

该回归新增金融点值调用为0，不是对原目标面板的新运行。
原 [RESULTS.json](RESULTS.json) 继续绑定 d95fb6c 首跑源码，未冒充对修改后源码的完整重跑。
当前 solver SHA256 为
`f104dfcc7aed4b8c86282a62f37875874e8fca5fbb9f06887e7098cddce4e52d`。
精确高精度输入请使用十进制字符串或 Decimal；普通实数输入按接口转换为二进制64位再精确保留该值。

## 6. 可复现构建与归档摘要

[CLOUD_SOURCE_MANIFEST.json](CLOUD_SOURCE_MANIFEST.json) 固定首跑所需的10个源/数据文件；
[build_cloud_payload.py](build_cloud_payload.py) 只构建单文件包，不执行实验。
由于当前 solver 已作上述一行修正，重建首跑字节时应提供 d95fb6c 的检出目录。

```bash
git worktree add --detach /tmp/hcsn-inverse-source d95fb6cbf7faed5cd97f593ed7d80dfc4d918e54
python tools/hcsn/feature_target_inverse_20261230_r2/build_cloud_payload.py \
  --source-root /tmp/hcsn-inverse-source \
  --execution-id hcsn-target-inverse-20261230-colab-v1 \
  --output /tmp/hcsn-inverse-original-payload.py
```

该命令用于逐字节重建审阅。本次已实际重建并确认与原245306字节包相等，
见 [PAYLOAD_REBUILD.json](PAYLOAD_REBUILD.json)，未重跑实验。
真正新执行时给构建器和 hepta-compute 使用同一个全新 request/execution id，保留原记录；
随后按 plan → execute → collect 完成并确认释放。入口命令为：

```bash
hepta-compute plan --provider colab --accelerator cpu --timeout 240 \
  --request-id "$TARGET_INVERSE_RUN_ID" --source "$TARGET_INVERSE_PAYLOAD" \
  --artifact hcsn_target_inverse_bundle.json \
  --colab-resource-profile public-ml-600s-work1g-art32m-v1
hepta-compute execute --request-id "$TARGET_INVERSE_RUN_ID"
hepta-compute collect --request-id "$TARGET_INVERSE_RUN_ID" --max-bytes 2097152
```

| 产物 | SHA256 |
|---|---|
| 原 Colab 单文件源 | `96e26d756dbb7e23b458f50da35dfc9950995cfe566bd6758d375416c223724e` |
| 收集 bundle | `5f76709c836e51ab78fa4fcaa1b85b231c380478e0850f90ea9a2c8995745cec` |
| RESULTS.json | `bd190c2661e96057f667455fc74e423061e03882e52b11e4fc42f8cb086f2c0a` |
| SOLUTIONS.json | `2d4a1b9694e512151f0f0312d4c4389bf7ce1be0cb28b50c9fb7d0e0a7a4c678` |
| INPUT_CONTRACT_RESULTS.json | `5340ba38535a8738daa2b6aa1c6745722e2df88623bd788ba1b995e836791d43` |

原完整函数可辨识、第一项极小盒、中心化扩大盒的结论和所有失败半径均保持冻结。
本单位增加的是带存在门、真实残差终止、未知目标接口、盲评与精确输入拒绝的求解过程。

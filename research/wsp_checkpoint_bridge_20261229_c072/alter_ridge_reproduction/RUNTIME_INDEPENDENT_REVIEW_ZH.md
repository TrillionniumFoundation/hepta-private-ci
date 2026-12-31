# ALTER 小矩阵复现与 Hepta 可迁移推导：独立只读审查

结论：已审的固定版本小矩阵复现与可迁移矩阵推导没有发现数学或结果身份阻断。可以称为 **ALTER 作者公开小矩阵例子的一次实际复现**；不能称为 GPT 电路定位、机器人/VLA 任务、Hepta checkpoint 或端到端收益复现。本审查没有运行作者例子、导入 NumPy/SciPy/研究模块、调用 solver/HIA/模型或重建任何工件。

## 1. 实际源码与原件身份

上游固定为 `lzrbit/ALTER` commit `770e482888011db216801645a3971f4627831254`。本次协议 SHA 为 `7c19d2f3be5a12e19409efb9a5e82fb471f228f6f7baf3e6b8f6bac4c2ba61cd`，driver SHA 为 `73cb02abc44c3f08a833c55a9c9fca2e5592ea2d6de239049dcb5612216f6769`。我重新读取全部 22 项协议输入，当前 SHA/长度与原执行前后两组记录完全一致。

七份 replay 模块与保存的作者源逐字节比较：六份仅删除一行 `from __future__ import annotations`，`__init__.py` 完全同字节。以标准库 AST 解析并移除该 future-import 节点后，七份 AST 完全相等。这里限定为数值代码主体和原测试阈值保持；删除 future import 在一般 Python 程序里会改变注解求值时机，不能推广为所有程序语义均不变。本例固定 Python 3.12.16，所用注解和提前加载的数值依赖均已在实际运行中成立。

本审查完整读了 driver、协议、minimal_ridge、ridge_path、guard_mix 和实际执行涉及的 ridge_map、top_energy/nullspace、AlphaEdit/RegMean 接口；未把未调用的 `recipe_fs`、flow-time MLP 或 checkpoint loader 当作已经执行。原 LICENSE 与完整原作者文件仍保留。

原 `qualification/RESULT.json` 为 15,079 字节，SHA `f966e03c8174d9ab70c8dc8b9525513c9ef6ff459024a7f3582db5608ea1afee`；stdout SHA 为 `9c2ebb5370b1604b53a23fa16e6540edce8e8506ebad1c1bd6a4df9603feb1f1`。输出清单三项的长度与 SHA 均重新核对一致。

## 2. 一次实际执行验证了什么

固定 seed 0，输入维 24、输出维 16、因子宽度 4，40 条 new 输入与 200 条 guard 输入，41 个固定 strength。原 terminal 是 session 91516、exit 0，`author_example_executions=1`、`automatic_retries=0`，实际状态为 `PASS_PUBLIC_AUTHOR_MATRIX_EXAMPLE`。

| 原检查/观测 | 实际值与准确含义 |
|---|---|
| dense 全局解与固定 B 的 A 编辑差距 | Frobenius gap `6.27084212603111e-13`。 |
| 正规方程残差 | `2.5279783193115193e-14`；计算残差不是梯度训练。 |
| 本例数值秩 | 4，等于本例因子宽度 4；不证明奇异 Cn 情况的普遍保秩。 |
| 固定 μ 的 path trade-off | 41 点的 guard 能量非增、new fidelity loss 加 μN 非减，三个原有限差分斜率对照通过。 |
| SciPy generalized path | 41 点最大 gap `2.9393744364469544e-10`，terms 最大相对误差 `1.1199401246067319e-10`；是容差内数值一致，不是逐位相等。 |
| O4 | 所选 7 维 Uk 上残差 `5.958605841498605e-15`。 |
| RegMean/ridge 特例 | 原 `alpha=1`、`s=n_guard/n_new`、`mu=0` gap `2.2453004748219393e-12`。 |

`p1/p2/ge/fam/ok` 全真，原 threshold 和 strengths 未改。`ModulePath` 在作者 example 前明确加载，版本后核和 stdout 均确认使用 `wsp_cl.ridge_path`；不是 numpy-only fallback。

数值运行约 wall 0.983331 秒、CPU 0.954845 秒，RSS 52,520 KiB；实际 AS 512 MiB、CPU 20/25 秒、单 CPU、nice 10。NumPy 2.3.5、SciPy 1.17.0。数值库版本是声明的可信运行时条件，没有完整 BLAS/所有系统依赖的字节 pin；记录没有冒称后者。HIA、模型前向、checkpoint load、梯度步、robot rollout 和外部模型调用均为 0，符合原例子的实际数值路径。

有两处表述必须继续保持边界：作者打印的 AlphaEdit 指标不是单独的等价性 pass gate；O4 的零响应只针对被选中的 7 维 Uk。作者 `top_energy` 是能量截断，不等于完整 Cg 的严格数学零空间。stdout 也显示 O4 的总 guard 能量仍为基准的约 0.054，而非 0。不能把这项局部子空间残差写成所有 guard 输入完全不变。

## 3. 可迁移理论的独立数学核对

已读 `PORTABILITY_THEOREMS_ZH.md`，4,818 字节，SHA `7d4f2212f273c15a101f7f818b1ee0810752f16931920824bf978742252ed1a5`。四部分的关键方向正确：

1. 对称 PSD 的 Cn/Cg、s≥0、μ>0 时，M=Cn+sCg+μI 正定，二次目标严格凸；正规方程 WM=SCn 给出唯一稠密最优解。S=BA 时该解仍能写为 B(ACnM⁻¹)，所以固定 B 的表示族包含这个最优解。固定 B 的 A 参数本身若有不可辨识方向，未必唯一；文稿声称的是有效 W 的唯一性，正确。
2. rank(W*)=rank(SCn)≤rank(S)≤r。文稿给出的奇异 Cn 二维反例确实从秩 2 降到 1；固定因子槽位不等于普遍保秩。
3. T=CnM⁻¹ 与 H=M⁻¹ᐟ²CnM⁻¹ᐟ² 相似，0≤H≤I。由 W*M¹ᐟ²=(SM¹ᐟ²)H 得到加权 Frobenius 收缩；普通欧氏权重范数没有同样保证。文稿的非交换二维族直接代入可得 M 的行列式 3ε²、W*=(-a/(3ε),2a/3)、guard 能量 a²/9 和 J 最优值 a(1+ε²)/3，均一致。此无界族让 μ 随 ε 下降，文稿没有偷换成固定 μ 下的无界性。
4. 由 J(W*)≤J(S)、其余两项非负，可得 μ||W*||²≤s tr(SCgSᵀ)+μ||S||²。此界不等于未覆盖分布或完整网络的安全保证。

上述公式在固定二阶矩、固定 S 和声明损失内成立。原 example 中 μ 固定；若用 `mu_ref=system` 使 μ 随 s 变化，就不能直接移用该例的 d(F)/d(Tg)=-s 说法。即使 μ 固定，斜率的比值形式也需 guard 导数非零；零导数点不能用 0/0 表达。原三项有限差分点并未触及这一问题。

## 4. 对 Hepta 的接入判断

ALTER 的闭式目标主要保留给定已学 S 在 new 输入上的响应，并压低 guard 输入上的**更新响应**。它没有从二阶矩中构造未知任务正确标签。本文推导也没有替代原 PRICE 分类、ACT、非线性 decoder 或递归 NDU 的实际目标。

对当前 Laya，已有有效权重预算与不可达性证据的适用族不因更换求解器而改变。对 HCSN，固定表示及损失凸域的结论可用于进一步定义新编辑器，但必须实际证明域非空、父点可比性、law/样本身份和参数接线。现有已用 HIA 整数 profile 也不会因这个 NumPy/SciPy 成功自动获得浮点闭式求解能力。

未发现需要阻止这份限定范围公开复现与理论文稿发布的问题。应将它作为小型数值原语复现和数学可迁移分析单列；本次审查不新增科学试验，也不授予模型质量提升、原生 WSP 路由闭环或生产恢复资格。

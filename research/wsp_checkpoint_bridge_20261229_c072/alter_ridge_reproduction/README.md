# ALTER：作者公开小矩阵例子的一次固定复演

本包完成了 **ALTER 官方小矩阵 example 的一次实际复演**，四组原作者判据全部通过。另有闭式算子可迁移性的数学推导和两份独立结果审查。这里没有运行 VLA/机器人任务、真实 Hepta checkpoint、模型前向或 GPT 权重规划。

## 实际完成的工作

上游固定为 [lzrbit/ALTER commit 770e482888011db216801645a3971f4627831254](https://github.com/lzrbit/ALTER/tree/770e482888011db216801645a3971f4627831254)，对应[原论文](https://arxiv.org/abs/2612.16706)。原作者 MIT 许可、7 份原始 Python 文件、Git blob 身份和本地 SHA 全部保留；许可见 [upstream/LICENSE](upstream/LICENSE)。

|固定项目|本次值|
|---|---|
|作者入口|`examples/minimal_ridge.py`|
|种子|0|
|输入维 / 输出维 / 因子宽度|24 / 16 / 4|
|合成 new / guard 输入行数|40 / 200|
|strength|`geomspace(0.01,100,41)`|
|μ|沿路径固定，按作者公式由 guard trace 计算|
|Python / NumPy / SciPy|3.12.16 / 2.3.5 / 1.17.0|
|实际运行|session 91516，exit 0；example 执行 1 次、重试 0 次|
|资源|单 CPU，nice 10，AS 512 MiB，CPU 20/25 秒，wall 上限 60 秒|
|实际消耗|wall 0.983330833 秒，CPU 0.954844736 秒，RSS 52,520 KiB|

new/guard 在这里是作者随机合成矩阵的角色，不是市场样本、机器人 rollout 或新收集的泛化测试集。所调用的是公开矩阵算子，不包含原论文的完整训练、Agent 搜索或真实策略部署。

[PROTOCOL.json](PROTOCOL.json) 的 SHA256 为 `7c19d2f3be5a12e19409efb9a5e82fb471f228f6f7baf3e6b8f6bac4c2ba61cd`，固定 22 项输入。[qualification/RESULT.json](qualification/RESULT.json) 为 15079 B，SHA256 `f966e03c8174d9ab70c8dc8b9525513c9ef6ff459024a7f3582db5608ea1afee`。实际启动和终态见 [EXECUTION_TERMINAL.public.json](EXECUTION_TERMINAL.public.json)。

## 四组原作者判据

|原判据|实际观测与范围|
|---|---|
|P1：dense 正规方程与固定 B、仅编辑 A|有效更新 Frobenius 差 `6.27084212603111e-13`；正规方程残差 `2.5279783193115193e-14`。解析全局性质另依赖严格凸二次目标。残差计算不是梯度训练。|
|P2：固定 μ 的 strength 路径|41 点 guard 能量非增；新响应误差加 μ 范数项非减；3 个原有限差分点通过。这是固定点集的数值检查。|
|GE：SciPy 广义特征路径|最大差 `2.9393744364469544e-10`，terms 最大相对差 `1.1199401246067319e-10`。容差内一致，不是逐位相等。|
|fam：O4 与 RegMean 特例|O4 残差 `5.958605841498605e-15`；RegMean/ridge 差 `2.2453004748219393e-12`。|

原容差、种子和输入未改变，`p1/p2/ge/fam/ok` 全真。实际使用 `wsp_cl.ridge_path`，没有运行 NumPy fallback。22 项输入的执行前后摘要、当前字节、6 个实际加载模块和输出 manifest 均通过独立只读核对。

O4 仅针对按 guard 能量选出的 **7 维 Uk**；它不等于整个 Cg 的严格零空间。stdout 中其总 guard 更新能量仍约为原更新的 0.054，不能写成所有保护输入完全不变。RegMean 对应作者指定 alpha=1、μ=0 特例。AlphaEdit 只输出附带度量，没有单独的等价性通过门；本例数值 rank=4 也不构成一般保秩定理。

原完整 stdout/stderr 和输出清单保存在 [qualification/](qualification/)。三个有限差分斜率只以原四位小数字符串保存；独立审查未声称恢复其未舍入值或重新执行矩阵计算。

## 单独成立的数学移植结论

[PORTABILITY_THEOREMS_ZH.md](PORTABILITY_THEOREMS_ZH.md) 分析给定 S=BA、对称 PSD 二阶矩 Cn/Cg、s≥0、μ>0 时的二次目标。令 M=Cn+sCg+μI，其唯一有效权重解为

$$W_*=SC_nM^{-1}=B(AC_nM^{-1}).$$

固定 B、仅改 A 可以达到这一 dense 二次目标的全局最优。唯一性针对有效 W；A 存在不可辨识方向时，不保证 A 参数本身唯一。文稿还证明和说明：

- 固定因子宽度不等于保持数学秩，奇异 Cn 可导致降秩。
- 广义方向的收缩保证对应加权范数，不能直接当作普通 Frobenius 范数预算。
- 一个解析二维族说明：目标值和 guard 更新能量下降时，普通权重范数及未覆盖探针响应仍可增大。该族是数学反例，没有作为新模型实验执行。
- 该目标保留给定已学更新 S 的响应，不能从二阶矩中产生未知任务的正确标签，也不能替代 PRICE 分类、ACT、非线性重建或递归 NDU 原目标。

真实 Hepta 接入仍需同源表示、样本/概率律绑定、实际损失可行域、原预算、保护覆盖、浮点执行及验证/回滚合同。更换闭式求解器不会绕过同一编辑族与预算上已有的不可达上界。矩阵例子通过不扩大上述数学结论。

## 准备历史与源码

`upstream/**/*.py.source` 是原作者字节，未执行；`replay/**/*.py` 是本次副本。六份副本仅删除一行 future annotations import，`__init__.py` 不变，原数值代码主体 AST 和阈值保持一致。删除 future import 在一般 Python 中会改变注解求值时机，不能推广为任意程序的语义等价；本次固定 Python 和依赖已实际通过。

首次准备源审发现：原 wrapper 在整个作者 example 结束后才拒绝 fallback，缺库时仍可能先运行 NumPy 替代路径。**该版本没有执行。** 原协议和入口完整保存在 [preparation_v1/](preparation_v1/)，历史见 [PREPARATION_HISTORY.json](PREPARATION_HISTORY.json)。首次实际运行前已改为先核 NumPy/SciPy 版本、加载固定 ModulePath，成功后才执行未改的作者 example；没有在看到结果后改变判据。

## 审查与文件索引

- [INDEPENDENT_SOURCE_REVIEW_V1_ZH.md](INDEPENDENT_SOURCE_REVIEW_V1_ZH.md)：原未执行准备版本的问题。
- [INDEPENDENT_SOURCE_REVIEW_ZH.md](INDEPENDENT_SOURCE_REVIEW_ZH.md)：执行前修订差异和全部输入审查。
- [INDEPENDENT_RESULT_REVIEW_ZH.md](INDEPENDENT_RESULT_REVIEW_ZH.md) 与 [INDEPENDENT_RESULT_READBACK.json](INDEPENDENT_RESULT_READBACK.json)：原结果的只读复核。
- [RUNTIME_INDEPENDENT_REVIEW_ZH.md](RUNTIME_INDEPENDENT_REVIEW_ZH.md)：另一同伴对实际数值、来源与数学的独立审查。
- [SOURCE_IDENTITIES.json](SOURCE_IDENTITIES.json) 与 [UPSTREAM_BINDINGS.declared.json](UPSTREAM_BINDINGS.declared.json)：作者来源、Git blob、SHA 和副本变更。
- [MANIFEST_PUBLIC.json](MANIFEST_PUBLIC.json)：最终公共包逐文件长度和 SHA，不含 manifest 自身。

## 未完成的范围

本包没有复现完整 VLA/机器人任务结果，没有重新让 GPT/Agent 生成或搜索权重程序，没有加载/编辑私有 checkpoint，没有模型前向、梯度训练、HIA 调用或收益验证。AlphaEdit 的附带打印不是完整 AlphaEdit benchmark。NumPy/SciPy 版本已记录，但未声称完整 BLAS/全部系统依赖逐字节锁定；cgroup OOM 计数也未观测。

这里封存的是一次限定复演。`qualification/` 是原执行结果，不覆盖它重跑；后续复演应另立目录与执行记录。原作者代码、已执行 wrapper、协议、RESULT 和 OUTPUT_MANIFEST 在封包中保持原字节。

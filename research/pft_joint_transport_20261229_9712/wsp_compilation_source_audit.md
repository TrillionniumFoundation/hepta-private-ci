# 主来源增量：Weight-Space Programming as Compilation

核查日期：2026-12-29。主来源审计阶段只读官方页面、README 和核心源码；后续只对下面明确指出的剪枝阈值执行了一个固定 NumPy 字典反例，见末节。未执行第三方完整示例或测试套件，未下载模型。

## 1. 版本与来源

- 作者：Ahmed Bahloul。
- [alphaXiv 页面](https://www.alphaxiv.org/abs/2612.weight-space-programming-compilation) 当前标注 **Submitted 29 Dec 2026，v4**。这是本次打开页面的值；不能把较早搜索摘要中的 28 日继续当作当前版本日期。页面没有在本次读取中单独给出 v4 的修改时间。
- DOI：`10.83249/rn5j-qw67`；当前为作者的 alphaXiv 文稿。
- [官方代码库](https://github.com/ahmedehabb/wsp-compiler)，本次只读 `main` 的文件。下表记录独立内容身份，不声称六次请求构成原子仓库快照。

| 文件 | 本次读取的 Git blob SHA |
|---|---|
| README.md | 2152a4eacb34539fbf41b1f07970b5ef00db0a99 |
| wsp_compiler/python_mlp.py | eca51d116dae308f4ca9b5bf62cb1d0d6816367d |
| wsp_compiler/mlp_backend.py | e2e25a7aeff26a66f24bf59696bb0e41cf261434 |
| wsp_compiler/static_analysis.py | b884384e44f243822d47fbca6fea0d9701bc1754 |
| wsp_compiler/compiler.py | d64eb3ebb348dd8e737d1a3fd912455abb3ddddf |
| verification/verify_theorems.py | a49492ca88261e6edaf151cccded4f8e66eac404 |

## 2. 它解决的是程序到权重

README 将已知规则的 Python/IR 编译为 ReLU MLP、looped Transformer 或适配器。离散路径把残差通道用作寄存器、attention 用作受界定的读取、FFN 用作逻辑门，并以重复前向推进程序。

其输入含可执行规则、架构和容量约束；输出是一组实现该规则的权重。它不从少数 input/output 样本识别未知大模型的全部历史权重，也不消除该逆问题的不可辨识性。源码的 AST lowering 是对已知程序进行确定性翻译，不是一个通用的程序发现或未知参数反演器。[README](https://github.com/ahmedehabb/wsp-compiler/blob/main/README.md)、[Python MLP lowering](https://github.com/ahmedehabb/wsp-compiler/blob/main/wsp_compiler/python_mlp.py)

## 3. parallel splicing 的精确契约

将每层若干旧槽位划给 patch，清零 patch 与剩余 base 之间的交叉连接，再将两个输出相加。对于兼容的激活和精确 padding，这给出

\[
f_{splice}(x)=f_{base\setminus S}(x)+g_{patch}(x).
\]

这里的第一项是删除所占槽位之后的 base。要进一步得到 f_splice=f_base+g_patch，必须证明这些槽位在目标域 D 上确实没有原有函数贡献。要在保护域上完全保留原输出，还须 g_patch(x)=0 对所有 x∈D 成立。

`splice(select="min_norm")` 仅按下一层 outgoing L1 norm 选择槽位，不调用 deadness 验证，也不在返回 report 中建立域内零影响。低范数槽位仍可能有非零贡献；此时应使用删槽扰动界或实际任务验证，不能直接复用 dead-slot 的精确结论。[splicing 源码](https://github.com/ahmedehabb/wsp-compiler/blob/main/wsp_compiler/python_mlp.py)

两隐层 ReLU 情形，作者的 A.1 检查区分了删除旧贡献的误差：令 h₁、h₂ 为旧激活、S₁/S₂ 为所占槽位，则其核对的上界为

\[
\|f_{splice}-g_{patch}-f_{base}\|_\infty
\le \|W_3\|_\infty\sum_{i\in S_1}\|W_{2,:,i}\|_\infty |h_{1,i}|
+\sum_{j\in S_2}\|W_{3,:,j}\|_\infty |h_{2,j}|.
\]

dead 槽位使这些项为零，min-norm 只是在相应幅度同时受控时可能减小它们。[作者数值核对源码](https://github.com/ahmedehabb/wsp-compiler/blob/main/verification/verify_theorems.py) 自身说明数值检查不替代理论证明；本次没有执行它。

## 4. 精确性依赖域、阈值裕量和数值语义

从官方实现可直接确认以下前提：

1. **布尔比较有裕量条件。** MLP 的 step 实际是 clamp01(s·u+0.5)，在 |u|<1/(2s) 时返回连续中间值；`>` 与 `>=` 被相同 lowering 处理。它不是对任意实数输入都精确保持 Python 分支语义。
2. **门控值须有界。** gate 的精确性要求 flag∈{0,1} 且 |value|≤M；Python 路径使用固定 M=50。域边界及比较裕量必须是编译合同的一部分。
3. **激活匹配。** ReLU 非负 lane 的 identity padding 可精确；tanh padding 使用 tanh(5x)，不是实数恒等映射。源注释同时出现“exact”与近似值，不能据注释推广为任意激活下的精确拼接。
4. **离散容量有限。** 整数 bit width、max_len、递归/存储容量与 attention 读取裕量均需固定。整数布尔状态的 snapping 契约不同于上面的连续输入阈值。

来源：[MLP 基元](https://github.com/ahmedehabb/wsp-compiler/blob/main/wsp_compiler/mlp_backend.py)、[Python lowering 与 padding](https://github.com/ahmedehabb/wsp-compiler/blob/main/wsp_compiler/python_mlp.py)、[离散 IR 编译器](https://github.com/ahmedehabb/wsp-compiler/blob/main/wsp_compiler/compiler.py)。

**明确的实现审计点。** `static_analysis.py` 以 `pre_hi <= 1e-9` 判定 dead。一个正的、仅为 5e−10 的 preactivation 仍不等于 ReLU 的零输出，且后续权重可以放大其影响。因此当前阈值不能无条件支持“exact zero interference”的字面结论；精确域证明需非正的有效上界，或明确将残余贡献传播为误差预算。IBP 给出的逐层区间是包络，通常不是多层相关输入下的紧确范围；F64 计算也未在本次读取中看到向外舍入。字典返回路径另会转为 F32。这些因素均须进入实际数值合同。[静态分析源码](https://github.com/ahmedehabb/wsp-compiler/blob/main/wsp_compiler/static_analysis.py)

## 5. 与 HIA 的关系：建议的解释

以下是结合当前 Hepta/HIA 架构的推论，而非该论文已经实现的 Hepta 集成。

它支持把已知规则和可证明的局部修正交给编译器：共享程序 IR 可选择生成神经权重，或生成 HIA 机器执行计划。HIA 可承载矩阵布局、槽位与坐标检查、域/范围检查、dtype 语义、更新和回滚；neuron/cell 的任务模型仍需提供未知行为的学习依据。

可行合同是“已知程序 + 输入域 + 比较裕量/值域 + 可用槽位 + 数值 profile → 权重或 HIA 实现”。这与本轮 PFT 的已知基座、观测约束和最小更新求解可以组合：前者提供可解释的候选规则，后者检查、补偿或拒绝有限观测上的变化。它不把已知 input/output 自动升级为全部未知权重的唯一解。

以上编译路线和 benchmark 结论来自主来源审计，未执行其编译器、完整 benchmark 或测量 HIA 对应的速度/质量收益。下节的单点剪枝反例只验证一个具体数值合同。

## 6. 固定剪枝阈值反例

后续使用仓库 blob `b884384e44f243822d47fbca6fea0d9701bc1754` 的原样完整模块，直接调用 `prune` 的 NumPy 字典分支。源码内容由 Git blob 哈希核验，执行前后未改动；没有 AST 改写或依赖 mock。模块导入使用已安装的 CPU Torch 2.10.0，实际被测数值路径为 NumPy 2.3.5，没有创建 Torch 模型。

固定域 x∈[0,1]，W₁=0、b₁=2⁻³¹、W₂=2³¹、b₂=0。预激活上界是 4.656612873077393e−10，严格为正且≤1e−9，原输出在整个域恒为1。官方函数返回 `dead_per_layer=[1]`、`total_dead=1`、`total_hidden=1`、`pct_neurons_pruned=100.0`；删除后输出恒为0。0、0.5、1三个域内点均实际得到绝对差1。所有非零常数在 F32/F64 中均精确表示，排除了类型转换舍入造成该差异。

实际 report 只有剪枝计数，没有非零误差预算，也没有一个宣称“实测零误差”的数值字段。因此准确结论是：这个正 dead 阈值不足以支持文档的无条件精确零干扰表述，而非整个编译路线存在一般性安全漏洞。HIA 若接入近似删除，须按下游放大界传播残余激活；本例传播量恰为2³¹×2⁻³¹=1。

可复现脚本、MIT 许可证、源身份和完整返回值位于 `compilation_counterexample/`；固定原样官方模块另存于独立复现包，公开脚本以显式参数读取并校验其身份。仅测试这一网络、这一输入域和这一调用。

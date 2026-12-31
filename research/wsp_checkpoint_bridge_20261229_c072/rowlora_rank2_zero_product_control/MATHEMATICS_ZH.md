# 合成双通道因子的零实数乘积与非零数值路径

**目前仅完成数学设计，未运行 IEEE 模拟或框架控制。** 不改动 `weighted_full_layer_interval/` 的已封存结果。本例不是当前 checkpoint 的实际因子，也不是已验证的原 parent 可行编辑。

## 1. 既有反例与本例的增量

旧 `wsp_continuation_20261225_3b67/act_rank1_machine_bound/RESULT.json` 有实际 68 个合成 case、272 个 IEEE 参考变体，SHA `36eee82556924651c4e3088d25384dbbeb3087fcb98db8d94f51c134e4b0c125`。首 case 的 rank1 A=[2^-26,0]、B=[−1,1]，实数 BA 非零，但加入 base=1 后被 F32 舍入吸收，merged 范数为 0；未合并路径的间隔变化为 2^-25。四种参考累加方式均已保存该结果。这里引用原件，不重跑旧 68/272 控制，也不把它称为原生 Torch 实测。

旧例已否定“有效更新半径为 0，所以未合并数值输出误差必为 0”。本例的有限增量是：**BA 在实数中已经严格为 0**，无须借助 base 吸收；并且可以在原 factor-width=2 的 RowLoRA 类中作一次框架机制控制。它不是首次发现 merged/nested 不一致。

## 2. 固定有限 F32 构造与推导

取 K=2^20，两个非零输入坐标为 x=[1,2^-24]；

\[
A=\begin{pmatrix}1&1\\3&3\end{pmatrix},\qquad B=(3K,-K).
\]

这里因子通道参数为 2，A 的数学秩为 1；不能称 BA 或 A 的秩为 2。A、B、x 全部是有限且精确可表示的 binary32。

实数 BA 的每列均为 `3K−3K=0`。按两个 F32 乘积再累加计算 B@A，乘积 ±3K 亦精确，和为 0。

现在要求第一层每个输出先物化为 F32，再送入第二层：

\[
\operatorname{RN}_{32}(1+2^{-24})=1
\]

因为这是 1 与下一 F32 数的正中点，ties-to-even 选 1。而 3 附近的 ulp 是 2^-22，因此

\[
\operatorname{RN}_{32}(3+3\cdot2^{-24})=3+2^{-22}.
\]

第二层的两个乘积分别为 `3K` 和 `−3K−1/4`，仍均可精确表示，故

\[
\operatorname{RN}_{32}\bigl(3K-K(3+2^{-22})\bigr)=-1/4.
\]

这证明的是带中间 F32 物化的两阶段 RNE 路径。不能授予任意跨层融合、重写、低精度乘法或另一种舍入模式；实际框架如果运行，必须保留其真实中间值和终值，不以理论期望替代观测。

## 3. 拟议的唯一合成框架控制

仅复用已安装、已验证的 AI395 独立 CPU 环境，Python 3.14.4、Torch 2.13.0+cpu。原完整 `model.py` SHA 为 `64bfa801f4d98c795f64d76fedea70c377b5b9225a26d73c426893e5338be29d`；原 RowLoRALinear 类文本段 1,157 B，SHA `62b58daf838e0c7907c8bd1a0afd761a177f2ef57b41ed62b6534743bbfc4ebd`。此前 Python 3.14 的类 AST 摘要为 `0c85fd99ca7e902e09d07963256a1ff00fc4a7a5900dcb1387686187f741a1f1`；AST dump 与 Python 版本有关，不能拿本地 Python 3.12 的不同序列化摘要冒充它。

为保留原 W1 形状，拟构造合成 nn.Linear(768,768)，仅选中输出行 0–3，因子 A[2,768]、B[4,2]。上述非零项放在前两输入列、首个适配输出行，其余补零。合成 base 只取 W[0,2]=1、bias=0，而 x[2]=0，使 base 范数非零但本输入的 base 输出为 0。该 base 不是实际 parent。

拟做一例，不选 seed/样本：原 RowLoRA.forward 一次；另外两次 F.linear 记录 Ax、B(Ax)；原 full_effective_weight 一次；merged F.linear 一次。计入原 forward 内部 base/A/B 的调用后，合计六次线性算子调用、一次合成 RowLoRA.forward；不是完整 Laya、encoder 或实际 checkpoint 前向。期望首个 nested 输出为 −1/4、其他为 0；merged 全为 0；完整 merged weight 与合成 base 相等。

拟资源为现有 CPU venv、512 MiB、单 CPU、nice 15、60 秒。没有模型下载、真实因子/样本读取、训练、生产门调用或候选发布。**执行代码尚未冻结，当前设计不允许派发；如决定该框架增量值得做，还需把最终源码、环境、类身份和实际调用计数写入执行协议，经审查后才运行一次。**

## 4. 与实际因子诊断的关系

此合成例有 `||A||F²=20`、`||B||F²=10K²`、`||BA||F²=0`。放大量比值零分母，须报告 undefined/null 及非零因子精确抵消状态，不输出伪造有限比值或 JSON Infinity。

它不能证明当前 parent/child 含此结构，不能否定当前已执行 native replay，也不能把严格实数族界自动改写成原生全族界。实际两 checkpoint 的小型因子聚合诊断位于独立的 `factor_amplification_diagnostic/`；即使实际比值不大，也不证明完整 native 图的数值安全。

所有构造值有限，所以这里也不声称有限 F32 的输出误差“数学无界”。准确结论是：仅凭有效权重更新范数，无法推出数值路径误差在该半径为零时也为零；要把实数域结论推到具体原生路径，还需额外的因子、算序及舍入合同。

# 当前 HCSNQ001 的权重语义与可直接编辑子空间

来源：[hepta-private-ci@8e49e8b6d8ce994d898e19e336b2aa9c6884374c / hcsn_qvi.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8e49e8b6d8ce994d898e19e336b2aa9c6884374c/codex-rs/hepta-neuron/src/hcsn_qvi.rs)。本稿完整读取该源，给出源级映射与数学推导；0新checkpoint执行、0训练、0质量评估。它补充当前模型的迁移路径，不把历史fit53实测冒充当前166参数模型的实测。

## 1. 166个参数的明确含义

| 参数下标（闭区间） | 数量 | 实际用途 |
|---|---:|---|
| 0–19 | 20 | 前4个cell各自的5维输入线性权重 |
| 20–27 | 8 | 8个cell的drive bias |
| 28–43 | 16 | 各cell的Call/Risk双通道raw gain；经softplus变成正gain |
| 44–51 | 8 | 各cell自身归一化boundary反馈 |
| 52–67 | 16 | 前4个cell的旧boundary向后4个cell传递的4×4权重 |
| 68–75 | 8 | 初始boundary raw logits，经sigmoid映到[LOW,HIGH] |
| 76–155 | 80 | 8维时序特征到10个输出logit的线性readout，feature-major |
| 156–165 | 10 | 10个输出logit的bias |

实际文件长度1526B：198B固定header/形状/常量，随后166个little-endian F64词。header中的整数使用big-endian；不能把整个文件统一按一个字节序解码。第i个参数的词从198+8i开始。

11个物理常量（含MU、SIGMA、R、Q、RESET、TAU等）由decode逐bit核对。修改这些常量不是普通可接受参数编辑。raw gain有限也不自动足够：极负数的softplus可能下溢到0，from_parameters明确拒绝非正或非有限gain。

该文件使用Call/Risk观测及10类logits；没有与fit53六动作头同布局的独立Belief/Continuation Q行。不能用“都是Hepta Neuron”跳过参数语义适配。

## 2. 可明确隔离的90参数readout

前76个参数决定初始边界、各步drive、边界速度、active/age/escape质量和事件。forward处理全部输入后才构造8维特征：

- 后4个cell归一化boundary的时间平均（4维）；
- 相同cell最终归一化boundary（4维）。

参数76–165仅在最后计算10个logit时读取。对固定输入序列、前76参数、源码及执行画像，只编辑这90个词不会通过该源的前向数据流改变状态轨迹或8维特征。这是源级依赖结论；完整文件仍须decode并用原native执行路径验证输出、有限性与动作/类别语义。

令N个保存序列的增广特征矩阵为H∈R^(N×9)，末列为1；令Θ∈R^(9×10)按上表解码，则实数readout为Y=HΘ。若目标是指定logit改变量D，则最小Frobenius范数编辑在一致条件下为：

ΔΘ=H†D，且可实现当且仅当HH†D=D。

这里†是Moore–Penrose逆。该等式来自线性方程解的正交分解：所有解可写H†D+Z，HZ=0，最小范数由Z=0取得。它不需要神经网络反向传播。

若需精确保留一组锚点Hp，而在目标集Ht施加Dt，令Π=I−Hp†Hp，A=HtΠ。一个最小范数保留编辑为ΔΘ=ΠA†Dt，存在条件为AA†Dt=Dt。若锚点的增广特征已满列秩9，Π=0；此时要求任何非零目标变化都与精确保留冲突。选择性修复可能不可实现，不能用更大的LLM掩盖秩约束。

类别正确性通常对应logit差的线性不等式，不必强制任意完整目标向量；可以求90维最小修改凸QP。权重范数、目标margin、保留样本、数值秩判据和失败规则须在实验前固定。改进logit或分类率不自动改进部署NDU。

## 3. 物理正确与收益不足为什么可以同时出现

当前速度满足v=1.5(target−boundary)，boundary与target均在[-0.45,-0.05]，故实数|v|≤0.6。以Δt=0.0125、网格h=0.05、扩散D=0.03125计算：

- 相对漂移MU−v∈[-1.1,0.1]；
- 右跳率D/h²+(MU−v)/(2h)∈[1.5,13.5]；
- 左跳率D/h²−(MU−v)/(2h)∈[11.5,23.5]；
- 内部Euler留存率为0.6875，边界留存率至少0.39375；
- 新boundary是旧boundary和target的凸组合，混合系数0.01875。

这些推导解释了有限合法参数下的解析结构为何能维持非负质量与边界范围；浮点实现另有原始误差检查。重置队列在新boundary坐标下重新deposit，escape质量另记。它们不是对类别识别、世界模型校准或任务NDU的质量结论。readout和控制权重仍可能给出差的行为。

## 4. 实施边界

当前完成的HIA F32 safetensors编辑链路不能直接当作HCSNQ001 F64 codec已经实现。迁移需要固定198B header、166词布局、完整原字对比、F64有限性与gain有效性检查，以及对应的完整原生forward和恢复门。只做64bit字节读写本身不需要HIA浮点运算；规划、非线性验证和质量判断仍是另外的组件。

这条90参数路径是当前源码中可直接检验的研究入口。它与pocket4的ModernBERT PRICE/ACT LoRA、历史fit53的196参数头分别具有不同输入、权重、任务和准入条件。本稿没有选择实际候选、替换正在训练的模型或宣布端到端收益提升。

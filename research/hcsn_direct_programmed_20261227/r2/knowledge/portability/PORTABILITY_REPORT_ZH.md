# R2 参数产物可移植性：真实跨机器失败与独立修复

## 找到的具体原因

同一 provider 源码 `dd5e42c8bc8e80b1ec554665682359755dc480c79bbc55442da725f55d453109`
在本地 Python 3.12.16 与 Pocket4 Python 3.14.4 上，初始模型身份分别为
`db1f5d6474fbd1ebd0f840e49cf84e5b420fe88756e75396d8b1080f291805e1` 和
`836827181afaac04934aad1cbad6d37597a2ea2a0859e389a8ae8871dddce890`。
两个环境的 NumPy 版本都是 2.3.5。

诊断逐项记录了源代码哈希、每张表的形状/类型/数值/浮点十六进制、typed 成本、
bank 与技能身份。对比证明：完整 source contract 相同；bank 快照、两项动作
成本、所有输入/物理参数、event/prediction 权重、protected digest 都逐字节相同。
不同的只有派生的价值 alpha 表：provider alpha_2 有 2 个数不同，最大差
`2.7755575615628914e-17`；alpha_3 有 41 个数不同，最大差
`4.440892098500626e-16`。直接使用 literal seed 成本时，alpha_3 也有
32 个数不同，最大差相同。每个差异位置和双方精确十六进制数保存在 COMPARISON。

因此，本次差异不是成本、物理模型或源码被改动。NumPy/BLAS 累加或具体 kernel
舍入差异是合理解释，但实验没有证明某一个特定指令或后端就是原因，不作更强归因。

不同字节的权重拥有不同身份，本身正确。真正的 blocker 是旧加载器要求接收机器
重新计算出的 alpha 与发布产物逐字节相等，于是把一个合法、完整保存的外部权重
判成无效。本地旧加载器拒绝 Pocket4 的技能和预算产物；Pocket4 旧加载器反过来
拒绝本地产物。两种真实失败都保留在新资格验证的 strict_restore 记录中。

## 独立导入路径

新 `portable_weights.py` 是独立阶段，没有改动冻结的 v1 provider、bank 或
budget 编译器。调用者必须显式传入预期已发布身份：

```python
skill, validation_report = restore_skill(payload, expected_identity=published_skill_id)
policies, validation_report = restore_budget(snapshot, generation, expected_identity=published_budget_id)
```

导入器读取产物的真实 alpha 参数，重新散列这些实际字节并验证原身份。它不四舍五入
身份，不把产物替换成本机新编译结果，也不把两个不同产物归并成同一个模型。
加载后的 NumPy 参数具有不可写的 bytes owner。

所有输入/物理参数、整数拓扑、event/prediction 张量、源版本、精确预算路径成本、
形状、generation 和非法 Boolean/nonfinite 检查仍然严格。仅移除 alpha 与本机
重编译字节相等这一条件，并用独立的 Fraction 递推验证每个已存 alpha。
物理张量本身若存在跨平台差异，当前导入器会拒绝，不能把此次修复宣传成任意平台的
全模型位级一致性。

## 明确的数值误差合同

每个输入 binary64 法则系数被解释为其精确二进制有理数。固定绝对系数误差预算为
`epsilon = 2^-40 = 9.094947017729282e-13`，不是从测试样本拟合出的参数。
这约束的是存储的离散法则，不意味着这些浮点系数等于未舍入的真实物理常数。

对任意非负且归一化的 belief b，逐项误差不超过 epsilon 可直接推出

\[
|b^T\alpha_{stored}-b^T\alpha_{exact}|\leq\epsilon.
\]

因此，在同一合法策略集合上，以已存参数作精确 argmax 的策略相对精确参考值的
regret 不超过 `2*epsilon`。预算可行集合不受影响：路径成本仍然用原有 Fraction
精确验证，未放宽任何成本或物理约束。运行时浮点 dot、posterior 更新和后续 Q24
量化误差分别处理，不能把系数误差保证冒充完整未来推理的位级一致性。

## 已完成验证

双方实际生成的技能及预算产物，都在本地和 Pocket4 加载成功，并保持其各自原身份：

| 产物 | 保留身份 |
| --- | --- |
| 本地技能 | dcaab55dd8bd9e48ec1d85f7bdcec0735a8cac0a0f569c9aec1c3a643a95d82e |
| Pocket4 技能 | 19236bb0965d6baa3d089c4dabf04a9daa82103a97eb76d4fc4aa2001489d401 |
| 本地预算 | 8c331b49f4cc2456f2abd5174d2959d6c796eec72ecb1bcec9c5e577cbdd06fe |
| Pocket4 预算 | f79ca2e146ea2fcd785e1b116e579d2ffebcccdfff4f9ec47040655f3617eca1 |

每个技能验证 278 个 alpha 系数，观测到的最大绝对误差为
`3.5562205399472657e-16`；每个预算产物验证 1,492 个系数，最大绝对误差为
`4.52595853322665e-16`。双方都通过 15 种非法产物拒绝测试，包括错误发布身份、
物理张量改变、路径成本改变、Boolean/形状/非有限数，以及“篡改 alpha 后重新算出
正确内容身份”的产物。最后一种仍被独立有理数误差检查拒绝，说明验证不只是对散列。

Pocket4 实际接收本地生成的 checkpoint 并继续计算；随后本地实际接收 Pocket4
生成的 checkpoint 再次继续，两方向均通过固定 `2e-12` posterior 门槛。
原始报告保留了 checkpoint、后续状态、决策、精确误差分数与 strict loader 的失败。
没有梯度、优化器或 GPU 权重更新。

## 整合要求与仍未宣称的能力

父 provider 应把导入作为另一个显式版本中的可选已发布产物路径。声明输入与物理
参数一致性检查，要与 alpha 产物身份检查分开；再次拿整个导入技能身份与本机
`skill_for_bank` 新编译身份比较，会把同一个 blocker 重新引入。
原有作用域、revision、generation、adoption/rollback 和历史成本记账要求仍然保留。
这里的哈希用于完整性与产物绑定，不提供调用者认证或外部行动权限。

该阶段关闭了实测的 alpha 重编译引起的跨机器误拒绝，并给出可复核数值边界。
它没有证明一般语言理解、通用世界建模、任意设备算术一致性、或 0.1B/0.5B/1B
foundation model 的广泛能力。

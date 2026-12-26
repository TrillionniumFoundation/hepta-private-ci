# Robust risk：第一次有限资格结果

**首次资格通过，原件完整保留。** 运行绑定完整源冻结 commit [bcc577ac58dce46260a62f4311fab8f8a348d9ee](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/bcc577ac58dce46260a62f4311fab8f8a348d9ee/experiments/multimodal_output_portfolio/ndu_robust_promised_risk_20261225) 和 manifest c94ec7488aa793fccf8c6cfeed8e81b7692184d734aea163e5b4953327907d23。执行位置为本地 executor CPU，标准库、单 worker；不是 Colab。没有改源、改阈值或重试，没有重跑旧 nominal promise 资格。

## 结果与检查范围

| 检查 | 实际结果 |
|---|---:|
| 固定 profile × work cap | 8 × 3 = 24 |
| 完整策略比较 | 334 |
| 风险断点及相邻阈值比较 | 428 |
| 完整 witness 节点核对 | 1,574 |
| 独立完整端点分配 | 15,626 |
| 语义反例组 | 7 |
| 拒绝用例 | 56 |
| 名义 NDU 组装最大绝对差 | 0.0 |
| 内部资格 wall time | 1.0128558319993317 s |
| 科学子进程 wall time | 1.2563834399998086 s |
| 外层含原件归档 wall time | 1.3598218099996302 s |

风险与 work 按精确 Fraction／整数相等检查。名义比较复用同一个已经冻结的 scalar NDU kernel，因此差为0表示两套有限策略组装在本例中相符，**不等于新做了 scalar kernel 的独立高精度或完整 IEEE 证明**。原固定容差为4e-14。

拒绝覆盖46项 before-kernel输入合同、5项编译后非法查询、1项继承的正名义尾概率下溢，以及4项资源上限。风险上界中保留2^-1200与把它作为原F64 NDU的正名义概率，是不同接口：前者可以精确处理，后者按原数值域明确拒绝。

仅24次主矩阵生产编译共记录510条记录、344次名义备份、166条终端记录、632个风险端点。此计数不包括独立oracle、语义负例和拒绝用例的构造，不能称为整次资格的全部算术工作。

## 关键语义证据

**可能支持完整保留。** 名义概率为0但上界为正的child仍进入风险、最大work和follow_visible。最坏矩端点恰为0也不允许删除另一个可能发生的长工作路径。

**精确稀有风险不能按F64阈值替代。** ε=2^-1200时，实际上界1/4+ε/2大于预算1/4+ε/4；两者转F64都为0.25。精确选择器正确拒绝较小预算，并保留稀有事件child。

**固定目标的兼容集合与矩形外包不同。** 三个固定prior的完整四原子、事件边际和条件矩均保留。兼容风险都是7/16，而矩形上界为5/8，因此预算1/2会被矩形法保守拒绝。对所有连续prior的结论来自冻结理论中的代数证明，不从三个检查点外推。

**风险可行不意味着真实law下NDU最优。** 资格中两条策略的矩形风险都为1/2，名义law选择A；在另一个允许law下，A、B的NDU分别为0.2130594409029463和0.6435064001470858，次序相反。最坏矩改善也不能自动推出逐law基线非劣。这些负例保留，不能被“资格通过”掩盖。

## 身份、原件与首次执行

外层在启动科学Python之前检查了预期完整manifest SHA及其全部15成员，并核对独立源快照；没有把程序内部identity检查当成pre-import admission。源码顶层会导入资格模块，因此这一外层步骤是实际执行合同的一部分。

外层原上限120 s，预留10 s用于停止及归档；本次exit0，无超时。完整PREFIX有1,724行，包括修正后的oracle调用前phase/plan和每个兼容prior断言前的原子行。

原ZIP共有31文件，其中30项由原件manifest逐字核验。它保留完整冻结源、外层wrapper、pre-import admission、环境与执行配置、全部fixtures／策略／见证／阈值／拒绝／语义数据、stdout/stderr及逐项前缀。

- 原ZIP：171,354 B，SHA256 e5f930bbdaced83d93ae953c1bbe48829868a660e19b07b052fc4fe2db8253b4。
- qualification.json SHA256：234728fab9c2c6b1959547de4072cd7baeebe06c72069ecf65ac1e8441e96157。
- Library原件：[robust_promised_risk_qualification_first_v1.original.zip](https://chatgpt.com/library?file_id=libfile_fde3_f-f36685b05ab08191886bf7e4ac53181f_8da960a3c0b48191a74898256d846263&account_id=personal)。

Library version0及全部返回xattrs和library-file-id均已在本地原ZIP上验证，归档字节SHA未改变。

## 结论范围

已获得的证据是：给定有限矩形条件量合同、固定名义NDU和完整确定性可见策略时，风险上界、可能支持、硬预算和见证保全的本轮固定资格通过。人口覆盖、学习真实posterior、真实law的NDU最优、全Hepta物理接线、自然多模态质量提升与硬件收益均没有由本资格证明。下一固定隐藏law向量片将单独处理跨历史law一致性和逐law基线约束，不改本次冻结源或首次结果。


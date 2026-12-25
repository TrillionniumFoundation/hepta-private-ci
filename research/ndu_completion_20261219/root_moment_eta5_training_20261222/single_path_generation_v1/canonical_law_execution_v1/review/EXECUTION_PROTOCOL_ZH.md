# Canonical 单路径 law：最小外层合同

本包 source-only，未执行候选。本外层仅接第一批固定核心（CORE_INDEX 379122d095427d212422707bdcdf170a0ee1d7a9）、保存值投影与既有 checked/put/Reader/Epoch。旧真实 30 条比较仍为 exit 1、8/30 严格通过，不改判据、输入或旧原件。

## 数值 profile 与可验收结论

固定 initial_baseline / mean600 / full_root600 三权重和原 P1078 行 0、1（IDs 1059、205）。目标/标签只参加原数据完整性检查，不选输入或路径。三模型 18 参数、3 buffers 及公开输入的完整身份首末相同才可通过。

每个正支持叶直接调用原 single_path_generate.py v2；不调用 full tree、不缓存网络前缀。原一行 encoder/head、rank-3 初始/I context、rank-4 T/TI context、refiner/actor/Q52 的形状和归约次序均保持。即使理想公式相同，也不合并 I/TI 的实际图像。

在固定纯算子、同一模型/输入/数值 epoch，并且内部票逐步条件独立均匀 uint52 的条件下，全部正边展开及重复完整前缀的 words/counts/features 相同，给出实际 selected-path 叶分布：每叶质量为沿途 count/2^52 的乘积。共同分母为 2^208，所有 320 槽质量严格和为 1；正质量输出一一保存，零质量槽的 image 为 null。核心直接检查正边集合闭合，不能只凭调用数或质量和终止。票源均匀性是外部条件，本阶段不认证。

这是独立的新算术 law。原训练、原批量图和 3234 行 saved-law 保留旧解释，不能直接移用其约束余量。一次完整枚举的诊断费用也不能混成一次线上生成费用。

## 保存30投影

SAVED30_COMPARISON.json 只从新 law 取原五路径，与两个既存对象分别比较：

- 对原保存 selected-path：token/leaf、64图像字、actor全部96特征字、节点概率字/counts、精确Q52质量。本阶段要求这组投影字段30/30同值。
- 对原保存 batch-tree：同字段差异完整报告，不能因此重写旧8/30判定。
- 原 soft_path_mass 没有重新求乘积；新结果明确 includes_soft_mass_gate=false，不把投影字段相等称为原七门全过。原完整负例另存来源和原判定。

不增加 full-tree、模型参考、exp/log/CE、LP或随机调用；原正叶若缺输出必须明确不等，不能补零或改路。

## 到真实NDU值还缺的环节

1. 用新叶实际 token/image 和原 target/label/scorer 重算 quality、pixel、reward。旧capture没有完整叶图像，不能替代。
2. 用新联合law和新reward求认证moment/CE；P1078主目标及C512同mu硬门需另行固定并支付完整重建和评分。两个旧输入不覆盖最坏pixel ID446。
3. 独立计量票源、dispatcher、encoder、每个算子、内存和decoder等完整费用。当前只闭合原命名算术/linear-MAC账；约45旧linear-MAC余量不是完整成本保证，约2e-13旧pixel余量也没有转移。
4. 若新增费用改变remaining-budget特征、可行动作或reward，须另立策略profile并重建law；不能改成本列却沿用原概率。共同输入依赖费用也不能无条件在跨输入entropic根聚合抵消。

结果中的 actual_NDU_value、physical_budget_pass、decoder_equivalence、root_ticket_uniformity及旧硬门转移均保持null。这里不声称一般recursive NDU、encoder充分性或全局最优。

## 来源、费用与输出

运行源45 payload＋freeze/MF=47件491784B。36个原payload逐字复用，另原比较freeze原字重命名，合计37复用件；8件新增/替换。新5模块与所有继承helper在before snapshot前加载。after之后JSON序列化沿原已声明epoch边界；不做新NPZ或网络计算。

15输入为原8NPZ、资格RESULT/MF、capture RESULT/MF、原负例RESULT/MF/COMPARISONS。每件和源/AUTH完整首末读取，正常126次；按AUTH64KiB上限预约27480214B<32MiB。作者已完整核COMPARISONS；大RESULT的原文闭合由Root完成，新H仍必须实际读原件，不能拿review替代。

每组至多320调用、141节点、461队列项。全320正叶时每组4029760 linearMAC，六组24178560；逐调用预约14496，六组总预约27832320。新增图像导出最多122880words/983040原字节，原网络导出另计。整数辅助单位是有界块预约，非CPU指令。所有attempted/returned和失败部分保留。原三模型构造和8NPZ解码属于准备工作，不记免费forward。

正常9输出：6LAW、SAVED30_COMPARISON、RESULT、MANIFEST。每LAW含work限3MiB，保存对比1MiB，RESULT6MiB；按manifest16KiB上界，正常总上界26230784B。总写32MiB/16尝试，普通写留64KiB晚期收尾；正常9次、晚期最多第10次完整读回，readback总帽32MiB+16。首错停后续law，not_run/active_call/partial_law保留；源/输入/Epoch/输出/期限失败均非零。紧急文件自身失败仍受原帽，不能改成成功。

H300/work240/final280秒、2GiB/CPU200、原Reader/Epoch不变。AUTH待Root填source_review_complete和真实publication；actual_H及结果槽null。Root完成47件create-only全读后才唯一派发，旧16/18/capture/30不重跑，不自动重试。

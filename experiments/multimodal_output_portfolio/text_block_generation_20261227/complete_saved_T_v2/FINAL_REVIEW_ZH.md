# T V2 原件的独立只读恢复

## 结论及状态

独立只读作业 `1a2b6285272-d253-3ac95` 正常退出 0，完整持久化 stdout 262 字节、stderr 0 字节；10,166 项检查全部通过。完整科学返回、参数、实际载荷、评分、费用和六模式结果可以从原保存记录恢复。此次没有模型、LP、codec、评分、native 或新目标源调用。

原科学作业 `1a2b61ca61a-d253-3a9f9` 仍为 FAILED。原程序已经保存全部 1,208 次调用的请求和返回、647 个 snapshot，以及闭合的 3,063 captures / 2 events / 3,065 frames / 101 个 ACK。后续读取完整返回时复制数组导致 MemoryError；原 science receipt 另保留 archive_verify 阶段的 MemoryError 与 preservation_passed=false。独立恢复没有改写这些字段，也没有把原作业改称正常成功。

第一版独立审计误将原 science 归档验证成功作为准入条件，已保留它的源码、失败和原归档。第二版严格绑定原失败行，并用独立完整流式 SHA / CRC / EOF 核验原 science 的 27 个归档成员与外层 113 个成员。新验证成功与原 receipt 的失败分别记录。

## 原值及有限菜单

以下数字均来自原保存的实际返回；F64 hex 原字另见 `actual_readback/ALL6_MODE_COMPLETE_OBJECTIVE_WORDS.json`。本表不把保存浮点结果称为全 IEEE 图误差外包。

| 固定模式 | 递归 NDU | 外部 CE | 构造和菜单状态 |
| --- | ---: | ---: | --- |
| base_static | 0.7061913627944769 | 0.7061913627944769 | 原基线 |
| zero_T_static | 0.7056913627944770 | 0.7056913627944769 | 完成；低于原基线 |
| zero_T_dynamic | 0.6515740961859326 | 0.6991491894120657 | 完成；低于原基线 |
| shared_T_static | 0.9569392552150624 | 0.9569392552150623 | 共享 T 构造通过；有限菜单选择此项 |
| shared_T_dynamic | 0.8772577978871381 | 0.9503842590026772 | 共享 T 构造通过；低于同 T 静态 |
| strong_direct_T | 0.7056913627944770 | 0.7056913627944769 | 原候选被严格参数盒拒绝，实际使用 zero 回退 |

两行原根文本分别为 `oiek uao` 和 `tirk un tep`，实际文本质量为 1/2、7/11。共享 T 的两行全部已保存路径分别输出 `open tap` 和 `turn on tap`，文本质量均为 1。其余模态的原输出、可见拷贝、状态及实际评分分别逐项核验。共享 T 的动态结果提高了本次开发输入上的基线分数，但仍低于同一 T 的静态输出；这没有证明 continuation 胜过强静态对照。

这些是两个已曝光的开发输入 ord0 / ord1；不是新的独立留出样本。固定菜单不声称连续参数或总体最优，也不自动采纳任何候选。

## Direct 拒绝的精确原因

两个 LP 都由原 HiGHS 返回 status=0、success=true。共享 LP 有 3,720 个精确返回词 margin，最小值为

`1260181288071923464509637076471 / 20282409603651670423947251286016 > 0`。

Direct 的原 6,393 维 F64 向量中，两个参数 `x[4531]` 和 `x[5891]` 同为 `0x1.0000000000c3fp+2`，即

`4 + 3135 / 1125899906842624`。

它们分别对应 `(slot=2, class=78, component=9)` 和 `(slot=3, class=64, component=9)`。原固定门要求全部 6,392 参数严格落在闭区间 [-4,4]；该门是唯一未通过的原始返回资格条件。状态、形状、有限性及正 gamma 门都通过。程序因此没有执行 Direct margin 验收，保存的 margin 数量为 0，并按照原合同回退 zero。

这是求解器浮点容差与严格参数盒准入之间的差别，不是 Direct 不可行的证明。零回退的实际质量不能代表同容量 Direct 的最优能力。两份完整原始 LP NPY、每项失败门和原 IEEE 字在 `supplement_v1` 中保存；此次只读工作没有投影、裁剪、重新求解或生成新输出。

## 完整性与计数

- 原 23 块、829,287 参数词在完整图中保持原值；三个 T checkpoint 各为 6,392 词，包含 zero、shared_T、strong_direct_T 的实际完整数组和身份。
- 两个完整原 LP 返回、稀疏矩阵、全部类别约束、共享精确 margin、实际输出实现检查全部对应原调用记录。
- 10 次原初始 T 生成与两个原静态 bundle，加 12 个候选 bundle，共 24 bundles / 96 硬载荷；完整实际 decode 为 208 次，实际评分行为 24 行。
- 128 个原 q-step、8 个 fresh native LINEARIZE、39 个 native callback 原件及全部费用/预算返回均从保存记录核验；没有追加运行。
- 初始 12 bundles 完整封口后，原程序读取 2 个目标 descriptor 和 2 份文本目标；候选 12 bundles 完整封口后，再读取 6 份非文本目标。两个 ACK 边界、载荷原字和调用次序均核对。操作端此前搬运目标的读数独立保留，不混入本次科学计数。
- 六模式的实际 gross / joint score、终端费、入口费、路径费、NDU、外部 CE 与保存调用逐词对应。费用仍是冻结的规范性 tariff，不能当作硬件实测成本。

## 读取器和资源

新读取器保留原 graph 类型与 descriptor，并让相同原 NPY 内容共享不可变 buffer；未调用原模型类构造器。全部 3,063 图的实际最大 descriptor visits 为 943,869，固定门仍为 4,000,000 visits / depth 256。1597 份唯一 NPY 内容合计 26,706,456 字节，固定独立缓存上限为 128 MiB。

独立正常作业固定 240 秒 / 2 GiB / 1 CPU，内部工作上限 180 秒；实际 wall 76.871295 秒、user CPU 75.930960 秒、system CPU 0.403893 秒、peak RSS 335,176 KiB。原科学作业与本次只读成本分开，不能用后者替换原作业失败或费用。

## 证据交接

权威独立审计 ZIP 为 10,068,504 字节，SHA256 `8d4f6d0c9b773c3eb58df3b2ed81ce890fef668415baef6d1aea27ec10efd170`，69 个完整成员。原 ZIP 留在 ROG；确定性 gzip 运输副本为 1,861,370 字节，SHA256 `273e32931520dc46668e2bf5ef89ad8d9cf1a95c2524fb21c9587b610aca022f`。本机完整解压后重算原 ZIP 全 SHA、所有成员 SHA 与 CRC / EOF，全部一致。

`FINAL_HANDOFF.json` 和 `PUBLICATION_INDEX.json` 列出完整源码、正常控制、原件、全部审计报告、原失败及远端权威档案的位置。`SAVED_SIX_MODE_SUMMARY_BEFORE_FULL_AUDIT.original.json` 是早期投影，保留其 `full_independent_audit_passed=false` 原字；最终验收另见 `READBACK_RESULT.original.json` 与 `LOCAL_COMPLETE_TRANSPORT_REVIEW.json`。

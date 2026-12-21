# R2 共同最坏 context 的已有逐叶数据：最小只读提取合同

## 已经确认的字段位置

已按正常 Git 完整取回并静态阅读实际写入源：

- `actual_ndu_assessment.py`，Git `496220f29ebef58f818ae9a0331ce38c8f664295`，21,617 B：`assess` 保存每 context、每 law 的 73 个 `leaf_probabilities`，以及九个节点的原 `policy_f32_hex`、精确归一值和 Hamilton 计数。它保存四模态的加权均值，但没有把每叶四模态质量完整另存到 assessment 顶层。
- `neural_media_tree.py`，Git `ae8ae423f7811f6b896e9da2039fe07a426b9b0f`，24,665 B：`tree_record` 保存全部 76 个 payload 的精确质量分数，73 个叶的 `payload_ids`、深度和计数，以及九个原 policy 节点；`text_memory_tree_record` 增补持久 encoder 路由信息。
- 实际 R2 coordinator，Git `e68e71857d9b02b024f674750c0dcb3efe78b201`，118,093 B：`archive_tree` 把该完整 record 作为 `TREE.json` 写入每个 ZIP，并附 checkpoint、输入/目标身份及全部媒体存储索引；归档方法是 ZIP_STORED。`load_anchors` 已消费同一旧 archive 结构。

因此，所需数据已经由原科学过程保存。**无需重新运行网络或 decoder 就能取得每叶四质量和重建三 law 概率所需的原政策词。** 这项结论来自源与已冷验原 archive pins；本包作者还没有打开 ZIP 原字节，也没有预填提取成功。

## 为什么最小菜单是四份 ZIP

共同最坏点是 context 2 / P14_03。固定读取：

1. 已接受的 5f668 half 锚点的 context 2 archive；
2. R2 full 的 context 2 archive；
3. R2 half 的 context 2 archive；
4. R2 quarter 的 context 2 archive。

四个原 ZIP 合计 4,414,829 B。INPUT 列出完整只读原路径、bytes、SHA256、checkpoint 与原 manifest 路径；FILE_REQUIREMENTS 同时给出完整 pins。

提取器只复制各 ZIP 中的原 `TREE.json`，保持 UTF-8 原字节。整个 ZIP 先按原 SHA 全量核对，因此不会把不同媒体原件里的树记录混入。媒体文件只核目录/存储元数据，没有调用任何媒体 decoder。全部 ZIP 都是原来的 78 项：TREE、CALLS 与 76 个媒体文件；本合同不读取 CALLS 正文、不输出媒体 payload。

这四份 TREE 支持下一份固定纯数据菜单的 **36 个候选×law×模态坐标**，即 3 候选×3 law×4 模态，在同一 context 内完整保留四模态。它不能冒称覆盖整个 cohort 的 288 个 M/P 坐标。若以后需要后者，FILE_REQUIREMENTS 已列出全部 32 个原 ZIP（35,316,344 B）；它们不属于本提取器的执行菜单。

## 原概率和质量怎样连接

原 TREE 的每叶四质量可按
\[
q_{\ell,m}=\mathrm{payloads}[\mathrm{leaves}[\ell].\mathrm{payload\_ids}[m]].\mathrm{quality}
\]
读取。九节点三 law 从保存的 F32 概率词及原精确归一构造；下一纯数据程序可以按实际 allocator 固定定义重建，并与 TREE 中的 normalized probabilities、integer counts 和既有 endpoint 的质量均值逐项核对。

实际 leaf_law 源明确：动作 0..3 对应四模态，动作 4 为 STOP；后续物理分支按第一动作及两次固定创新排成 73 叶。由该索引可确定，本次 \([3,2,2,3,6]\to[3,3,2,2,6]\) 是条件动作名额从视频索引 3 移到图像索引 1。此信息仍不决定最终四模态期望影响的大小，必须结合叶质量求和。

未来的分解仍用预先写明的交叉项归属：
\[
\Delta Q=\sum_\ell p_{\rm new,\ell}(q_{\rm new,\ell}-q_{\rm old,\ell})
+\sum_\ell(p_{\rm new,\ell}-p_{\rm old,\ell})q_{\rm old,\ell}.
\]
第一项包含交叉项。每个物理叶按原索引保留；不能只用合并的 public class 平均来替代物理叶概率。

## tie 与 cell margin 的边界

TREE 内保存的五个原 F32 policy 词及精确归一值，足以在下一有理数据程序中计算：

- 11 个残余名额的精确 floors；
- 五个 fractional remainders；
- 原小索引优先的排序与 winner 集；
- floor 的上下边界距离及 winner/loser 余数差；
- 锚点与三个候选的真实 normalized p 变化。

这些距离应作为精确值报告，不事后挑一个“足够近”阈值来决定 near-tie。概率空间中的余数差，也不是神经参数空间的安全步长。四个离散点并不能证明所有中间参数的 p 单调，亦不能证明任意正步跨界。

本提取器只核字段存在、身份和有限结构；它不计算上述概率、余数、M/P 或媒体质量，因而没有提前作 near-tie 或因果归因。

## 执行与失败保全

作者只写源并做静态文本/身份检查，未运行 Python、import/AST/compile、H 或任何科学程序。ROOT 审核后唯一执行。新输出目录固定为：

`/home/qian-qi/HeptaRuntimeTasks/ndu-roundcontext-r2-focus-tree-extraction-v1/actual_one`

原目录只读；新目录必须不存在。脚本只创建原四份 TREE、RESULT、MANIFEST，正常为六件。异常保留已经复制的真实前缀与可出版的 FAILURE，仍退出非零；早期准入失败或硬时限终止，以 ROOT 原终态和日志为准，不补造缺失的 TREE。

预算：工作 8 CPU s /15 wall s，出版累计 10 CPU s /20 wall s，RLIMIT_CPU 11/12，建议 H 外层 25 s、256 MiB、100% CPU、nice 15。原件及源码/INPUT 预计完整读取 4,436,623 B；只做一次完整 ZIP SHA pass。每 ZIP/TREE 最高 2 MiB，累计读写分别最高 8 MiB。所有这些上限都是拒绝门，不是事前完成保证；实际输出大小与耗时等待 ROOT 正常原件。

全部主体流程置于 main 函数作用域，JSON 写出 helper 名为 json_bytes，未把 helper 与 loop 临时数组复用同名。静态检查不能代替实际完成；ROOT 若发现准入失败，应保存原失败并按真实原因处理。

## 后续交付边界

ROOT 只需把四份原 TREE 文本及提取 RESULT/MANIFEST 的真实完整 pins 交回。随后另冻结 context 2 的三 law、四模态 M/P 与精确 tie-margin 数据程序及其计数，再按授权一次执行。当前已完成的 R2 288 slack 诊断、全部拒绝、原保留 80/96 和 thetaF=null 都不改变。

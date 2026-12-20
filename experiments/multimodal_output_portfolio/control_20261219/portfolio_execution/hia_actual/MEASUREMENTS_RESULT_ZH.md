# HIA 原始逐例测量的完整接收与独立核对

原 `x230/1a290ca2320-774e-a3b4` 评估的完整 measurements 已接收。原结果为 **unchanged**，并未产生新 image 或执行 adopt。此次只恢复、核对保存记录，没有重新运行模型、Core VM 或 native 程序。

## 原件与恢复路径

`measurements.json` 为服务端原始 193,986 字节，SHA-256 为 `f0ba8c8105f1beed0a15c90fda6a2f3a7e49a9a5517a52260dfc7660be3ff34e`。三页原字节长度分别是 65,536、65,536、62,914，按原页序拼接后与完整 artifact 摘要一致。

最后一页没有重新申请计算。对原读取 job `x230/1a2910263f5-774e-a6d2` 查询，取得 succeeded、exit 0、完整输出与终态发布记录，再按原 stdout 游标读取五段，共 70,216 字节。完整 worker stdout SHA-256 为 `07ae321efdb125b46051941b60218c31170e1b1595f88a78ecaec5b8d888aa5a`；其中 `hia_read` 的末页绑定同一个 artifact，`next_cursor=null`。原 unknown 观察仍保留在 `PAGE_RECOVERY.json` 和 operation log 的历史中。

## 实际核对结果

`verify_received_measurements.py` 使用 Python 整数解析全部原 JSON，保留 `2^64-1` 等边界输入，不经过 JavaScript binary64 转换。独立核对包含：完整页与原过程游标、冻结 workload 身份、Core/ELF 身份、全部输入和返回、VM 账本、native 与 VM 的完整原 observation 数组、终态和时间总和。

| 项目 | 原评估与接收核对结果 |
| --- | --- |
| 冻结 workload | 60 个原输入，全部存在且顺序相同 |
| 合法 / 拒绝输入 | 52 / 8 |
| native 返回记录 | baseline 与 candidate 各 60，共 120 |
| VM 返回记录 | baseline 与 candidate 各 60，共 120 |
| 返回不一致 | 0 |
| native image | 两侧均为 `61f682cd4c76af7ee14bb3c9934f0687014ae5cd1186e96f28845a7df35079af` |
| 目标与实际结果 | `artifact_bytes`；两侧 13,712 B，改善比 0，unchanged |
| 额外执行 | 本次接收未调用 native 或 VM，未 adopt |

Core 的明确语义是：令 `D=2^40`，先检查 `draw<D`、`first_count<=D`、两个 component ID 均小于 3。合法输入按 `draw<first_count` 选择第一 ID，否则选择第二 ID；非法输入返回 `2^32-1`。程序只比较整数与传递 ID，不作溢出敏感的计数乘法。实际记录覆盖 0、1、`2^32` 附近、`D` 附近、u64 最大值及非法 ID。所有 VM 记录分别为合法 14 步、拒绝 13 步，allocation/owner/loan 项均为零。

两侧原 native 时间合计分别为 142,564 ns 和 138,009 ns，均包含 ctypes FFI，warmup 为 0、每例仅一次。两侧是同一 image，且时间并非本次优化目标；这些值只作为原始运行证据，不据此报告加速。此前独立完整组合桥接的 131,072 次 native 调用是另一份实现符合性实验，也不合并成独立质量校准样本。

## 仍需保留的两个原件缺口

截至 `ORIGINAL_PROCESS_STATUS.json` 中的 2026-12-20 01:49:33 UTC 观察，完整 cost ledger 的下一页原 job `1a290f78e63-774e-a666`，以及 native proof receipt 的原读取 job `1a290d9b3af-774e-a4aa`，均返回原 job 目录不存在的错误。该错误不能证明任务从未执行，也不能确定其历史终态。因此这两个原件仍记未完整接收，没有换 key 分配替代任务。

已保存的 `machine_proof_evidence.json` 与这里的有限 workload 返回核对是不同证据：前者有自己的受限机器模型及假设，后者只核对实际保存的 60 个输入。完整 measurements 的接收关闭了逐例返回缺口，没有扩张为全语言健全性、GPU/张量后端、全模型训练或性能提升结论。

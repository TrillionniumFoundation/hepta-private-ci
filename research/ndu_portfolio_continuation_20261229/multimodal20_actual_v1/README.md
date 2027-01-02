# Multimodal20：固定合成资格的实际原件

本目录发布已完成的一次固定资格及其独立审阅。实际作业 `1a2cdd1cb3d-13a23-5a19` 退出码为 0，完整进程树已退出；本次发布没有再次执行候选、参考或模型。

## 实际范围

- 20 次候选调用：10 次返回、10 次预期拒绝；保存 11 个候选点与 5 次数学 backup。
- 参考保存 11 个点、5 次根求解及 1,400 次 h 计算，另核 34 项解析关系。
- ROOT 对 18 个节点值和 35 个梯度坐标的 53 个原始参考数值逐项比较，全部位于原 P256 区间内，没有使用原参考的 `1e-65` 扩边。
- P02、P09 的保存目录包络达到 `GAP_REACHED`；P10 保持 `RESERVATION_LIMIT`，其 lower、gap 和 selected policy 的未知字段原样保留。
- 候选保存计量为 1,024,587 reserved units、1,024,715 attempted units。实际模型调用和训练调用均为 0。

## 原件与交付

`actual_originals/` 包含原 ZIP 全部 259 个成员（展开共 1,837,405 B），其中 258 件由原归档 manifest 逐一绑定。原件包括 113 个冻结源码文件、最终 AUTH、126 个科学文件、84 件参考前封存原件、18 个环境身份，以及真实退出、两流和收取记录。

`archive/` 保留原 9 个 ZIP 字节分块、1 个 receipt 分块及原交付 carrier。原 ZIP 为 563,290 B，SHA256 为 `21e3077d911190f1cde5fa3b3ebfa064dd5977a202334390453434f8fd3ae8f8`。每个分块与完整 ZIP 都已实际核对；逐成员 CRC、字节数与 SHA256 全部一致。

原 carrier 和 ROOT 早期接受记录中的 Library pending / TRANSFER_GAP 是当时原始状态，没有改写。后置 `delivery/ROOT_LIBRARY_SAVE_V1.json` 记录原 ZIP 已保存至 Library 的 version 0，ID 为 `libfile_fde3_f-50bfe1930784819186559e9f53804e24_8da960a3c0b48191a74898256d846263`。本次没有重复上传该 Library 文件。

`recovery/` 保留旧本地副本缺失、一次过长工具读取被截断及随后分块取回的全部数据收取历史。这些是读取与运输记录，不是科学重跑或候选失败。原始源码里的 SOURCE_ONLY、旧审阅状态和时间标签都保持原字节。

## 解释范围

本次通过仅限已经冻结的合成概率与数值资格。自然条件律校准误差、真实在线规划费用、完整物理成本和整树内存硬上限仍未建立；没有证明真实四模态语义 encoder / decoder，也没有实现动态物理资源分配。这里的固定目标不等同于后续随机持续时间目标。

ROOT 实际接受见 `reviews/ROOT_ACTUAL_ACCEPTANCE_V1.json`，完整独立原件及精确算术读回见 `reviews/ROOT_ORIGINAL_READBACK_V1.json`。出版保持普通 fast-forward、完整原件与并行上游变更。

# 选中完整输出的同内容保全已补齐

本补充将远端 R1 已完成执行的两份选中 logits 和 hidden 全部关联到 Git 二进制对象。原 abfe3a2832499049c79bebd231fba30a75c89830 内文字与原始回执保留，不修改其中“当时待完成”的历史状态。本次未重新执行 Gate、模型或数值日志解码。

| 选中输出 | 字节数 | Git blob |
|---|---:|---|
| SELECTED_A_LOGITS.f32le | 6438912 | b6d41a4d267360f7cf713261eb38e99c068846f4 |
| SELECTED_B_LOGITS.f32le | 6438912 | de0528b17fd680a809e87c0b0296b4f30dd47173 |
| SELECTED_HIDDEN.f32le | 32768 | 03e963a4b18c48955e44990644acde825275ed8d |

A/B 从 runtime_reconcile 已保留并核验的原 parent_a/parent_b NPZ 字节取得；重新核了两原 NPZ 完整 SHA、每件三个 member 的 CRC 和 NPY 头，只复制 logits.npy 的原始数据区。NPZ member data offset 为 16922，NPY 头为 80 字节，所以 raw payload 起点为 17002。它们不来自另一轮远端 replay 输出读取。hidden 来自原固定 capsule 的相同原始字节。

本次实际 replay 先已检查 64 份选中完整词表与父输出逐字相同，并给出输出 SHA；新物化的两个 raw payload 完整 SHA 与这两个实际输出 SHA 相同。完整 provenance 文件区分 worker 的原件/CRC核验、此处的身份相等检查，以及真正科学执行时的全字节比较。没有用仅摘要推测数组内容，也没有重新计算 logits。

全部三二进制对象及两份实际 JSON、stdout/stderr、H 原始终态和 source/executable 身份均已关联到本包；没有创建重复 ZIP。Git repository 为 public，文件名中的 private 不表示访问控制。Git 创建响应/树项身份与大小已核；这不冒称新增一次全部二进制 Git 下载。原完整 ZIP 的本地 .part 没有被读取，local V1 仍为 0 派发。

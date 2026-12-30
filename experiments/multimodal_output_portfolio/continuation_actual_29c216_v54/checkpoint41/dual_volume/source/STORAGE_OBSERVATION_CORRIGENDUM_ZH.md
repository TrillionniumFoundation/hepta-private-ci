# 双卷观测范围更正

本附注绑定源清单 `984a737d378d7591331c9c9e9f049fb2d148266062a5e47282b344882130d1da`，不修改冻结源或历史报告。

`RESOURCE_PROOF_ZH.md` 第 6 节的历史设计文字写到 controller 必须保存文件 `st_blocks`；实际 `storage_snapshot.py` 没有采集每文件 `st_blocks`。实际保存的是两卷 `fstatvfs` 可用字节和 inode、root 身份、完整 placement-link 原字及稳定 token；其他源码还记录逻辑预写 reservation 和 ZIP write high-water。

因此本包不能声称已经观测每文件物理块数，也不能声称证明 ext4 物理占用峰值或获得独占空间 reservation。逻辑内容上限、部分写入失败不退款及全部 ZIP 写入上限不受此定位差异影响；文件系统额外开销仍是明示的条件假设。根后续实际观察与准入单独保留，本附注不填任何未来通过状态。

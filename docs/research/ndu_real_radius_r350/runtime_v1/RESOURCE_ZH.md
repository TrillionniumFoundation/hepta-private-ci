# 事前固定资源与可检查计数

这是一轮有限的 R350 已保存点重评，不是求解器搜索或神经训练。所有上限在运行前冻结；失败后不改菜单、不换账户接着算。

| 范围 | 冻结界限 |
|---|---:|
| seed / 每 seed proposal / 每 proposal context | 2 / 8 / 4 |
| 原 Work 实例 / 单实例 hit / 总 parent hit | 2 / 2,000,000 / 4,000,000 |
| 原整数参数位数 | 4,096 bit |
| radix 构造 / 区间 NN / saved-control | 16 / 64 / 64 |
| 新 residual 根包围 | 320，非新根搜索 |
| context / split 比较 | 32 / 16 |
| 新初始基线 / solver / Torch F/B / 采样 | 0 / 0 / 0 / 0 |
| 旧私有输入 tar | 3,499,785 B |
| 原数据成员 / 加索引后成员 | 163 / 164 |
| 原成员字节 / 加索引后字节 | 20,943,307 / 20,968,207 B |
| gzip 展开的 tar 流上限 | 22 MiB，含 tar header/padding |
| 旧输入逻辑读取总帽 | 96 MiB |
| 新单个结果 / 新原始写入总帽 | 2 MiB / 32 MiB |
| 新 evidence 文件数量 / 审计 trace | 512 / 1 MiB |
| evidence 自读取 / archive 输入读取帽 | 各 64 MiB |
| 新 archive roundtrip 展开上限 | 40 MiB |
| 唯一压缩 archive | 小于 4 MiB，不自动分片 |
| 整体新工作目录硬合同 | CPU600 的 1 GiB 工作文件帽内 |
| 地址空间 / CPU soft,hard | 1 GiB / 550,560s |
| 科学 / 收口 / alarm / 父 wall | 480 / 580 / 590 / 600s |

旧输入读取的保守式为 2×3,499,785 + 22MiB + 20,968,207 + 20,943,307 + 20,968,207 = 92,947,963 B，小于 96MiB。对应物理 tar 两读、完整 gzip 流、成员接纳、逐个消费、成员后验。实际输入原字有各自独立 pin，cap 不替代一致性。

新 source JSON 总部署原字另限 1,536KiB，单个源≤2MiB；两 private input 各<4MiB、总<8MiB。完整 source JSON 实际字节由构建 manifest 再核。公开 LAUNCH.py≤262,144B。source 前后和 launcher/source JSON 回读、archive 回读分别记录，不冒称在父数学 Work 中。

1GiB 地址空间和各字节帽是执行拒绝界限，不是声称所有 Python 分配已逐条计价。主要保留量为约21MiB旧原件、≤22MiB展开流及其短期副本、≤32MiB新输出和≤40MiB roundtrip；旧文件不再次物理复制。实际入帽不足即保首错停止，不扩大资源。

只有完整原件与实际双流证明成功，才能报告完成。当前 source/AST 阶段的次数全为零；宣告次数是单次未来菜单的上界或成功完整性检查，不是已执行结果。

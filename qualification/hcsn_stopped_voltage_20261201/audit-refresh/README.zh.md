# 主线变化后的第二次全仓快照

美东 2026 年 11 月 30 日 21:37:26 再次固定 Git 远端公开的整张引用表。较 20:23 的第一次快照，本次从 24,670 个引用到 24,707 个，存活引用包括工作分支、PR 头和合并引用、标签及服务指向。主线为 a50fce5fce9a09bfc276b37dcb9f56bd179d8ab4，有 11,268 个文件路径、11,131 个不重复正文，119,173,858 字节。重新读完这些正文，核对 Git 对象身份与独立 SHA-256。

24,707 个引用合计可以到达 90,919 个提交、426,127 个树、236 个标签对象和 396,350 个不同正文，正文精确大小 30,448,428,925 字节。与持久的前次冷审相比，这次完整复算全部 3,642 个新增正文、488,919,700 字节以及所有可达历史元数据。两次本轮快照之间又增加了 518 个不同正文、101,646,563 字节；有些来自此 PR 正在补充的实验。整表广告和正文清单都有可复算的内容摘要。

主线在首轮快照以后修改了 175 个路径，包括原生 tabular supervised runtime。研究分支 #7635 在 19c5714dc40056a0d656c04a17a843146d564fe7 归档第 88 轮，新增了 23 名留出受试者的 144 个手机/手表配对窗的结果。成段缺测下首达的额外收益为 +.00674 nat，按人区间 [−.00577,+.01858]，未达到原 .01 门槛。#7660 在本次快照仍指向 978549db24bf0a352466b4b0bd95b0e50ec051f8。[第 88 轮原记录](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/19c5714dc40056a0d656c04a17a843146d564fe7/qualification/hcsn_joint_flow_20261130/continuation/rounds/0088/conclusion.md) · [合并到主线的运行时变更](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7629)

在本目录运行以下命令可重建独立快照。全范围是对象和内容身份的审计；主题语义审查沿研究与产品入口、实验源、证据和对照展开。存储对象的完整性和每行代码的人工语义阅读是不同计量。

```sh
python ../audit/verify.py --graph /path/to/full-promisor-index.git --delta refs-delta.json --out /path/to/fresh-output --fetch
```

[第二次快照结果](snapshot.json) · [第一次快照和基线](../audit/README.md)

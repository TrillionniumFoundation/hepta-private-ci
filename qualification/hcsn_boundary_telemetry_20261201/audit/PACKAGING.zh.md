# 固定全仓审计清单的分片保存

远端 CI 在 commit `19a60900206032573dfff8491c5e4539bbdab154` 报告两个新二进制文件超过既有 512,000 字节上限：完整路径清单 882,419 字节、完整引用快照 774,198 字节。此次只改变保存方式，没有增加大小白名单，也没有删除审计记录。

[snapshot_index.json](snapshot_index.json) 保存原文件名、原压缩 SHA256、原解压 SHA256、记录总数，以及每个独立可读分片的长度、起始序号和 SHA256。11,268 条路径记录按原顺序分成四个 JSON 数组；24,765 条引用记录按原顺序分成五份 TSV。每片单独 gzip 压缩且低于原上限。

原始大文件仍可从上述历史 commit 获取。原 [current_main_summary.json](current_main_summary.json) 与 [current_refs_summary.json](current_refs_summary.json) 中的原始摘要保持不变，不能把重新打包伪装成重新读取了远端仓库。

重组验证命令：

```bash
python qualification/hcsn_boundary_telemetry_20261201/audit/partition_snapshot.py
```

该命令逐片校验，按起始序号重组，检查原始未压缩字节摘要，并在本次 Python/zlib 环境中重新生成原 gzip，检查其摘要也一致。实际验证结果为 11,268/11,268 路径记录、24,765/24,765 引用记录，原始字节及原始压缩文件 SHA256 均一致。不同 zlib 版本可能产生不同压缩字节；这种情况会明确拒绝压缩摘要一致性，原始内容摘要仍可用于独立核验。

重新采集固定 checkout 时，先运行原 `current_snapshot.py` 生成本地完整文件，再对该目录使用 `partition_snapshot.py --source <目录>`。远端引用是观察时刻的快照，不应以现在的引用列表覆盖旧证据。

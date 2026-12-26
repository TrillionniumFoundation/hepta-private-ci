# 原始 NPZ 无损 Git 归档

本目录的 COEFFICIENTS.npz 是原实验 70d5… / study_run_v2 的完整原文件。FIT_INPUTS.npz 因 GitHub 连接器的 MCP 单请求 16 MiB 上限，以两个原始字节分片保存。分片没有解压、数值转换或重新序列化。

重建命令（Python 标准库，无需 NumPy/模型）：

```sh
python3 rebuild_raw_parts.py FIT_INPUTS.parts.json
```

可以使用 --out 指定另一个尚不存在的输出文件；目标父目录必须已经存在。脚本拒绝任何已有目标，包括同名符号链接，先检查按 offset 排序后的连续覆盖、逐片长度和 SHA256，再验证整文件长度和 SHA256。通过全部检查后才使用同目录 hard-link 原子发布；并发创建目标也会导致拒绝，现有文件不会被覆盖。

通用字段定义见 RAW_PARTS.schema.json。manifest 使用 schema="raw-byte-parts-v1"，output 含 name/bytes/sha256；parts 含相对 path、offset、bytes、sha256，可附 git_blob_sha。path 相对于 manifest 所在目录，不能离开该目录。git_blob_sha 是 Git 对象编号，内容完整性由 sha256 核对。provenance 可记录原来源。重建器不执行 NPZ 反序列化，也不修改 Git 引用。

原始 FIT_INPUTS.npz：17,810,025 字节，SHA256 3808619e95c586d1cd87ec1df14016e6928f4245cdb5083f0881d64e81b4b916。
原始 COEFFICIENTS.npz：7,357,562 字节，SHA256 fccc1d0e147c6c1e86436705d3bcf10b175c004fa49fa3b2561e8949e743b39a。

NPZ_ARCHIVE_RECEIPT.json 保留来源版本、全部 385 页的偏移/长度/SHA/调用耗时、上传结果以及单文件请求被拒绝的原始回执。ARCHIVE_VERIFICATION.json 是独立 Python 文件完整性和重建行为核验，不是数值实验重跑。上传 blob 后由 root 负责将这些对象写入研究分支。

所有归档只读取原始产物；原实验没有为此次归档重跑。传输调用耗时可重叠，不能把它们的总和当作实际经过的墙钟时间。

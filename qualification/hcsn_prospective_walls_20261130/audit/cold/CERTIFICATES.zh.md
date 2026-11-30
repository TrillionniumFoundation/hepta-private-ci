# 冷镜像审计分段校验

原始 Git 引用广告保存在 [advertisement.tsv.gz](advertisement.tsv.gz)。解压后的 SHA-256 应与 [COMPLETE.json](COMPLETE.json) 的 advertisement_sha256 一致。分段证书见 [segments.json](segments.json)，包括元对象、历史内容、引用尖端内容、命中研究主题的逐行清单。原始全量清单由保留的镜像及 [cold.py](../cold.py) 生成。每段对应顺序输出中的连续记录。

# HCSN 文件与分支清点方法

日期：2026-12-29。本清点提供逐条路径和引用，**不是2,547份文件或257个分支的逐份内容审读**，也不以目录或分支数量认定能力已经实现。

## 文件清单

固定基线为 `4d328bcbf01400e869a8cb0206411a577e471ec0`。在 `/tmp/hcsn_85cbbb4d4f72/hepta-current` 读取 `git ls-tree -r -z 4d328bcbf01400e869a8cb0206411a577e471ec0` 元数据。全树24,303条目，选择type为blob、完整路径忽略ASCII大小写后含字面`hcsn`的条目，共 **2,547行**。未使用`--long`、未为清点读取blob内容、未抓取缺失大blob。

[HCSN_FILES_4d328bcb.csv](HCSN_FILES_4d328bcb.csv.gz)字段为`commit,path,blob_sha,mode,object_type,family,category,extension`，按完整path排序，UTF-8编码、LF换行、标准CSV引用。extension为最后一个文件名后缀，不判断实际内容。

category只由路径首段决定：

| 首段 | category | 行数 |
|---|---|---:|
| .github | repository_configuration | 1 |
| codex-rs | rust_workspace | 42 |
| experiments | experiments | 139 |
| qualification | qualification | 11 |
| research | research_records | 999 |
| tools | tools | 1,355 |

family共107组，机械规则是：`tools/hcsn/<子目录>/...`归入`tools/hcsn/<子目录>`；直接位于`tools/hcsn`的文件归入`tools/hcsn/_root`；其他路径取前至多两级目录，不含文件名；无目录则记为`_root`。完整分组计数见manifest。

路径未含`hcsn`但与Cell、HIA、PFT或owner相关的源码不在此CSV内。此前架构审计另行阅读了相关依赖，不能将命名清点称为全语义依赖审计。

## 分支清单

输入是已保存的 `/tmp/hcsn_85cbbb4d4f72/audit/remote_heads.tsv`，含6,285条refs/heads，SHA256为`3f2003d12c9c9e17d5423af26bb03a16d9ead56993eec903949d587a76343c50`，与归档`research/hcsn_stem_field_20261229/audit/remote_heads.tsv.gz`解压字节相同。

选择短分支名称忽略ASCII大小写后含字面`hcsn`的引用，共 **257行**。[HCSN_BRANCH_REFS_257.csv](HCSN_BRANCH_REFS_257.csv.gz)字段为`snapshot_sha256,ref,branch,head_commit,namespace`，按完整ref排序。namespace是短名称首个`/`前的部分；无`/`则为`_unprefixed`。

此步骤没有重新请求远端全量分支、没有下载或审读257个分支内容。引用保留历史快照，不能理解为生成时远端所有最新tip。main单独刷新至`a73eafa8c5b99c4383c07b321d3d71b3c6f9c798`，见[MAIN_DELTA_a73eafa_ZH.md](../MAIN_DELTA_a73eafa_ZH.md)，该时间不能替代历史分支快照时间。

## 文件身份

| 文件 | 数据行 | 字节 | SHA256 |
|---|---:|---:|---|
| HCSN_FILES_4d328bcb.csv | 2,547 | 558,526 | f1e6c2a77be8edaf803cf6b5f1c6bab232bdeea52dcedaa4fcaf9c105fd18cf8 |
| HCSN_BRANCH_REFS_257.csv | 257 | 55,147 | d6a6d38cdfb78e38e47c800353f626eb5d085d0b1cc4be7ea97c0edf725a7afc |

[HCSN_INVENTORY_MANIFEST.json](HCSN_INVENTORY_MANIFEST.json)保存规则、计数和身份，并标明`blob_contents_read=false`、`content_review_claim=false`。

仓库交付的两份CSV使用gzip无损压缩，表中的原始字节数和摘要对应解压后的内容。

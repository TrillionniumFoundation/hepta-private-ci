# 固定 Git 树结构恢复

此目录只恢复 Git 对象中的 path、mode、type、Git object SHA 和 blob size，不是原来已离线的全 blob SHA-256 内容清单。没有重新读取全部文件内容、重跑审计或改变原审计覆盖结论。

通过 ROG 的无凭据公共 GitHub API 读取两棵固定 recursive tree，未发送 Authorization，均核实 truncated=false：main 7dbed7e359f00a64af682449c248624fe734c2d7 含 12636 个 blob；研究 5bc4e02ac61f4af60343c6fbbacd5bfd96923755 含 15142 个 blob。

git_tree_structure.jsonl.gz 为确定 gzip 压缩的 UTF-8 JSON Lines。每行包含 entry（path/mode/type/sha，blob 含 size）与 trees（该完整条目属于哪些固定树）。按完整条目去重后为 19202 行；目录 tree 对象也保留，blob 数和全部 entry 数分别见 STRUCTURE_RECOVERY_MANIFEST.json。

清单中的 sha 是 Git 对象 SHA，不是文件内容 SHA-256。manifest 内的 SHA-256 仅用于标识本次 API 响应及压缩清单字节，不能充作缺失的逐 blob 内容 SHA-256。Git LFS 指针如有仍只是对应 Git blob，没有解析外部大文件。

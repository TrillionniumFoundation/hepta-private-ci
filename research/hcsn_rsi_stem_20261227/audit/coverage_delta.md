# 9仓路径树覆盖缺口补全

2026-12-27。原41仓snapshot与已有审计文件保持不变。本补充闭合此前9仓GitHub API大响应transport缺口；41/41默认head现在都有完整路径树，主仓HCSN分支范围沿用原审计。

| 仓库 | 原snapshot SHA | 文件/gitlink项数 | 方法 | HCSN命名路径 | 索引有效路径数 / 已不存在 |
|---|---|---:|---|---:|---:|
| NDU | `419b467c6db6460959e4bf26c6089b1c17861c3f` | 24,044 | API逐子树 | 0 | 54 / 0 |
| hepta-runtime | `ba4ff924efcf02d166394bf6da010631de2f4eac` | 11,667 | Git partial clone | 0 | 7 / 0 |
| Trillionnium-Chain | `660e56ddb933c9a30740599d86ea932d07dc6f5e` | 41,872 | Git partial clone | 0 | 0 / 0 |
| HeptaTorch | `05091ee89fe406c88e60e42c07880a7608359339` | 190,989 | Git partial clone | 0 | 0 / 0 |
| HeptaKernel | `9e5067515937d10b27ecdf3ec7e056eb32a6ec9f` | 23,127 | Git partial clone | 0 | 0 / 0 |
| theta-theory | `60981c4f1329b25bcca94971ef9ddc686521ce15` | 34,004 | API逐子树 | 0 | 0 / 0 |
| RAZR-SLIDE | `92d80fbef80bef4cde8dc7d759399f19fe8ba7ce` | 25,595 | API逐子树 | 0 | 0 / 0 |
| AI395-native-WMMA | `d182bf1094f5016236d49bb1bb5065473712f095` | 16,274 | API逐子树 | 0 | 0 / 0 |
| heptavideo | `2c94329f5e31b44f312b50dc9c04e3a3338db427` | 44,800 | API逐子树 | 0 | 4 / 0 |

只读克隆采用验证TLS、depth 1、single branch、filter=blob:none、no-checkout，没有下载模型大blob或改动他人的工作树。5个私有仓在本地没有HTTPS Git凭据，改用已有连接权限的GitHub API；先固定commit及root tree，再将过大响应按子树拆分。每个完成子树都明确truncated=false，最终pending=0。API证明记录包含每个子树SHA和路径前缀；完整TSV固定每个blob/gitlink SHA。

九仓没有文件路径本身含HCSN，因此未发现遗漏的HCSN命名文件。原索引有效匹配仍需按内容解释：NDU以跨仓审计引用为主，hepta-runtime为数值/权重运行时关联，heptavideo为资源/证据关联。HeptaTorch/theta-theory此前编码文本假阳性的判断不因路径树补全而变成科学代码。没有HCSN命名路径不等于没有内容提及，不能从此宣称逐行审完所有仓库。

所有条目与路径文件、SHA256、索引路径缺失差异见 `coverage_delta.json` 与 `tree_refresh/*_snapshot_tree.tsv`。原41仓覆盖清单和snapshot未覆盖重写；本补充不扩展为所有仓库的所有历史分支审计。

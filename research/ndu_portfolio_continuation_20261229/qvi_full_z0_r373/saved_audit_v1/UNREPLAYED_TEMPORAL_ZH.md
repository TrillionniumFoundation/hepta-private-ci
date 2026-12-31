# 24 项未单独双落盘的瞬时检查

父源码 qualification/qvi_full_z0_qualify_v1.rs：
- 16105 B，SHA256 69b6d12a529e781572dee8ae708ef19a856e5e81e5a740ff0c18fed37c1186e8。
- 原整包 bcbd81d0d85b28d7113a9b4e9b649ad70b3d60f4，232927 B，SHA256 56eff6ed9f90bb5afb0ac5e30fc402125f4087c111c00d929d6eef7ffd82cb64。

group() 的第 172 行把 split 初态存入内存 before；第 173–176 行做超界/零步检查，并由第 176 行 c.same 比较 before 与当时 inspect。第 178–183 行创建早期 checkpoint/resume、调用 early.finish() 验证 Incomplete，再由第 183 行比较同一 before 与 split.inspect。这两次 c.same 的两个时间端点没有各自 file.put。

原持久化 tag10 在第 155 行，是另一条 whole 路径的初态。split 的首对快照由第 195 行 restore 调用生成；restore 第 97–106 行将 tag100/101 的完整 words 写入。它们发生在这两个瞬时检查之后。因此 whole tag10 与 split tag100 的完全相等可以作为独立跨路径端点关系，不能冒称两次原瞬时 c.same 的独立保存重放。

| 分组 | 组数 | 初态每次比较 words | 未双落盘检查/组 | 未重放 words |
|---|---:|---:|---:|---:|
| N=80，两个 TraceMode | 8 | 591+5×80=991 | 2 | 15856 |
| N=16，两个 TraceMode | 4 | 591+5×16=671 | 2 | 5368 |
| 合计 | 12 | — | 24 | 21224 |

| 原直接保存关系 | 每组原 words | 扣除两瞬时 words | 组数 | 可直接复核 words |
|---|---:|---:|---:|---:|
| Omit, N80 | 13979 | 1982 | 4 | 47988 |
| Omit, N16 | 8828 | 1342 | 2 | 14972 |
| Retain, N80 | 293531 | 1982 | 4 | 1166196 |
| Retain, N16 | 69756 | 1342 | 2 | 136828 |
| Omit/Retain 核心 Output | 428 | 0 | 6 | 2568 |
| 合计 | — | — | — | 1368552 |

1,368,552 + 21,224 = 原报告的 1,389,776。原执行成功事实不删除；本审计不把后者计入 independently_replayed_original_word_comparisons。额外 12 条 whole 初态 vs split cut0 比较共 10,612 words，另列 additional_cross_path_relation，不归入原缺口的补证。

这属于原保存覆盖范围，不是新发现的模型数值错误；没有重跑、改计数、修改驱动或增添候选。

# 已曝光队列排除审查

日期：2026-12-27（America/New_York）。本次仅检查既有源码、结果和已公开旧 prefix 成员；没有读、下载或哈希 parquet，没有 tokenizer、模型、新选择或候选计算。

## 已用范围

[EXPOSED_COHORT_LEDGER.json](EXPOSED_COHORT_LEDGER.json) 完整保存本谱系 137 篇文章的 split、dataset revision、article_index、文章 SHA、first64-token SHA、任务号、原顺序与源 commit/blob。所有摘要都有直接来源，无缺失；137 个文章 SHA 与前缀 SHA 分别互不重复。

| 队列 | split | 原 seed / 选择 | task IDs | 篇数 |
|---|---|---|---|---:|
| study train | train | 2026122201 合格48篇前32 | 0–31 | 32 |
| study protection | train | 同48篇后16 | 32–47 | 16 |
| study development | validation | 2026122202 | 48–63 | 16 |
| study test | test | 2026122203 | 64–95 | 32 |
| AE target | train | 2026122211，排除原48篇 | 0，八个位置 | 1 |
| AE heldout | test | 2026122212，排除test32 | 1000–1015 | 16 |
| tail Stage B | validation | 2026122213，排除dev16 | 4000–4015 | 16 |
| AQ fresh8 | validation | 2026122214，排除dev16+tail16 | 1000–1007 | 8 |

因此 validation 必排除40篇；test必排除48篇；train已有49篇。索引按split命名空间解释，test索引不能直接混入validation。跨split比较文章与first64内容摘要。task号只在单次运行内有效。

validation原顺序：dev16 为 17,12,56,18,57,9,52,53,58,32,43,51,15,37,24,59；tail16 为 7,40,42,1,50,11,21,4,47,6,31,48,20,33,39,25；AQ8 为 2,55,46,5,44,30,29,0。

## 来源与重复暴露

账本 sources 精确绑定 source381 下的 study RESULTS（blob40afb1f4…）、失败 RESULTS（e0f0f674…）、tail COMPARISON（5b631099…）、AE RESULTS（2be0e0a5…）。AQ原件绑定已发布7a4dd7c下的 RESULTS：blob d58681fb34d0ce0dd78ea92275f7a9455a238034，43051字节，SHA256 6ab299243b900066b0d0328ce7a5d705fe06a2eeafe9e36118b589e949509ebd。

AQ保存的dev16/tail16排除身份与各自原结果逐项相同。最初study的embed_out失败前已读validation，但保存的dev16与正式run完全相同，没有新增16篇。AE protection也重复原16篇文章，只是另次hidden观察。旧缓存重放和artifact-only核对不是新队列。

## 选择语义与前缀核对

固定WikiText revision b08601e04326c79dfdd32d625aee71d232d685c3、原Pythia tokenizer及文件SHA均在账本。原data_model.articles按顶级标题分组并保留section行；select_articles/select_excluding按固定NumPy permutation遍历，先排除索引，再要求至少129 tokenizer tokens，不按损失或命中过滤。普通位置63/127，AE目标位置63–70。固定抽取后检查文章SHA/first64重复，冲突失败、不补抽。相关协议与函数路径见 AQ_SOURCE_CONTRACT_INDEX.json 及账本source引用。

旧study的first64只从已有Git blob ab1749eaf2d7b00bc8dd9a0c14ea83f589613924读取。原OBSERVATIONS为135503字节、SHA0c2b7e96aacb5cbfe86f14ef83a3b7dc10420d62548c69669a511c44ca9120ed；只解压四个旧prefix_tokens成员，核对NPY dtype/shape、payload、-1 padding和两位置共有前64一致。摘要是64个signed int64 little-endian token IDs的512原字节SHA256，不含header。其他旧结果自带tokens，使用相同编码；未解码文本、未读取hidden/labels算损失。

## 后续边界

后续须先冻结候选、源/协议/binding、排除账本、规模与seed，再执行一次登记选择；不足/冲突保留失败。本次没有选择新规模/seed，没有判断剩余合格数量。

另读的Dec17 fresh_model协议使用Frankenstein/Time Machine，Dec20 functional_kl DATA_PROTOCOL使用tinyshakespeare；不增加WikiText validation行ID。已查研究树元数据不是全仓内容审计。此账本只覆盖固定study/AE/tail/AQ谱系；接入其他使用相同revision的谱系时须补其实际已用身份，不声称全部分支/仓库/历史会话均已排除。

旧运行已经打开数据文件；后续“新队列”只指本谱系此前未选择/评估的文章，不表示文件从未读取或预训练未见。原AQ mean/worst2失败保留。

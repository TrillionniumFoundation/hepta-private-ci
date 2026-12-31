# 历史对象核验，第 36 批

承接 [上一份对象位图](history_receipts_33.json)，本批新增 280 个不重复对象，4,759,903 字节。身份核验 280 项，结构核验 0 项，未新增数值复算。累计 **42,863 / 44,762** 个对象有记录，余 **1,899** 个。

原 42,322 项按原批次混合深度保留。之后累计只核身份 535 项，核到结构 6 项，另做数值分析 0 项。本批按主路径一级目录汇总为 experiments 24 项，qualification 132 项，research 60 项，tools 64 项。其中 log 223 项、stderr 29 项、stdout 28 项。

见 [核验层次与数据边界](HISTORY_RECEIPTS_ZH.md)。日志及可能含个人信息的记录只核字节，不展示内容。使用固定原件和 [通用核验程序](history_receipts.py) 可复核位图、摘要和层次计数。本机使用完整私有别名映射重放，逐字节一致。

```sh
python3 -I -B history_receipts.py "$CACHE" history_receipts_33.json --ledger "$LEDGER" --proof history_receipts_36.json > checked.json
cmp history_receipts_36.json checked.json
```

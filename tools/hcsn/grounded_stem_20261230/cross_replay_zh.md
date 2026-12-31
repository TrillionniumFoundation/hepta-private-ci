# 中文复跑勘误

[cross_score_zh.md](cross_score_zh.md) 末尾的示例把评分输出摘要写进了审查输入摘要的位置。历史说明保留。正确命令如下，使用[评分前的独立提交](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/f7ce47f974c47607f57a9709bc514e3f90e599d7)保存的审查文件摘要。

```sh
node cross_gate.cjs score cross_review.json e6e80e8fbd0414bfe628cf4871a69480d632d92a8b3821f122be665d45e9fe63 cross_test.json | cmp - cross_score.json
```

已从已封存的聚合文件独立复跑。正确摘要返回 0，输出逐字节等于已有评分，SHA-256 为 `04a62d28ad9470a0bd9ccd33f13cfcb7de4bd068901006884cd5531b97b9ff66`。错误摘要返回 1 并明确报 seal mismatch。[执行记录](cross_replay.json)保留正负两项。未再次读取原始测试对话或变更任何候选。

# 12 月 25 日晚的全仓增量审计

[第三次记录](REVIEW_ZH.md) · [检查程序](snapshot_current.py) · [分支和主树](fourth_census.json) · [文本去重](fourth_across.json) · [主树变更](fourth_changes.json)

美东 19:44:45 冻结 5902 个远端分支头。解析 5898 个不同提交、5862 个不同根树和 94980 个 Git 树对象，文件位置计入跨分支重复共 85876753 处，未遇到外部 gitlink。按名字匹配 HCSN 的分支只有 247 个。按原路径规则匹配 2812 个头，其中 2565 个分支名不含 HCSN。按既定类型与路径在全头去重，读取 14781 个源码与文档对象，共 125507551 字节。7830 个 Python 对象中 7828 个可解析，两个失败对象与上次相同。没有用分支数推测独立实现数量。这个范围不含每个历史提交的所有二进制内容，也未运行每个分支的持续集成。

[main 5bb826a](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/5bb826a44b29a15edfb3edafcae25be5f0c24461) 的全部 18918 处文件与链接共 320557735 字节。按原规则路径命中 1238，另有 32 个仅由内容命中。相对 c85ff8b 新增 592 项，全部在 [WSP 研究目录](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/5bb826a44b29a15edfb3edafcae25be5f0c24461/research/wsp_continuation_20261225_3b67)。仅两项新增直接命中。一项在 paired_statistics/design_source/joint_protocol.json 限定离散合成世界适用域，另一项在 research_contract/SIX_MODULE_INTERFACE_BOUNDARY.zh.md 区分 E6、HCSNQ001、HCSNPD01、Q24 与 Pocket4。主树中既有神经元和服务代码没有因此变化。

## 确认与新增实验可比的对象

[原模型结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5bb826a44b29a15edfb3edafcae25be5f0c24461/research/wsp_continuation_20261225_3b67/pythia_same_support/results.json) 的六道题均在第六层第 55 号单元编辑 257 个数。两种 TP0 阈值和 TP0+ 都在六题提高主句目标间隔，却均未越过零。固定同支持 Adam 32 步只解出方向题。主句目标与四个共享前缀分别计分。同题的开发和评估复用主句。

按这个差距制定[全词表约束方案](VOCAB_PLAN.md)。已冻结的旧实验不能证明同一参数集合无法达到目标。新实验在本研究分支进行，不改动任何其他分支。原 T4 申请的[观察记录](contract_cloud.json)保留从分配未知到确认无分配的过程，内核提交为零，不能作为 GPU 计算结果。

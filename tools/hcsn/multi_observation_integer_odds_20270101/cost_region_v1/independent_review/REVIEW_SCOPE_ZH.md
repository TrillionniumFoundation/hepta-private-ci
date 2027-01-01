# 独立静态审阅与最终执行的版本边界

INDEPENDENT_REVIEW_ZH.md、ADDITIONAL_TESTS.json、REVIEWED_SOURCE_MANIFEST.json 均逐字保留。reviewed_source.tar.gz 含 manifest 所列 10 份当时源码，可在本目录解包恢复 reviewed_source/ 路径；每份成员的字节数和 SHA-256 均已核对。

被审 cost_region.py 与实际执行版本一致：a098f9b68a519e72e1388183d7083c9307cedafe58bc4999a1841e303ecc0529。静态审阅 driver 是 fa03afa3053837bcdc05a0575ba0c3fd4653bef66c7fae7d782731b9df1d771b，实际冻结执行 driver 是 ac27158e5c8c33b21225fff7d61d1ea740eb798fd9385729181dab7cd69644b8。两者身份分别保留，不把旧报告伪称为对最终 driver 字节的独立审阅。

最终冻结协议纳入了独立建议中的闭单点、纯上下界交叉、单独 envelope 失效三组。它们已经在真实 127 项结果中出现。其余实际 observe/源占用篡改建议和可选无界半直线保持提案状态；本次没有把这些未运行建议计为已验收。

当前 THEORY_ZH.md 也包含冻结前加入的三个解析例子，因此与历史审阅快照的理论文件哈希不同。历史原文及其明确身份保存在 reviewed_source.tar.gz。独立审阅是数学和源码静态审阅，科学执行次数为 0；真正 Colab 执行与释放由 colab_validation 原始结果和回执证明。


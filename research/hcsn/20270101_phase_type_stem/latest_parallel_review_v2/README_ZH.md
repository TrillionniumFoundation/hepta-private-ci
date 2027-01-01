# 最新并行研究的有界独审

本目录保存两个独立范围：固定 cfd4bcd0 的 15 个 Git 对象与记录一致性核对，以及固定 5965ebe7 的四对象联合状态／预算反馈审阅。均没有新增模型、优化器、测试或原生执行。

`CFD_BOUNDED_REVIEW_ORIGINALS.tar.xz` 包含原审阅目录、15 份精确 Git 读取、初次多一个 LF 的保留副本、元数据脚本和结果。内部 ROOT_BUNDLE_MANIFEST 逐件登记长度和 SHA；外层 BUNDLE.json 绑定压缩文件。inspect_records.py 只能在展开后的原布局中复核存盘记录，它不会重跑所审计模型。

同目录 CFD_REVIEW_ZH.md、CFD_READSET.json、CFD_MACHINE_REVIEW.json 提供可直接阅读的摘要与源链接。JOINT_STATE_AND_FIXED_BUDGET_REVIEW_ZH.md 单独绑定后继四个 Git 对象。两个审阅都不覆盖其全部并行变化路径，不将记录里的合成 BP 更新计入本轮知识直接赋权。

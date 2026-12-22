# 两仓主分支增量：固定至 Hepta 06cb

只读观察以 Hepta main 的 06cb7eee504efe93169ab68fc1e5e504a3ab2c67 为终点，对照此前 d636347fce6be76881ec890a65a1e9b12fea583e。完整 56 个根条目比较显示，变化只在 research 与 tools；codex-rs 树仍为 72e4b67887554cc41f7750496b1edd9687cde22c，AGENTS、构建入口和依赖没有变化。[完整报告](package/REPO_MAIN_REFRESH_20261221_ZH.md)保留两次读取和范围限制。

同期 Chain main 仍为 59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88，研究分支仍为 7ee5bbbc91eeaa509079194ff3e2f6755b46bf1f，两次观察一致。这是固定身份的快照，不表示此后远端永不变化。

54 个文件保存 HCSN 14 个实际叶级变化的库存、七份修改源码的前后原件与差异，以及选定研究报告。主线研究结果按原报告引用，没有重跑模型；首次 compare 返回的 300 个文件不被当成全部研究叶级差异。新研究材料不自动提升生产代码资格，也不改变 Chain 当前受限 learner/router 定位。

原字证据见[包清单](package/MANIFEST.json)、[源码快照清单](package/SOURCE_MANIFEST.json)、[完整根树判断](package/ROOT_ASSESSMENT.json)和[HCSN 叶级差异](package/HCSN_COMPLETE_LEAF_DELTA.json)。本次发布整理没有新科学、Rust 或仓库状态写入。

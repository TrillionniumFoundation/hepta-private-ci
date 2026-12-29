# 原生向量资格的 codec 范围更正

原 README_ZH.md 的“未执行 codec”如果指整个科学过程，范围过宽。原文件按初次发布清单保留；本说明更正其范围，不修改原始源码、结果或运行。

科学入口通过 mm4_inputs.load_public 准入两行既有公开四模态输入。run_vector_qualification.py 为该独立输入 recorder 声明 cost(decode=8)，实际为每行四模态，共八次已有公开输入 decode。

准确表述是：本次执行八次已有公开输入解码；没有新 hard 输出 serialize／compose／hard scoring，没有 private target 释放，没有基础 encoder forward。17 个探针图自身的 decode=0 与整个作业的输入 decode=8 属于不同计数范围。独立档案读回器没有 codec 或目标调用。

此更正不改变 17 个新物理图、136 LINEARIZE、8 VJP、四方向各两步长的实际结果，也不需要重跑科学工作负载。

补充独审来源：[24af9fd 独立源码与证据审阅](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/24af9fd674520ef34f261eec4f3ac6f34059950a/experiments/multimodal_output_portfolio/mm4_native_reverse_20261227_9325/root_independent_review_v1/INDEPENDENT_REVIEW_ZH.md)。根代理另行核对了已发布 runner 的输入 recorder 与 load_public 调用。

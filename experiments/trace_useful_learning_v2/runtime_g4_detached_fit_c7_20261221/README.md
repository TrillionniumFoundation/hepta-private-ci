# 实际 g3 → g4 后台拟合

这次安装 C7.1a、C7B、C7.2、C7.3 的最终组合实现：完整 21 个源码文件直接从已发布 C6 的 codex `41ad1330a70f779c4076d122af4e04ab439872fb` 变为 `586a6dcace5e36fe877adb8c8a649fb1c49b9364`。固定 g1 优化锚点与已采用的实际 g3 分开绑定；worker 计算期间可运行同一 owner 的推理，完成时复验当前模型、epoch、原始来源和新授权。

- [完整实现与范围](package/README.md)
- [精确最终源码及直接安装](package/final-source-v2/FREEZE.json)
- [原生 102 PASS 日志](package/gate-attempt1/gate.log) 与 [原生 JUnit](package/gate-attempt1/NATIVE_JUNIT.xml)
- [root 独立核对](root/C7C_ROOT_REVIEW_20261221_ZH.md) 与 [逐项结果](root/ROOT_C7C_FINAL_REVIEW.json)
- [完整 235 文件清单](package/MANIFEST.json)

本次一次完整门槛包含全部六项 C7B 与七项 C7.3 新案例。先前取消运行、fixture 失败、格式化整理和封包修复的原始记录均保留。返回的是 fitted g4 candidate，实际运行模型仍为 g3。

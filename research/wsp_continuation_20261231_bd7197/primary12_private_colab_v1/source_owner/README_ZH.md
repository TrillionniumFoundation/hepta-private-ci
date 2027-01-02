# 原保护12维：四次有界精确规划的私有 Colab 包

这份包准备一个新的、单次、正常私有输入执行。HCSN/EWMA各作原父后验加权L1最小和加权L2最小两次尝试，起点固定为原current a0；354保护行、原零q母体预算4和old24不变。有限active-set最多64轮，独立KKT核验才允许连续最优结论。20个手写checker病例单列计账。

原数学源曾独立源审通过，当前没有执行这四次规划。新输入适配器只从原748086B StageA ZIP取9个已知原件，整包SHA和9成员身份均强验；混合TRAIN JSON会完整解析，标签/latent字段不会进入新目标。本轮不读已暴露64流。

新source entry约33KiB，15正常private inputs、无需NumPy；metadata/source和最终执行权限分离。详见 PROTOCOL、EXECUTION_HANDOFF_ZH.md 与 OBJECTIVE_UNITS_ZH.md。QP objective_value=物理后验加权L2平方的一半，结果同时给2倍；不冒全字段物理量，不产生F32字段。

所有函数计数都是计划上限或真实完成边界；失败中的内部未返回工作标UNKNOWN，不当0。原JSONL每事件fsync/readback后才恢复生成器。CPython45秒alarm不是OS硬界，60秒正常provider合同须实际独立绑定。输出完整失败前缀，绝不因失败或退化删样本、换目标或重试。

宿主准备时离线，新文件先存不可变Git。实际部署、AST/compile-only、metadata与science状态须分别由后续原字回执说明，不从此README推定成功。

# 连续控制 projected Armijo 修正版：独立定点复核

**结论：本次只读复核通过，所报两项问题及新加 checkpoint 链检查已落实；不构成资格运行结果。**

1. `projected_search.py` 先逐元素判断投影位移是否为零。非零位移的平方范数下溢为零将显式抛出 `FloatingPointError`；内积非有限或不严格为负同样拒绝。`1e-200` 梯度负例已列入待执行资格，不会再将这种情况称为驻点。
2. `verify_projected_search.py` 的连续 4 步与 2+保存/加载+2 步比较，现在用数组 dtype/shape/bytes 与规范 JSON 比较，兑现所声明的该人工实例字节一致检查。它不声称任意平台或任意输入都字节一致。
3. `train_allocation.py` 核对 history 的编号、相邻 before/after digest、拒绝时参数不变和末次 after digest 与实际 checkpoint 参数一致；资格包含末端 digest 被改的拒绝例。该链是内部一致性校验，不是外部认证。

数学范围仍是预先固定坐标的可行域 F；24 次回溯耗尽、浮点位移为零和数值失败都不能升级为全局最优或精确梯度零证明。本次未执行优化、资格或数据实验，未修改科学源码；准确源 SHA 与初版问题证据的关联保存在同目录 `REVIEW_FINAL.json`。

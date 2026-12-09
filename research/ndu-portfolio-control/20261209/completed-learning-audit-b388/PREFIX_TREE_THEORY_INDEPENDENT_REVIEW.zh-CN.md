# Prefix-tree harmonic 值界的独立审阅回执

独立 core 审阅者核读 `ndu-harmonic-law-grid-b388/PROOF_AND_IMPLEMENTATION.zh-CN.md` 第 8.2 节及 `nested_value.py`，回报未见公式阻断。该审查为只读数学/源码，0 神经执行。

核查结论如下：

- 半曲率 A=i beta/(i m+beta)^3、相互条件独立 child 的均值方差上界 range²/(4n)、Lipschitz 传播以及 Jensen 向下偏差方向成立。
- 改变深度 d 的一个独立基础创新至多替换一棵值域为 range_d 的后续子树；沿祖先均值和 Lipschitz 传播后的根影响为 product L * range_d / N_d；该深度 N_d 项的平方和给出文中 S。
- bounded-differences 方法分配 alpha/2 时使用 log(4/alpha)，与逐节点条件 Hoeffding 的总 alpha/2 相交仍保持至少 1-alpha 的覆盖。
- 有理 ceil-log2 上界和 dyadic 向上平方根不会因数值舍入缩窄置信界。

审阅强调四项不能省略的前提：固定时间 i/beta profile、独立基础创新、完整不可变状态 clone、全域定义且有界的随机核。receipt hash 和一棵成功树不能证明这些前提。先前已声明的拒绝域之外仍有数值限制，因此不能把本界的条件结论写成对原始神经实现所有浮点输入均无条件有效。

所审 reader SHA256 为 `583b8d96f62c8bf09118b014535a68c7f2e00b1d55e2cfc7a8425280a6b0569f`；接口 seal 为 `76cbe356735243054d51e0bb2691cdecafdc87863f8930de68d2bc81718ba46d`。这里是独立审阅消息的落盘记录，不把它冒充新的全树神经实验。

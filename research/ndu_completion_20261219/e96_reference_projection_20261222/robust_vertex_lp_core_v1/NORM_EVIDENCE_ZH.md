# 原件纠正：方向盒是无穷范数，不是 L1

本报告只读原代码和保存结果，未重跑rank、LP、模型或Fraction核算。
原先把“norm=1”解释为L1的摘要不成立。以下三份完整CHECK明确字段 equations.norm_inf=[1,1]：
- 7103/CHECK.json：5604 B，0593a78ae16dacc36e2871354cc76a12cafb09d875bf890bee9b4bdb119ef77e。
- 8207/CHECK.json：5606 B，e4bfaf84734995cb63f6f999bbd4bb8efbf5ea9b688a1f40b5781694bf1030fd。
- 9301/CHECK.json：5604 B，b7c8e719e5965853076e9517364f3fe0cbd04abe17955ae97709d696d181273e。

它们的根是 /home/qian-qi/.cache/ndu-e96-sparse-reference-result-282018167c22-v1。
三份原文在本包 references 中逐字保存；大整数保持十进制原字，未经过JavaScript Number重序列化。

原 sparse_nullspace.py（5674 B，240594e8d68d211002551da9677057b8680be8670aedf45f772538470c637a8d）
依 M=max(1,max|c_i|)构造 z，并逐坐标取max(abs(z_j))作为norm。
原 check_saved.py（8519 B，6051f77ff0caf614ed5d328b87862d45f838c2a9aaa6bbe89124320f60fa6536）
独立逐项核Bz、根内积、max(abs(z_j))和support；验证字段名也是norm_inf。

原 mixed96 CHOICE.json（801 B，83de97749a6608a1f9cbda51b195696783049d95f48979739d5f185dc8bc82e5）
固定两个块 r=rho=1/16，k=0..7，三seed一致；不是L1规范。
实际7103/CANDIDATE_0.json（60161 B，91d54509eb3523c3fe97fcc8350032806d924a852a91cff6a412469da69f25e5）
也保存old_radius=1/16、rho=1/16、scale=1。未重新形成这些字值。

后继方向允许 ||z||_infinity<=1；零方向可行但不算根严格改善。
正最优的齐次盒问题在 ||z||_infinity=1 达到边界；这不等于 ||z||_1=1。
旧Bz=0是旧均值零空间算法的选择；新硬目标是全部污染顶点<=0，不加入该等式。
源码的L1只出现在正确的盒支持函数/对偶上界，不改变原物理步长。

本包没有新的候选、端点评价或可行性结果。全部实际状态仍以原H与原件为准。

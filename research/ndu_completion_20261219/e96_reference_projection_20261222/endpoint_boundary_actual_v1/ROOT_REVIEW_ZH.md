# Mixed96数值合同：20项实际有限检查

日期：2026-12-22（America/New_York）。

真实H 1a2a7e0539e-d253-1bb1c；request digest f377f6d0791c3ff79953410136d43d5ba92dddfcdb7af42e104e7fd2a29a007a。实际退出0、complete/durable/terminal confirmed；stdout1110 B、stderr0 B，两端EOF。

20个固定case全部passed，名称与原CASE_PLAN完全一致。9个形成后独立验证的对象中，5个qualified=true、4个qualified=false；后四个正确识别舍入损失或裕度破坏。另10个API负例按规定错误标签拒绝，1个直接位长负例拒绝。它们不被合并为“20个候选合格”。

form和verify各14次尝试、9次返回；3次原稀疏checker实际返回。没有模型、AD、NPZ、LP、rank search或真实端点评价；两个原proof/slot设置与三个人工固定基有各自费用记录。

覆盖了off-support负零保留、精确零与负下溢零、偶/奇中点舍入、仅一次向内调整、实际舍入破坏理想nullspace、k7、输入字/原SHA/旧步长/保存值篡改、布尔冒充整数、4097位原输入和32769位派生返回拒绝。最大有限字测试观察“不变而不合格”，不声称覆盖了实际溢出。

2份原件共870,546 B全部由Root完整回读并核SHA，870,321 B RESULT保留原字节文本。34件源/依赖首末相同；原runtime首末相同。核心有限检查wall 71206209 ns、CPU 71166727 ns；入口到RESULT前wall 386431616 ns、CPU 216334379 ns。这些时间不含Root读取与Git发布。

本结果关闭上述固定数学/字值边界的实际执行项。它与真实训练24槽的实际构造和独立验证分别保留；真实双角色模型端点与全局NDU五门仍由后续新实验检验。

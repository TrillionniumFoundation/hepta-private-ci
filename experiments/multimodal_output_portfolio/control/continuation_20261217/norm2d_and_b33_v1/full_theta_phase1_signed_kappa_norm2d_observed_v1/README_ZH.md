# 单轮 signed κ：等价整数归约与阶段观察

本包是新的静态实现身份。它从同一原始 θ0、同一已接收48条 native F32 VJP 开始，不消费旧失败前缀中的部分norm作为科学输入。旧作业1a2961a5430-d253-1580的exit1/INCOMPLETE_FIXED_MENU及其独立数据接收原件保持不变。

两项改动分别审阅：

1. exact norm以一次五lane二维int64 scatter代替五次一维scatter。全部1495桶、Q/2^446与最小dyadic σ的成功结果相同；新增stack一般上界33,084,920 B，原parts仍同时存活。没有性能保证。
2. 记录固定214个范围的原始CPU/wall/rusage，共428个边界。它们只作观察，不改目标、方向、λ、预算或验收。失败时保留真实部分trace；完整正常日志并不替代科学验收。

原科学菜单完整保留：文本adapter/head0四块原字冻结；重新计算全部2304 GᵀB；signed κ−Q0、195行、16×16 sweeps、原γ和行预条件、exact coefficient L1及两项proxy门；三个λ都作真实模型/codec/三律/三profile/288位置评估。额外nonreg仍是诊断，actual exact filter与原96κ保持；无eval、无新VJP、无目标臂、无自动采用。

资源仍为CPU0单核、100%quota、nice15、1GiB cgroup/swap0、180 CPU/240工作wall/250发布wall。正常57文件菜单不增加：观测只进入PROGRESS_FINAL与RUNTIME摘要。只有ROOT可stage并唯一执行，任何失败不能被自动重放或省略案例补成成功。

阅读顺序：THEORY_ZH.md → 两份完整SOURCE差分 → INPUT.json与WORK_BUDGET.json → PROCESS.json → OBSERVATION_RECEPTION_ZH.md。不可变Git全文是本地offline期间的完整保存来源；本地不存在的文件不应被描述为已落盘。完整代码未由作者执行/import/AST/compile。新科学结果、实际速度、候选可行性均尚未知。

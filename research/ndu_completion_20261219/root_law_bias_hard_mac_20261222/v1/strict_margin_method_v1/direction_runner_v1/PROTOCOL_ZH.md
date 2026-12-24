# 三组保存参考的严格余量 LP 与 24 个字值槽：SOURCE ONLY

## 1. 这次固定的问题

输入只来自原 S2 的三个完整 CERTIFICATE JSON：7103、8207、9301。
分别读取保存的 g0、g1、g2、c 与 64 个原始 binary64 bias 字。
不读取旧 S3 实际端点，不重新提取成本、梯度、模型权重或 NPZ。
输入文件、原 S2 父结果和实际发表回执的完整路径/字节/SHA 固定在 INPUT_BINDINGS 与 PHASE_directions。
原结果与旧失败全部保留。本包只新建独立来源目录和未来独占结果目录。

令 a=(g0,g1,g2,−c)，非零行按各自精确 L1 范数归一为 v。
每 seed 只进入一次 strict03 solve，求 max κ，约束 v_i·u≥κ、||u||∞≤1、κ≥0。
精确对偶是 min ||Σ λ_i v_i||1，λ≥0、Σλ=1；输出由完整 primal/dual 同值独立核对。
方向固定 d=u/16。这个目标是四个保存参考共同的一阶余量，不宣称最大化 root NDU 主目标。
零参考行单列；非零行 κ=0 只阻断共同严格一阶改善，不推出真实 q+ 或全参数空间不可行。
资源、算术、IO、身份、时限等任一失败均保持 unresolved/incomplete，不能代替 κ=0。

## 2. 两个不同的实际准入

本来源必须先发布并逐文件正常分支全文和 blob 回读一致；入口核完整 inventory 与其回执。
三 seed 请求还要求独立有限资格的实际成功回执，不能只凭资格源码存在。

资格固定为 qualification_source_v1 的 SOURCE_FREEZE：
696ad982a0141e87d8215352a15659d2740199a7efe64bef7ae0e0f38eecc39c。
新入口核资格实际 H/父/子 exit0、三个持久终态、双 EOF、正常分支发表与完整父结果。
完整父结果必须保留 34 项实际核验、ECHILD、源/runtime 首末相等和该资格完整来源 inventory。
margin_certificate、margin_simplex、strict_slots、Output、Owner、saved_streams 与 runtime 清单在两包间逐字相同。
资格不覆盖新三 seed 控制器的所有路径；本控制器还须独立源码审阅、发布和根单独授权。
没有资格→三 seed 自动链。当前三 seed 执行次数为零。

固定原 S2 回执 SHA：
0697ea6786212132f17d11a9985c0b0dc9796206ce4fa2ec593ae96fd8daacbf。
原 S2 父结果 SHA：
ea6d8269ebb525d04850717d0561dcdf98f4b9a0c0c880d282c19927e033df52。
原真实三 seed 参考发表于 f4741968fb1a451d48f4420136f253fd7ac0bdcf。
这里只继承保存数据来源，不继承任何新方向、字值槽或真实端点成功。

## 3. 字值槽与独立核对

仅当保存参考的精确 κ>0 时，形成 k=0..7，t=2^(−k) 的八个候选。
每个候选从同一原始 bias 计算精确 b+t d，一次 binary64 RN-even。
若实际位移超过 t/16，每坐标最多一次向原字值的 nextafter；随后重新核全部实际半径。
不逐步复用前一个候选，不归一化已保存 d，不调整 k、半径或试验顺序。

对实际字值位移 s，四个门固定为 a_i·s≥t κ ||a_i||1/32。
所有内积、误差向量和门判断用确切 Fraction。
独立 verifier 不调用 producer 的 float(target)；它用相邻有限 binary64 的确切距离与尾位奇偶重核 RN-even。
再次核一步向内修正、全部 64 字、512 B 候选 SHA、四个实际参考门、字值误差与 1/4 根预测值。
调用方必须先以相同四参考和同一保存 proof 调用 verify_saved；strict_slots 自身不取代 LP 证明检查。

κ=0 或零行时仍保存八条 not_formed 记录，明确“不形成”和“未进行真实端点”。
κ>0 但实际字值门为 false 时保存真实失败槽；不得因失败换步长、半径或再次求解。
若某槽算术/字值检查超限或失败，记录该未完成槽并结束本轮，后续槽/seed 明确未运行。

## 4. 结果与费用范围

每 seed 保存完整新 CERTIFICATE、独立 VERIFICATION、SEED 摘要和八条 CANDIDATE 包装。
LP_PIVOTS 流保留所有完成 pivot；WORK_EVENTS 流在实际算术前 fsync 记录初始与 pivot 预约。
FRACTION_ROLE_RESERVATION 在进入任何 seed 前 fsync，固定输入解析、独立证明、槽 producer/verifier 的实例上限。
每个 Fraction 实例最多 20000 次受检返回值，分子/分母各不超过 16384 bit。
producer 的证明费用、独立 verifier、输入解析、字值 producer/verifier 分别保存；不合并成 simplex 的 scalar 次数。

每 LP 最多 20000 pivot、700000000 个登记 mul/sub/div；初始预约 scalar≤20000、proof checks≤20000。
每 pivot 预约 scalar≤34842。三 seed 最多 60000 个 pivot 预约与完成记录。
这些计数不是全部 CPU、整数/GCD/比较次数或模型 MAC；实际 wall/CPU、rusage、字节与 IO 另存。
父进程仅重核保存 primal/dual、完整状态/事件/费用、三个输入与至多 24 个字值槽；不再次求解 LP。
父端每 pivot 只解析两个受检 Fraction，独立记录次数；其时间和费用不混入 child scalar 计数。

## 5. 固定资源与一次性请求

REQUEST_TEMPLATE 只允许根填四个实际身份：本 source freeze SHA、正常发表 ref、source receipt SHA、资格实际 receipt SHA。
原 S2 input receipt 路径/SHA 已固定，不可替换为新梯度。
唯一 key 为 ndu-hard-mac-strict-margin-directions-282018167c22-v1。
H 上限 1200 秒、2 GiB、CPU 100%；child 截止 850 秒、owner 900 秒、父最终截止 1190 秒。
保持开始剩余磁盘至少 512 MiB、保留至少 256 MiB；结果根最终不超过 256 MiB，worker 预约不超过 224 MiB。
JSON 单件 16 MiB、单行 8 MiB、每压缩流原文 128 MiB。
输入源码/输出 gate、runtime 158 件清单、Linux owner/subreaper/进程组与 ECHILD 契约沿既有版本。
拒绝 -O，固定 isolated/no-site/-B、little-endian binary64 与 FE_TONEAREST。
父/子最终 manifest 后与 stdout flush 后都重新核截止，H 实际非零不能被较早写出的 passed=true 掩盖。

任何失败或 UNKNOWN 保留同一 key 的全部实际输出；不重放、不换 key、不自增限额。
本源码冻结只做 AST/JSON/字节和归档反读，不 import、资格、LP、模型、梯度或端点评价。

## 6. 与原目标仍分开的部分

实际接受仍需 root CE 严格改善、quality 非减、pixel error 非增、期望路径 MAC 非增和原 1/4 Armijo 五门。
本阶段没有运行其中任一真实门，也没有修改这些门。
保存连续 c 不能证明 q+ 硬成本；同样 g0/g1/g2 不能冒充量化后真实 evaluator 的梯度。
不填未知二阶、桥接、量化或浮点函数误差常数，不据局部 κ>0 保证八格中存在真实成功。
后续若要消费 CANDIDATE 包装，需显式读取 slot 子对象并核同一 proof/input 身份；旧 S3 flat schema 不直接兼容。
本次不派发后续实际端点，不采用新权重，不宣称共享参数/全局 NDU/真实 backend 已闭合。

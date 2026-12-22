# N6 单一共享 video head 行的整数事件候选

## 实际起点和范围

新载体尚未执行。作者仅做正常 Git 对象读写、源码和纯 JavaScript 检查，未运行 Python、Torch、LP、H 或修改 ref。ROOT 独占执行发布。N5 实际非零 mean/NDU 候选分别只通过 94/95/95 个原门；三个 resource 零对照通过 96/96。ROOT 已报告原 cold 的九候选、72 树逐字复算一致，最终三组都选 seed。它们的未准入目标上升不构成可接受训练进步。

context 2 在半步和四分之一步没有 Hamilton 变化仍违反 video 门，说明单独冻结 counts 不够。N6 因而直接处理真实 codec 整数事件。沿用 θF、原 θ0、半径1/8、train8、全部96原门及原 law/profile。当前参考要求 N5 三个实际 resource 零角色全部可行、目标一致，八个完整 ZIP 和 assessment 与已固定 seed 相同。

只改一个共享 video head 输出行：16 weights + 1 bias。其他827106个 F32 word 全部逐字保留。原 layout 的 offset 是字节：head3_w=2472908、head3_b=3259340；核心只在构造 word slots 时 //4 一次。实际 F32 写入后精确核 L1≤84/1024、box4、相对原θ0平方距离≤1/64。冻结指字节限制，不更改 requires_grad。实际 wrapper 保持 I/E/F=100；先重放152个原 video head，完整 head F32 hash 和 raw payload 都须与当前参考相等。

## 固定状态、law 和 NDU 的充分条件

每 context 的内部 video 输出是 initial、第一次 video refine 的两个创新符号，共24个。候选须保留24个**完整 raw payload 字节**，不是仅冻结选中的像素。其余早期模态参数不动，完整树还会实际核其输出。

原 public key 只含 h/mask、action 和完整 early raw；不包含 checkpoint SHA、候选标签或随机种子。from_checkpoint 使用零构造后载入全部参数，不调用随机 initialized。依次有 initial h/output 相同，first raw/feedback/public key 相同，advance 输入相同，后继 h/policy 相同。因此 conditional continuous/fine64/Hamilton law、公共分组、合法状态和 fee 均固定。最终仍核实际 policy_nodes、first_branches、全部 decoder 参数状态和叶路径/计数/fee，不以参数冻结代替观测。checkpoint SHA 的变化仅是归档元数据。

视频 q=1−SSE/D，D=12288×255²=799027200。128个终端 video 输出要求其他12287像素不变、选中像素 SSE 不增。预选正概率终端旧整数误差 d≥2，严格区间 |new−target|≤d−1 给 SSE降幅≥2d−1≥3。原 joint=sum(q)/8+min(q)/2，因而 joint增量≥3/(8D)。精确整数关系 3×2³²>2×8D 保证未量化 joint 跨过两个Q32单位；仍以实际584个叶 reward_q32_raw 非减和正概率至少一叶严格增加为最终门。

固定完整归一化 law、公共 partition 和图时，原 nested implicit cubic q8/9 对每个正条件质量坐标严格单调。沿严格改善叶的正概率路径逐层传递严格性，再经固定八 context 先验得到整体 NDU 严格增加。这里不依赖 θ 空间凹性或 HJB 全局最优。runner 还要求实际新 NDU lower > 当前零对照 upper、mean非减、三种law的 expected fee 完全相同，以及全部96原门。

## 单一有限提议

一次152×17私有特征的 F64 仿射 chart，分析扫描12288行的 bias-only 可行窗口；early 像素保持原 round bin，terminal整数误差非增，选定一处严格改善。内部 guard=1/64像素，严格窗口至少宽2^-18。排序固定为原 leaf count×保证SSE下降、窗口宽、bias位移、像素和调用索引。扫描无新head/LP/模型候选。

只对选中的一个事件求一次17变量共享系数 LP，另17个绝对值辅助量，≤339不等式，最小L1，原box和L1不变。highs-ds只产生提议：F64 atanh分箱不是IEEE/codec证书。没有事件、LP不可用、F32半径失败均记录无更新，不换行、不再扫lambda。

候选一次落成F32后，另152次真实head/codec探针检查24early完整raw、128terminal长度/其他像素/SSE，以及预选事件的冻结降幅。通过才生成一次完整8树，跑原96门和全部实际状态/law/Q32检查。原 evaluator 第一个槽位名 mean_lambda_1 仅是未改源码接口的内部兼容别名；本次不是mean-arm、九角色比较或三臂优势实验。

任何 warm 接受仍待独立 cold。没有 heldout/adoption、rawencoder完成、在线未知targets utility oracle或全参数global optimum主张。选事件和质量评价使用训练targets，属于监督训练局部步骤。

## 入口、真实成本和失败保留

只有一个新的create-only任务根和一个H请求。完整3文件bundle<512KiB；先纯元数据验hash和2源compile-only，再exec。21旧源原位置只读。私有TMP在首个subprocess前创建，事先要求任务fs至少3GiB/256空闲inode；只改本次自身H unit的MemorySwapMax。

最大实际调用：bank decode64；baseline head/emit/archive decode各152；proposal tanh144、GEMM1；LP1；candidate head/emit/decode各152；完整树 initial8/advance64/policy72/head608，每项codec608。总head≤912、decode≤976；新VJP/rawencoder/heldout均0。所有参数重建和扫描实际CPU也计入同cgroup。

沿用原warm900CPU/1200wall，发布930/1260，H1270，单CPU/2GiB/swap0/CPU5/nice15。RESULT计时是发布前快照，ROOT仍核原H终态、完整日志和最终成本。失败LP日志、一次checkpoint、探针prefix和完整树原件保留；硬终止可能阻止最终publication，不能伪称完整receipt。成功warm后才能固定实际bytes安排独立cold；本交付无预造cold结果。

# 第二轮 anchored 恢复：源码差分与数学独立静态审阅

## 结论与范围

已完整阅读三份初始差分、coordinator 的最终三行增量、相关完整函数上下文及理论 d5802b6e4dfda21c0c11489ed37220beabbcf297；未发现本次变更的静态阻断。原整包全文审阅继承 T 的 62cc18c12a91e941531d8bd7e35b7b5e5c74902e，前一轮独立接收器源码审阅继承 057401af087b49e65756eafe5322361b148de3c3。本件没有把继承审阅说成重新逐行阅读全部未变正文。

这只是源码/数学层意见。最终 INPUT、PROCESS 和实际原件字段闭包尚待独立附审；不授权本作者运行。作者未运行模型、范数、Gram、VJP、LP、codec、接收器、AST/import/compile/H 或项目测试，未移动 Git ref。只进行普通文本完整 Git 获取、SHA/字节身份、统一差分的正反全文重建和静态阅读。

## 冻结身份与精确变更

| 文件 | 原 Git blob | 最终 Git blob | 最终字节 |
|---|---|---|---:|
| run_anchored_restoration.py | c9fc25b68862716430dbc495baef5af68bf64608 | 459e7cb992219129009fbee402cead4e3b9c4e3d | 114395 |
| anchored_norm_matrix.py | bc98f810dc528246bd07f38d6ed93a5cd653bbdd | 67eab8fd5699d8f0c9a0257aefe923c0254cbff0 | 28053 |
| anchored_restoration_proxy.py | db4d5a2a4f00264b5a5f7417f05dfa40134e2832 | b47509d1885cca302cf98d85d562e21cbb12c566 | 16030 |

coordinator 初稿 27915be4006354b4da35e25d4659358f74365d95 对原稿为 8 hunks、58 增/42 删；最终增量 46fac13b17c9af8d0a4c875bf15404c41bc389a8 只补 3 行原件关系检查。最终完整差分 463e2fefb3d02f771ed02dd84f55f4734b55a4c1 为 8 hunks、61 增/42 删。norm 差分 a08ddbd9fdab2ebfe09896e69c30cdc141183b2c 为 1 hunk、6 增/4 删；proxy 差分 cbb5002e1f2d80b1e213d172f749838eb1b33532 为 1 hunk、1 增/1 删。每件均已重建完整前像/后像，逐字相等。MENU、IMPLEMENTATION、SELECTION、LP_OPTIONS、LP_CAPS 的完整赋值文本与原协调器相同。

## 三个参照不能混用

1. 原点 677ddee8fdf8751826202bf153a4b5ddf69e395777c13c0f4832d80aef360cb8 仍是所有最终 F32 参数总距离和原 Q0 诊断的参照。
2. 前轮生成/过滤锚 0f54dab2f46a6f386d1c4677597f4b9d30647c7b054f55596fb65222cdac08f2 只用于核前轮独立接收的真实来源。本轮不得把前轮 anchor_residual 称作原点残差。
3. 新锚 d0827d711b067bc0cc24d3e9737487fc4688d916a6170c8d2736d92efc43544b 是前轮 classifications/endpoints/candidates 的 index 1、lambda_1_2；本轮从它重建全部代理，并以它的实际 H、S 过滤。

admitted_previous_partial 显式核前轮 receiver schema/source/input/manifest、30126092 checks、partial/无 thetaF、完整三候选和新锚 index。最终三行将前轮 decision 的 norm_reference 连接到 677d，并将其 anchor_residual 逐字段连接到前轮 RATIONAL 的 anchor_quality。前轮 filter_reference 在 decision 和 classification 两处均要求 0f54。原 96 κ、坐标顺序、baseline_quality=原 Q0 仍逐行保留。

validate_current_anchor 又把当前所读 assessment 的 96 项质量和 κ 对到同一独立 classification，并核完整 H、S 和原 79/96 事实。retained_parameters 与同一 RESULT 的完整详情表相连；原始 manifest 中 half checkpoint/layout/assessment/8 树均改为同一个 lambda_1_2。新历史来源标签区分前轮和本轮，保留同名 lambda 的出处。没有改旧原件。

## 范数与保护链

remaining_radius 读取新的 anchored endpoint schema 与 index 1；核 baseline=677d、checkpoint=d082、generation_anchor=0f54、actual_radius_reference=original_theta0，以及完整参数词/保护词/自由 RNE 词数。保护四块继续对原点原始字节相等，包括负零。

对已独立接收的全词平方距离 q，最小整数 n 满足 n²≥2^20 q。名义余量 rho=(127−n)/1024；n≥127 仅表明这一固定方法没有正名义余量，不能推论原问题不可行。源码先出版 radius 记录，再由既有异常/前缀路径停止，不应被报告为完整三端点实验或科学不可行证明。

各新列在保护投影后重新计算 norm/dyadic scale，完整重算 GᵀB；精确表示系数 L1≤1 保证名义方向 L2≤rho。结合 ||anchor−theta0||≤n/1024 得名义总距离≤127/1024。若原已声明的 F64 每坐标误差≤2^-40、最终 F32 每坐标误差≤2^-23 成立，sqrt(P)<2^10 给总额外误差<2^-30+2^-13<1/1024；box 投影对盒内原点非扩张。此条件论证没有替代最终逐词原点距离检查。此审阅没有重算新的 q、n 或梯度。

proxy 唯一正文变化为固定 anchor SHA；共享初始层、非文本头、反馈、policy、48 原生 F32 VJP、allow_unused 的显式零、16 参数块和全部状态/head commitments 逻辑保持原字。固定原 4 个保护块只限定实际更新子类，不意味着已经训练完整可自由变化的全参数空间。

## 数学边界

理论关于单个整数样本向目标移动一步的 SSE 改善式成立，前提是其余样本、后继媒体和权重保持不变，不能当作共享网络可实现性结论。设 e=z−s，|e|≤1/2，硬/软质量差为 [-2Σ(z−y)e+Σe²]/(nL²)，Cauchy–Schwarz 给文中上界；音频评分 span 65535 与 feedback 的 32768 分母不同，理论已分开。

固定 reference 的一阶残差分解是代数恒等。O(||u||²) 只在固定拓扑邻域、二阶可微且 Hessian 有界时成立；F32 VJP/收缩/最终写回误差另列，codec/Hamilton 跨格误差不能由本恒等式自动控制。相同 canonical 叶对应和所有 Hamilton 节点计数相同足以固定该 law 的叶概率，但不固定其他 law 或未来候选。

实际 filter 为 H≤Ha 且 [H≤15Ha/16 或 S≤Sa−Ha/16]。Ha>0 时，第一分支严格降 H；第二分支在 H 相等时严格降 S，因此通过点严格降低 (H,S) 字典序。它不证明任一固定 lambda 必通过，不证明有限轮抵达 H=0。Ha=0 应按实际全部 κ 可行状态处理，不能沿用“严格进步”结论。

原 legacy 16 的五个 base quota 使残余 N=11；文中 floor 与 remainder 的大小索引严格/非严格条件正确。固定 policy 参数不足以固定 p，因共享可变状态仍可改变其输入。该局部 cell 论证没有被偷换为实际科学门。

## 不能省略的后续验收

最终合同必须明确绑定同一独立 RESULT/PARAMETERS/两详情、前轮完整 manifest 和 8 个 half 树；前轮完整接收事实与新执行成功分开。实际三端点即使 proxy flags 为假仍完整评价；96 原 κ、三分配律、文本、domain、四保护块和原点总半径都保留。没有 heldout/全局 NDU 参与恢复排序；恢复仍不是原全局 NDU 训练目标闭合。ROOT 真实运行和后续独立接收才能产生新的实验事实。

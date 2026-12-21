# F64 joint Phase-I：新共享伴随、有限方向与独立冷验

本包只准备一轮可行性恢复。它不声称已经找到共同可行点，也不启动 mean/NDU/资源三个训练臂。代码、输入和预算全部为静态交付；ROOT 唯一负责载体准入、实际运行、实际数据接收和 Git ref。

## 当前事实与新方法

当前锚是已正常独立验收的 half checkpoint d0827d711b067bc0cc24d3e9737487fc4688d916a6170c8d2736d92efc43544b，仍为79/96，thetaF=null。原半径原点始终是677ddee8fdf8751826202bf153a4b5ddf69e395777c13c0f4832d80aef360cb8。原32个κ重复用于continuous、fine64、legacy三律，不把κ改成当前质量，也不重新加入额外全96 nonregression硬门。

已有F32 primal/F64 continuous-lift共同链实际完成216方向、960 actor坐标与24真实前向值检查；独立v3接收完整16个F32前向容器、480 F64→F32 RNE词和72个偏置差。它保留原13个F32伴随失败及receiver-v2名称遮蔽失败。这些证据不证明全部新48梯度，更不证明硬codec目标可微。入口按七份原件精确针准入，不能以一个“passed”字样代替完整身份。

本轮重新构造8个quality图，以同一16块、827123参数产生48个完整原生F64 VJP。终端软反馈、flow、heads、policy和公开alias均经过已检查共同链。每图6个质量标量：三个非文字模态，各continuous与legacy锚定代理。legacy代理是 qH(anchor)+qC(theta)-qC(anchor)，不能预测Hamilton配额跳变；fine64提案复用continuous行，真实fine64仍独立验收。8个新前向容器必须逐字匹配正常v2在同一锚的原件。

新基底在四保护块投影后计算。所有原生F64词完整保存，先按整数二次幂归一再乘box余量；每个浮点阶段的非零→零单列记录。五limb/5115桶精确求的是实际represented v的平方和，之后dyadic缩放的舍入另计，不能把Q冒称最终B或原真实导数的精确范数。全部2304收缩重新计算，没有旧VJP、旧Gram或旧列尺度复用。

唯一HiGHS-ds子进程求原96 signed κ−Q的有限48列L1模型。结果经过exact represented-coefficient L1、原exact RHS和最小向上F64 RHS两种primal检查与有理弱dual。数值optimal、小于tol的残差或很小gap均不等于原模型精确零elasticity，更不等于96硬质量通过。两个proxy flag都不会短路三个真实端点。

## 三候选与冷加载

三个λ固定为1、1/2、1/4；三个完整F32检查点全部冻结后才开始24棵训练树。四保护块逐字复制，包含负零；全部候选重新检查对原θ0的实际F32范数≤1/8、box、文本、公开分组、动作支持、domain及原96κ。H/S过滤和排序沿用原冻结规则，不用NDU分数或heldout选择。跨cell或公开partition改变如实记录，不擅自变成新科学拒绝门。

生产者的thetaF_label始终null。即使selected_common_feasible_label_pending_cold有值，也要由独立进程完整重载三个检查点，重建24个完整ZIP、三个完整三law/三profile assessment、structure、endpoint和H/S decision，与生产者原件逐字比较。然后仍由ROOT独立最终接收。冷验不是候选搜索，也不重算VJP/Gram/normkernel/LP。

## 文件入口和运输

- 生产者：run_anchored_restoration.py，具体INPUT.json和PROCESS.json已完整冻结。
- 新辅件：anchored_restoration_proxy.py、anchored_norm_matrix.py、solve_anchored_lp.py。
- SOURCE_CLOSURE.json列16源、7份正常receipt和全部已有数据的精确来源。新root需24文件617262字节，旧原件只读。
- 四份DELTA.patch保留与原round2来源的完整文本差分；差分不是源码语义审查的替代品。
- 冷验：verify_cold_endpoints.py；COLD_INPUT_TEMPLATE和COLD_PROCESS_TEMPLATE在producer真实原件到来前不可执行，只准绑定明确列出的身份字段。
- COLD_REUSE_MAP明确10个实际树/codec/quality/selection函数是全文不变的复制；冷验不import生产者或梯度模块。
- METHOD_ZH.md、WORK_BUDGET.json和RECEPTION_PLAN_ZH.md分别限定数学、工作量和未证范围。

工作目录只在ROOT的独立native任务中建立；作者没有把当前functions缓存说成本地磁盘落盘。本包正常不可变Git对象可被独立完整读取。原unknown round2不重放、不改判。

## 预算与失败

生产者180CPU/240wall工作、189CPU/250wall出版；1GiB真实共同cgroup、swap0、CPU5单核、nice15。CPU guard取自身加已回收child与完整共同cgroup usage的较大值，子进程运行中也累计计费；child15CPU/25wall不是额外额度。终态后仍核stdout/stderr各≤1MiB。

48×6616984=317615232字节原F64已超过旧256MiB产物帽，所以本轮明确512MiB产物上限，单文件8MiB；这不增加时间、CPU或内存。8个质量前向容器另29182848字节。48梯度四遍完整SHA读共1270460928字节，性能能否在限额内完成尚未知。

冷验另固定90CPU/140wall工作、99CPU/150wall出版，单文件8MiB、产物128MiB，instrumented read≤256MiB/1024次，原bank helper读另按完整旧bank两遍上界计。ROOT可拒绝载体或保留超时前缀，不得删候选凑预算。冷验与producer是不同的已声明有限任务，绝不自动启动。

任何缺原件、非有限、无LP候选、资源耗尽或不一致都保留真实非零前缀。完整负结果可以正常返回；正常退出不等于κ全过，不等于理论收敛或全局NDU训练成功。

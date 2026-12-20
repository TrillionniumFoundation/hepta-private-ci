# Phase I 正常负结果的最小独立数据接收

本包只准备接收器，未执行、未导入、未解析 AST、未编译该候选；实际执行仍由 ROOT 独占。绑定对象是已正常退出的原 Phase I 作业 `1a295681260-d253-ed9`，原 manifest 为 13,353 B、SHA256 `93c8455a78603fec49a6702ad34d1ab0432f733696164e0250a3094671c5551e`。ROOT 报告其完整菜单为 105 件、207,845,528 B，原决定为 `NO_ACCEPTED_RESTORATION_DIRECTION`。这些是已保存原记录所述事实，本接收器的独立核验结果须等 ROOT 唯一执行后才能声明。

## 接收范围与实际结论

先按原 manifest 全量读回 105 件，包括全部 48 份原生 F32 梯度、完整 F64 方向、三个完整 16-block F32 checkpoint、24 个实际树 ZIP、所有三 law/三 profile 记录。结束前再次完整读回。全件名称、大小、SHA 与专用输出目录集合必须一致。代码不会因为科学结果为负而删掉梯度、候选或负质量坐标。

然后只做足以判断这次实际结果的校核：

1. 从原生梯度声明与保存的有限系数模型记录核对 48 行顺序、原 F32 声明、16 块布局、固定 74,496 次访问计数及 exact represented coefficient L1 清理。这个步骤不重新算 VJP、Gram 点积或 Hildreth 迭代；梯度数值在本包仅全字节哈希保全。
2. 对三个最终 checkpoint 共 2,481,369 个参数逐词复核：同一保存的方向、固定 λ=1、1/2、1/4、独立 F64 乘法与加法、box4 投影、软件 F32 ties-to-even 舍入。独立计算每块/全局改动词数、精确 L2 平方、Linf、投影数量。这里证明的是保存方向到最终参数的关系，并不把方向到 48 个梯度的完整收缩关系假装已验。
3. 读取原 baseline 的 8 个完整 ZIP；其原媒体质量/feedback 先绑定已实际通过的独立 media 接收结果（433,687 B，SHA256 `51b7e9c0ab4aa962dd6ca70c52b937a7b518921e49b48105c628fc881d86f128`）及原 `ROOT_EXECUTION_ORIGINALS.json` 正常终态。对新 24 个 ZIP 的 1,824 个媒体逐个比较完整原始字节、模态及原 target 身份。全部相同时才继承原先已经独立解码验收的质量、完成状态和 feedback；任一字节不同，本包明确给出范围不足的失败接收记录，不调用新 codec、不把保存的 quality 字段直接当独立证据。
4. 从保存的真实 F32 概率词独立重建 continuous、fine64 largest-remainder、Hamilton16 三种完整 law 和 73 个物理叶质量。采用固定旧 rational receiver 的标准库函数；没有导入 producer、模型、Torch 或 codec。原 32 个 κ 来自原 bundle 的固定 mapping；每个 law 的原 32 条和另加 baseline 非退 32 条均完整保留。
5. 公共分区使用原 literal `(state words, mask words)` 和它拼接 `(action, actual bytes)` 的元组。先形成全 cohort root 类与全局 child `(context, leaf)` 成员，再验证 child 只能属于一个 root 类。跨 root alias 不会被按 root 偷拆。实际全局诊断及保存的全局诊断会出现在失败原件中；普通 payoff 域失败与不可形成合法 nested partition 分开处理。
6. 对全部保存的 recursive NDU 局部证书重算有理 mean、second-moment variance 和 RHS；对 Q80 下上端只检查单调三次多项式不等式及相邻网格，不重跑求根搜索。再按单调性逐层包围全局值。旧 entropic CE 的 exp/log 证明不在本包重做；其输入/区间代数和原记录保留，相关旧 CE 比较明确以保存证书有效为条件。
7. 在所有实际质量与参数记录之后，独立重建整个 Phase I 决定。排序仍是训练集的 exact 最大缺口、总缺口、实际 F32 L2 平方、固定 λ 次序。原 κ 门、增加的非退门、text 等号、domain、参数帽、`CELL_EXIT` 和 `PARTITION_CHANGED` 均分列。跨 cell 仍按执行前冻结的规则判断；不拿 heldout 或 NDU 分数事后选点。

## 为什么逐字继承是充分的

原媒体质量是固定模态解码规则对实际媒体字节和同一 target 的确定函数；feedback 也是同一规则下实际解码结果的确定函数。本包先固定原科学代码闭包、原 bank manifest、target SHA 和基线独立接收，再对每个物理位置比较完整字节并比较继承字段。故相同媒体字节与相同 target 可以传递已经验证的质量，不需要重新解码。这里不要求新的神经隐藏状态或 raw-head hash 相同，也不从媒体相同推断神经 forward/VJP 正确。

媒体相同与 law 相同仍是不同命题。即使媒体相同，新 actor 的 F32 概率词可能改变；本包仍从每个保存的 F32 词重新构造三 law 和 exact expected quality，分别报告媒体相等、law 相等、全部 96 个质量相等、最大/总缺口相等以及参数变化。不会把参数词非零变化当作质量改善。

原质量 text κ=1、完整正支持的条件继续保留；19 个 text payload 与原 target 的字节相等逐一核对，73 个叶 text quality=1 则从对应实际质量重建。不会把 surrogate=1 当作真实等号门。

## 预算与历史

这是一轮独立数据接收，work CPU 60 秒、wall 90 秒，RLIMIT_CPU 65/66 秒，publication alarm 100 秒；原件读取上限 512 MiB、检查上限 32,000,000、观测 RSS 上限 1 GiB。ROOT 根据已正常使用的 desktop systemd carrier 准备独立新 unit；其实际 cgroup 观测另行保存，不以本地假想环境代替。ROOT 后续只按完整 INPUT/PROCESS 调度一次，不自动重试、不提升预算。源码自身没有进程、网络或后台任务。

成功的 `normal=true` 只代表数据验收通过，科学状态仍须由独立重建的决定给出；本版本明确要求原真实负结果及 selected/θF=null 相符，不把正常 exit0 说成恢复成功。输出不授权部署。

旧 `full_theta_phase1_subspace_receiver_core_v1` 源码、范数证明与 21-stage 预算保持原件。本包只复用其 endpoint 与清理/选择的数据函数，不调用 fold/primal/Gram 的完整验收路径；该完整路径仍是未执行的验证提案。此前未封存的 IO 草稿遇 exec runtime replacement，其内存 store 丢失；没有把它说成已封存或已执行产物。本包在 Library 实际落盘并另建身份。

首个本包 50,604 B 静态草稿已按 Git blob `4c00456c6f18ac463687884cc0bf38bf25f2eebc` 正常 create/full-fetch 保留。后续只完善 publication reserve 中不重复触发 work 检查、独立 media 正常终态绑定、原 global partition 失败诊断和 native unique-byte 计数用语；未改科学源、门槛、候选、菜单或已保存数据。

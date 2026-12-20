# Phase I 独立复核、尺度诊断与运行时审计进展

本次归档把正常完成的负结果、精确数学诊断、已通过的运行时原始测试和仍待验证的修复草稿放在同一个可核验入口。它不把保存矩阵的结论升级成完整神经模型不可行，也不把这些小型媒体实验称作全模态 foundation model 已训练完成。

## 已核实的主要结果

|对象|实际状态|直接证据|
|---|---|---|
|原 Phase I 三步长恢复|固定菜单正常完成；没有可接受恢复方向，thetaF 为 null|原科学作业 1a295681260-d253-ed9；full_theta_phase1_restoration_v1|
|独立负结果接收|正常退出；25,288,154 项检查|full_theta_phase1_negative_receiver_v1/ROOT_FINAL_RECEPTION.json|
|保存矩阵第一轮 dual 诊断|正常退出；全菜单精确有理数核对|full_theta_phase1_projection_diagnostic_v1/ROOT_RESULT_RECEPTION.json|
|agentd 原 crate 门|327 运行、327 通过、1 slow、6 原 skip|f21_test_host_startup_owner_v1/actual_fullcrate_v4/ROOT_COMPLETE_LOGS.json|
|memory 原 crate 门|311 通过、8 原 skip；1 项原重试后通过|memory_historical_witness_adjacent_reuse_v1/actual_fullcrate/ROOT_COMPLETE_LOGS.json|
|源代码覆盖|固定 9b849 基线 1393 / 12636；已验证 dd25 转移 1395 / 12636|batch_28 的 ROOT_REVIEW 与 ROOT_DD25_TRANSFER_REVIEW|
|F27 / F28 草稿|已审阅并正常隔离应用；格式化和限定 lint 正在进行，原测试尚待派发|两个 package 的 DELIVERY、GATE_PLAN；不能把静态 metadata 当运行通过|

主仓仍需继续审阅，不能把全树枚举或完整 Git 对象下载计入逐件语义审计。新发现的 B29 材料在本次冻结时仍未获得 ROOT 接收，不增加上述覆盖数。

## 完整原始输出已上 GitHub

[提交 5e512b6375a365b169ab2b15af5bfe88e06fd61f](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/5e512b6375a365b169ab2b15af5bfe88e06fd61f) 保存 105 件、207,845,528 B 原始输出的完整归档、manifest、结果和选择决定。tar.xz 为 42,459,244 B，SHA256 为 11c14a14f3f387d90288eb5a9e1733d0387bedfb23e010febc9d2ccb97e12cfb，Git blob 为 2fba0e97d72da3625bf258682491e8404a3c49b5。

归档来自原正常任务，无重跑。第一次 write-tree 因缺失 promisor blob 失败，随后全量 refetch 超时；两个失败原件保留。最后一次仅重建发生变化的目录链，使用默认验证的正常 git mktree，未使用 missing 放行选项，并以普通非强制 push 完成。独立 GitHub ref 和 commit 读回与本机普通 push 回执一致。整个归档没有被宣称已经下载到本次本地 Library。

原 ARCHIVE.json 中的 independent_scientific_reception_pending 是当时冻结的历史状态；现在完成的独立接收结果由本目录单独追加，原件不回写。

## 独立复核确认了什么

接收器对原 105 件文件进行两轮完整哈希，对三个 827123 词的实际 F32 checkpoint 重建舍入更新，核对 24 棵树、实际媒体原字节、所有 quality 位置、三种 law 和完整 profile。实际 1824 份媒体字节与原基准完全相同；3×96 个精确 quality 值、3×72 个 policy 节点 F32 字节及三种 leaf law 均保持原值，cell 与 partition 没有退出。

接收器正常耗用 CPU 20.666509665 s、wall 21.26475846581161 s、峰值 RSS 86,339,584 B，实际读取 479,367,218 B。systemd cgroup 的峰值指标与 RSS 是不同指标，未相互替代。

因此上一轮选不出恢复点是已经接收的实际负结果。48 份 native VJP 文件的身份完整保留，但接收器没有独立重证 VJP 代数、2304 个梯度收缩、Hildreth 更新或全局最优性。

## 精确诊断与方法修正依据

原保存模型为 291 行、97 变量，包含 96 个质量目标、96 个基准非退约束、非负系数与 L1 预算及弹性变量 t。独立程序从完整保存矩阵重建全部约束，不调用原求解器、模型或 codec。

对系数满足 ||c||1≤1 的模型，每个质量行给出 t≥d_j−||A_j||∞。本次真实精确结果是：

- 保存模型最小 t 的已证区间为 [7.994235701354553e−8, 1.0328160441967902e−6]。
- 第一轮保存 dual 的投影 gap 为约 1.2908921606395418e−7，其导出的下界为负，不能收紧上述单行下界。
- 第一轮保存 iterate 的最小精确约束残差约为 −6.162712851999453e−16，因此不能拿该 iterate 冒充严格可行的 primal 点。
- 诊断完整核对 31403 个 F64 词、64 个舍入邻居、113393 项有理数 dot 乘法、4608 次行比较和一次 Q80 整数平方根上端。正常完成六件输出 72427 B，CPU 0.28669 s。

这些结论只适用于原保存的有限近似模型。它们表明在原基方向尺度和原系数集合中，单纯增加迭代或对 t 作等价重命名不能得到 t=0；但不证明原全参数神经问题无解，也未证明所有停滞都来自数值尺度。

新的候选方法将原统一分量上限改为逐方向精确 L2 尺度。令 h 为 box4 的 dyadic headroom，rho=127/1024，选择最小二次幂 sigma 使 sigma≥||g||∞ 且 rho² sigma²≥sum(hg)²，令 B=hg/sigma。每个 B 的名义 L2 范数不超过 rho，||c||1≤1 时组合范数仍不超过 rho。实际 F32 更新仍逐词检查原 1/8 范数门、box4、文本原字节、全部质量非退和真实残差下降。

另设 t=gamma tau，gamma 为固定原数据计算的正二次幂；此步骤保持保存近似模型的目标排序，但改变有限算法的度量和迭代。扩展基方向族与等价坐标变换是两项不同变化，必须分别分析。新候选的源码和 peer 审阅仍不能代替真实端点验收。本次归档只包含其先行数学分析，不声称新的实际恢复成功。

## 对整体 NDU / Merton 路线的含义

可行的工程对象是“给定输入与上下文，在资源、质量、状态域和停止约束下，控制多个生成过程的联合轨迹”。encoder 可提供初始隐状态，但须保留足够的任务信息；后续控制状态还需要已经生成的内容、跨模态一致性、剩余预算和停止状态。全局递归 NDU 是共同控制目标，不能等同于已求得非凸训练的全局最优解。

生成器间的分类随机选择、时间分配与连续幅度混合具有不同转移规律和协方差。它们不能共用一个未经证明的 Merton 权重公式。当前实现以真实离散生成树、完整状态和实际质量门为基础；连续 HJB 类比需要另行证明一致性和比较条件。

本次使用四种冻结的输入 embedding 与小型可训练媒体生成网络，所有 827123 个参数都进入完整更新和 checkpoint；这证明全参数控制实验可以被具体实现，不证明 encoder 已端到端训练或达到大模型规模。HIA 可承载有界 NDU、分区与控制算子；当前完整张量训练、设备后端、真实加速与产品运行时接线仍须实测。

## 资源与运行时闭环

已优先核对当前 HeptaRuntime Colab/Kaggle。Colab 当前可用私有 CPU 合同限 wall60 / CPU 软限45、硬限46 / 单文件4MiB，并没有本实验所需的实际 cgroup 合同；外层任务3600秒不覆盖内层限制。Kaggle 当前返回 HTTP_ERROR / auth=false。因此本实验使用已获授权、实际受限的 desktop 任务，不修改云 profile、不把 UNKNOWN 任务视为终止。

agentd 的新完整原门保留原测试、原超时和原重试。只把两个重型真实 fleet 场景归入同一个 nextest 单并发组，各场景内部的五/六个 peer 仍并行。新的 327/327 原门结果与先前失败回执共同保留。memory 的 311 通过中有一项使用了原有重试，不能写成全部首轮通过。两者是运行时可靠性进展，不是模型质量结论。

# 确定性 Phase4 单事件桥接：整合入口与审阅

## 结论与来源

同一公开分支 `research/pft-joint-transport-20261229-9712`、固定 head `7976ff9cb95879163d0eb0cb7150477beb18eac9` 还保留了真正调用 Phase4 原向量场的单事件桥接与实际数值记录。它不是只有 prepared 文档。原件按各自源路径保留，包含 `hcsn_phase_event_bridge_v1/` 与 `hcsn_phase_event_local_once_v1/` 共 26 文件、214,108 字节，身份及记录核对见 [整合来源清单](INTEGRATION_PROVENANCE_20270101.json)。

对 main `759ceeb6eccbc48d07fcca843f4df304f6e1cd0c` 的完整叶树检查，这 26 条路径全部缺失。其中 6 份 vendor 金融/坐标/Phase 源与 main 的已有源 blob 完全相同；它们是冻结原实验的依赖快照，不是 6 个新的方法。两个 single-event vendor 核与已整合的单事件纯代数模块共享原 blob。两处原 terminal 文件也是同一 blob，只代表同一次执行。

本次按原路径加法整合这些既有研究证据，保留原源码与执行身份。它保留原有明确初态、目标和 14+2 参数图，不代表全部现有 HCSN 接口都已接入事件机制。原来源分支整体未合并。

## 当前预检与导航

发布前 main `79789e3195d9f74ca4d2376aaf68e53e166339dc` 的完整祖先目录树确认两个目标目录均不存在；26 件原文与两份新说明作加法整合。8 件对应 main 依赖完整回读，与冻结 vendor 字节一致。历史 prepared、失败和双层 terminal 均保留。原有真实运行计数是 7 条 hybrid、16 次积分、5 次 exact API；本次新科学执行为 0。

- [原数学范围](THEORY_SCOPE_V1_ZH.md)、[桥接源码](phase_bridge.py)、[原科学协议](PROTOCOL_V1.json)。
- [原执行说明](../hcsn_phase_event_local_once_v1/README_V1_ZH.md)、[完整原 stdout](../hcsn_phase_event_local_once_v1/actual_local_v1/child.stdout)、[原终态](../hcsn_phase_event_local_once_v1/actual_local_v1/TERMINAL.json)。
- [已整合的单事件代数](../hcsn_single_event_v1/INTEGRATION_REVIEW_20270101_ZH.md)。

## 本次实际阅读与静态结论

全文阅读新增桥接、科学 driver、源锁、单次外层及全部 8 份 vendor Python（2 份精确核以已读相同 blob 复用），并阅读理论、协议与现有 peer。冻结表/源前后表和原始执行 JSON 另作完整结构核对。未 import/执行原代码，未重算 ODE、差分或模型。没有重证整套金融原论文或 SciPy/NumPy 依赖；审阅重点为事件与实际接口、参数链及原证据的对应关系。

桥接调用原 `_flow`，固定 external=0。h/r 的连续直接偏导为零，但事件矩阵与事件时刻导数完整进入总梯度。事件前以 z0 作自变量积分物理时间和其余状态；终点 z0=h 是所给坐标的恒等式，不是把近似根 residual 覆盖成零。所积分的敏感度是固定物理时间的 S(t(z))，所以 `(Fq*S+Ftheta)/F0` 正确；它并非 hodograph 状态的固定 z 参数导数。

前向 saltation、`tau_theta=-(Sminus[0]+gtheta)/Fminus[0]`、后段固定时间灵敏度、junction/running 时间项、正号 lambda 的反向段积分及原 14 列到 h/r 的坐标链一致。重置前后继续域门保留。原理论的单一横截与不再触发界仅在原金融继续域/光滑性前提下成立；采样 margin 与 DOP853 容差没有被当成严格全域误差外包。

源码/协议中的上限为 7 条 hybrid、16 次 ODE、5 次 exact API、6000 次 flow 准入。普通失败先留账本再传播；科学 stdout 与外层终态分别保全。源冻结、实际解释器/包身份、完整 pipe EOF、wait4 返回和有限自身 child 收尾均有明确合同。对恶意 native 的隔离、所有底层调用计数及完整服务成本不属于该合同。

## 原始实际结果核对

完整 `child.stdout` 为 37,519 字节，SHA256 `2a37688e738c4a9523d357b4b74b45f7dc6abc1657ab154866876308aa032974`，与 terminal 所列实际 artifact 身份相同。其 `numerically_passed/scientific_acceptance=true`、无错误；保存 7 条已返回轨迹、16 条已验证积分和 5 次完整 exact API。3384 次 flow attempted/returned/validated 相等，未用静态计划填实测计数。

原 16 分量前向/伴随最大绝对差 `8.193445921733655e-13`。三条预声明中央差分方向的原误差分别为：物理 14 坐标混合方向 `1.837096481882572e-10`，h 方向 `2.4169977130839015e-10`，r 方向 `1.0627516644490242e-9`，全部在原门内。它不是 16 个独立差分方向，也没有用新调参扩大样本。数值 baseline 的事件时刻记录为 `0.00781319227250074`，漏时钟项的 h 列幅值 `1.1938464930365655`，原 sampled log-distance 最小值 `0.29004695258846147`；这些都是读取既有结果，不是本次实测。

科学 freeze 的 13 项及外层 freeze 的 3 项字节/hash 均与原件一致；科学前后 13 源相等，外层前后 14 项（含科学 freeze）相等；外层自身源码与所选 runtime 身份前后相等。原 child exit 0、terminal_confirmed=true、unknown=false，两管道 EOF 且接收字节等于保存字节，stderr 为空。重复保存的 TERMINAL_STDOUT 与 TERMINAL 为同一 Git blob。

原 wait4 whole child 用户 CPU `18.737284 s`、系统 CPU `1.191798 s`、父侧启动至观察终态 `22.755090673999803 s`、峰值 RSS `58,724 KiB`。外层 cutoff 不是完整外层生命周期成本，原 `complete_outer_process_cost` 保持 null。本次依据已发布的完整 child/outer 记录进行核对；未重新观察历史进程，未虚构独立外层服务退出回执。

## 复现、去重与能力边界

原严格外层要求科学目录仅含 freeze 指定的 13 文件加 freeze 本身。已发布目录还含 peer/审阅文件；将来复现时必须物化这 14 个冻结文件的独立目录，不能直接把含额外文件的整个研究目录当作原 exact roster。原 Python 3.13.5、NumPy 2.2.4、SciPy 1.15.3 合同也应保留；其他环境需要新的明确环境协议，不能冒称原运行。

可以在入口将纯代数核、此实际连续事件示例、R19 概率分布与 matched-control 分别链接，避免 prepared 状态遮蔽已存在的实际结果。冻结 vendor/terminal 重复属于来源证据；整理导航与主实现权威入口即可，不删除原实验依赖或双层终态。

该证据关闭的是“这一个确定性 Phase4 实例是否真实调用原流并完成事件梯度数值检查”的范围。原 Brownian first-passage 梯度、严格 ODE/舍入误差证明、多事件拓扑变化、任意参数域、native、真实任务收益与分布式性能仍没有由这次原实验得到证明。新增科学执行次数为 0。

# 待 root 审阅：占用变化与动作通道 gap 变化

本目录只准备一个新事件的协议、源码和输入范围。源程序没有执行新诊断。原 C_REGRET v1 源码、运行及结果不变。

问题是：固定 305 个已曝光 world 和 7 个保存策略中，已观察的 continuation/terminal 回报差由哪些代数量组成？该问题没有被原两通道分解回答。

对每个状态和每个通道，使用各策略自己的占用 d0/d1，以及 h0=I[a0 属于通道]g0、h1=I[a1 属于通道]g1。E6 锚定分配是 (d0−d1)h0 与 d1(h0−h1)；对称分配是 (d0−d1)(h0+h1)/2 与 (d0+d1)(h0−h1)/2。两者都必须相加为 d0h0−d1h1。设 interaction=(d0−d1)(h0−h1)，则 E6 锚定占用项减对称占用项等于 interaction/2，对称 gap 项减 E6 锚定 gap 项也等于 interaction/2。

显式指示函数确保 T→C 和 C→T 不丢项。另报 T→T/T→C/C→T/C→C 的 exact 通道贡献和状态行数。零占用行保留，所选动作仍检查合法性；不对 occupancy 作除法。gap 已包含原 legacy 费用约定，不再扣费。

每个 world/arm/channel 的结果必须精确等于已封存 v1 的 candidate_minus_E6_channels；这只是对已知固定结果的新增代数分解。不会重新估计转移、计算 occupancy 流量、跑 Bellman/DP、训练、产生 policy 或生成 world。

固定输入范围为 3,356 个 CAS 逻辑资产，另读原 ZIP 索引和 3 个封存 v1 参考文件。完整 ZIP SHA、索引 SHA、全部已选资产 SHA 都验证。candidate 的动作和 occupancy 来自原 C_REGRET；其与独立 action word/PMF 的绑定已由封存 v1 完成，本事件明确继承该限制。

输出保留所有 2,135 个 world/arm；使用原 177/64/64 队列和 old/train/validation/iid/ood 标签，逐 world 等权。均值和逐 world 符号数同时报告。两种锚的分配可能不同，都不是参数块因果 credit 或模块干预收益。所有数据已经曝光；不称新独立评价。

运行仅在 root 审阅并确认数学/语义后。资源为单 CPU、nice +15、512 MiB、CPU 240/270 秒、wall 360 秒、输出 64 MiB；没有时长目标。若约束失败，保留原失败事件，禁止自动扩大资源或删失败行。

文件：
- ownc196_regret_occupancy_gap_d01ae8c518bc_v1.py：待审源码。
- ownc196_regret_occupancy_gap_INPUT_SCOPE_d01ae8c518bc_v1.json：固定输入范围和来源限制。
- ownc196_regret_occupancy_gap_PROTOCOL_d01ae8c518bc_v1.json：预定公式、所有输出/分层/检查与资源。
- PREPARATION_RECEIPT.json：实际源码、协议和输入范围 SHA。

main 的首次源码 binary_write 及两次 file_info 曾返回 SSH deadline。随后只读 durable job 1a29b62a427-d253-706a 实际 exit0，确认源码已存在、30,016 bytes、SHA a020619ddb5ccbbfd0eaa92d508b1cabfd740c82157c0200fc000b06d13cbdbe。一次 rog 源码 staging 写入也超时，rog 的落盘状态尚未确认；执行前必须明确核对。没有由这些超时启动科学任务。

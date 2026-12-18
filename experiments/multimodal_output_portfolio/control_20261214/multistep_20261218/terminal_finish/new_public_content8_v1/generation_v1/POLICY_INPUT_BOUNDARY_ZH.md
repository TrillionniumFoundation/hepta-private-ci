# 观察运输包与决策边界

POLICY_ONLY_INPUTS.zip 包含 88 件：原 encoder index/12 个 context+noise 文件、36 节点各自 JSON+NPZ、实际旧8拟合 POLICY，以及两个包装元数据。全部 86 个科学原件与各原 artifact manifest 的 size/SHA256 相等；全部 88 件 CRC 与包内 manifest 均通过本地核验。ZIP 1,549,731 B，SHA256 7a2a4f97d3acd58994d75a5887af6bcf06e2d9e12209693dbc99067f29a077c9，Git c1bdc9e61da81e4b7703fa4fe5851bbbd2fd5dde。

容器保留 cohort_NNN 身份、path_id、固定顺序和模型绑定哈希；这不是语义匿名或完全无标签数据。index 没有显式 seed/condition 字段；节点 binding 含 labels_sha256/null_labels_sha256 等模型调用绑定，也不是可供策略选择的输入。包装说明 contains_targets_endpoints_quality_seed_condition_labels=false 仅表述包不含对应评价文件与显式 seed/condition 字段，不能用来宣称身份不可推断。

真正可核验的信息边界在决策函数：只接收当前节点的 state_x、context_c、initial_noise_z 和 node/u/预算/reserve/有效 eta 等已冻结 ABI；path_id、容器顺序、seed、condition、哈希字符串、未来节点与任何端点/target 均不能成为选择特征。读者只沿已选路径打开当前观察，全部 144 个决定先持久冻结，再打开独立评价原包；采集账本与事后质量必须在评价阶段读取。624 NFE 是已发生的完整采集费，反事实选路2/4/16不退款。

为独立 reader 的完整 manifest 绑定，STAGE_POLICY_INPUTS.py 另按原字节在两个隔离 root 放入两份原 artifact-manifest；canonical ZIP 未改。字节解压后的 full encoder root 已就绪，full generation root 在本 staging 时尚未就绪；receipt 不宣称已取回全原包。

该包装和本地验证只比较 bytes/CRC/SHA 与元数据键，不执行策略、模型、质量或数组数值分析。原生成 job 1a28948908e-774e-5650 authoritative succeeded，实际 624/624 batch NFE、4992 sample NFE、342532030464 decoder Linear MAC。完整原生成包127件另以 ORIGINAL_GENERATION_RESULTS.zip 保全。原 encoder v1 的历史未知费用保持独立，不设为零。

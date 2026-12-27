# 计量独立 B 的实机重放，固定初次执行标准

[前次限时结果](INDEXED_RESULTS.md) · [付款与恢复契约](SETTLE_CHAIN.md) · [本次 B 计量](B_METER.md) · [构建](meter_build.json) · [隔离副本](meter_manifest.json)

沿用 [PEER_PLAN](PEER_PLAN.md) 的可复算普通任务样例、两台 Linux 机器、受控 Rust 学习入口和一个外部主控。A 训练、B 独立评分及重放、采用或保持、C 调用和冷恢复，2013–2024 年顺序进行，每年八个槽。两端分别单核绑定 CPU 1，CPU 配额 25%，内存 2 GiB，不使用交换，进程上限 256。全程 96 个槽。既有公开日历与原始答案已经用于开发，此次检验运行机制与计费，不再当成新独立样本。不会用此次重放证明普通生产守护进程已覆盖任意任务。

本轮更换 B 的付费提供程序，测量真实读取、追记、同步、提交和往返。AC 继续用前一版字符索引源码，使用重新构建的学习二进制与命令行。跨轮还改变了构建位置、缓存状态与执行时刻，只作描述性比较。外部主控从每个未使用的目录启动一次。失败保留年、槽、已交付回复以及可核实的副作用，不拼接历次的成功槽。

## 主要条件

- 两端及主控通道逐年一致，96 个槽按原任务全部签收，判断、训练或保持、实际 C 选择和冷恢复对应。核对有效采用和正确保持两类。两端所有阶段总量和逐年费用须和原任务一致。
- 付款账与已消耗的请求逐组对应，实际调用次数与计费数量一致，结束时没有剩余授权。各个嵌套计时满足 [B_METER](B_METER.md) 的条件。
- 原四秒条件是每个槽全长不超过 4,000,000,000 ns，96/96 才过。报告超过的具体槽、扣除全部交换后仍超时的槽、主控与端点 CPU 及峰值。原独立的 16 路并发服务验收仍单列。
- 任何结果都不替代原生产环境、强外部基线、多代改进器的证据。不得从不完整的付款记录推算速度。

## 构建与启动

本次锁文件摘要及四个研究源见 [meter_build.json](meter_build.json)。使用 Rust/Cargo 1.96.0，单独的空目标目录，CARGO_INCREMENTAL=0，CARGO_PROFILE_DEV_DEBUG=0。学习入口以 indexed_build.json 中的 signedcheck 配置执行 cargo build --frozen --jobs 4 --message-format=json --profile signedcheck -p codex-hepta-agentd --test learning_runtime。命令行用相同通用参数、默认 dev profile 和 -p codex-cli --bin codex。首次依赖不足，复用经锁文件校验的缓存后，两次最终冻结构建各自成功。学习构建 1,262 个单元，命令行 1,258 个。这里校验产物、四个研究源和锁文件，未独立重建整个供应链。

[meter_suite.py](meter_suite.py) 的 check 路径在两机对原文件做只读校验和编译。用生成器、构建摘要和空目录安装隔离副本，在不同设备以 meter_peer.py install 建立角色分别为 AC 和 B 的未用目录。仅传送 B 的公开 ID，摘要 45fc9c33f04bfd78acb74869c920a2133da5797e8c1f443ef8c1c3e9f076840d，用 attach 完成绑定。主控源码来自隔离副本，摘要 d772abf616fe47f2fee4c522c2bce26d35c6e095de6745ecadf0f743990ea95e。两端 check 均通过，未启动学习试验。提交并回读这份说明后才允许主控执行 run。

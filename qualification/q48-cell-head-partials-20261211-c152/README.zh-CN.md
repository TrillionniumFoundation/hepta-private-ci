# CellHead raw Q48 partials 与独立列 shard

原始基线：`ec70fb3a26f3639112c0467bbd89fc0006bdef36`。第一提交 `4e3bc6402b6a498b348df5c79dcad1da1b8dc34d` 增加真实 `CellHeadV1::evaluate_partial` / `merge_partials`；第二增量增加只持局部列权重的 `CellHeadColumnShardV1` 与没有权重矩阵的 `CellHeadMergePlanV1`。第一提交及其 `VALIDATION.json` 保持可追溯，第二增量的最终源码与回执见 `VALIDATION_OWNED.json`。

每片保留未加 bias、未截断的 i128 Q48 点积；收到 `[0,input_width)` 的完整、无重叠覆盖后，加一次 bias 并向零截断一次。片段绑定 cell、head、encoder、generation、request、input 与 feature；错配、缺失、重复、重叠、形状和范围错误会被拒绝。

## 第二增量解决什么

第一版接口要求计算方和合并方持有完整 CellHead，单独把列区间传给函数并不能让 worker 只保存该片参数。现在已验证的 head 可以导出 immutable column shard；每片的 weights allocation 仅复制选定列，不包含完整 head 的 Arc，也不包含 bias。merge plan 只保留身份、维数、阈值和 bias。导出后可以销毁完整 head，分别将 owned shards 移到工作线程，最后仅凭 merge plan 合并。

原 partial/merge API 保留。所有入口复用同一 batch 检查、Q48 累加和 canonical 输出构造；完整 head 的数值循环与 canonical head digest 函数不变。canonical action digest 函数现在借用内部 metadata view，字段编码及顺序不变；冻结 action transcript 的原生回归也保持完全相同。

在原许可域 `Q=2^24`、`d<=4096`、`|x|,|w|,|b|<=8Q` 内，绝对累加界为 `2^66+2^51`，i128 足够。2048 列的同号片可达 `2^65`，所以局部 i64 在最终结果可抵消为零时仍可能不够。两片各为 `Q-1` 的反例说明逐片先截断会丢失最终的一单位。先求和再截断在既有双 peer 研究中已验证；本 PR 的增量是一般分片的主线类型接口、独立参数持有与回归。

## 实际原生验证

使用固定基线的完整 `hepta-neuron`、`hepta-infer-core`、`hepta-types` 源码和全部 fixture，建立隔离最小 workspace。原三个 crate 的 Cargo.toml 不变。外部依赖保持原锁版本 serde 1.0.229、serde_json 1.0.157、sha2 0.10.9、pretty_assertions 1.4.1。

|阶段|原生 scoped crate|冻结 differential|模型调用|
|---|---|---|---|
|第一提交|303/303，0 skipped|219 个整个 native Result 相同|0|
|第二增量|304/304，0 skipped|219 个旧接口及 219 个 owned-after-drop 输出分别与完整头整个 Result 相同|0|

每个阶段都使用 Linux、Rust 1.96.0，顺序执行原 `just fmt`、`just fix -p codex-hepta-neuron --offline`、一次 `just test -p codex-hepta-neuron --locked --offline --config-file ../harness-nextest.toml`，最后执行独立 replay driver。第二增量只读复制第一轮已测隔离 repo，再建立全新 git/target；未改动原目录。四源码在 fmt、fix、最终测试各阶段 hash 一致，第二轮 Cargo.lock 前后逐字相同。

第二阶段的八项 shard 测试中，210 个不同宽度/动作数/任意分区实例先保存完整输出，再导出 shard/plan、drop head，并用 Weak 断言原完整权重 allocation 已释放；随后仅用 owned shard/plan 比较所有输出字段和 action digest。另有实际 scoped threads 移交 owned shard 的测试；其余覆盖 4096 维 i128 抵消、正负提前截断、七类绑定错配、缺失/重叠/重试片、累加边界与 uncertainty 错误。

外部 driver 使用同一批冻结 219 个实例，217 成功、2 输出域负例。归档部分为 49 hidden 位置 × 36 实际 edited 词表行，共 147 个 case，其余 70 合成 case 和 2 负例。没有增加独立模型样本数。两轮标准输出与 Python oracle 的 SHA-256 都为 `bbe8aeb15d7fc359b878380449e95f3c29d4c52edb5aadd60f0a66336ddba7f4`；成功输出的 action digest transcript 都为 `bcd7ccd2ea70ecf8e403bae4e6b99ddc40080eb563573a39da3e679121df3ecf`。

`just fix` 仍报告七个未修改测试文件中的既有 unwrap/expect 警告；四个目标源码没有这些诊断。未把整个仓库描述成 Clippy 无警告。完整 native 日志、JUnit、独立 driver 和精确源 hash 均随研究附件保留。

## 保证范围

这次关闭了 trusted export 后计算和合并仍依赖完整参数矩阵的组件缺口。各 shard 仍接收完整 SharedFeatureBatch；没有网络解码或任意原始权重构造器，也没有远端 owner 认证与恶意计算验证。实际跨进程/跨主机装载、真实独立来源、分布式可用性、授权 frontier、新鲜度、生产采用和跨主机撤回需要单独集成。

generation 相同只说明材料版本相同，不证明该版本此刻仍获授权。生产使用继续依赖原 owner 的 registry、lease 和使用时 fence。未运行完整 workspace / Bazel / 所有平台 CI，未激活生产参数；不能从整数数值一致推导 FP32 等价、普遍学习收益或全参数 FBSDE 可识别性。

理论与真实模型研究记录见 [hepta-papers PR #89](https://github.com/TrillionniumFoundation/hepta-papers/pull/89)。本 PR 保持 draft，未合并 main。

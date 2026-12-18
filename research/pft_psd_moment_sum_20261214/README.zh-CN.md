# 不同 PSD 验证基的精确矩聚合：实现与验证范围

## 交付目标

基线固定为 `TrillionniumFoundation/hepta-private-ci@5390d01b0c923d4013cc1472cc56680242a974d5`。此次修改补齐 `HeadCongruenceMomentsV1` 与 `HeadSddMomentsV1` 到现有原生 ridge 求解器之间的组合接口：各分片可以采用不同的整数合同变换证明原始 Gram 矩阵半正定，再在相同规范坐标中精确相加。

此前 `HeadSddMomentsV1::merge_exact` 只覆盖 SDD 分片；合同变换声明具有单片求解入口，却缺少能够保留不同验证基的聚合类型。此缺口也记录在 `hepta-papers@5d30800ddce94c0213020d02fe910c45018864ae` 的 `research/pft_fbsde_hepta/r8/network_audit.md`。本修改不需要重新寻找一个适用于总矩阵的共同变换。

代码仅涉及 `codex-rs/hepta-neuron/src/` 中四个文件：新建 `head_psd_moment_sum.rs`、`head_psd_moment_sum_tests.rs`，修改 `head_ridge.rs` 与 `lib.rs`。依赖 crate 的源码和 Cargo 清单没有产品修改。

## 数学依据

第 s 个分片声明原始矩阵 G_s 和 b_s，并且通过既有受检类型证明 G_s 半正定。对于合同变换类型，其可逆下三角整数矩阵 C_s 满足 D_s = C_s G_s C_s^T 为对称弱对角占优且对角非负。因此

\[
G_s=C_s^{-1}D_s C_s^{-T}\succeq0.
\]

同一坐标系中的任意向量 v 都满足

\[
v^T\Bigl(\sum_sG_s\Bigr)v=\sum_sv^TG_sv\ge0.
\]

所以总矩阵保持半正定，无须令 C_s 相同，也无须让任何一个 C_s 继续验证总矩阵。相加的是原始 G_s 与 b_s；从未相加局部变换后的矩阵，也未平均局部最优权重。

所有样本 ID 集合必须不相交，N 为并集大小。令 Q = 2^24、lambda_q 为正则强度的 Q24 整数编码、p_0 为实际先验参数字，原有求解器继续使用

\[
G=\sum_sG_s,\quad b=\sum_sb_s,\quad d=N\lambda_q Q,
\qquad H=G+dI,\quad h=Qb+dp_0.
\]

这保留全局样本均值归一化、偏置正则和统一先验。正则项在聚合后按全局 N 加入一次。H 不小于 dI，且 d 正，因此实数最优解唯一。既有浮点 Cholesky 只提出 Q24 候选；精确整数残差 r = Hp-h 继续给出原有外向误差界

\[
\|p-p^*\|_2\le\sqrt{k}\,\|r\|_\infty/d
\le k\,\|r\|_\infty/d,
\]

其中 k 为含常数偏置的维数。此次修改没有改动分解、整数残差、参数范围或信赖域算法。

每片的逐项矩上界均随样本数线性增长，因此相加后在总样本数不超过 65,536 时仍满足原上界。对称性、偏置对角项 NQ²、偏置相关的 Q 整除约束也在求和下保持。代码仍采用 i128 checked addition；分片宽度与动作数由不可变且完全相等的合同绑定。

## 受检类型与身份

`HeadPsdMomentSourceV1` 只接收既有受检的 SDD 或合同变换对象。`HeadPsdMomentSumV1` 的字段私有，不提供未经验证的原始矩构造器或反序列化入口。聚合检查完整 `HeadLearningContractV1` 相等，包括编码器、特征模式、归一化、目标单位、目标函数、先验、generation、特征宽度及动作 ID 顺序。

`merge_exact` 拒绝任何重叠样本 ID，并在产生总和前检查容量。失败不改变两个输入。每个总和保留所有输入声明摘要和完整样本 ID 集合；新摘要采用独立 `hepta.head-moments.psd-sum.q48.v1` 域，绑定排序后的输入摘要、样本并集以及原始 G、b。每个输入摘要已经绑定其合同、矩和自身验证基。合并树的括号和顺序不会改变摘要；换成另一个有效验证基会改变身份，但相同原始矩的求解结果保持不变。

这些身份是声明内容的承诺。样本 ID 唯一性无法单独证明现实数据互不重复，摘要不能替代来源认证、抽样真实性、数据使用权限或 owner 授权。SDD/合同变换接纳也仍不证明所声明矩能由有限个有界 Q24 行共同实现。

## 有意义的回归用例

新增测试涵盖以下独立行为：

1. 两个各自不满足 SDD 的分片使用不同 C，经聚合与集中行统计得到完全相同的 Gram、RHS 和求解结果；另用解析分数 19/33、8/33 检查参数，而非只比较两个调用相同实现的路径。
2. 构造更强的反例：单行特征分别为 (2,0)、(3,0)，各自的 C 能验证各自 Gram；总矩阵既不满足 SDD，也不能通过任一局部 C 的接纳。新聚合仍可求解，并对照解析最优值 (27/35,0,2/7)。
3. 混合 SDD 与不同合同变换来源，验证交换律、结合律、完整输入摘要和样本覆盖，以及集中行解的一致性。
4. 重复整个分片、重复已合并的子分片、不同声明复用相同样本 ID 均拒绝，且输入对象不发生部分修改。
5. 九类合同字段或动作顺序差异均拒绝。
6. 65,536 个样本的已接纳声明再并入一个独立样本时拒绝，并保持原身份。
7. 改用另一个有效 C 后，身份变化、候选参数不变。
8. 继续执行统一目标绑定、精确误差预算和信赖域边界；价值/不确定性参数行保持原值。

## 源码与构建证据

三个依赖闭包 crate 的全部 213 个源码/清单/夹具 blob 均根据基线远端 Git tree 的 SHA-1 blob 标识逐一核对；详细清单在 `BASE_SOURCE_MANIFEST.json`。已修改文件的基线字节另外保存在 `source/hepta-private-ci/`，避免把本次修改误记为原始 blob。

构建使用独立三 crate 源码投影，因为此工作目录没有完整上游工作区。原 crate 清单不变；投影根 Cargo.toml 只保留三 crate 成员及依赖声明，继承同一 edition、包版本、license、lint 和构建 profile。投影锁文件从原锁图裁剪，实际解析出的每个包的名称、版本、来源和 checksum 都必须存在于原锁文件。无关 crate 的 nextest package override 从本地投影配置中去掉；默认与 local profile、超时和重试策略保留。这些构建辅助变化不包含在产品补丁。

`BUILD_PROJECTION.json`、`BUILD_CARGO_METADATA.json` 和 `BUILD_RUNNER_SOURCE_MANIFEST.json` 记录投影、依赖和运行脚本范围。使用项目固定的 Rust 1.96.0，并通过原 `just test` / `scripts/run-nextest.py` 运行。最终执行结果另见测试日志与结果 JSON；此文档不把投影测试称为全仓 CI、Bazel、真实云端训练或生产去中心化资格。

## 仍需由更上层系统闭合的事项

本补丁闭合的是规范坐标下受检 PSD 声明的精确组合与同目标原生求解。它不改变固定特征头部训练的适用范围，不推导任意大模型原始权重的唯一恢复，也不提供 Transformer 全参数训练加速结论。

生产调用方仍需携带并验证原始输入声明包、来源身份、实际样本分配及覆盖、owner 授权、快照与时钟新鲜性、部署准入和后续行为评估。网络传输、独立故障域、多方恶意行为、隐私以及端到端吞吐/通信成本也未在此数学接口测试中得到证明。需要将这一入口接到现有选主/owner 协议并实测，才能声称后续系统级 blocker 已闭合。

## 本轮执行结果

`just test -p codex-hepta-neuron --locked --offline` 在单 Cargo 构建任务、关闭增量编译的设置下完成：346 个测试通过，0 个跳过。总命令耗时约 71.10 秒，其中 nextest 报告测试执行约 21.97 秒；新增八个聚合测试全部通过。首次两个 Cargo 构建任务并发时，编译器进程被 SIGKILL；随后只降低构建并发，保留原 debug profile、全部测试和判定，得到成功结果。源与依赖未因失败而更改。

对应证据：`rust-test-neuron-serial.log`、`rust-test-neuron-serial-result.json`、`rust-test-neuron-junit.xml`、`TESTED_SOURCE_HASHES.json`。

随后 `just fix -p codex-hepta-neuron --locked --offline` 通过，只移除了新测试夹具中一次无用的 `clone()`；`just fmt`、`just fmt --check` 与 `git diff --check` 均通过。格式化后没有再重跑已经通过的测试。`DELIVERY_MANIFEST.json` 记录最终四文件摘要与补丁摘要；`head-psd-moment-sum.patch` 已对当前工作副本通过 `git apply --check --reverse`。产品补丁为四文件、638 行新增及 1 行删除；没有携带本地投影的 Cargo 或 nextest 配置改动。

整个测试运行包含 6 个测试二进制，JUnit 记录 346 tests、0 failures、0 errors、0 skipped。工具版本、完整锁定依赖、实际源码与运行结果分别保存在 `TOOL_VERSIONS.json`、`BUILD_PROJECTION.json`、`BASE_SOURCE_MANIFEST.json` 及对应日志中。213 个 blob 的完整性核对不等于逐行审阅整个仓库；人工阅读范围和未覆盖范围见 `AUDIT_COVERAGE.json`。

合并成本主要是矩阵逐项加法和有序 ID/来源集合并集，求解仍沿用现有稠密 Cholesky。对于大量分片，应使用平衡合并树减少不可变集合的重复复制；本轮没有给出吞吐或通信加速测量。当前上限为 64 个特征、16 个动作、65,536 个样本，不能将此限定头部接口外推为万亿参数全模型训练。

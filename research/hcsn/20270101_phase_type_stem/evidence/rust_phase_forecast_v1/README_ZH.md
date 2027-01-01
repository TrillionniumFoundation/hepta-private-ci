# Phase 未来读出分化：Rust 功能资格 V1

本包记录一次真实的、有界的 horizon-only 子细胞分化：复用同一个已观测四相后验，
让两个子代分别预测当前与 1.6 秒后状态，并实际进入现有 typed owner 的决策与提交路径。
它新增了受控来源和读出目标迁移，没有新增 F32 数值权重，也没有取得通用 foundation 或 RSI 资格。

## 固定来源与执行结果

基线为 `475bae8f978796e2fb8cd7ffc33bd4f72a8ad230`。
该版本 `hepta-neuron/src` 的 191 个路径和 Git 对象与 `1280afc35628e336d3e2e5347fb243460d31d6f6` 一致。
实际源码、前像、冻结、完整请求、日志、JUnit 和格式后源码都保存在本目录归档中。
完整归档：[phase_forecast_evidence_v1.tar.gz](phase_forecast_evidence_v1.tar.gz)。
旧的 508 项组合基线成绩仅作来源；本次没有重新运行未改动基线。

| 顺序 | 实际命令/阶段 | 结果 |
|---|---|---|
| 1 | V1 定向编译与测试入口 | exit 101；`assert_eq!` 导入歧义，0 个测试执行 |
| 2 | V2 定向 `just test --locked -p codex-hepta-neuron -E 'test(phase_forecast_)' --success-output immediate` | exit 0；4 passed / 509 skipped，8 binaries |
| 3 | V2 `just test --locked -p codex-hepta-neuron --success-output immediate` | exit 0；512 passed / 1 skipped，8 binaries |
| 4 | `just fix --locked -p codex-hepta-neuron` | exit 0；13 份候选源码字节均未改变 |
| 5 | `just fmt` | exit 0；4 份源码发生格式变化 |

V1 的 34 条 E0659 诊断来自同一个宏名歧义；修复只增加显式 `pretty_assertions::assert_eq` 导入。
原失败、修复差分与 V1/V2 冻源均保留。V1 没有运行包回归，不能记作一轮失败的科学实验。
4 个新增测试在定向和包回归各执行一次；这是 4 个案例的两次执行，不是 8 个独立样本。
原始日志未见测试重试。JUnit 原件分别有 4 和 512 个 testcase，包报告有 7 个非空 suite。
Nextest 的 8 个 binary 与 JUnit 的非空 suite 数是不同计数。
默认跳过项是 `saved_e64_unit_words_pass_existing_stem_and_one_shared_call_per_packet`，
位于 `src/multimodal_f32_e64_tests.rs`，原 `#[ignore]` 要求私有 E64 ZIP fixture 及其完整 SHA256。
该源码已逐 Git blob 核对与本次基线一致；没有启用该跳过项，也没有把它记为通过。

## 真实变化与数值样例

保留原 2 传感器、rate=1.25、17 F32 的 Phase 数值 profile。
父配置 H=300000 微秒；两个子配置分别为 H=0 和 H=1600000 微秒。
过滤生成矩阵、发射、latent 顺序、数值实现、时钟和编码器不变；新增 F32 数量为 0。
输出量为给定已消费历史后，`t+H` 时位于正相位集合 `{0,1}` 的概率；Q24 单位为 `2^-24`。
实际普通 owner 操作执行 prepare → infer → decide → commit，两个子代选择 `a` 与 `b`，均非弃权。

| 子代 | H（微秒） | 实际 Q24 前两项 | selected_candidate |
|---|---:|---|---|
| now | 0 | `[16037362, 739854]` | `a` |
| delayed | 1600000 | `[7957834, 8819382]` | `b` |

两子代这一操作后的 observation time 都是 `9223372036854775826`，sequence 都是 2。
完整后验 F64 位模式均为 `3fde96bd1caac7cf, 3fde96bf80914593, 3f96942e3553831c, 3f969407f6eba6d9`。
Q24 与独立四环闭式读出相符，容差为一个 Q24 单位。
另一个控制只改变子代标签而保持同 H：实际数值和策略完全相等，身份摘要不同。
这些结果说明新 H 被实际消费；它不是新增知识、随机任务准确率提升或通用语义能力证据。

为取得数值信号，测试在普通决策后对同一个 proposed tick 做了一次额外的只读 kernel 计算，
并比较其完整 checkpoint 与原提案相等；没有第二次 encoder、transport 或 owner 操作。
原 stdout marker 由 Python 按整数精确解析，保留大于 `2^63` 的时刻；未经 JavaScript 数值重编码。

## 来源、身份与恢复边界

新 genesis 使用独立外层域 `HPTAPF01`，目标摘要包含固定语义域与 horizon 的 u64 大端字节。
prepare 从活父 owner 获取 witnessed checkpoint；父前进后，旧来源操作不能重新 prepare。
私有兼容投影只调用原严格 clone 验证器，不会被打开或执行。
最终 payload、checkpoint、receipt、scope、body、config 和 objective 绑定实际子代目标。
旧 `phase_belief_clone.rs` 严格数值验证器逐字未改，普通 CJ03 格式未改。
`cell_journal_phase_clone.rs` 只补 exhaustive match 对新 receipt 类型的拒绝分支。

新测试检查改 rate、emission、generation、clock、objective、source request、保留 H 或 identity 的拒绝；
拒绝前后的完整 snapshot 与 journal/witness 文件字节保持一致。
还检查新 horizon 的绝对 u64 时刻溢出，合法父配置不会自动授权不合法子配置。
本次 forecast 子代 reopen、原操作去重在同一 OS 进程内验证。
包回归中原有两个 Phase fresh-process 案例均通过；它们没有变成新 forecast payload 的跨进程证明。
测试 fixture 在结束时清理临时 journal/witness；归档保存源码、断言、stdout 与结果，不包含这些原始二进制文件。

## 测试源和格式后源

V2 冻结 SHA256 为 `e919ea0d67fa3c4ee8f3910bf5ef3c3609ff17319267e9cf5a952a17a572b975`。
实际 512 项回归绑定 V2 冻结字节；按仓规，fix/fmt 后没有重跑测试。
format 变化为换行/缩进、尾逗号、导入排序及一个未改变表达式的 closure block；
有界 token 归一比较相等，不把这种审查冒充重新编译或独立语义等价证明。
两个新生产模块格式后为 250、140 行；新增测试模块为 608 行。

源码已分为两个依赖闭合分片采用：A 为 11 文件、+477/-3（480 changed lines）；
B 为测试与注册 2 文件、+611/-0，依赖 A。没有分别对发布分片执行额外 gate。
A 采用提交为 `bbb9e0baf08b65643442136f7ff8ae73a958d51d`，B 为 `8e5390d23fde8261f67c2dddbd7ead86122358da`。
发布方逐路径核对 13 个预期前像或新路径缺席状态，保留并发主线；此采用没有改变科学冻结字节。
源码最终身份和每个旧文件 Git 前像见 [SOURCE_MANIFEST.json](SOURCE_MANIFEST.json)。
归档成员身份见 [ARCHIVE_MANIFEST.json](ARCHIVE_MANIFEST.json)，机器结果见 [SUMMARY.json](SUMMARY.json)。
实际 gate 仍只绑定固定基线加此候选；采用提交不能自动扩大为任意新主线全仓资格。

## 仍未闭合

当前 metrics 只允许原 profile 的 objective 受控更换，runtime calibration 除 generation 仍受旧严格合同约束。
没有重新测定两个 H 的 ECE/OOD 或真实部署风险，也未取得 host runtime/clock 认证或 loader 准入。
`filter_digest` 只是过滤兼容摘要；完整初始条件、共同历史和来源仍由 checkpoint/lineage 绑定，不能据它直接融合器官证据。
父仍可写，本切片不含 fence/cutover、真实任务器官、HIA/设备调用或自主提出并采用修改的闭环。
它完成的是有真实数值效果的有限读出分化，不是通用 foundation model、全模态系统或 RSI 原目标完成。

## 执行与归档范围

实际环境为 ROG Linux x86_64，rustc 1.96.0、just 1.58.0、cargo-nextest 0.9.154；CPU、离线依赖、专用 target。
使用独占 `phase-forecast-475bae-v1` 工作树；没有接触旧未知 formatter 或其他工作树。
format 首次启动 API 超时，保留错误后按完全相同幂等键和 payload 对账，得到唯一已确认 job 并记录成功终态。
所有实际日志和失败回执原样保留；大块重复 base64 传输副本和缓存没有打入归档。
主代理的两次纯日志解析假设修正及最终复核一起保留；它们没有执行模型或改变门槛。
归档发布前扫描常见凭据格式并记录结果；运行路径保留在这个私有仓库证据中。
`/workspace` 空间不足后只把新包装文件写到独立 `/tmp`，没有清理其他任务文件或覆盖科学原件。

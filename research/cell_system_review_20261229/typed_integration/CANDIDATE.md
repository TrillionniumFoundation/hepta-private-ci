# 阶段 B：Typed / mixed Cell 核心集成

## 交付与固定身份

25份 neuron 源文件已整合为提交 `c45529d036ed800051288011535f3da3fa7ae3e2`，父提交为 `58ec5767e888efc6ec94903ceed564d693b0e72c`。分支发布的实际回执另行记录；创建 commit 不自动等于更新 main。

本次执行结果：`just test -p codex-hepta-neuron --locked --retries 0` **348通过、0失败、0跳过**；Agentd、infer-worker-host、intelligence 的 `cargo check --all-targets --locked` exit 0。`just fix -p codex-hepta-neuron --locked` 与 `just fmt` 均 exit 0。测试后24文件逐字节不变；`cell_journal.rs` 仅把泛型 header 函数签名换行，没有 token 变化。

|对象|身份|
|---|---|
|原始审计主线|`b46b15eb8009597e4dda0f06fd6603537869bed5`|
|原始 typed/mixed 实现|`f564ad396e3142fa306b6a40305c6c24b33f539d`|
|阶段 A 已发布修复|`4da9b93f48fae5ded3c5ff7b4f44aa4b63fca3a5`|
|测试前25文件集合 SHA-256|`56ce2e399f13941ca47ffff6e015f4b9b29827bc45b87eb1eb9cbaee00d41bd0`|
|最终25文件集合 SHA-256|`5c6155de47c6d442316755b6a75a1760670e3b943a08dcf3e6d7fe33e6a98b28`|

集合摘要定义为按路径排序，拼接 `path + NUL + file_sha256 + LF` 后取 SHA-256。完整来源、初始／最终摘要、原件裁剪差异见 [SOURCE_SELECTION.json](SOURCE_SELECTION.json)。这是把研究分支已有实现整合进主线，不宣称首次发明这些抽象。

## 源码范围与实际合同

- sealed `CellKernelV1` / `CellCheckpointV1`，`K::Checkpoint` 贯穿 definition、编码请求、snapshot、admission、proposal、owner 与 replay；默认参数继续使用 Sparse。
- `CellRoleKernelV1` / `CellRoleEncoderV1` 将七族、11 roles、17个允许绑定纳入运行身份；Communication 必须指明 family。
- TemporalTrace V1 与按分区冻结的 Sparse/Temporal mixed dispatch；错误 checkpoint kind 明确拒绝，不能当作新 lineage。
- 保留 main CJ03 的 lock、独立 witness、reservation、queue cost、pending admission、CAS、poison、丢失确认恢复和 tail repair 次序。
- 在线 append 前调用同一纯 `validate_commit` 重算状态，并与 proposal 的完整 checkpoint 比较；冷恢复不调用模型。
- 不增加 Cargo 依赖，不修改 `hepta-types` 或持久协议版本。Sparse 数值机制及旧历史读取／更新辅助接口保持原件。

**保留的边界：**本次未移入专用 MEM owner、split/CJ04/profile、decision-input 或 Agentd typed 策略接线。`cell_journal_history.rs`、`cell_journal_readback.rs`、`propose_cell_update`、`RuntimeBindingV2` 仍有 Sparse 合同，不能由执行泛型化推定学习和后继采用已全部泛型化。

## 阶段与审查体量

下表是测试前候选相对原基线的实际统计；最终 fmt 只额外增加函数签名的两个换行。

|阶段|新增／删除|改动行|内容|
|---|---:|---:|---|
|S0|+45/-10|55|runtime 共用 binding 校验与 calibration，保留 Sparse 包装。|
|S1|+1682/-227|1909|定义、kernel、role、泛型执行／owner／journal／population，以及兼容与拒绝回归。|
|S2|+870/-0|870|TemporalTrace 数值核、状态与真实持久 owner 测试。|
|S3|+463/-0|463|固定 mixed 分区分派及七族混合恢复。|

最终不同文件25份；测试前总计+3060/-237，其中生产代码1619改动行、测试及挂载1678行。S1可按定义／kernel／role（577行）、执行／持久 owner（561行）、回归（771行）审查；S2可按纯核（399行）与持久恢复（471行）审查。这些是审查块，**不是分别编译过的中间树**。

S1保持一次原子类型迁移：同一 owner 的 `K::Checkpoint` 必须同时穿过所有路径。用临时类型擦除、Sparse 转换或缺失提交校验把它拆小，会新增过渡语义。本次保留完整测试并记录大于仓库建议体量的原因，不通过删测试降低行数。所有新生产模块少于500行；两个原有文件继续略高于500行，并只作关联迁移。

## 七个依赖裁剪文件

|文件|保留／排除边界|
|---|---|
|`cell_journal.rs`|原 CJ03 全生命周期＋泛型＋完整提交前检查；排除 MEM/split/CJ04/profile。|
|`cell_owner.rs`|原 owner＋泛型／role scope；排除 split 生命周期。|
|`cell_population.rs`|typed cohort／role／current witness；排除 decision-input 子模块。|
|`cell_types.rs`|泛型与 Sparse 默认；去除 split 专用错误项。|
|`lib.rs`|只挂载选定新模块与导出；不复制无关研究模块。|
|`cell_journal_tests.rs`|保留所有 main 测试，仅增加选定子模块。|
|`cell_temporal_journal_tests.rs`|保留 typed/role 的重开、pending、deadline、时钟与 mixed；排除 MEM/paired 及其未使用的 Current fixture。|

18份测试前文件与 f564 原件完全相同。来源中的 `cell_journal_export.rs` 有一处 CJ04 的条件性注释，本候选没有该协议实现；已安装的生命周期仍是 CJ03。

## 验证记录与解释范围

1. [TESTED_SOURCE_BEFORE.json](TESTED_SOURCE_BEFORE.json) 固定25份候选、阶段 A 的12份最终源码及传输 payload。
2. [TEST_RESULT.json](TEST_RESULT.json) 固定实际 durable job、两条命令、完整 stdout/stderr、原始与发布版摘要；其中日志只替换远端临时目录及 HOME 前缀。
3. [REVIEW.md](REVIEW.md) 记录独立只读审查；没有确认的 P0/P1/P2 缺陷。
4. [FIX_FMT_RESULT.json](FIX_FMT_RESULT.json) 和 [FINAL_SOURCE.json](FINAL_SOURCE.json) 记录唯一格式差异与最终源码。依仓库要求，fix/fmt 后不重跑同批测试。
5. [ARGUMENTS.md](ARGUMENTS.md) 给出合法 Sparse 历史的条件性兼容论证、真实整数界和 V1 量化停滞反例。

七族测试使用受控模型端口与真实文件／witness，不是独立语义任务质量实验。348项是本轮新执行，阶段 A 的472项属于更早源码；两者不相加成同一最终树的通过数。

## 环境恢复与并发更新

本地临时文件系统在验证后重启丢失；ROG 独立目录、完整运行记录及已创建 Git 对象仍在。根任务重新克隆固定对象，从已保存并校验的 ROG 字节恢复交付；SOURCE_SELECTION v2 是重新生成的来源清单，不声称与丢失的旧工作清单字节相同。25份最终 Rust 文件与已上传 Git blob 逐项一致。

阶段 A 后到58ec，主线新增12份 HCSN／parameter-field 文件，均位于 `tools/`；这个区间没有改变本轮 Rust/Cargo/scripts/docs/工作流对象。来源提交c455完整保留它们。增量路径及提交记录见 [UPSTREAM_INCREMENT.json](UPSTREAM_INCREMENT.json)，其历史实验不记为本轮测试。

随后主线1466940新增长期 renewal 数值回归、CPU qualification 与工作流，并修正 Python flow 的长时域稳定计算，共4文件；记录见 [UPSTREAM_POST_SELECTION.json](UPSTREAM_POST_SELECTION.json)。该增量未触碰本轮 Rust 或 Cargo。最终发布以新主线与 c455 作为合并父节点，保留双方改动。新增工作流尚需读取真实执行结果；旧 HIA profile 仍绑定旧源码，不能为新公式作资格背书。

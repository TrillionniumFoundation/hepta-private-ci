# 独立的 ordered rank-one V2 recorded shadow consumer

本目录提供显式 V2 研究入口，接收已经完整回收的真实 rank-one producer 输出。它不是修改旧入口的 source 常量，也不是扩大一个任意来源 allowlist。旧 `hcsn_shadow_readout.rs` 正文逐字节保留，只追加显式子模块声明。

新 `HcsnOrderedRankOneReadoutV2` 钉住本次新 backend SHA、完整八个实际 producer 依赖 SHA 和独立 learning RULE。它复用原 native crate 的严格 `Artifact` / `Flow` / `Tensor` 解码器，但拥有独立的 contract schema、scope 和 origin。artifact、contract、candidate 原件、epoch、source manifest、base parameters、support、feature 原件均要求调用者在外部独立持有的非零 pins。

contract 包含原 `CASE.json` 或 `MERGED.json` 的完整 UTF8 字节。native loader 对原字节核 SHA，逐项比较其中候选的真实 FP64 权重／bias bits 与 artifact，并检查 artifact 的 flow 完全等于固定 epoch 的原冻结 flow。它还接收原 `FLOAT64_CASES.json` 或 `FLOAT64_PARTITION_CASES.json` 的完整 UTF8 字节，核独立 SHA、候选一致性、特征顺序及原 row IDs 集合。

## 两种特征执行域必须分开

实际 producer 的批宽 2 与独立 episode 批宽 1 产生了不同的 risk 位模式。本入口把它们标为不同的 `RecordedFeatureProfileV2`，每个 origin 包括确切 feature-source hash。`predict_recorded` 只读取已 seal 的原 feature rows，不接收调用者任意提交的向量。错误 feature origin 在运算前拒绝。

这是已记录输入的只读消费合同。它不生成新 feature、不证明在线 encoder provenance、不提供跨 owner 认证或生产 adoption。所有成功加载的实例都返回 `AuthorityPosture::DENY_ALL`。旧 producer 的失败和修复版本总体参数等价门 `FAILED` 都保持原结论。

## 可审查源码与冻结执行

- `source/` 下有五个完整输入文件；`SOURCE_INPUT_MANIFEST.json` 记录新 SHA 和原文件必须匹配的 prior SHA。除父模块外，其他四个文件要求原位置不存在。
- `SOURCE.patch` 是四个 Rust 文件的文本差异；对应真实 fixture 已包含在 `source/.../tests/fixtures/hcsn_rankone_v2_cases.json`。已有 `defs.bzl` 的 integration `compile_data = glob(["tests/**"])` 自动覆盖该文件，无依赖或 Bazel 图修改。
- `prepare_recorded_inputs.py` 只做已存原件的 hash / 字段映射，不运行模型或 solver。它生成的十个 cold requests 在 `COLD_REQUESTS.tar.xz`；`FROZEN_EXECUTION_PROTOCOL.json` 在第一次 native 执行前保存每个 request 的独立身份和预期门。
- 冻结计划：八个合法 candidate × feature-domain 组合分别冷加载，每个实际执行四行 FP64 forward，共 32 次；另两个冷进程验证 V1 / V2 相互错配拒绝，均应在 forward 前拒绝。不同 task episodes 和不同原 unit rows 均不增加。
- 六个新增 Rust 合同测试覆盖合法来源、跨版本拒绝、旧 source / RULE 拒绝、candidate/source 双绑定、错误 feature-domain 拒绝，以及旧 V1 对重新哈希后的新 producer graph 仍拒绝。已有整个 neuron scope 测试将同时检查 legacy 行为。

当前目录是执行前的审查输入；具体 native build、测试、冷进程和浮点误差结果由后继收据给出。在这些收据到达之前，不把本目录当作已通过 native 资格。

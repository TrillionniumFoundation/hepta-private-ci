# 独立的 ordered rank-one V2 recorded shadow consumer

本目录提供显式 V2 研究入口，接收已经完整回收的真实 rank-one producer 输出。它不是修改旧入口的 source 常量，也不是扩大一个任意来源 allowlist。旧 `hcsn_shadow_readout.rs` 正文逐字节保留，只追加显式子模块声明。

新 `HcsnOrderedRankOneReadoutV2` 钉住本次新 backend SHA、完整八个实际 producer 依赖 SHA 和独立 learning RULE。它复用原 native crate 的严格 `Artifact` / `Flow` / `Tensor` 解码器，但拥有独立的 contract schema、scope 和 origin。artifact、contract、candidate 原件、epoch、source manifest、base parameters、support、feature 原件均要求调用者在外部独立持有的非零 pins。

contract 包含原 `CASE.json` 或 `MERGED.json` 的完整 UTF8 字节。native loader 对原字节核 SHA，逐项比较其中候选的真实 FP64 权重／bias bits 与 artifact，并检查 artifact 的 flow 完全等于固定 epoch 的原冻结 flow。它还接收原 `FLOAT64_CASES.json` 或 `FLOAT64_PARTITION_CASES.json` 的完整 UTF8 字节，核独立 SHA、候选一致性、特征顺序及原 row IDs 集合。

## 两种特征执行域必须分开

实际 producer 的批宽 2 与独立 episode 批宽 1 产生了不同的 risk 位模式。本入口把它们标为不同的 `RecordedFeatureProfileV2`，每个 origin 包括确切 feature-source hash。`predict_recorded` 只读取已 seal 的原 feature rows，不接收调用者任意提交的向量。错误 feature origin 在运算前拒绝。

这是已记录输入的只读消费合同。它不生成新 feature、不证明在线 encoder provenance、不提供跨 owner 认证或生产 adoption。所有成功加载的实例都返回 `AuthorityPosture::DENY_ALL`。旧 producer 的失败和修复版本总体参数等价门 `FAILED` 都保持原结论。

## 已完成的实际资格

| 门 | 实际结果 | 范围与原件 |
|---|---|---|
| 两个相关 Rust integration binaries | 13 通过，0 跳过 | legacy 7 + 新增 6；其他 crate tests 未选取、未计数；`results/BUILD_AND_TEST_RECEIPTS.tar.xz` |
| example build | `cargo build --locked` exit 0 | `hcsn_rankone_shadow`，编译前源码与 binary 身份独立冻结 |
| 十个独立冷进程 | 10/10 预定门通过 | 8 个合法组合各执行 4 行，合计 32 次 FP64 readout；2 个跨版本错配在 forward 前拒绝 |
| 精确二进有理数复核 | 32/32 通过固定舍入界 | 最大绝对误差 `2.6919293943156365e-16`；最大 error/bound `0.09587040649319879`；`results/DYADIC_REVIEW.json` |
| scoped fix、fmt | 均 exit 0 | Clippy 无源码变化；格式化后未重复测试、构建或冷读取；`results/FIX_AND_FMT_RECEIPTS.tar.xz` |

六个新增合同测试覆盖合法来源、跨版本拒绝、旧 source / RULE 拒绝、candidate/source 双绑定、错误 feature-domain 拒绝，以及旧 V1 对重新哈希后的新 producer graph 仍拒绝。相关原 legacy 测试同时通过。原 build 收据中的模板字段 `model_calls: 0` 指零次新云模型或预训练 encoder 调用；测试确实执行了 readout 算术，测试内部的 aggregate readout 次数没有计量。`results/COUNTER_FIELD_CLARIFICATION.json` 保留这一明确更正。冷进程的 32 次另行完整计数。

本轮复用四个实际已保存候选和两套不同特征位模式，新增 flow / encoder / proposal / solver 次数均为零，新增 task episodes 为零。四个原 unit rows 不因重复冷读取而变成新样本。冷进程编排实际墙钟约 1.733 秒，纯算术复核约 0.00562 秒；这些记录不构成在线训练速度或端到端模型性能比较。

## 源码、binary 与原件身份

`source/` 现在保存五个**格式化后**完整文件，身份见 `FINAL_SOURCE_MANIFEST.json`。`SOURCE_INPUT_MANIFEST.json` 保留**执行前**冻结的五个输入身份和当时零构建计数；它不是最终源码清单。实际编译、13 项测试及冷进程对应的源码原件在 `results/BUILD_AND_TEST_RECEIPTS.tar.xz` 内嵌 `SOURCE_INPUTS.tar.xz`，内层 SHA256 为 `fd9fa6c92f010403319b0c88b12ec45dc6afe768bd7d3edf66186f2a0786789b`。

实际运行 binary SHA256 为 `98abaebfd90652a54ec1e94b34b6469e7014e6905cd70b4531ea24adba974424`，大小 14,066,360 字节；仓库保存身份与可重建输入，不复制大 binary。其唯一冷进程编排 job 为 `1a25ecc28e1-10ced-1af3`。原 28 份其他已验证源码的身份保持不变。

`just fix` 前后五个文件逐字节相同；`just fmt` 修改布局、尾逗号，以及 example 内一处 map closure 和三处 match arm 的透明表达式 block braces。新模块、父模块和测试的非空白／非逗号 token 与全部 string literals 保持一致；example 的四对 braces 已逐处检查。`results/FORMAT_REVIEW.json` 记录有限的词法复核范围，不把它称为 AST 等价证明。原父模块完整正文逐字节保留，fixture 逐字节保留。最终源码没有重新编译，不能把编译前 binary 的 SHA 归给格式化后源码。

`SOURCE.patch` 是格式化后四个 Rust 文件相对精确 `3ffe1e370c2759322f6598b1221e11e7521f4c8e` 父模块的差异，已在独立临时目录完成 `git apply --check`。第五个真实 JSON fixture 单独完整保存在 `source/.../tests/fixtures/hcsn_rankone_v2_cases.json`。已有 `defs.bzl` 的 integration `compile_data = glob(["tests/**"])` 覆盖此文件，无依赖或 Bazel 图修改。

`prepare_recorded_inputs.py` 只做已存原件的 hash / 字段映射。十个原请求在 `COLD_REQUESTS.tar.xz`，`FROZEN_EXECUTION_PROTOCOL.json` 在首次执行前保存身份与预期门。`results/COLD_EVIDENCE.tar.xz` 保存全部请求、原 stdout/stderr、每次进程收据及输出；`PROCESS_RECEIPTS.tar.xz` 保留外层实际启动／状态／读取与回收。`results/ARCHIVES.json` 给出四个完整压缩包的 77 个直接文件成员各自大小和 SHA256；`results/FILES.json` 汇总直接结果文件。

## 仍然开放的边界

该入口闭合了“明确的新 producer 版本 → 原候选原件 → 独立 typed scope → 冷加载 → 真实 native readout”的有限研究链条。它仍是 `DENY_ALL` 的 recorded-shadow 消费。原 producer 的严格 Gram 对称性失败、修复版本的参数等价门 `FAILED`，以及两种实际 feature-domain 不同的事实，均未被本轮通过覆盖。

统计来源的认证 owner、持久化原子去重、epoch 定义、撤销／删除与真实任务收益仍需要相应 owner 合同和独立证据。调用者持有的一组 hash 不能自行证明来源已授权，四个历史 unit fixture rows 也不能证明部署泛化。

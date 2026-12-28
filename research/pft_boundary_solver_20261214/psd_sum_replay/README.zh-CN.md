# PSD 分片汇总的原生调用入口

此目录提供固定的本地数值夹具及独立有理数复核，复用现有 `head_sdd_compile` example；没有新增库级 DTO 或部署接口。需要 CI `5390d01b0c923d4013cc1472cc56680242a974d5` 的原生矩求解实现及后续 `HeadPsdMomentSumV1` 聚合补丁。

## 复现

从仓库根目录运行，使用仓库固定的 Rust 1.96.0：

```bash
just test -p codex-hepta-neuron --example head_sdd_compile --locked
cargo run --manifest-path codex-rs/Cargo.toml -p codex-hepta-neuron --example head_sdd_compile --locked < research/pft_boundary_solver_20261214/psd_sum_replay/request.json > /tmp/head-psd-plan.json
python3 research/pft_boundary_solver_20261214/psd_sum_replay/verify_fraction.py research/pft_boundary_solver_20261214/psd_sum_replay/request.json /tmp/head-psd-plan.json > /tmp/head-psd-verified.json
```

输入 profile 为 `hepta.head-psd-sum.row-oracle.research.v1`。它使用两个不同整数合同变换声明和一个 SDD 声明，来自三个明确的本地合成样本。样本特征分别为 `(2,0)`、`(3,0)`、`(0,0)`；第一个动作目标为 `2,3,1`，第二个动作取负。每片都必须显式绑定同一个 `contract_digest` 和 `source_head_digest`，各自采用原有构造器检查形状、数值范围和 PSD 证明，然后实际调用 `HeadPsdMomentSumV1::merge_exact` 与 `compile_head_psd_sum_ridge_v1`。

省略 `transform` 表示 SDD 接纳；提供整数下三角 `transform` 表示合同变换接纳。请求保持 16 MiB 上限、1–256 片范围、严格 JSON 字段检查、非零且互异的 packet 声明、CellHead 参数摘要验证，以及原 solver 的实际先验、generation、正则、误差和信赖域约束。

新 profile 必须携带 `central_rows`，由独立的行到矩构造路径检查完整样本覆盖、原始 Gram/RHS，并对照现有集中行求解结果；不一致即失败。原 `hepta.head-sdd.import.research.v1` 输入仍可用，但不能混入新 profile 的字段。输出是数值计划，包含合同、目标、先验、来源、完整样本覆盖、候选参数和 oracle 比较。候选保留源 generation，`head_installed` 与 `action_execution_allowed` 均为 false。入口不调用生产 owner 的更新或提交路径。

## 独立 oracle

`verify_fraction.py` 从原始行重新构造矩，使用 Python 标准库 `Fraction` 做精确高斯消元；不调用原生 Cholesky，也不使用分片声明来构造参考矩。它比较最近 Q24 参数字，并精确检查实际误差平方不超过 Rust 返回的误差界平方。本夹具的第一个动作实数最优参数为 `(48/71,0,31/71)`，第二个动作取负。

该脚本还检查请求字节摘要、固定夹具 common/packet/candidate 内容摘要、完整覆盖、未改变的非动作行及无部署权限输出。内容摘要只证明本地内容匹配，无法证明不同运营者、真实数据来源、抽样诚实性或更新授权。Rust 中的 provenance 字段仍明确标记为 caller claims；不会据此授予权限。

夹具的 common、packet 和 candidate 内容摘要采用排序键、紧凑 JSON 的 UTF-8 字节；请求摘要则绑定实际 stdin 原始字节。旧 SDD profile 对任何新字段保持拒绝，包括显式 `null`；结构化反序列化同时保留重复字段拒绝。

## 本轮限定验收

在 HeptaRuntime 已配置的 `mac` operator host 上，以独立任务目录、Rust 1.96.0、just 1.58.0、cargo-nextest 0.9.143 和固定锁文件离线执行，新增 example 的 7 个测试全部通过，0 跳过。实际运行生成 JSON 计划后，独立 Fraction oracle 通过；把第一个动作权重改动一个 Q24 参数字的负对照被拒绝。两个动作的实际误差平方均为 `754/5041` 个参数字平方，小于返回的行误差上界 `5` 的平方。

`just fix`、`just fmt`、格式复核和补丁空白检查均通过。此前四文件聚合补丁的 SHA-256 在运行前后保持一致。此次仅验证新增入口；构建沿用三个 crate 的精确源码投影，不能记作全工作区 CI、生产部署或 Colab/Kaggle 训练。

此演示要求提供行供复核，因此只证明限定头部数值接口的一致性。它不提供无行见证的来源真实性证明、独立多方去中心化资格、隐私保证或全参数大模型训练效率结论。

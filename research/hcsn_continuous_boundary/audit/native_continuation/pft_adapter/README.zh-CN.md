# 真实 temporal compiler → PFT → HCSNQ001 原生资格

本目录实际执行已有的 166 参数 temporal trajectory compiler，随后独立重建其全部局部方程、SPD/metric-dual 证书、完整概率律和训练/保留轨迹，再把真实 payload 与证据交给 main 原 Rust decoder、内容 gate 及 owner 测试链。数学分区有9个，覆盖166参数；这些不是9台物理worker。

## 最新有效结果

| 证据 | 实际范围 |
|---|---|
| `FINAL_NATIVE_GATE_SUMMARY.json` | 永久28文件相关9项及原fix/fmt通过；后续完整neuron199通过，Agentd315通过/3个旧capture的/tmp quota失败/6原ignored，完整Agentd未全绿 |
| `qualification_v6/RESULT.json` | HCSNQ001 1,526-byte模型、639-byte PFT handoff、21项拒绝控制全通过 |
| `qualification_v6/linear_check.json` | 实际Cholesky、全列秩/primal residual、完整lambda和 `M theta=A^T W lambda`；最大stationarity约5.03e-13 |
| `qualification_v6/forward_check.json` | 24×32训练轨迹，以及12×16、12×64独立autonomous retention replay |
| `qualification_v6/CLOCK.json` | Python参数编译与独立科学资格阶段1.80596秒（source/solver/拒绝控制/序列化）；历史目标获取0.120825秒另计，Rust编译及owner测试耗时单列 |
| `NATIVE_V6_RESULT.json` | 真实四crate；新neuron5 tests；PFT18 passed、0 failed、1个原有child-entry ignored |
| `NATIVE_CARGO_V6_SOURCE.tar.gz` | 上述原Cargo运行的精确格式化源码与lock；公开版仅规范化日志路径和归档owner/time，原档案和各成员SHA明确保留 |
| `FULL_MAIN_NEURON_JUST_RESULT.json` | 后续完整固定main workspace、原Rust1.96和just/nextest配置下，新neuron 5/5 tests通过 |
| `FULL_MAIN_NATIVE_PREDICTION_IDENTITY.json` | 完整main的两份1495样本native输出，与已保留mini crate输出逐字节相同 |
| `main_gates/FULL_MAIN_AGENTD_EXISTING_PEN_RESULT.json` | 完整Agentd真实依赖编译/链接，并通过原PEN撤回回归；739.63秒 |
| `main_gates/FULL_MAIN_QVI_CONSUMER_V2_RESULT.json` | 3个实际新consumer tests全通过；Memory grant/cold load/predict/revoke/withdrawal与错误候选拒绝 |

旧 `qualification`、`qualification_v2`、`qualification_v3` 等保留迭代历史，不能将旧payload研究envelope当作新typed decoder已通过。`qualification_v6/adapter_source` 是当次执行的冻结代码；当前顶层CLI仅将默认输入改为相对目录，重运行必须选择一个新的output目录。

## 已实际穿过的原生链

实际compiler → 原 `decode_pft_boundary_handoff_v1` → 原 `prepare_pft_boundary_publication_v1` → 原OwnerService测试签名发布 → 独立create-only snapshot/payload文件 → drop owner → required signed CURRENT冷重开 → `load_pinned_candidate` → HCSNQ001严格decoder → 8cells/40active/8age完整概率律predict。

最终logit与真实compiler目标的最大差为3.0531e-16。Payload篡改、CURRENT过期、dataset withdrawal均实际拒绝。这仍是测试fixture授权与测试key；不冒充生产source grant、生产签名admission、worker activation或selection。

## 原生类型与数值语义

固定main为 `494689d10dde0883f9140b9ed6c42f1c97833fac`。Digest32使用SHA256；StableId stable语法为1..128字节ASCII字母数字和`._-:`；operation digest是原字符串字节hash，不是JSON；Generation是非零u64；全部8个wire计数为big endian；owners须可转u32。这些由原Rust类型实际运行核验。

fit coordinates 使用正的effective gains和physical initial boundary。目标为零参考点下的等式约束最小范数；完整列秩、精确可实现时解唯一。它不是task-loss gradient，也不是容差管内的最小参数改动。当前teacher重构后参数与base最大差约3.95e-11，没有把它说成新任务学习质量收益。

六项family profile在producer、native core和consumer一致。原BP-only handoff没有被伪造；这里复用已经存在的非BP PFT接口。Typed HCSNQ001与旧HCSNPD01完全分开。

## 可复现入口

在本目录执行，输出必须是尚不存在的新目录：

```bash
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python qualify_adapter.py \
  --source-root qualification_v6/source \
  --main-contract qualification_v6/source/pft_boundary_candidate.rs \
  --output /absolute/new-qualification-output
```

`prepare_native_workspace.py --checkout /path/to/git-checkout --output /path/to/new-research-workspace` 会从固定Git对象创建四crate研究工程和精确fixture，不修改输入checkout。它保留原just recipe/config；原config引用完整workspace的package overrides，因此在仅四crate下nextest会以96拒绝，不应修改这些filters来冒称仓库gate通过。该限制已实际触发并保留在 `JUST_ISOLATED_GATE_STATUS.json`。

完整主仓复现使用相邻`native_integration_patch/`中的4个可审查阶段：neuron core、只读consumer、neuron永久数值回归、consumer永久权限回归。也可先运行`install_full_main_fixtures.py --checkout /path/to/checkout --check`核对全部源/fixture身份，再去掉`--check`应用全部增量文件。它要求固定main Git对象存在，拒绝替换任何与基线及精确补丁均不匹配的已有内容，不修改Cargo依赖、nextest规则或生产权限。

测试和冻结fixture直接位于crate路径，consumer测试仅通过现有owner module内的`#[cfg(test)]`访问私有字段，不增加生产ingress。`include_bytes!`与两个BUILD.bazel的数据声明一并更新，避免只在Cargo工作目录下才可读取fixture。Bazel实际运行仍与Cargo/just结果分开记录，不能仅因声明完整就写成Bazel CI通过。

本轮真实原recipe命令如下；完整结果和失败迭代保留在`main_gates/`：

```bash
just fix --offline -p codex-hepta-neuron
just fix --offline -p codex-hepta-agentd
just fmt
just test --offline --release -p codex-hepta-neuron \
  --test hcsn_qvi_golden --test hcsn_qvi_trained_predictions \
  --success-output immediate
just test --offline -p codex-hepta-agentd --lib \
  -E 'test(shared_terminal_runtime::qvi_model_tests::) | test(pen_loaded_adapter_rechecks_owner_dataset_withdrawal_and_permanently_closes)' \
  --success-output immediate
```

这只是受影响项目的scoped gate，没有执行或声称全仓tests、真实worker启动或production activation。

`hcsn_qvi_native/build_golden.py` 和 `export_trained.py` 均接受明确source/data/output参数；后者只做冻结权重导出与anchor head代数折叠，不训练、重选checkpoint或使用官方测试集。

## 公开证据说明

本文引用的运行回执为公开副本：仅移除运行者目录前缀；命令参数、时间、退出码、测试结果及数值保持原义。原始文件SHA、公开副本SHA和每一处字节偏移替换记录见`PUBLIC_REDACTION_MAP.json`（在本证据目录根部）。所有生产/科学源码、权重、数值fixture及Git补丁保持原字节。历史V6档案中的源码与lock成员也保持原字节；档案内日志的目录前缀和归档owner/time元数据已规范化，因此公开档案SHA与原始档案SHA不同，二者均明确保留。`pft_adapter/FINAL_NATIVE_GATE_SUMMARY.json`中的evidence_sha256对应公开副本，original_evidence_sha256对应原回执。

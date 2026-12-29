# Chain 文档到验收入口的核对

固定提交 `660e56ddb933c9a30740599d86ea932d07dc6f5e`，树 `2cf04cbc100c84c59eb8c834532816dcbf116673`。本项回答规则能否逐步执行、执行到哪一层。**有详尽的开发规格和可执行入口。普通确认不授予执行权，候选分数不构成升级收据，清单正确不保证可持续取回。** 这三道边界都直接影响 Hepta 对接。

## 证据范围

`docs/README.md` 第 3–19 行列出总计划、协议、M00–M17、实现清单以及实测资料。总计划 `docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md` 使用前期固定提交目录记录，blob 为 `a80c2c3157f6c55e7e9583d4f71ae7b5abe72432`，本轮没有重读全文。以下四篇专项规格、P2P 说明和相关执行入口均取自指定提交。项目配置 `config/consensus-mainline.json` 中 production_candidate、production_consensus_activation、public_testnet_ready 和 release_ready 均为 false。

`projection441.json` 的 files 含 27 个新取文件和 6 个此前同提交文件，逐件核对长度、Git blob 与 SHA-256。links 绑定 7 处文档片段的行号、片段 SHA-256、真实入口名和已调用标志。两份归档的 source.json 共同确认提交及树，身份检查本身不执行测试。本项未从完整 Git 历史重建所有文件的包含证明。

## 文档与执行入口

下表规格均在 `docs/development/specs/pon/`。Rust 节点源码相对 `trillionnium/crates/trnm-pon-node/src/`，Python 参考程序相对 `formal/pon-nakamoto-v1/`。

| 规格与检查位置 | 正常路径 | 当前可支持的结论 |
|---|---|---|
| NATIVE_GROWTH_CONFIRMATION_V1.md 18–46、70–85 | `store.rs` 6891–6912 → `store/growth/confirmation.rs` 122–215。接收、关闭、重开测试见 `store/growth/tests/confirmation.rs` 5–53，合法调难见 280–337，重新选择分支见 339–376 | [已实现] 当前分支成员资格、深度和累计所需工作量共同决定 confirmed。finalized 与 execution_authority 均固定为 false。本次无新 Rust 执行。 |
| MODEL_EVOLUTION_V5.md 41–120、144–226 | `test_model_evolution_oracle.py` 8–13 → `model_evolution_oracle.py` 183–219。独立解码 ILF3，从父模型逐项重建 ILM3，再以完整参考行计分 | [已验证] 正常向量、模型系数、路由和分值。接收、付费采纳、跨轮部署需要另验原生 tag24、评估和 tag8。 |
| FOUR_PROPOSITIONS_EVIDENCE_VIEW_V1.md 13–30、84–119 | `four_propositions_v1.py` 126、150、174、214、262、344。命令需要 `--input`、`--pins`，对照旧视图加 `--check-view` | [已实现] 分开重放需求、效用、升级；本轮仅静态核对。绑定历史参考 `e2a02f9271b49f146e70806c8a66e161b5973971` 的 17 个源与配置，未取得独立审阅的完整事件及 pin。四个授权字段全为 false。OBSERVED 不推出 proven。 |
| CELL_COMPLETE_VERSION_V1.md 32–50、95–125 | 仓库根 `scripts/cell_complete_version_vector.py --check` → 独立解析 TCV1、TMR1、TCD1、TCR1、TCM1 | [已验证] 两个依赖闭包、四个声明文件、十二个摘要分片和整件承诺。此项使用公开合成字节，未调用缓存或模型。 |
| `docs/protocol/pon-nakamoto-v1/details/CELL_P2P_V1.md` 283–334 | `trnm-cell verify-release` 要求存储、根、版本和预算。缓存所有者另有 `CellVersionManifestV1::verify_cached`，需读取真实环境和模型字节 | [未解决 / 纯概念] 本轮不能据此确认持续可用、自动发现与真实加载联合通过。原文另载 266 片、8 个文件的三主机记录，明确未执行模型；本轮未重放该记录。 |

## 实测与推导

**[已验证] 公开回顾行的分数可从真实向量重算。** 参考生成器显式传入三笔预期分数。因此另写解码器按 ILF3 中的目标矩阵和秩展开整数乘积，核对三代各 3,855 个系数及完整 ILM3 字节。重建父引用、制品、更新、贡献、分配叶和候选 release 摘要。每代在相同的 25 行上以实际父模型和 4 个历史对照中的最高命中为基准，分数为正向命中差乘 1,000,000 后整除 25。创世命中 3，对照命中 18、19、19、19。

| 顺序 | ILF3 长度 | 启用掩码 | 基准→命中 | 相对父代改对 / 改错 | 分数 |
|---|---:|---:|---:|---:|---:|
| 路由与专家更新 | 1,806 | 7 | 19→24 | 22 / 1 | 200,000 |
| 基底与掩码更新 | 1,284 | 2 | 24→25 | 1 / 0 | 40,000 |
| 仅改掩码 | 242 | 3 | 25→25 | 0 / 0 | 0 |

三代各 25 行都只选中专家 1，尽管第一代和第三代允许多个槽。第三代的矩阵与预测未变，身份发生变化，分数低于最低采纳值 1。候选 release 字段存在也不能推出已发布。该样本已暴露并饱和，不支持跨任务泛化、独立评估人治理或持续进化结论。验证原生采纳还需检查受控开发配置的三名合资格评估人中两名有效确认、来源预算和付费释放。

**[已验证] 合成清单的独立解码。** 2,413 B 外层清单中，模型及环境各有两项。独立按固定周期生成 4 × 32,769 B，逐片校验 16,384、16,384、1 B，另核对整文件、环境根、路由与模型根。离线包仅保留压缩的公共合成元数据与摘要，没有模型载荷。原生缓存的绝对时限和环境总预算不在此试验中。

**[理论可行] 确认算术的独立示例。** 按 `consensus.rs` 141–147、172–212 和 devnet 参数，单块工作量取 2^256 除以目标加一的下整。两条示例均假设交易在当前分支且其余验证通过。难度未变时六个后继块贡献 12，门槛 12。以相对创世时间 1 和原测试第 280 行起的时间序列重算，16、32 高度两次调整后，第 31 块工作量为 7，其后六块贡献 12，未达 42。仅核对整数谓词，未生成有效区块或执行测试节点。

**[已验证] 既有 CI 的阶段边界。** 同提交归档 17919531726、17922745514 的 `from-zero-native/confirmation/report.json` 中，第一阶段均有独立最终确认调用记录，各确认 1 笔。第二阶段均无该阶段记录，各确认 0 笔，完整有限业务目标 0/2 达成。仅按记录位置归纳，不能推出第二阶段验证器返回了否决，也不把这两份报告计入上述增长模式专用单测。

## 复核方法

在此目录运行，Python 3.12 仅标准库。离线核验用掩码重算分数和相对改对、改错数，用公共二进制元数据独立核对合成清单，另算确认算术。原脚本退出状态、矩阵比对、路由计数和历史回执属于投影记录，需原始输入复核。

```sh
sha256sum -c SHA256SUMS
python3 -ISBO verify441.py | cmp - results441.json
```

若在原工作区保留同级 `src441`、`local382`、`work382`、`recap344` 和 `p6/work/confirm`，可额外运行 `python3 -ISBO project441.py | cmp - projection441.json`，核对源文件前后身份并重新执行两条正常 Python 用例。项目源不随本包分发。单独复跑公开固定提交时，从仓库根使用以下只读命令。切勿省略第一条的 `--check`。

```sh
python3 -ISB scripts/cell_complete_version_vector.py --check
(cd formal/pon-nakamoto-v1 && python3 -ISB -c 'import sys, unittest; sys.path.insert(0,"."); unittest.main(module=None)' -v test_model_evolution_oracle.ModelEvolutionOracleTests.test_committed_context_wire_model_and_successor_vectors)
```

已核对 framing 脚本与向量 Git blob 分别为 `e18a4a75e7f1784d9c6a7687f2b898e092cc9744`、`d4448691af1d23c9f48f42e34791404aa15295ab`。V5 单测、参考程序和向量依次为 `981e9dbdf1edf35ef66aaf3981e276c71c77601d`、`1e0abb2f5a405f1f1ba647032808b449a52ba5ad`、`0903107d5ff92f32eaefe58f3aaf7c2de0ab044f`。

有完整固定源码及锁定依赖时，正常冷重开验收入口为项目预检通过后，在仓库根执行 `cargo test --locked --offline --manifest-path trillionnium/Cargo.toml -p trnm-pon-node --lib growth_confirmation_reaches_independent_native_receiver_and_cold_reopen`。应核对实际匹配一项、重开前后 observation 相同且库行未变。V5 原文列出的独立测试目标为 trnm-protocol 的 integer_evolution_v3、trnm-mvcc-fee 的 model_evolution_v5、trnm-pon-node 的 evolution_cli。本轮未执行这些 Rust 目标。

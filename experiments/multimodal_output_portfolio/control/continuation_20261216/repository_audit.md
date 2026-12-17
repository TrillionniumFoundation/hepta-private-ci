# hepta-private-ci 仓库清点与 NDU 多模态输出控制审计

## 1. 审计基准、覆盖和证据边界

本次固定 main commit 为 `ce719c539b3b2e59be459aae7286c18f57cb0709`，tree 为 `136946ea9b237acca8ecf1e116fe6f58ac5871d7`。commit 时间为 2026-12-17T02:34:33Z，即纽约 2026-12-16 21:34。主分支保护要求 `CI required` 和 `Architecture required`。

对根目录及 codex-rs 各子目录分块递归读取 Git tree，并去重整合。所有用于统计的子树返回 `truncated=false`。完整覆盖该固定快照的 14,255 个 tree 节点，其中 12,586 个文件 blob、1,669 个目录，blob 字节合计 176,092,691；无 gitlink/submodule 条目。这是全树元数据清点，并对研究相关源码、协议和主要已有实验进行内容审查，不能表述为已经逐行审查全部 12,586 个文件或复现所有分支实验。

| 文件类型 | 文件数 | blob 总字节 |
|---|---:|---:|
| Rust .rs | 6,872 | 95,264,074 |
| JSON | 859 | 12,495,001 |
| Snapshot .snap | 751 | 561,427 |
| TypeScript .ts | 714 | 496,348 |
| Markdown | 621 | 4,828,536 |
| Python | 532 | 5,889,883 |
| TOML | 272 | 430,111 |
| SQL | 241 | 357,835 |
| Bazel | 233 | 136,386 |

main 此快照没有 `.hia` / `.hepta` 文件；不能据此断言其他研究分支没有 HIA。全树只发现根 `AGENTS.md` 和 `codex-rs/tui/src/bottom_pane/AGENTS.md`。前者已阅读；后者不覆盖本次 NDU 文件。

关键子树节点数：`codex-rs/hepta-ndu` 62、`hepta-neuron` 136、`hepta-intelligence` 55、`hepta-infer-core` 26、`hepta-bellman-operator` 21、`docs` 309、`experiments` 45、`research` 14、`qualification` 809、`tools` 583。主干研究目录不能代表全部研究进展；新结果主要仍在未合并 PR。

基准：[固定 main 树](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/ce719c539b3b2e59be459aae7286c18f57cb0709)。完整紧凑 [inventory JSON](repository_inventory_main_ce719c539.json) 对应 Git blob `ab92a94aa129459b45d45fc3e88a5a2851f5bbdc`，UTF-8 1,799,792 bytes，保留 14,255 条记录全部 path/mode/type/sha/size 字段。URL 由 repository/type/sha 确定并可重建；完整逆变换与原始 metadata 比较零不匹配，path 重复数为零。

## 2. 主干实际已经实现什么

下表路径均绑定上述 main SHA。

| 精确路径 | 审查结论 | 尚不能据此声称 |
|---|---|---|
| `codex-rs/hepta-ndu/Cargo.toml` | 包为 codex-hepta-ndu，依赖以 hepta-contracts/types 为主 | 已集成大型 tensor training runtime |
| `codex-rs/hepta-ndu/src/recursive.rs` | 有限时域、标量、零噪声递归效用；Q32 ties-even；horizon 1–512；校验折扣、边界、digest 和 sequence | 已完成随机 FBSDE 训练或连续时间全模态控制 |
| `codex-rs/hepta-ndu/src/feedback_generation.rs` | Emit/Refine 外部值消费接口；预算预留、session/version/depth/hash 绑定；显式状态机；最多 64 次 refinement | 此文件自身求解 Bellman 或学习真实世界转移 |
| `codex-rs/hepta-ndu/src/modality_portfolio.rs`、`modality_portfolio_protocol.rs`、`bin/ndu-modality-portfolio.rs` | MP1 有 Emit 与 text/audio/image/video refine 五种动作；外部 Q 输入；Adaptive/Committed/Clean；验证非目标模态 latent hash 不变 | 通用、任意预算和任意动态的 optimal portfolio solver |
| `codex-rs/hepta-neuron/src/shared_encoder.rs` | 一个 encoder driver 调用，Arc 共享特征向多个 Cells；校验 digest/model generation | 原生文字、语音、图片、视频语义 encoder 已训练完成 |
| `codex-rs/hepta-neuron/src/multimodal_stem.rs` | Q24 仿射投影和 missing-modality mask；有槽位、维度和参数上界 | 大规模端到端四模态表示学习已被验证 |
| `codex-rs/hepta-neuron/src/continuous_time.rs` | 连续时间区间计划和 checkpoint 绑定 | 数值积分器或随机求解内核本身 |
| `codex-rs/hepta-bellman-operator/src/lib.rs` | build_targets 及历史名 train 实际构建确定性 targets | 执行模型拟合的训练循环 |
| `docs/learning/NDU_FBSDE_SPEC.md` | 定义条件 FBSDE、dU=-f dt+Z dM、ZΣ=B，要求分离效用/敏感度与参数梯度 | 规格即训练回执，或 Z 可以直接替代参数梯度 |
| `docs/modules/utility.ndu/STATUS.md` | 明确为确定性 NDU/preference candidate 加随机数值积木；部分只读集成 | production learned FBSDE 已闭合 |

MP1 是研究 profile：预算 351,232，初始化 3,584，最多 2 次 refine，四 decoder MAC 成本 `[6656,69632,53248,200704]`，合计 330,240，每次 refine 8,704，q_index 限制小于 8。新实验必须读取这些约束或显式定义新 profile，不能把硬编码数值当作一般 Merton 问题解。

feedback_generation 接口使用 `candidate.value > emit.value + 1e-12` 的决策阈值，维持 Ready → AwaitRefinement → Ready 和 Emit → AwaitOutputs → Sealed 的状态转换；refine 必须为后续 emit 留足预算。这是有价值的执行契约，但 supplied Bellman values 的正确性属于上游 solver 的责任。

shared_encoder 最多面向 4,096 Cells，特征数上限 4,096；multimodal_stem 最多 32 modality slots，单输入宽 4,096、输出宽 1,024、总输出 4,096，每 projector 参数上限 262,144。这些是类型/资源约束，而非自然多模态训练能力指标。

main 的 `experiments/multimodal_output_portfolio/v6` 仅 5 个文件：`CONTINUATION_NATIVE.md`、`continuation_native.rs`、`continuation_differential.py`、`continuation.json` 和 `paired_records.json`。主要是四个标准化线性 continuation heads + STOP=0，以及两条工程 fixture 的差分验证；它不是最新神经生成实验全貌，也不是新科学有效性结果。

来源：[NDU 源码目录](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/ce719c539b3b2e59be459aae7286c18f57cb0709/codex-rs/hepta-ndu/src)、[Hepta Neuron 源码目录](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/ce719c539b3b2e59be459aae7286c18f57cb0709/codex-rs/hepta-neuron/src)、[FBSDE 规格](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ce719c539b3b2e59be459aae7286c18f57cb0709/docs/learning/NDU_FBSDE_SPEC.md)、[NDU 状态](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ce719c539b3b2e59be459aae7286c18f57cb0709/docs/modules/utility.ndu/STATUS.md)。

## 3. 必须复用的现有研究分支

### 3.1 PR #8583：有限/鲁棒 NDU generation control 已存在

原审计 head `6f5b452f70d6f20cecd12348161e61e59272f42d`，分支 `research/ndu-output-control-20261214-3179`，OPEN draft、尚未合并。随后格式修复为 `cda91f24e9bc74731c2988d1c6c6ae95f6b79ecd`；本轮最新集成 head 为 `65e8125f14742f2a3685ec012a3c0c842cbc7a1e`。入口为 `experiments/multimodal_output_portfolio/control_20261214/README.md`。

这条分支已经提供 finite joint-generation Bellman 的 expected/entropic 目标、当前与后继状态的 emission reserve、feedback 接口绑定、完整树独立参考解、Rust 差分、策略学习、质量约束 occupation LP、动态风险预算、TV 鲁棒策略修复、PSD covariance 准入以及 HIA reserve kernel。因此重新从零做外部 Q 表或有限 Bellman solver 会重复已有工作。

该分支记录的历史实验包括：12 项 Python 测试；35 个 native 模型 / 1,224 次 query，零差分不匹配；NDU crate 166 tests、fmt/scoped fix 曾通过；256 个 LP 中每目标 11/128 可行、117/128 不可行，22 个可行策略重放 7,136 个终端历史。TV 扰动 δ=.001 后两种目标的原策略都只保留 3/11 的质量可行性，策略池修复了各自失去的 8 个上下文，含 600 candidates 和 1,024 个独立小 LP 对照。HIA 记录 126 unique cases、252 次调用、零差分。这里是阅读已提交历史回执，不能写成本轮重新运行这些计算。

HIA 证据针对有界整数 reserve 计算，不包含整个随机 FBSDE、梯度训练或四模态 decoder 的编译与运行。通用 Refine(index)、旧 feedback 子集和不同模态 mask 顺序之间必须显式映射：MP1/feedback 使用 text/audio/image/video，而部分 rollout mask 使用 text/image/audio/video。

旧 prompt-optimizer covariance durable desktop job `1a2783fbe0c-10ced-1c97b` 的原 status/read 本轮均遇到 MCP timeout。没有返回 terminal receipt，没有重启，状态仍 unknown。一次已在途的只读 operation_start 状态查询也 timeout，未获得 operation_id。不能从观测超时推断原测试失败或成功。

来源：[PR #8583](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8583)、[固定历史 README](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6f5b452f70d6f20cecd12348161e61e59272f42d/experiments/multimodal_output_portfolio/control_20261214/README.md)。

### 3.2 PR #8570：已有真实 T4 小模型训练及已冻结的下一实验

head `0258ddd19087b9b55c33b6df80abd253eb3ccf2c`，分支 `research/ndu-controlled-generation-20261213`，OPEN draft。权威状态入口为 `experiments/multimodal_output_portfolio/control/CURRENT_STATUS_20261214_ZH.md`。

该分支已报告真实 Colab T4 执行，而非只有设计：cheap feedback IID 相对固定策略净增约 .00088457，但 OOD 比 STOP 低约 .00215597；affine decoder repair 联合 IID 成功约 .439453%，OOD 为零；raw MLP factor IID 86.5885%，raw OOD 11.23%。full generator VJP 校验覆盖 16,792 参数 / 67 张量，52,992 request-level 和 1,656 mean-level 检查。随后 18 条 trajectory repair（3 seeds × 2 cores × 3 arms）、5,760 次 AdamW 更新，记录 T4 约 126 秒：initial_full 联合 IID 为 Hepta 8.203125%、ordinary 8.072917%；加入 factor CE 降至 4.947917% / 4.850260%；所有 OOD 联合成功率为零。这些结果支持推进修复方法，不支持宣称 Hepta 已取得稳定优势。

MUNI 发布模型绑定涉及 243,085,824 参数、251 个 tensor，但评价输入是 synthetic feature，不可写为自然四模态基础模型的任务质量实验。不同小模型/factor/联合生成的指标并不互相等价。

冻结的下一研究目录 `control/neural/step_projection/` 已有协议、runner、contract、train/projection、preflight、source_manifest 和反例测试。请求 ID `ndu-generator-step-projection-20261215-v1`。该方法先构造包含 momentum/preconditioning/clipping/weight decay 的 native shadow AdamW step p 与 mixed step m，再将 delta=m-p 投影到主目标原始梯度 g 的半空间 g·delta<=0。它只保证局部一阶关系，真实有限步损失、联合语义质量和 OOD 仍须测量。

协议冻结 3 seeds × 2 cores × 3 arms =18 trajectories，20 epochs，原六个 base checkpoints，5,760 次更新 / 11,520 个 shadow steps，约 52,534,075,392 dense MAC。source cap 480 秒/provider cap 600 秒；科学实验要求真实 T4，无 CPU fallback。所需原 base_results 的 result.json SHA256 为 `4b2f011a81c2ce97ea4d1166ef5abd73a5bca0abe3f6ecde8d2358051c5f2138`，artifact-manifest SHA256 为 `520ddcf4982d881eb9daa7b4fe6543830904ceb999d02b050e004acf12536c1d`，不能用后续 repaired results 替代。

本审计确认 runner、manifest 和旧 CPU workflow 已存在；本审计没有提交或完成新的 T4 科学运行。实际 request 恢复和运行结果由对应 runtime execution receipts 补充。

来源：[PR #8570](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8570)、[固定状态报告](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0258ddd19087b9b55c33b6df80abd253eb3ccf2c/experiments/multimodal_output_portfolio/control/CURRENT_STATUS_20261214_ZH.md)、[冻结 step-projection 目录](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/0258ddd19087b9b55c33b6df80abd253eb3ccf2c/experiments/multimodal_output_portfolio/control/neural/step_projection)。

### 3.3 其他防止重复工作的重要历史

[PR #4225](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/4225) 仍 OPEN，head `7db3b8347080326ded0cba037fc770df76c94a6a`。已有 596,985–863,161 参数的 trainable generator、16×16 图像、4 帧视频、1,024 音频样本、两类文字，19,688 trajectories /78,752 files、36 个 controller、139 tests；只 2/8 mechanism endpoints 通过，跨宽度优势不重复，学生成本节省置信区间跨零，observer quality 未过 60% gate。这是实际小模型，不是全模态大模型完成。

[PR #3370](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/3370) CLOSED 且未合并，head `812fd5e124e8c34a001627ae47b0e9aae399b7cc`，已有 6,144 synthetic feedback worlds；相对基线损失改善约 -.2783361、MAC ratio .9769563，但 recursive vs myopic 的区间跨零、robust control 更差、自然接口仍是 tiny fixture。

[PR #5314](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/5314) CLOSED 且未合并，head `4ee935f5a45b455245de10fcb155215a1f4954d4`，只有 Colab T4 preflight 成功、Kaggle CPU 无 CUDA、desktop 权重获取超时；记录零 episode、零 fit、零 pretrained-model 成果。不能把 provider ready 或预检成功当作真实 campaign 成功。

## 4. 本轮恢复的工程证据与实际修复

### 4.1 #8570 CPU preflight：历史 queued 状态已更新为真实成功

GitHub Actions run `49482031585`、job `152327614144` 在精确 source `ca502f6f0f57000fb3dec05e8b4a36b010be0b80` 上已完成 SUCCESS，开始 2026-12-15T07:34:28Z，结束 07:35:01Z。日志确认 checkout、CPython 3.12.16、8 个冻结 source roles 校验/物化、精确 CPU wheel 安装、bounded CPU engineering preflight 和 receipts 上传全部成功。

原日志明确输出 `source_preflight_complete=true, source_roles=8`；工程执行输出 `complete=true, scope=CPU optimizer engineering fixtures only, outer_wall_seconds=2.5711856730000022`。

Artifact `16853949227`，名 `ndu-step-projection-cpu-49482031585-1`，94,132 bytes，GitHub SHA256 `eea2e04e414bd8d91b58a08fa2be3c55e5ee0b15d2adc4785fda1cf169b9ce8f`，查询时未过期。本轮读取了原 workflow/job 和完整日志，没有下载并审查 ZIP 内每个 receipt，亦没有重新提交重复作业。此结果关闭 CPU 工程执行不明，不关闭 T4 科学实验。

来源：[原 job 和日志](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/49482031585/job/152327614144)、[原 artifact](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/49482031585/artifacts/16853949227)。

### 4.2 #8583 CI：区分真实代码缺陷、身份不匹配和运行未完成

历史 head `6f5b452f70d6f20cecd12348161e61e59272f42d` 有 53 个终态检查，`CI required` 和 `Architecture required` 均失败。读原日志定位 `codex-rs/hepta-prompt-optimizer/src/resource_covariance_tests.rs` 两处精确 rustfmt 差异：三行 profile array 应折叠为单行；行列式 >=0 条件应按 formatter 折行。root 已在原分支按 blob SHA CAS 提交 `cda91f24e9bc74731c2988d1c6c6ae95f6b79ecd`；本审计独立读取新 blob，确认两处内容正确。

cda91f24 新 CI 中 cargo-deny（job154024290475）、Codespell、Native Hepta Ubuntu 已成功。cargo-deny 的成功是该确切 head 的检查结果，不替代后续 head 的检查。该工具未能返回历史 cargo-deny 完整日志，故本审计不编造原失败原因。

Architecture base-merge 新 job `154024123460` 的原日志显示，失败原因是 frozen event base `7f467abbd6d64bf4c939010d2f0863499f3fd09c` 与 live merge 第一父 `ce719c539b3b2e59be459aae7286c18f57cb0709` 不一致，非 rustfmt 修改引入架构问题。历史 source-head 曾成功；contract gate 也曾因 checkout 既非 source head、又非精确 synthetic merge 而失败。必须重新绑定确切 source/base 检查，不可放宽身份规则。

root 随后构造与 GitHub 无冲突 synthetic merge 同 tree 的集成提交 `65e8125f14742f2a3685ec012a3c0c842cbc7a1e`，parents 为 `[cda91f24e9bc74731c2988d1c6c6ae95f6b79ecd, ce719c539b3b2e59be459aae7286c18f57cb0709]`，非 force 推回原研究分支。本审计查询 PR API 独立确认 head=65e8125f、base.sha 已更新为 ce719c539、mergeable=true。

新 head 的 Architecture run `49970140662` 中，base-merge job `154026306655` 已 completed/success，原精确 base/source 身份阻塞在此 gate 关闭。source-head job `154026306274` 尚 in_progress。CI run `49970140787` 中新 Rust format `154026873903`、cargo-deny `154026710437`、contract gate `154026710582` 与多数 scoped shards 尚排队。最终 required contexts 必须以该 exact head 的终态补充，不能继承旧 head 的通过结论。

历史 scoped native shard 0 终态为 3,600.69 秒超时，returncode -9 / exit124。原日志的两项 TRY 1 FAIL 在 TRY 2 均 PASS：app-server 的 hosted_success_page 测试和 core 的 permission_request_hook 测试。因此不能记为两项最终测试失败。超时导致该完整 shard 未获成功回执，这一 blocker 仍须在新确切 head 检验。

来源：[格式修复提交](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/cda91f24e9bc74731c2988d1c6c6ae95f6b79ecd)、[集成提交](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/65e8125f14742f2a3685ec012a3c0c842cbc7a1e)、[历史 Rust format](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/49483544057/job/152389496633)、[cda91 base-merge 漂移日志](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/49969544556/job/154024123460)、[新 base-merge 成功](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/49970140662/job/154026306655)、[新 CI run](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/49970140787)、[历史 shard 0](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/49483544057/job/152356538502)。

## 5. 研究结论与尚未关闭的科学缺口

现有实现支持把 encoder 状态、共同 latent、各模态生成轨迹、预算、停止和 refinement 纳入动态控制问题；有限离散模型上的可行性和递归最优性已经有 solver、独立参考和可重放实验。剩余距离主要在验证学到的动态和效用是否能够改善真实生成。该判断基于上面的代码及实验范围，不能当作全模态大模型已经可行的经验性证明。

必须保留以下未闭合项：

1. 自然文字、语音、图片、视频联合生成的可靠数据、checkpoint、质量评价与跨模态一致性；上述联合小模型实验的 OOD 成功仍为零。
2. 随机动态、条件协方差及 NDU 的学习和校准；有限模型控制正确性不等于真实 decoder 的 Bellman 一致性。
3. 递归效用、时间一致性、约束可行域和训练梯度的对应；不能将 Z 当成模型参数梯度。
4. 跨 seed、跨任务、跨模型容量的稳定净收益；包括 controller/encoder/evaluation/refinement 的总成本，以及对 myopic、固定预算、STOP、普通核心等公平基线。
5. projected-step 实验的真实 T4 receipt、checkpoint/输出/hash、有限步损失和 OOD 结果；CPU preflight 只能关闭工程门槛。
6. HIA 对控制 kernel 的明确收益与端到端代价。HIA 可用于有界、可验证的执行与部署，但不会自动提供最优控制证明或语言层面的训练优势。
7. 精确新 head 的 CI 及原 desktop covariance job terminal evidence，不能从 timeout 或成功的旧 head 推断完成。

因此本轮正确的续接点是恢复已有 #8570 frozen step-projection 科学运行，结合负结果改进方法并保持评价边界，同时修复 #8583 可复现工程 blocker。现有证据没有支持全模态大模型已经完成、所有 blocker 已全部关闭或 20 小时持续推进已经完成的说法。

## 6. 可复查的原始证据入口

| 证据 | 固定标识或入口 |
|---|---|
| main commit | ce719c539b3b2e59be459aae7286c18f57cb0709 |
| main tree | 136946ea9b237acca8ecf1e116fe6f58ac5871d7 |
| 全量紧凑元数据 JSON blob | ab92a94aa129459b45d45fc3e88a5a2851f5bbdc；14,255 rows；1,799,792 bytes；原字段可无损重建 |
| Git tree API | https://api.github.com/repos/TrillionniumFoundation/hepta-private-ci/git/trees/136946ea9b237acca8ecf1e116fe6f58ac5871d7 |
| #8570 CPU preflight | run49482031585 / job152327614144 / artifact16853949227 |
| #8583 历史 head | 6f5b452f70d6f20cecd12348161e61e59272f42d |
| #8583 格式修复 | cda91f24e9bc74731c2988d1c6c6ae95f6b79ecd |
| #8583 当前集成 head | 65e8125f14742f2a3685ec012a3c0c842cbc7a1e |
| 当前 architecture run | https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/49970140662 |
| 当前 CI run | https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/49970140787 |

本报告的检查状态是观察时刻的快照；后续终态须使用精确 head 和 run 补充。主分支全树统计固定在上述 main SHA，不随研究分支后续提交自动改变。

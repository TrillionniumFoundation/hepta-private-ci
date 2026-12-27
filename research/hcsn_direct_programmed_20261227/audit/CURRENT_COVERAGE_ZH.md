# HCSN 全仓覆盖刷新：2026-12-27

本报告固定到记录中的提交，补充前次全仓审计的仓库、默认分支、文件路径和研究分支覆盖。它是来源与覆盖清单；文件存在、搜索命中和分支数量不构成模型能力或研究结论已成立的证据。

## 1. 本次已完成的覆盖

- 当前连接可见 **41 个仓库：37 个 TrillionniumFoundation，4 个 ProfHepta**；第二页为空。没有新增或消失的可见仓库。
- 41 个默认分支的当前提交均已确认。相对前次审计，**4 个提交变化，37 个保持完全相同**。
- 41 个当前默认分支的完整路径树均有覆盖依据：变化的 4 个重新枚举；其余 37 个使用相同提交身份以及前次完整树记录。不能把这表述为本次重新逐行读取了 41 个仓库。
- 分仓执行 41 次 HCSN 搜索，避免主仓库 100 条结果上限遮蔽其他仓库。4 次首次 HTTP 429 已重试成功；ProfHepta/- 的索引标为不可用，其零结果不作为内容穷尽证据。
- 主仓库固定到 [`beab161a409ec0c621d016065c632a7af905cae3`](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/beab161a409ec0c621d016065c632a7af905cae3)。当前完整树包含 **21,806 个文件对象、1,420 个 HCSN 命名路径**。
- 主仓库全部分支头为 **5,922**，其中 **248** 个名字含 HCSN；其他 40 仓库再找到 2 个 HCSN 命名分支，总计 **250**。所有这些数量均指名字或元数据覆盖。

## 2. 四个发生变化的默认分支

| 仓库 | 前次提交 | 本次提交 | 本次文件对象数 | HCSN 命名路径 | 方法 |
|---|---|---|---:|---:|---|
| [TrillionniumFoundation/hepta-private-ci](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/beab161a409ec0c621d016065c632a7af905cae3) | `bf0c17bac93e` | `beab161a409e` | 21,806 | 1,420 | Git 元数据，不读取 blob |
| [TrillionniumFoundation/HeptaKernel](https://github.com/TrillionniumFoundation/HeptaKernel/commit/fe1b4cb0bfe16d129e6347696d6eb6258b207dff) | `9e5067515937` | `fe1b4cb0bfe1` | 23,420 | 0 | Git 元数据，不读取 blob |
| [TrillionniumFoundation/HeptaTorch](https://github.com/TrillionniumFoundation/HeptaTorch/commit/3ad7ea11f6271fe800194dca3f2c2c562fc2c60c) | `05091ee89fe4` | `3ad7ea11f627` | 192,640 | 0 | Git 元数据，不读取 blob |
| [TrillionniumFoundation/theta-theory](https://github.com/TrillionniumFoundation/theta-theory/commit/34d709437a434df1b7027ff33b874ec6b02efce5) | `60981c4f1329` | `34d709437a43` | 35,059 | 0 | GitHub API 分块路径树 |

theta-theory 的 Git 直连认证不可用，已通过连接的 GitHub API 完成等价固定提交路径树枚举：114 次树请求中，113 个分块成功；1 次过大递归响应以子树拆分解决。成功节点均标记 `truncated:false`，树对象身份一致，叶路径无重复。这里仅检查路径和对象标识，没有审查其理论正文。

## 3. 主仓库最新 HCSN 增量

相对前次固定提交 `bf0c17bac93e3cabe991dc5b399316f579554117`，主仓库共有 **493 个路径改变**。其中 HCSN 范围内 **40 个：35 个新增、5 个修改、0 个删除**。新增路径主要分布于下列三个研究目录，必须纳入架构候选比较；目录名本身并不证明研究结果成立。

| 新增研究目录 | 固定提交入口 |
|---|---|
| `tools/hcsn/feasible_target_control_20261227/` | [源码目录](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/beab161a409ec0c621d016065c632a7af905cae3/tools/hcsn/feasible_target_control_20261227) |
| `tools/hcsn/pareto_shared_control_20261227/` | [源码目录](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/beab161a409ec0c621d016065c632a7af905cae3/tools/hcsn/pareto_shared_control_20261227) |
| `tools/hcsn/curvature_pareto_control_20261227/` | [源码目录](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/beab161a409ec0c621d016065c632a7af905cae3/tools/hcsn/curvature_pareto_control_20261227) |

`research/hcsn_audit_20261227/` 下的 `BLOCKERS.json`、`INDEPENDENT_REVIEW.md`、`README.md`、`RESEARCH_ZH.md` 和 `validate_delivery.py` 为本次检测到的 5 个修改项。完整 40 路径和旧/新对象 ID 已收录到同目录 `CURRENT_COVERAGE.json` 的 `main_delta.hcsn_path_changes`。

主仓库旧记录中的 247 个 HCSN 命名分支均保留且提交未变。唯一新增 HCSN 命名分支为 `research/hcsn-rsi-stem-20261227-49878`，固定到 `143a05e75e0c2bc3bb2b7d23196316dff5968eb0`。本次直接编程工作基于该已有 stem 来源开展；它与最新 main 的研究增量需要分开审查。

## 4. 分仓搜索结果及误命中处理

| 仓库 | 原始命中 | HCSN 上下文候选 | 编码文本偶然命中 | 解读 |
|---|---:|---:|---:|---|
| hepta-private-ci | 100 | 100 | 0 | 达到 100 条上限；使用完整树另行覆盖 HCSN 命名路径 |
| HeptaTorch | 57 | 0 | 57 | 57 处编码负载子串；搜索索引提交落后于当前默认分支 |
| NDU | 54 | 54 | 0 | 含审计索引、清单与交叉引用，不等于 54 项独立研究 |
| hepta-runtime | 7 | 7 | 0 | 当前默认分支的上下文引用；另有未合并实现分支 |
| heptavideo | 4 | 4 | 0 | 资源/GPU 所有者上下文引用，不等于 HCSN 模型实现 |
| theta-theory | 2 | 0 | 2 | 两处编码负载子串；搜索索引提交落后于当前默认分支 |
| 其他 35 仓库 | 0 | 0 | 0 | 索引结果，不构成所有分支内容不存在的证明 |
| **合计** | **224** | **165** | **59** | 按仓库独立查询 |

上下文识别允许下划线、连字符等标识边界，避免把 `hcsn_...` 文件名误删为噪音。未对编码负载解包或执行。HeptaTorch 的 57 个旧索引路径和 theta-theory 的 2 个旧索引路径仍可在当前完整树找到，但本次没有由此推断它们的当前文件内容或模型相关性。

## 5. 默认分支之外发现的两个重要研究分支

这两个分支说明：只查默认分支会遗漏 HIA 和 SmallHCSN 的实现。它们是需要核对的独立来源，尚不能假定已合并。

| 仓库与分支 | 固定提交 | 相对默认分支 | 路径覆盖 |
|---|---|---|---|
| Hepta / `research/hcsn-projection-v154-5177` | [`da1756d9ee9a`](https://github.com/TrillionniumFoundation/Hepta/commit/da1756d9ee9a7b60e6418c8b63ab43edc07a093d) | 分叉；领先 20，落后 166 个提交 | 完整分支树 4,144 个叶文件，35 个 HCSN 命名文件 |
| hepta-runtime / `codex/wsp-smallhcsn-standalone-context-20261205-30796` | [`9a799f27f0a0`](https://github.com/TrillionniumFoundation/hepta-runtime/commit/9a799f27f0a0880edba0ed117d3bfb7e07c2ec3e) | 分叉；领先 2,072，落后 439 个提交 | 已枚举 28,095 个叶路径，40 个 HCSN 命名文件；整分支树仍为部分覆盖 |

### Hepta 分支：HIA / HCSN 接口

该分支相对默认分支的 compare 返回 113 个文件变更，其中 35 个 HCSN 命名文件；完整树单独校验为 `truncated:false`。重点文件包括：

- `docs/HIA_HCSN_FINITE_NONLINEAR_V1.md`、`HIA_HCSN_FULL166_SEQUENCE_V1.md`、`HIA_HCSN_NATIVE_PHASE_V1.md`、`HIA_HCSN_PROJECTION_SUBSET_V1.md` 及对应 ABI JSON。
- `examples/hia_f64/hcsn_finite_nonlinear_v1.hepta`、`hcsn_full166_sequence_v1.hepta`、`hcsn_law_step_v1.hepta`、`hcsn_phase_cache_boundary_v1.hepta`、`hcsn_projection_boundary_readout_v1.hepta`、`hcsn_readout_v1.hepta`。
- `tools/construct_hcsn_*.mjs`、对应 reference、frame 与 qualification 文件。

这些名称表明存在接口和构造工作的来源；实际类型语义、精度、边界条件与本次 stem 的兼容性由独立源码审查确认。

### hepta-runtime 分支：SmallHCSN 执行实现

已完整枚举 `src`、`docs`、`examples`、`qualification` 等顶层子树元数据。关键入口包括：

- `src/mcp/weight_smallhcsn/model.rs`、`physics.rs`、`semantic.rs`、`native_tests.rs`。
- `src/mcp/weight_artifact_smallhcsn_compile.rs`、`weight_artifact_smallhcsn_execution.rs`、`weight_artifact_smallhcsn_inverse.rs`、`weight_artifact_smallhcsn_journal.rs`、`weight_artifact_smallhcsn_ndu.rs`。
- `docs/weight-runtime/SMALLHCSN_FINITE_POLICY.md`、`SMALLHCSN_NATIVE_COMPILE.md`、`SMALLHCSN_PROFILE.md`、`SMALLHCSN_SESSION.md`。

GitHub compare 恰好返回 300 个文件，不能用于全量差异判断。递归路径树在大目录发生传输失败，已拆分到 326 个成功树节点；`tests/hia_native` 根节点已读取，但其 339 个子树没有继续扩展。因此 **40 个 HCSN 命名文件是已知下界，不能声称该分支完整路径或全部测试已审计**。完整的已知 HCSN 路径、对象 ID、未扩展子树和分块依据都在 JSON 中；这个限制不影响 41 个默认分支路径树的覆盖结论。

## 6. 41 个默认分支的固定提交清单

“复用”表示提交与前次完全相同，沿用前次完整路径树依据；“重枚举”表示本次新获取完整路径树。完整默认分支名、对象 ID、搜索路径和来源都在 JSON 中。

| 仓库 | 默认分支 | 本次提交 | 路径树依据 |
|---|---|---|---|
| [ProfHepta/-](https://github.com/ProfHepta/-/commit/e613ac8c7c4e108c2e1c76fdc6ea5be655cfeb4c) | `main` | `e613ac8c7c4e` | 相同提交复用 |
| [ProfHepta/ccs2026-poco-artifact-20260430_200441](https://github.com/ProfHepta/ccs2026-poco-artifact-20260430_200441/commit/f6ddfd3c55a0f6d19b0739c1957e6bc296fd30b3) | `master` | `f6ddfd3c55a0` | 相同提交复用 |
| [ProfHepta/Design-core-reference](https://github.com/ProfHepta/Design-core-reference/commit/414e6e130ae9bf780cb01ffde8596079d964f120) | `main` | `414e6e130ae9` | 相同提交复用 |
| [ProfHepta/zbj-cloud-studio](https://github.com/ProfHepta/zbj-cloud-studio/commit/b68990209b235f9afd9d444debb9aa3191cc5622) | `main` | `b68990209b23` | 相同提交复用 |
| [TrillionniumFoundation/academic-rebuttal-maintainer](https://github.com/TrillionniumFoundation/academic-rebuttal-maintainer/commit/2bb5c501691e55a1a503d025f775e7fdc97cd75a) | `main` | `2bb5c501691e` | 相同提交复用 |
| [TrillionniumFoundation/AI395-native-WMMA](https://github.com/TrillionniumFoundation/AI395-native-WMMA/commit/d182bf1094f5016236d49bb1bb5065473712f095) | `main` | `d182bf1094f5` | 相同提交复用 |
| [TrillionniumFoundation/android_device_motorola_leap](https://github.com/TrillionniumFoundation/android_device_motorola_leap/commit/37621d894da96cd3aa3fac15886dbc90fff7b446) | `main` | `37621d894da9` | 相同提交复用 |
| [TrillionniumFoundation/CEX](https://github.com/TrillionniumFoundation/CEX/commit/8e685ec2e056db7bf5893a752527f8eee94f6424) | `main` | `8e685ec2e056` | 相同提交复用 |
| [TrillionniumFoundation/Hepta](https://github.com/TrillionniumFoundation/Hepta/commit/e8e4620c38ddad64a57a8fc54aed027fb85b82b7) | `main` | `e8e4620c38dd` | 相同提交复用 |
| [TrillionniumFoundation/hepta-glasses](https://github.com/TrillionniumFoundation/hepta-glasses/commit/719b4bdb38d56e3a77a320d9765241ecdd3b4751) | `main` | `719b4bdb38d5` | 相同提交复用 |
| [TrillionniumFoundation/hepta-paper](https://github.com/TrillionniumFoundation/hepta-paper/commit/156938b3f0ddea97660409e7d3f01411839d4501) | `main` | `156938b3f0dd` | 相同提交复用 |
| [TrillionniumFoundation/hepta-paper-legacy-reference](https://github.com/TrillionniumFoundation/hepta-paper-legacy-reference/commit/a282c06ba317913578cb6f3b0c749452374198f3) | `main` | `a282c06ba317` | 相同提交复用 |
| [TrillionniumFoundation/hepta-papers](https://github.com/TrillionniumFoundation/hepta-papers/commit/90a602cef330309a7c34638731a00a6df18a4597) | `main` | `90a602cef330` | 相同提交复用 |
| [TrillionniumFoundation/hepta-private-ci](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/beab161a409ec0c621d016065c632a7af905cae3) | `main` | `beab161a409e` | 重枚举 |
| [TrillionniumFoundation/hepta-runtime](https://github.com/TrillionniumFoundation/hepta-runtime/commit/ba4ff924efcf02d166394bf6da010631de2f4eac) | `main` | `ba4ff924efcf` | 相同提交复用 |
| [TrillionniumFoundation/hepta-web](https://github.com/TrillionniumFoundation/hepta-web/commit/e49e3a098e970895deca8a06d50769d824ae86ed) | `main` | `e49e3a098e97` | 相同提交复用 |
| [TrillionniumFoundation/HeptaBao](https://github.com/TrillionniumFoundation/HeptaBao/commit/e947b0ba6cd8d7fc6b44efb4fb45a492f2c2b4ff) | `main` | `e947b0ba6cd8` | 相同提交复用 |
| [TrillionniumFoundation/HeptaDLL-main](https://github.com/TrillionniumFoundation/HeptaDLL-main/commit/fcd804427f664076910bdbe20458d4fa91aa0f45) | `main` | `fcd804427f66` | 相同提交复用 |
| [TrillionniumFoundation/HeptaKernel](https://github.com/TrillionniumFoundation/HeptaKernel/commit/fe1b4cb0bfe16d129e6347696d6eb6258b207dff) | `main` | `fe1b4cb0bfe1` | 重枚举 |
| [TrillionniumFoundation/HeptaTorch](https://github.com/TrillionniumFoundation/HeptaTorch/commit/3ad7ea11f6271fe800194dca3f2c2c562fc2c60c) | `main` | `3ad7ea11f627` | 重枚举 |
| [TrillionniumFoundation/heptatrader](https://github.com/TrillionniumFoundation/heptatrader/commit/51bb798efd594d556bd13e6ba0c64b165986656a) | `main` | `51bb798efd59` | 相同提交复用 |
| [TrillionniumFoundation/heptatrader-ib-paper-qualification](https://github.com/TrillionniumFoundation/heptatrader-ib-paper-qualification/commit/835da5fcd7fc032da2562ac88aa15c590392a11f) | `main` | `835da5fcd7fc` | 相同提交复用 |
| [TrillionniumFoundation/heptavideo](https://github.com/TrillionniumFoundation/heptavideo/commit/2c94329f5e31b44f312b50dc9c04e3a3338db427) | `main` | `2c94329f5e31` | 相同提交复用 |
| [TrillionniumFoundation/ICLR-2027](https://github.com/TrillionniumFoundation/ICLR-2027/commit/239f1e1ef07c1290646ed13fb1ec264cc2b7e5c4) | `main` | `239f1e1ef07c` | 相同提交复用 |
| [TrillionniumFoundation/Image_gen](https://github.com/TrillionniumFoundation/Image_gen/commit/3c8b77ec2490038df8e8ff82ef0c77d0332d56da) | `main` | `3c8b77ec2490` | 相同提交复用 |
| [TrillionniumFoundation/libfprint-pocket4](https://github.com/TrillionniumFoundation/libfprint-pocket4/commit/697a2613dece578bd5f64729a7a1fe38b9170780) | `pocket4/ft0752-hardening-20260930` | `697a2613dece` | 相同提交复用 |
| [TrillionniumFoundation/NBO](https://github.com/TrillionniumFoundation/NBO/commit/64007af0e97e76f35646f19e08fc57e0c4d4a2d3) | `main` | `64007af0e97e` | 相同提交复用 |
| [TrillionniumFoundation/NDU](https://github.com/TrillionniumFoundation/NDU/commit/419b467c6db6460959e4bf26c6089b1c17861c3f) | `main` | `419b467c6db6` | 相同提交复用 |
| [TrillionniumFoundation/NSE](https://github.com/TrillionniumFoundation/NSE/commit/ac1c381141699b4a8b1442e9a2d492f06b245597) | `main` | `ac1c38114169` | 相同提交复用 |
| [TrillionniumFoundation/pipecat-rs](https://github.com/TrillionniumFoundation/pipecat-rs/commit/5a6ca71878abf127d3763c64808a495d5c69b502) | `main` | `5a6ca71878ab` | 相同提交复用 |
| [TrillionniumFoundation/RAZR-SLIDE](https://github.com/TrillionniumFoundation/RAZR-SLIDE/commit/92d80fbef80bef4cde8dc7d759399f19fe8ba7ce) | `main` | `92d80fbef80b` | 相同提交复用 |
| [TrillionniumFoundation/theta-theory](https://github.com/TrillionniumFoundation/theta-theory/commit/34d709437a434df1b7027ff33b874ec6b02efce5) | `main` | `34d709437a43` | 重枚举 |
| [TrillionniumFoundation/Trillionnium-Chain](https://github.com/TrillionniumFoundation/Trillionnium-Chain/commit/660e56ddb933c9a30740599d86ea932d07dc6f5e) | `main` | `660e56ddb933` | 相同提交复用 |
| [TrillionniumFoundation/Trillionnium-Integration](https://github.com/TrillionniumFoundation/Trillionnium-Integration/commit/200f548ab76120e94cd778793e8d313c0264c0bd) | `main` | `200f548ab761` | 相同提交复用 |
| [TrillionniumFoundation/Trillionnium-OpenRA-RTS](https://github.com/TrillionniumFoundation/Trillionnium-OpenRA-RTS/commit/2ad7a5077cd4ed48c97109a4d76c7052ad03eb0b) | `main` | `2ad7a5077cd4` | 相同提交复用 |
| [TrillionniumFoundation/trillionnium-os](https://github.com/TrillionniumFoundation/trillionnium-os/commit/d784e3e1264056430965a00bebc12550cc8fbd17) | `main` | `d784e3e12640` | 相同提交复用 |
| [TrillionniumFoundation/trillionnium-os-desktop](https://github.com/TrillionniumFoundation/trillionnium-os-desktop/commit/16bc329f1874397f074bde6d0514c57163f854fd) | `main` | `16bc329f1874` | 相同提交复用 |
| [TrillionniumFoundation/trillionnium-web](https://github.com/TrillionniumFoundation/trillionnium-web/commit/48916344b5fe7e3ef00d97bdd1d53d32d04130a8) | `main` | `48916344b5fe` | 相同提交复用 |
| [TrillionniumFoundation/Trillionnium-World](https://github.com/TrillionniumFoundation/Trillionnium-World/commit/0f6117a56263bcb5bf89e34b8bcda557a7da2e6d) | `main` | `0f6117a56263` | 相同提交复用 |
| [TrillionniumFoundation/TrillionniumGame](https://github.com/TrillionniumFoundation/TrillionniumGame/commit/7b8f8b5c0b51bc46412667e1dbe3b7fbf415752b) | `main` | `7b8f8b5c0b51` | 相同提交复用 |
| [TrillionniumFoundation/workspace-source-recovery](https://github.com/TrillionniumFoundation/workspace-source-recovery/commit/66c1e39049216f06230d5bff11175853b31a804a) | `main` | `66c1e3904921` | 相同提交复用 |

## 7. 覆盖边界与尚不能推出的结论

- 本次固定默认头和路径树覆盖不等于全历史、全分支、逐行语义审计。HCSN 命名分支筛选也会漏掉采用其他名称的相关研究分支。
- 前次报告引用的历史 `/tmp` 原始 TSV 不在当前工作区；37 个未变提交的覆盖依据来自已入仓的前次审计记录，而非声称重新下载了这些 TSV。
- 搜索索引可能滞后，零命中与未索引仓库均不能证明不存在相关内容。主仓库 100 条上限已通过完整命名路径树补充，但中性文件名里的相关正文仍需要有目标的源码阅读。
- 未合并分支的代码存在不证明当前默认分支具备同样能力；来源、ABI、运行时状态和数值行为必须分别核对。
- 元数据审计不能证明 0.1B/0.5B/1B 模型质量、通用 foundation 能力、原生加速、GPU 实测或规模优势。不能把路径/对象/提交数量用作这些目标已完成的证据。
- 本次只读取元数据和索引中的相关上下文，没有读取或开展密码分析，没有解包编码负载，没有改动远端仓库或创建提交。

## 8. 复核入口

- 本报告的完整可机读来源：[CURRENT_COVERAGE.json](CURRENT_COVERAGE.json)。
- 前次覆盖基线：`research/hcsn_rsi_stem_20261227/audit/audit_inventory.json`、`coverage_delta.json`、`search_coverage.json`；其内容摘要 SHA-256 已记入 JSON 的 `prior_snapshot_provenance`。
- JSON 附带主仓库 1,420 个当前 HCSN 命名路径、40 个增量、248 个命名分支、其他 40 仓库分支查询状态，以及两个外仓研究分支的路径证据。
- 当前主仓库树元数据 TSV 的 SHA-256：`973902f1d60854b0415257c02a39ba8472ebd88c1aa230093431e8b7765e99d5`。

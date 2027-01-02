# Migration48 实际末态源码的生产路径晋升审查

## 结论与固定边界

固定主线只读取一次，得到 `ee2c133daf0668054d397a9e63dccde74848df9d`；本报告不追踪其后的移动主线。相对已知 `47fdfaeba6d0ded3531f61427654b7a1766bfb77` 的三个后续提交仅改变研究文件，没有改变本次 Rust、Cargo、AGENTS 范围。

**存在一个无源冲突、可按实际受测字节准备晋升的 37 文件集合：替换 15 个精确父像，新增 22 个当前不存在的路径。** 当前主线没有安装相同末态。另 11 个 immutable 源已与受测末态相同，应直接复用。

这里评估的是源码身份及受测上下文的可复用性。源码安装后仍只拥有原有限结构资格，不会因此获得 native 数值、worker dispatch、可写 Gaussian 激活、采用收益或 RSI 收益的资格。

## 实际科学证据

- 实际 run `53312152658`，job `165101523880`，artifact `18472237350`。
- 原独立审核为 52/52：25 个既有兼容性例及 27 个新结构例。611 条目录不是 611 次执行的证据。
- 实际固定生产基线：`dcf5832b31b24b0d8463a5d5b29901f5515d0f44`。
- 本报告使用原最终 `FINAL_SOURCE_CAPSULE.json`，680,622 字节，SHA256 `6a526fc88c77892003966b4c9078ffd540cae0ec026e5bf841e4f0a2a75fe503`，Git blob `666f2e07f826bc6a7e480a03bbf62499ca569343`。
- 26 个保存父像和 48 个末态源的完整内容、大小、SHA256、Git blob 与模式均重新核验。当前 26 个现有源逐字等于父像；22 个新增路径同时由固定 file fetch 的 NOT_FOUND 与未截断 src tree 确认不存在。
- 最终源相对输入 capsule 唯一内容变更是 `cell_gaussian_lineage_tests.rs:69`，`let mut altered = state.clone();` 改为 `let mut altered = state;`。晋升应使用实际末态，不能误用修正前的输入副本。

执行器重建后，独立审阅者通过原授权 ZIP 的有限成员范围恢复原 final capsule；原 CRC 与上述 SHA256 均一致。本报告没有重下完整归档、没有执行归档代码或重新运行科学。

## 精确 mutable 集合

以下路径全部位于 `codex-rs/hepta-neuron/src/`；每项均为 `100644`。完整当前／目标大小、SHA256 和 Git blob 在 `SOURCE_RECONCILIATION.json` 中逐项保存。集合包含 29 个生产文件和 8 个测试文件，共 3,687 行新增、14 行删除。

| 操作 | 文件 | 实际受测目标 Git blob |
| --- | --- | --- |
| 替换精确父像 | `cell_fence.rs` | `c1b60a6db88fae9158695980276fbdb8c1d1cb98` |
| 替换精确父像 | `cell_gaussian_checkpoint.rs` | `82d4cdb24632b9b72098d25648fd077ce022c5f1` |
| 新增 | `cell_gaussian_genesis_readback.rs` | `f4f15a16dee3ba7c8699d77337f3d4a7a0ddf0f7` |
| 新增 | `cell_gaussian_genesis_tests.rs` | `7cd01b3c1a213c8da6985a30ca19596cda9dd3ff` |
| 替换精确父像 | `cell_gaussian_journal_tests.rs` | `29cdc979f5a9fa26dfb288c5873282cbb0303c77` |
| 替换精确父像 | `cell_gaussian_kernel.rs` | `7456df59f6b62d017220860213340b9719411d17` |
| 新增 | `cell_gaussian_lineage_fence_fault_tests.rs` | `15966fad29761599ce692ac31db1056c30d2ef28` |
| 新增 | `cell_gaussian_lineage_fence_tests.rs` | `dbdfc60505c0091ebd6a460b9543ad89e44ea7ae` |
| 新增 | `cell_gaussian_lineage_fence_types.rs` | `e74fb361e3e48410764f8fa4d64a26c8506456aa` |
| 新增 | `cell_gaussian_lineage_journal_tests.rs` | `dcdc6693701b72e6ab9c583050913947b7dc161c` |
| 新增 | `cell_gaussian_lineage_tests.rs` | `6c35a81fe77ccb25208ee1764353a45e0174212d` |
| 新增 | `cell_gaussian_migration_checkpoint.rs` | `9c3e10ecf083636bb76433b7157b80db601a002f` |
| 新增 | `cell_gaussian_migration_payload.rs` | `d947a00f85ec0640f93bbc9b42e3813125859fa9` |
| 新增 | `cell_gaussian_migration_plan.rs` | `f988b331b9919549c6dc412917c3e7bd58520a10` |
| 新增 | `cell_gaussian_migration_plan_tests.rs` | `fddf80e6f3ce94a54e749629170f4d0ac5c78189` |
| 新增 | `cell_gaussian_origin_tests.rs` | `ecfc3da7a02eebc935ed32fab200367152d9d1ac` |
| 新增 | `cell_gaussian_origin_view.rs` | `60bbd39c5c33b699bcbb8ce41c5e4af8708e77fc` |
| 替换精确父像 | `cell_journal.rs` | `96d650f733ab4dbc90dc0acb6bc96968e63a67d8` |
| 新增 | `cell_journal_gaussian_genesis.rs` | `56a11c14627a6a02ead1161ec9e690e857ffc283` |
| 新增 | `cell_journal_gaussian_lineage_fence.rs` | `d72ab998c358eb7c28779eb1114ce755053447db` |
| 新增 | `cell_journal_gaussian_lineage_fence_codec.rs` | `bd502888cb9e4e10af71cc14458de31f159ecb73` |
| 新增 | `cell_journal_gaussian_migration.rs` | `182e82343af3780f3cdeb6eb6a1a4ec5e1d3e273` |
| 新增 | `cell_journal_gaussian_origin.rs` | `72a35420f82f5a4bbd0d59fe83a393c7ecbe95a7` |
| 替换精确父像 | `cell_journal_gaussian_source.rs` | `04bd0292958b72ac05ed451a3176135e1fbe923c` |
| 替换精确父像 | `cell_journal_genesis.rs` | `e9af6f7562ab6e63788a0f19d81f422fb6913ac2` |
| 替换精确父像 | `cell_journal_pair_clone.rs` | `fea66a39ee0a107605a070dd0027aa4013cb883d` |
| 替换精确父像 | `cell_journal_phase_clone.rs` | `5b4ec60ef8a4c2fd875be45e593dd2d1b970c42b` |
| 替换精确父像 | `cell_journal_phase_forecast.rs` | `16e619a4a69e8a750c67515327764c6a09f0a396` |
| 替换精确父像 | `cell_journal_readback.rs` | `cf35f5e7e978d559a0c5a95abcebf5e24acaa4a6` |
| 替换精确父像 | `cell_owner.rs` | `2276a2747536de53f3c102e10928fc6b65360818` |
| 替换精确父像 | `cell_owner_fence.rs` | `626f82c0ecb577ee5f5ed4cf93dc5a8842c19e4c` |
| 替换精确父像 | `cell_owner_gaussian.rs` | `e99f771598ce46158bd200357b26b18ac4c489d9` |
| 替换精确父像 | `cell_owner_gaussian_fence.rs` | `49f79a7e3f5e544d1f5173922664302c83e364ac` |
| 新增 | `cell_owner_gaussian_genesis.rs` | `c70598b384bcc740d7a75f62f6aaa242bffc788a` |
| 新增 | `cell_owner_gaussian_lineage.rs` | `de463b53c8ad5735cd1d96504609af318f68c877` |
| 新增 | `cell_owner_gaussian_lineage_fence.rs` | `bd158e72a0a116e6fb4998ed4ec47c5af5c8c197` |
| 新增 | `cell_owner_gaussian_origin.rs` | `f63fb22e89b401460ecdb14e2aecf8468cbe0265` |

## 直接复用的 11 个 immutable 源

这些原件既不需要重新安装，也不应为本次晋升修改：

- `codex-rs/hepta-neuron/src/cell_gaussian_prior_source_tests.rs`，blob `4e05c641ff4ce0621addcac7634ae68d820c5998`。
- `codex-rs/hepta-neuron/src/cell_gaussian_source_fence.rs`，blob `1ee7760bff8c77330295d9c75f31149fa44e5cbb`。
- `codex-rs/hepta-neuron/src/cell_gaussian_source_fence_fault_tests.rs`，blob `c5ca070e27a0cd3599fccaa51b89e1e4bf7fe7a5`。
- `codex-rs/hepta-neuron/src/cell_gaussian_source_fence_tests.rs`，blob `9ed3de826f0c4d0e117168ce265075e65b6cef36`。
- `codex-rs/hepta-neuron/src/cell_gaussian_source_tests.rs`，blob `d0c1e126f386d0a5b013aac43560fc1c3405cb7e`。
- `codex-rs/hepta-neuron/src/cell_journal_gaussian_fence.rs`，blob `7fcf580ea9d5fd78aec1fd7bcb18c14e72b2f8b6`。
- `codex-rs/hepta-neuron/src/cell_journal_gaussian_fence_codec.rs`，blob `de865206981342307d55c5c3283a8554e2b62884`。
- `codex-rs/hepta-neuron/src/cell_journal_gaussian_prior.rs`，blob `2c1477a9fc3d20f86e9aca00b5ca4ef95077fd02`。
- `codex-rs/hepta-neuron/src/gaussian_prior_migration.rs`，blob `4bcffd1f39a0ce5de380afe43086b30a51cb2cd1`。
- `codex-rs/hepta-neuron/src/gaussian_prior_migration_tests.rs`，blob `db5b52aa73d8e2fff9aed2b22b1f5aee2bafea73`。
- `codex-rs/hepta-neuron/src/lib.rs`，blob `10fc97be14d66d9be729fbaa1cef457b95fbf51b`。

## Cargo 与完整目录上下文

本次先从原实际 build 的 compiler-artifact 消息识别第一方构建项，再比较固定生产基线与固定当前主线的完整目录对象。三个依赖目录及 Neuron 自身全部相同：

| 完整目录 | 基线与当前相同的 Git tree |
| --- | --- |
| `codex-rs/hepta-types` | `7ae216fe78ab26ae397f06abd92547b2b82ddc62` |
| `codex-rs/hepta-cognitive-types` | `44b60b3ac1a00df4c7973f7aec10acbd09c91f1c` |
| `codex-rs/hepta-infer-core` | `abf86f98aafef66d80090858d1193794a32adf95` |
| `codex-rs/hepta-neuron` | `e2da7213902c60d88e53022dad5c0e1fd4bc0a17` |

这比只比较 Cargo.toml 更强：整个目标 crate 的未改源、fixtures、tests、BUILD 声明，以及三个依赖 crate 的完整内容均没有漂移。workspace Cargo.toml、Cargo.lock、工具链、Cargo 配置目录、根 Cargo 配置、justfile、defs.bzl、CALLERS 和 AGENTS 也相同。原实际 build 中 Neuron 的 feature 列表为空；可选 `codex-utils-hia-native` 不在该 featureless 构建的第一方产物中。

不需要为了这 37 个源改 Cargo 依赖、锁文件、features 或 BUILD 数据声明。新文件没有新增 include_str!/include_bytes!。现有 `defs.bzl:343` 使用 `src/**/*.rs` glob；新增 Rust 文件会被该声明发现。这是静态构建接线判断，不声称运行了 Bazel。

按完整目录对象和 37 个精确末态 blob 构造的预期结果：

- Neuron `src` tree：`00931c3956d86f2ab497c52deda1699297828eb7`。
- Neuron crate tree：`26c35805bb68ed547970e2636bf1a29bd541899e`。

这些是可用于落地后核对的预期对象；本轮没有创建远端 tree 或更新引用。

## 保持的权限边界与具体代码接线

`cell_journal_gaussian_migration.rs` 只构造 source-owned unissued plan/payload，重新读取原 journal、witness、完整 checkpoint 与 lineage，并要求原 durable fence。`cell_gaussian_migration_plan.rs` 明确区分内容绑定和数值／动作授权；没有将布尔字段作为升级权限的通道。

`cell_owner_gaussian_genesis.rs` 在全部检查与 owned clone 之后安装单目标状态，并设置 `GaussianWritePostureV1::UnissuedGenesis`。`cell_owner.rs` 的 writable 检查对此状态返回 `OwnerUnavailable`。原 bootstrap 也因此不能将 unissued genesis 激活成可写 owner。

新增模块与方法保持 crate 内部可见性；immutable `lib.rs` 保持原样，没有新增未受限定的 pub 声明，也没有新的跨 crate 调用入口。`cell_journal_genesis.rs` 将新枚举分支交给 unissued installer；原 temporal/phase/pair/forecast 分支仍走原 installer。旧 receipt reader 对新枚举分支明确返回 None，保留格式和资格的区分。

这些连接对应原 52 个指定例中的 lineage、计划、genesis、origin、fence 和兼容性检查。它们不等同于所有运行模式、全部历史测试或真实 native 输出的资格。

## AGENTS 与可审阅分段

当前适用根 AGENTS blob 为 `faa57cc0db48123e1011f1eb47692cd3bbbcfc3a`；`codex-rs/AGENTS.md`、crate AGENTS 和 src AGENTS 在固定主线均不存在。根规则要求项目范围的 just fmt、just fix/Clippy 与 just test，不直接调用 cargo test；本次原已验收流水线保存了这些命令在其限定范围内的实际结果。本轮只读审查没有新增测试执行，也不建议将它扩成全工作区重测。

完整集合的 3,701 行改动超过通常的 800 行审阅建议，且含非机械逻辑。可以先按依赖分成 lineage、unissued plan/payload、genesis/readback、origin/lineage fence 四部分审阅。最小有意义的先行逻辑阶段是派生 lineage 及其原观察回放接线：新增 `cell_owner_gaussian_lineage.rs`、`cell_gaussian_lineage_tests.rs`、`cell_gaussian_lineage_journal_tests.rs`，加 `cell_owner.rs`、`cell_owner_gaussian.rs`、`cell_journal_gaussian_source.rs` 和 journal test 模块的相应接线。

但这样的阶段必须挑选部分 hunks，不能把这几个文件的最终全文直接独立拼装。例如完整 `cell_gaussian_lineage_journal_tests.rs` 导入新的 `GaussianMigrationCheckpointInputV1`，第三个例检验迁移 checkpoint 的独立格式；若先做纯 lineage 阶段，只能取前两个原观察／过期回放例，并将该导入和第三例留给后续迁移 checkpoint 阶段。这是分段依赖分析，不是已经构造或编译过的阶段。它将形成不同于原 48 源末态的新中间身份。若采用分段落地，该中间阶段须单独完成范围内编译／测试。当前可以精确复用原科学证据的对象是本报告列出的完整 37 文件晋升集合加 11 个原样上下文，不把尚未构造的中间阶段说成已通过。

## 何时需要额外资格

固定当前主线与实际基线在目标 crate、实际第一方依赖和构建配置上没有差异，因此没有因主线漂移新增的源码修复或依赖资格项。后续真实集成提交仍应按原门禁取得 required CI 的实际终态；该步骤不修改批准规则。

若只晋升这组精确字节并继续声明原 Linux featureless 52 例结构范围，可以复用原证据。以下扩展则超出它：分段后的新中间源码、HIA/native feature 或新 ABI、可写目标 opener、worker dispatch/clock/selection issuer、跨平台与 Bazel 执行结论、全包目录测试的全通过声明，以及学习效果／RSI 收益。需要针对实际新增范围建立资格，不能修改旧 52 例的解释来覆盖它们。

## 本轮操作范围

生产源码修改 0，GitHub mutation 0，科学程序执行 0，新测试执行 0。私有 diff 是固定当前源与原实际末态之间的只读比较，尚未应用。`SOURCE_RECONCILIATION.json` 保存全部对象身份；`PROMOTION37_SOURCE_DIFF.patch` 保存完整差异。
## 固定 feature ec94583e 的最终晋升核验

本节将前述只读取一次的主线审查，明确移用到实际待写入的 feature 提交 `ec94583e970cac3ce5a1907745bc96baf0f004cd`。本次没有再次读取移动主线。feature 的完整 Neuron crate tree 仍为 `e2da7213902c60d88e53022dad5c0e1fd4bc0a17`，与已逐字核过 26 个父像并证明 22 个新路径不存在的固定主线完全相同。因此这次是完整 Git 子树相等性证明，没有将它描述为重新抓取 feature 上全部 48 个路径。

feature 上 26 个父像、11 个 immutable 均严格匹配；22 个新增路径仍不存在；15 个替换和 22 个新增均无冲突。三个实际第一方依赖目录、workspace Cargo.toml/Cargo.lock、工具链、Cargo 配置、rustfmt/Clippy 配置、根 justfile/defs.bzl/AGENTS，以及 formatter 本体及其 Python 配置和锁文件，也与实际科学基线相同。根 `.cargo` 的完整 tree 已用其唯一精确 `config.toml` 条目重建并核对。feature 的 `codex-rs` 目录没有额外 AGENTS，crate 和 src 的完整树相等性也排除了新增的下层指令文件。逐项对象身份保存于 `FEATURE_CONTEXT.json`。

明确有一项新集成上下文：feature 的 `CALLERS.toml` 为 `00298f748960bd7e8e94e86b5c3a2f8301ca2b85`，原实际科学基线及本报告固定主线为 `4154e83e7fe9020b5e9b48be635e036b70dcc007`。这是此前独立审阅的 learning-owner 调用清单维护，且本分支另有 CI 审核账本修订。它们不改变本次 Neuron featureless 构建源码，但原 52 个结构测试不替它们提供 CI 通过结论；应由新集成提交的现行门禁分别取得实际结果。排队、未执行或跳过都不是通过。

### 保留完整末态的一次机械晋升

根代理已选择把 37 个完整受测文件一次机械晋升，保留原末态身份；前文的分段分析只解释审阅依赖，不再作为落地步骤，也不构造未经原资格覆盖的中间源码。`PUBLISH_MANIFEST_37.json` 包含全部 37 个文件的完整 UTF-8 文本、模式、大小、SHA256、Git blob、精确父像或新增前提，以及 11 项不可变上下文的身份。文件内容直接来自实际最终 capsule，未格式化或重写。

审阅结构为五组：G0 journal 装配 1 个生产文件与 1 个测试；G1 原观察 lineage/owner 回放 4 个生产文件与 2 个测试；G2 migration checkpoint/plan/payload 6 个生产文件与 1 个测试；G3 unissued genesis/只读恢复及旧 codec 分支 8 个生产文件与 1 个测试；G4 完整 origin/lineage fence 与故障恢复 10 个生产文件与 3 个测试。总计 29 个生产文件及 8 个测试文件。`REVIEW_GROUPS.json` 给出完整路径对应关系，并标注跨组依赖，尤其 G1 的第三个 lineage journal 测试依赖 G2 checkpoint，G3/G4 又复用前两组的身份材料。

### 已满足的命令范围与剩余集成验证

原实际 run 的 13 条命令全部返回 0：四条工具版本记录、fmt_initial、metadata、scoped_fix、fmt_final、fmt_check、scoped_clippy、build_library、list_selected、selected_tests。范围内的 `just fix -p codex-hepta-neuron --locked --offline --no-default-features`、`just clippy` 和 `just test` 已在同一生产源码、Cargo 锁文件及构建上下文完成；唯一自动修正就是已纳入本清单的 clone→move。fmt 初末两阶段没有额外源码变化。52 个指定测试的 25 个兼容性例及 27 个结构例结果可按原 Linux featureless library 范围复用；611 条测试目录仍不代表全部执行。

因此，本次机械晋升无需为相同源码重新执行原 13 条科学资格命令。现行 required CI、CALLERS 和拼写审核等新分支门禁仍应在实际集成提交上验证；若 formatter 或其他门禁改变任一受测源码，必须重新核对身份并仅针对实际变化处理资格。HIA/native、可写 opener、worker/clock/selection issuer、跨平台/Bazel 或学习收益等仍是独立的未来范围。

该清单重建后的预期 `src` tree 为 `00931c3956d86f2ab497c52deda1699297828eb7`，完整 Neuron crate tree 为 `26c35805bb68ed547970e2636bf1a29bd541899e`。本轮只生成审阅文件和清单，没有修改生产源码、GitHub 或 ROG 工作区，也没有新增实验或测试执行。

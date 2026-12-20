# ROOT 应用与正常验证计划（尚未执行）

## 固定前置

只应用 proposed/ 下六个路径；完整差分为 PATCH.diff。原五个目标须与 PREIMAGES.json 的 size、SHA256、Git blob 全部一致。新增 src/taskflow_kernel_tests.rs 必须此前不存在；若目标分支已有不同文件，先静态合并并生成独立新 postimage，不能覆盖或把旧验收挪用。

根 AGENTS.md 原身份 faa57cc0db48123e1011f1eb47692cd3bbbcfc3a，22519 B，SHA256 c3f80e8386eb170b00af1e21de40d770c4941e464915687e728e2d14a7e79480；本包 context/ 保存其正常 Git 原字节。固定树对这些目标的所有祖先目录没有额外 AGENTS.md。ROOT 若应用到新版本，仍应核新分支适用规则。

## 门槛

以下均为给 ROOT 的具体执行计划，未在本包执行：

1. 在目标隔离工作副本确认五个 preimage 和新文件不存在，正常应用 PATCH.diff；记录最终六个源码/test postimage。
2. 从 repo root 执行 just fmt。格式化若改字节，ROOT 保存格式化后的独立身份，不覆盖本静态草稿的原身份。
3. 执行 just clippy -p codex-hepta-automation --all-targets，另执行带 --features taskflow-structural-qualification 的相同 crate Clippy 门。保持原 lint 和 feature 隔离。
4. 默认功能门：just test -p codex-hepta-automation。须包含 durable_causal_chain 的新增两菜单冷恢复与 Unix 上 authorized_effect 的新增原 Indeterminate→ProvenAbsent→Queued→冷开接管场景；不得跳过缺失依赖或删原测试。
5. 可选资格门：just test -p codex-hepta-automation --features taskflow-structural-qualification。须实际列出并运行 taskflow_kernel::tests::indeterminate_absence_writer_transitions_replay_after_cold_open，同时保留原 tests/taskflow_kernel.rs、taskflow_step.rs 的全部资格回归。
6. 保存实际命令、stdout/stderr、退出状态、测试枚举、通过/失败/跳过/重试和最终 source hashes，区分 default / qualification。若有 native gate 的既有 timeout 或失败，保留原回执，不能从静态检查推断通过。

根 justfile blob a215a76cf407ace9715bca39c20497014e7dd4dc 的 test recipe 会把参数交给 scripts/run-nextest.py；不以 cargo test 代替。此计划不增加 timeout、retry、资源配额，也不改变默认 feature。ROOT 可先运行窄测试定位普通编译或功能问题，但窄结果不能冒充上述完整 crate 门。

根 AGENTS 第 70 行另规定大型 Rust 变更最终运行限定项目的 just fix -p codex-hepta-automation，并且不因末尾 fix/fmt 再重复测试。此处 production 修正很小；若 ROOT 将包含新增回归的整包按大型变更处理，应遵守该末尾规则并保存 fix 的实际差分，不能静默挪用修正前的 source hash。

## 接线与平台

- 根 Cargo 默认 features = []；taskflow-structural-qualification 原来就是可选。新增 unit module 由该模块内 cfg(test) + 显式 sibling path 引入，只在资格 test 构建中存在。
- codex-hepta-fleet / pretty_assertions / tempfile / tokio test runtime 都是原 dev-dependencies。没有依赖变更或 Cargo.lock / MODULE.bazel.lock 更新需求；不能因此去掉原 build-system 检查。
- 原 BUILD.bazel 的 srcs = glob(["src/**/*.rs"]) 会把新 source 纳入资格 library 的可见源集。原手工 hepta-automation-taskflow-kernel-qualification-test target 的 crate_root 是 tests/taskflow_kernel.rs；它不执行新 library unit fixture。因此单独该 target 的通过不足以覆盖此回归，需上面的 feature crate test 门。
- authorized_effect.rs 原 #![cfg(unix)] 保持；此集成回归不会在非 Unix 目标运行。新的 generation 与 replay unit 测试不新增 Unix 限制。
- tests/authorized_effect.rs 和 tests/durable_causal_chain.rs 原内容逐字保留为前缀；新增回归仅复用其现有正常 fixture。不存在修改授权签名算法或访问凭据的操作。

## 成功判据

F27-01：两个固定 raw generation 菜单都可在 lease 到期后合法冷恢复，occurrence/run/message identity 持续，新 encoded generation 为预定值，旧 fence 仍拒绝。

F27-02：原 Indeterminate 保持不可 claim；只有既有 owner recovery 追加的 ProvenAbsent 且 run 已持久 Queued 后，较新的合法 fence 才能 claim。旧 step observation/fence/receipt 仍可验证，provider 调用数没有增加。

F27-03：基础 writer 已支持的两个 Indeterminate absence 转换可在冷开后完整 replay，生成与持久 projection 相同的结构视图；公开 absence entry 仍拒绝、只读 replay 不写库、默认资格 feature 仍关闭。

以上是待验证的行为要求，没有任何一项在本静态包中标作已运行成功。

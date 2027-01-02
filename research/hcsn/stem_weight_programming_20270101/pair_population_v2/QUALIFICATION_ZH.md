# Pair population 原 owner 接线：首次托管资格

## 结果与源码身份

PR #8949 的专用 workflow 在 run [53251113773](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/53251113773)、job 164908393777、attempt 1 首次完成，exit 0。没有 dispatch、rerun 或自动修复重试。

实际受测源码为 [98a1542106a0aa3492ce0259bce11abb43a2bdd5](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/98a1542106a0aa3492ce0259bce11abb43a2bdd5)，tree `5d9dce2ed9275b773d8b70d4a43dfec1e9c44252`，父提交 `245ee089e9db010c12b0323c81d7ea0fe097ebba`。两次测试的原执行回执均记录干净 checkout，before 与 after 相同。

最早的 12 源冻结清单为 `ORIGINAL_SOURCE_READY_UNTESTED.json`：9,555 字节，SHA256 `d7de301929c34a7609f96235802b6dbfd6cd3cdaf64c4d307bb1a14d1645d4d3`。研究基线为 `ff7a0dc462821bdfc168728f29168cc189846fab`；对象链迁移到 `9243a9d427004f99cf7dbb26723aa75b328fa148` 前已核实六个旧路径前像一致、六个新路径不存在。12 个受测源与冻结输入逐字匹配。

## 实际测试计数

| 门 | 通过 | 失败 | 跳过 | 原始日志 SHA256 |
|---|---:|---:|---:|---|
| `test(phase_pair_population)` 定向 | 7 | 0 | 581 | `42f1fa1b86c91eb5160ad2efda455eb96bf7579851a54b264d8749451d5d3d30` |
| 默认 `codex-hepta-neuron` 整包 | 587 | 0 | 1 | `3bfa8bd7c87d7ae7ec88e202ff8cb3e01762a07c3794406d338d6c7789d76893` |

两组计数不能相加：整包包含这七项及既有测试。完整命令见 `TARGETED_COMMAND.json` 和 `PACKAGE_COMMAND.json`；两者都经原 `just test`/nextest 路径运行，显式 `--retries 0`，没有 timeout 或输出截断。定向原日志 172,378 字节；整包原日志 404,621 字节。

唯一整包跳过项是 `multimodal_f32_input::tests::e64::saved_e64_unit_words_pass_existing_stem_and_one_shared_call_per_packet`。固定原 [E64 测试源码](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/98a1542106a0aa3492ce0259bce11abb43a2bdd5/codex-rs/hepta-neuron/src/multimodal_f32_e64_tests.rs) 已声明 ignore，原因是需要原 E64 私有 ZIP fixture 及接受的完整 SHA256。此次没有新增 ignore 或降低测试条件。

实际工具为 Rust/Cargo 1.96.0、just 1.51.0、nextest 0.9.103，完整版本回执见 `TOOL_VERSIONS.json`。

## 最终格式化字节与受测字节的边界

测试后按 AGENTS 执行 `just fix -p codex-hepta-neuron` 和 `just fmt --base 9243a9d427004f99cf7dbb26723aa75b328fa148`，两者均 exit 0。六个候选文件发生 342 行添加、104 行删除，共 446 changed lines；完整差分见 `POST_TEST_FIX_FMT.diff`。

两个生产源只发生换行及尾逗号变化。测试源中唯一额外修正为：将之后不再使用的 `input.clone()` 改成传入 `input`；断言、条件、其余调用实参和 owner 语义均保持。此差分由实现代理、独立审阅代理及 root 分别只读审阅，没有再运行测试或格式器。

最终源码是 [F 提交 f0ebcef272150064cd82cec63cfba8fb4fe10e8f](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/f0ebcef272150064cd82cec63cfba8fb4fe10e8f)，tree `f05459ce1425ab974cb78ffef0118e085c219acc`。**`final_bytes_tested=false`：最终格式字节未重测。** 本报告不把 98a 的成功状态转移给 F、G 或之后的 head。

G 提交 `67c947f284cac543c30e90db3cb3c580d8bb479e` 只将本新增非 required 专用门收口为 `pull_request.types: [opened]`，并解释历史资格。保留既有 `workflow_dispatch`，本轮不调用；required CI 事件和规则保持。PR paths 检查整份 PR diff，仅改路径过滤不能阻止后续 synchronize 事件重复触发旧冻结资格。

## 原始证据

`qualification_53251113773_attempt1.zip` 是 GitHub artifact 18446683995 的完整原 ZIP：2,351,443 字节，SHA256 `4f25ad6d041d6e80b68496d2dcd8ce3815444aa0a559edddba4136ff22efb91c`，Git blob `755320b900fe22a101a2252ea4d55ff49c89c401`。共有 175 项，解包 3,889,463 字节；包含 12 个 tested-source、12 个 final-source、完整测试/fix/fmt 原日志、源与工具输入、原始记录目录及完整 Git 跟踪树清单。

定向与整包使用不同证据目录。完整 ZIP 未删减科学数据；解包时只做路径与大小核查。环境重连清空 /tmp 后，只重新下载同一 artifact，并再次核对相同 ZIP SHA，没有重新执行资格。

该 ZIP **没有 JUnit XML**：runner 在其假定路径未找到文件，因而没有复制。实际通过计数来自完整原日志、七个定向 PASS 名称和执行回执；没有补造 JUnit，也没有为补产物重跑。

## 本轮能力及仍然存在的边界

本轮把 Pair 当前价值读出和精确子代 genesis 接到既有 `CellPopulationRunV1` 与原 journal/witness。七项集成测试覆盖真实 commit、peer 推进、role/mixed 上下文、pending 原成本、错 operation/request/clock/head、当前独立 witness、父子分别推进及冷恢复。没有新增平行 owner。

这次资格是默认 neuron 包的 source-head 验证；不等同于合并后的完整 required CI、HIA feature 门或真实设备执行，也没有完成 SequenceBridge 默认 scalar 适配、统一语义状态、全 foundation model 或完整 RSI。独立 CI 中观察到的旧 Codespell 证据绑定失败另行审查，未在此降低门限。

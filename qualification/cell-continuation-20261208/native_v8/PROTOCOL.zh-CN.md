# V8 源码与原生门禁准备

本目录是 **PRETEST 模板**。生成源码包只读 Git；它不启动原生构建、测试、普通任务、模型、训练或随机选择。远端实际启动由父线统一协调。当前不声明 V8 通过，不沿用 V7 的计数声称新源码通过。

## 原件与阶段边界

1. **本地源码包**：`build_packet.py` 接收最终候选完整 Git commit、原 V7 `POSTFIX-RESULT.json` 与新输出目录。它取精确 Git blob，保留测试源 `ea53b42d...` 到实际 post-format 的 13 项 preimage/postimage，收集新增原生源码和已有最小 Bazel 本地文件。阶段脚本的完整原字节也在包中。任何缺 blob 立即失败；不能把缺失文件当空正文。
2. **远端 SOURCE + BAZEL**：`source_bazel.py` 逐字节核对 V7 的 1,459,813 B 原图（SHA `1c507992...83858`）、13 项格式变更及真实 `postfix/SOURCE-AFTER.json`，再核 10,865 个实际文件。完整 909,178,824 B 旧 CLI 先 create-only 保存并独立全读回 SHA `4509a6c1...beeb88`；之后才建立独立 formatter index、同步新源码和执行真正 `just bazel-lock-update`。旧 v2 源码树逐 SHA 保持。任何部分失败保留现场，不自动重试或改身份。
3. **锁文件回收与 Git 冻结**：SOURCE 阶段不运行测试。它输出实际 `MODULE.bazel.lock` 改动的完整字节及所有源码的新图。如果 Bazel 改了其它源码，当前阶段失败，不能直接开始测试。父线回收实际锁并提交后，`freeze_gate.py` 核最终 Git 与所有变更文件一致；Bazel 前后唯一允许的编译输入差异是已回收的锁。
4. **实际清单与门禁**：`run_gate.py` 先读取真实 Cargo scoped metadata，并用 `cargo nextest list --message-format json` 冻结四个 crate、CLI、唯一新 held-bootstrap 的实际清单。所有清单均在第一项测试前落盘。随后运行项目规定的 `just test`，retries 为 0，四 crate 并发 2，显式 CLI 和 held fixture 并发 1。每个实际清单项必须有唯一 PASS，总数也必须一致。失败后不运行后续条件阶段。
5. **独立 postfix**：全部实际测试通过后，`postfix.py` 才构建实际普通 CLI，完整 pin 二进制，依次对四 crate 执行 scoped fix 与显式 V7 formatter baseline 的 fmt。每个新增/修改文件的完整最终字节均归档，不能只留漏掉 untracked 的 Git diff。再次完整核对 CLI 字节不变。**fix/fmt 后不测试**，编译源、post-format 源、实际二进制分别记录。

四 crate 固定为 `codex-hepta-agentd`、`codex-hepta-contracts`、`codex-hepta-memory`、`codex-hepta-learning-ledger`。显式 CLI 是 `hepta-learning-research`。ignored 阶段只选择 `fixed_bootstrap_blocks_task_import_until_complete_header_and_eof`，使用原 Python 3.13 绝对路径；不执行旧 Qwen 或其它 ignored 原件实验。

`REQUIRED-TESTS.json` 冻结必须存在的机制入口名称。它没有猜测总测试数；总数和完整 binary/test identity 取本次实际 catalog。可在 SOURCE 冻结前追加新阶段的必要名称；任何名称在实际清单中缺失、重复或被过滤均拒绝。所有选中项仍须 PASS，不仅这些显式锚点。

## 命令形状

本地准备：

```sh
python build_packet.py --repository REPO --source FINAL_CANDIDATE_COMMIT --v7-postfix ORIGINAL_POSTFIX --output NEW_PREPARATION_DIRECTORY
```

父线审核并部署完整 packet 与五份 phase script 后，才启动：

```sh
python source_bazel.py --packet SOURCE_JSON_ZLIB --packet-sha256 EXACT_PACKET_SHA --output NEW_SOURCE_BAZEL_DIRECTORY
```

回收实际 `RESULT.json`、`SOURCE-AFTER-BAZEL.json` 和锁文件，提交实际锁，再本地冻结：

```sh
python freeze_gate.py --repository REPO --source FINAL_GIT_COMMIT --packet SOURCE_JSON_ZLIB --packet-sha256 EXACT_PACKET_SHA --source-result ORIGINAL_RESULT --source-result-sha256 EXACT_RESULT_SHA --source-map ORIGINAL_SOURCE_MAP --remote-source-phase ACTUAL_SOURCE_PHASE_DIRECTORY --required-tests REQUIRED-TESTS.json --output NEW_TEST_FREEZE_JSON
```

父线实际测试与后续 postfix 分别启动，不能合并到运行中更换源：

```sh
python run_gate.py --freeze TEST_FREEZE_JSON --freeze-sha256 EXACT_FREEZE_SHA --output NEW_GATE_DIRECTORY
python postfix.py --gate ACTUAL_GATE_DIRECTORY --gate-result-sha256 EXACT_GATE_RESULT_SHA
```

完整源码图指实际部署的原生 profile。未变部分保留已核 V7 host profile；这不是声称整个 Git 仓库都部署到远端，更不是把旧两个明确 Clippy 配置 override 隐去。实际源码图 SHA、最终 Git delta、Bazel 原件、二进制完整 SHA 共同界定编译对象。

所有哈希、旧 CLI 拷贝、源码同步、catalog build、测试、修复和格式化均保存真实时长；它们不是模型或科学样本。运行中 Rust 进程不因耗时被脚本杀止或重派。测试框架原有有限超时仍保留。新的实际普通 learned 五命令另在 `normal_cli_v5`，必须等本门与 postfix 完成后使用一个新 namespace；本门本身不运行那条任务链。

Nextest JSON 字段依据官方机器可读清单契约：<https://nexte.st/docs/machine-readable/list/>。本脚本保留完整原 JSON，解析不认识的状态会拒绝，不猜测缺失项为通过。

# 宿主、成对效用和精确学习证据的逐版复核

四份结论各自约束在记录中的提交和机器。对原始归档做了只读核验。对公开到仓库的代码另行构建和测试。归档中已有的生成、采集、授权或结算命令均未重新执行。

## 宿主接入

已在原存储机核对 481217385 字节的压缩包。解压流中有 25625 个原始文件，合计 1882623876 字节，另含一份清单。所有文件长度、内容摘要和权限位均吻合。两个 CLI 和两个测试程序的内容摘要各有一个对应成员。没有提取或运行其中的程序，没有遍历比对未归档的原目录。初版检查器照搬外部清单名而拒绝最后一个成员。只读确认内部名称是 PACKAGE_MEMBER_MANIFEST.jsonl，外部名称是 FULL_MEMBER_MANIFEST.jsonl，两份内容完全相同。修正内部名称后从头读到 gzip 结束。

- [流式核验](original_ingress.py)与[原机结果](original_ingress.json)需要持有原包。仓库的 9 份交付文件能验证压缩前后的清单和来源信息，未包含这份原包。即使重新核验 Git 全部文件，也不能据此声称自行验证了全部原包数据。
- [源码与事件核验](observed_evidence.py)和[结果](observed_evidence.json)以 d90963a92223e9d52926c12f94dc81fcb3eb1a9d 为输入。原始最终提交 c0f93e857306f99f41a7ec0844c287f901c87a31 与重新发布的 da3bcb6dd6dd70585e53d26d2e5923defdcf1609 编号不同。对照清单的 1275 个路径、模式和 Git 对象，1274 个完全匹配。最后两处样式变化也与记录相符，分别位于 compaction_checkpoint_host.rs 和 observed_text_ingress_tests.rs。发布的样式提交至 d90963a 的这 1275 个路径没有进一步变化。
- 初次要求全部匹配的检查在 codex-rs/Cargo.lock 停止。保留该项失败，按两个已核实的具体对象单列差异。原锁和新锁分别为 419890、420027 字节。[锁文件复算](observed_lock.py)逐包检查 1525 个条目，只有 codex-hepta-intelligence-eval 增加八行依赖，零删除。详见[差异](observed_lock.json)。这正是后续必须用已发布锁重新构建的原因。没有把不同锁认作原始受测环境。
- 原先的完整 agentd 测试 351 通过、1 失败、6 忽略。之后单测 C03 通过。样式修改后没有原始全包通过记录。原 Bazel 依赖获取因 V8 包提前结束返回 37。
- 新的 d90963a 实测用 Rust 1.96.0、单测试线程、零重试。首次 observed_text_ingress 的 11 项中 C11 在 60.418 秒超时，其他 10 项通过。相同设置重跑 11 项全部通过，C11 耗时 0.644 秒。首次全包有 342 项通过、10 项失败、6 项跳过。10 项均报告缺少 codex CLI。之后从同一提交执行 cargo build --locked -p codex-cli --bin codex，新 Linux 二进制 SHA-256 为 6b82f222e2496a2b9152ccbfaca8468fe22035e7884090f7d37699072e013926。后续全包使用独立日志，不能把过滤运行的成功补入整包。

接入链路验证的是受控可见文本进入当前所有者的临时记忆。测试建立的授权和回环对端无法提供第三方授权、独立消费者效果、后续撤回可执行性和市场结算资格。对照对象不包括 2cbd4cadb1e2bf5b3d500721f680adfc383a60c5 后续加入的反馈所有者。

## 成对效用

[交付读取器](paired_evidence.py)在 cfa12c4a8306c89d495cf7c409370955cd3dc71e 核对 19 个传输片、4 份归档以及全部 8648 个成员。直接对照了 29 个有源文件变化的阶段，逐一比较了 53 次变更的前后文件和 39 个最终文件的对象。原分阶段提交号没有一个与重新发布的提交号相同。保留文件内容对应不等于复现原执行环境。详见[统计](paired_evidence.json)。

|阶段|用例数|原始记录|限制|
|---|---:|---|---|
|V3|16|15 通过，D08 报错|保留原始 187 个已执行 JUnit 用例|
|V5|8|7 通过，D08 断言失败|缺失等待记录仍不能补作完整开销|
|V6|1|D08 单独通过|只确认缺失等待信息时拒绝宣称完整|

恢复前缀的 62 份原文件未变，另有 4 份执行与元数据文件、3 份恢复文件。恢复命令墙钟 94293708 纳秒，CPU 94250000 纳秒，没有新增候选或观察者。原 wait4 仍然缺失，尾段未知，清理状态也未获确认。不能把恢复成本当成原始完整成本或用于训练加速比较。

## FTRL 和实际代码

两个 ZIP 的 36 和 42 个原始成员及两份内置清单全部核验。对照原始行字节、偏移、摘要和调用顺序，确认 238 条事件、84 次完整有理求解、65 次目标计算、8 项控制和零模型调用。原 F06 超额为 100663296。另有[新原生计算](PREFIX_UPDATE.md)，两者的算法范围和成本分开。

|发布提交|独立检查|通过|跳过|
|---|---|---:|---:|
|d90963a|intelligence-eval，direct-pair-memory-host|193|3|
|d90963a|neuron 库，含秩一更新|352|1|
|bc62a1d7376b93ce5dc3c38b3b90bc08c48405ef|neuron、bellman-operator 和 ndu 三个库|734|2|
|bc62a1d|格式范围测试|34|0|
|bc62a1d|类型调用方测试|10|0|

bc62a1d 相比 33253e4cf8b514ec2971be195dee1586e09a8f14 改动三个文件。在 bc62a1d 另执行调用方自测和核验，扫描 6705 份 Rust 源码。格式范围负例的单次 revision 错误保留，测试进程整体成功。d90963a 相比 cfa12c4 的 diff --check 报告 DERIVATION_V1.md 文件末尾多一个空行。该文件属于原始交付字节，未修改。

|本次运行|原始日志 SHA-256|
|---|---|
|评测|1a468dbdc84eb1ba55ddfec21ef4a5f7cbf855516108265c15974d548db8de6b|
|神经元|c3bf6c91662558f82fb53a32799441618485ac210c18d36aff11d41b1f369b6d|
|三库|59c75754f60c957bc9cbb9f51f1d3cf7b31d7b3945d862488184d418ae692e62|
|接入首轮|4873930bb201da835c8c00bf2277515aeecfbdd8764e30c8f30613f85a773420|
|接入复测|fbe66209cc11b54707a237013b283c5c3c98457d6ca6158202741e4d10587c70|
|缺少 CLI 的整包|bcce4060ed415dfacdfff1bb8e147eb174e927a13769aa90fa28cd6e3a58acff|

## 复算入口

前两个命令需要同时包含两段已发布历史和成对效用交付文件的 Git 仓库。后两个另外需要原始宿主归档和含两个锁对象的本地仓库。读取器不拉取或执行归档内程序。复核测试时在各自固定提交的 codex-rs 目录执行相应命令。

~~~sh
python3 -B paired_evidence.py "$REPO" "$DELIVERY_20261228_V6" | cmp - paired_evidence.json
python3 -B observed_evidence.py "$REPO" | cmp - observed_evidence.json
python3 -B original_ingress.py "$PACKAGE_DIRECTORY" | cmp - original_ingress.json
python3 -B observed_lock.py "$LOCK_REPO" | cmp - observed_lock.json

just test --locked -p codex-hepta-intelligence-eval --features direct-pair-memory-host --retries 0
just test --locked --lib -p codex-hepta-neuron --retries 0
just test --locked --lib -p codex-hepta-agentd -E 'test(observed_text_ingress)' --retries 0

just test --locked --lib -p codex-hepta-neuron -p codex-hepta-bellman-operator -p codex-hepta-ndu --retries 0
~~~

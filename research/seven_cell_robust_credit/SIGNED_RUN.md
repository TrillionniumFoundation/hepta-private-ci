# 同一份签名目标进入已提交 Cell、实际选中动作评价与持久决策

[上一个共同树](BRIDGE_RUN.md) · [运行清单](signed_run.json) · [复核](signed_run_check.py)

在 Agentd 里增加可选的 with_published_committed_intelligence_v1。宿主打开执行资源时收到身份、持久 RunStart 和本次已验证发布材料。打开之前检查发布和记录，打开后逐项复核 envelope、profile、context。缺材料、替换输入或混用提供方都不通过。保留原有工厂和延迟打开逻辑，不从命令行制造默认签名或评价。宿主回调必须避免在打开时产生不可撤销的效应，事后发现不符不能撤销回调自己的外部写入。

## 同一运行的四项新检查

1. 开发配置下使用真实控制套接字、签名请求、Fleet 和 SQLite 发布。宿主在同一 run_id 上收到并核对发布摘要。打开 Sparse 阶段，持久提交特征后按同一特征摘要准备策略。已选动作 action.read 获得一次被绑定的评价调用，返回 canonical_ready，运行登记一项，决策账本一条。
2. 在宿主构造时替换目标语言字段。检查在评分与评价前拒绝，没有运行登记和决策写入。先前的目标发布仍在。
3. 决策签名不符。评价已经发生，Cell 的日志也已存在，服务拒绝运行登记，决策账本仍为空。不能声称前面的状态更新自动回滚。
4. 无发布材料以及与原提供方混用的启动路径被拒绝。

凭据、评分、期望动作和独立角色的证据由测试构造。控制流使用真实签名验证和文件写入。评价方预先准备了指定候选的带签名材料，在选择后经端口交付。测试中宿主在评分时安装测试信任，不表示已具备常驻生产凭据配置或独立机构盲评能力。本次未覆盖真实用户模型、后续任务、训练或恢复。

## 证据

- codex-rs 子树为 `0b7b05198d9e669a2f0e33d4c749af6810e0ef17`，逐文件复核 10622 路径、10493 个不同对象。相对上一版 10 个文件变化，含两个新测试文件。
- 包级 cargo check 通过。第一次定向运行命令重复设置停止选项，测试没有开始。更正后 3 通过、1 失败。正向断言错误地期待编译阶段的 compiled，宿主已进入 canonical_ready。核对生产映射并修正断言，保留动作、运行登记和持久写入检查。4 个定向用例全部通过。
- ROG 在相同树构建新 CLI，耗时 961.97 秒，完整 Agentd 包测试命令耗时 516.34 秒，执行阶段 36.202 秒。462 个用例通过、13 跳过。上版通过的 458 项均保留，四个新增用例与定向运行一致。保留编译警告。没有声称全工作区或上游 CI 已通过。
- 独立副本中 just fix 与 just fmt 均返回 0。修正建议还涉及范围外的 compaction_checkpoint_host.rs。范围内建议删除测试函数签名中由父 trait 已保证的一个冗余 Send 约束。此提交保留原样执行过的树，清单另记建议结果摘要。没有把整理后副本当作测试过的树。

复核时 COMMIT 取本文件首次加入的提交。原机附加 --logs 和 --cli 可复核原始日志、JUnit、CLI 和每个用例的实际名称。签名配置继承 dev，opt-level 2，debug 0，debug-assertions 与 overflow-checks 开启，incremental 关闭，codegen-units 16。日志含本地路径，仓库只记录摘要。

~~~bash
python3 -B signed_run_check.py "$COMMIT"
cd ../../codex-rs
cargo check -p codex-hepta-agentd --locked --offline --tests
cargo build --profile signedcheck --locked --offline -p codex-cli --bin codex
HEPTA_COGNITIVE_TEST_CODEX_EXE="${CARGO_TARGET_DIR:-$PWD/target}/signedcheck/codex" just test -p codex-hepta-agentd --cargo-profile signedcheck --locked --offline --test-threads 4 --retries 0
~~~

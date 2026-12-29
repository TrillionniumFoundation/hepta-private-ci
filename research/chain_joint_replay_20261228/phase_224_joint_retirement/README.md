# LEARN-224 · 来源与消费日志之间的失效协调试验

**[已验证]** 单机、两个独立的原生文件 owner、每轮 13 个顺序子进程。来源端开始重置后，消费方已接受的旧提交仍能被其当前见证确认。此时本轮新增的显式协调适配器先检查两端，暂缓两个分区的新操作。消费方重开后一次只完成一个重置。两个分区收敛后才进入本例独立安排的替代来源接收，新一轮使用从日志读到不同的输入。旧运行继续停止。

适配器只存在于私仓的 Rust 测试模块。未修改正式 owner、启动路径、依赖、密钥、权限或现有测试正文。没有真实用户数据、外部授权、模型训练、跨主机协调及默认启用。直接调用原 owner 不经过本例的协调检查。

## 可提交内容

| 项目 | 实际值 |
|---|---|
| 父树 | `abc54a9628cbfa09dc3b7b8e484907cdf3e083ad`，前轮联合候选 |
| 实测暂存树 | `5aa79f250302d7e03a209d257ad0c72dad49d49a`，22,938 项 |
| `coord.patch` | 14,581 字节，SHA-256 `e0ced283d54a705fa069e9289606246174d9ac271be75147e7fb430a10042b3a` |
| 测试路径 | `codex-rs/hepta-neuron/src/cell_mixed_process_tests.rs` 仅追加模块声明；相邻新增 `cell_mixed_coordination_tests.rs` |
| 另一条上游投影 | 在 `caa24109` 加 216、220 的树 `6323b859a98083795847f15ebdde12be49c16751`，再应用本补丁得到 `fdd193eeee1349308204890649bb7d1b485542d9`。仅重算 Git 身份 |
| 两轮运行 | 宽选择 10/10，325 未选。定向复跑 2/2，333 未选。仅新增两项，未将复跑或内部进程计为额外任务 |

## 执行与停止条件

**[已实现]** `Linked::load` 按来源、消费方顺序独占打开两个日志与各自见证。每次新请求先核对本例指定的 Memory 和 Plasticity 两个分区的来源、写入者代次、状态有无。两端同时匹配时，原 216 的 `receive` 再次使用源端两个当前提交及其见证重算提案，核对已入表的消费方 Memory 参数包、生成号及无授权姿态。全部条件满足后才通过 `CellPopulationRunV1::step` 执行。来源与消费方的写入者代次分别匹配，替代来源代次 3 与新消费方初始代次 1 可以合法并存。

原生 `cell_population.rs` 第 130、157、202、215 行分别提供普通执行、既有推理恢复、当前见证和逐分区来源重置。第 157 行对于已经提交的原操作直接返回原决策。本例只用它恢复确定已提交的操作，并核对原检查点摘要、输入、权限与零读回调用。历史回放不增加新操作，也不证明该提交仍然在位。未完成派发的重试不在本例内。

| 子阶段 | 复核结果 |
|---|---|
| seed、consume | 原始来源第 1 代生成测试提案，run2 接收第 2 代。下一实际测试请求通过协调器调用，驱动为 `[0, 2Q]` |
| producer-one、partial-source | 来源 Memory 已重置、Sparse 尚未重置。消费方原检查点仍可见证。新请求停止，恢复分支不提前修改消费方 |
| producer-two、gap | 来源两个分区均退休，消费方两个分区仍在原位。新进程确认证据、暂缓两个分区的操作，等待显式恢复 |
| receiver-one、partial-receiver | 消费方 Memory 重置。重开后即使 Sparse 仍在原位，两条请求都不执行。旧 Memory 决策仍能精确回放，但其当前见证查询返回 `CommitConflict` |
| receiver-two、settled | 根据持久状态只补 Sparse 重置。重开后再次协调无需写入，仍暂缓新请求 |
| readmit、reconsume、replay | 本测试在已收敛的前提下切换来源，另行接收新配方并启动 run3。新任务驱动为 `[0, 3Q]`，原 run2 继续停用。最后重开两条历史均可复核 |

`partial-source`、`gap`、`partial-receiver`、`settled`、`replay` 五个进程前后逐文件名和字节比较整个夹具目录。每轮五次均一致。这证明最终字节未变，不测量底层写系统调用。暂缓由适配器的 `Ok(None)` 表达，未生成伪决策、拒绝回执或信用分。只有已指定的旧消费方允许按试验计划重置。替代来源的创建和接收是单独显式操作。

两次 `consume` 的正式执行经原状态引擎和测试用记录式控制端口完成。初始记忆值为 4Q，间隔 30，观察得到的时间常数分别为 30 与 90，因而留存 2Q、3Q，下一请求的实际第二通道与之相同。两份提案仍然是同一代 1 基座的两个代 2 后继。此处 `Q=2^24`。不能由输入不同推出质量提升。

## 有限状态检查及限制

**[已验证]** Rust 测试与离线 Python 表独立检查两种运行、两个来源槽、两个消费槽，每槽为当前、已退休或其他，共 `2 × 3⁴ = 162` 个抽象输入。两项全当前仅有资格继续校验原提案。157 项保持，2 项各允许重置一个指定槽，1 项已关闭。任一允许的恢复步骤将未重置的消费槽数严格减 1。

**[理论可行]** 在本地独占、来源保持退休、两个文件 owner 和独立见证可读、单步提交成功、调用者继续推进的条件下，最多两次成功的消费方重置可从完整间隔收敛。恢复游标来自已有的分区快照，未引入额外承诺日志。进程在完整操作之间正常退出，未测试写入途中的断电、乱序或链接失联。

**[未解决 / 纯概念]** 现有原生两个 owner 间没有由本例证明的跨日志原子提交。遇到源端半完成、未知代次或依赖不可读时，必须保持暂缓或传播原生错误，不能推断有权完成重置。适配器是同机固定表原型。要进入正式宿主仍需独立绑定权威来源、指定消费关系、失效通知与授权、请求入口覆盖、跨进程争用及失败重放规则。未扩展 `propose_cell_update` 的 Sparse 合同。

## 证据与复跑

首次两次磁盘预检低于 54 GiB，均未启动构建。满足门槛后才在新的私有 RAM 目录复制已备妥的源和依赖缓存，实际新 target 87 MiB，全程未借用旧构建锁。通过门槛后的最低采样可用空间约 61.46 GiB，非连续下界。结束后释放该 RAM 副本。首次封存器错误地用父树断言已套补丁的目录，外层退出 1。更正为实际新树后仅重读原日志，退出 0。未将封存错误当成测试错误。

使用 Rust 1.96.0、just 1.58.0，离线锁定，2 个构建作业、nextest 单线程。仓库 `just fmt` 涉及独立副本中的四个历史 bridge 文件，核对原对象后只撤回这四项无关变化。两个目标文件 rustfmt 通过，本包严格 Clippy 和含依赖常规 Clippy 返回 0。原依赖的 `len_without_is_empty`、未使用 imbl 补丁及稳定版忽略 `imports_granularity` 的提示保留。

目录内自包含离线复算如下。

```bash
sha256sum -c SHA256SUMS
python3 -IBO verify.py | cmp - verified.json
python3 -IBO tests.py
```

`inputs.zb64` 只含 Git 目录对象、前一轮测试模块及源码索引。验证器还原两份目标源码，逐个核对 Git blob、长度、SHA-256、实际树。运行日志和任务状态以去路径、去执行 ID 的投影保留。已记录未编辑原日志的长度与摘要，脱敏版自身不能重建删去的字节。nextest 成功输出重复列名，按 Summary 前的记录计数。每轮的 13 个新进程按当前测试可执行文件和精确测试名启动，父进程等待成功并核对子进程确实执行 1 项后才输出阶段标记。宽选择中的原版 11 进程用例单列。未按 PID 或见证数量推算独立参与者。

原生复验需用户私有仓库完整的 220 联合父树，独立可写副本，已填充的隔离离线 Cargo 缓存。`PATCH` 指向本包补丁，`PRIVATE` 指向隔离目录。

```bash
set -eu
test "$(git write-tree)" = abc54a9628cbfa09dc3b7b8e484907cdf3e083ad
git apply --check "$PATCH"
git apply --index "$PATCH"
test "$(git write-tree)" = 5aa79f250302d7e03a209d257ad0c72dad49d49a
export CARGO_HOME="$PRIVATE/cargo" CARGO_TARGET_DIR="$PRIVATE/artifacts"
export CARGO_NET_OFFLINE=true CARGO_BUILD_JOBS=2 NEXTEST_TEST_THREADS=1
export CARGO_INCREMENTAL=0 CARGO_PROFILE_DEV_DEBUG=0 CARGO_PROFILE_TEST_DEBUG=0
export RUSTUP_TOOLCHAIN=1.96.0 GIT_NO_LAZY_FETCH=1 GIT_ALLOW_PROTOCOL=file
cd codex-rs
just test --locked --retries 0 -p codex-hepta-neuron --lib --success-output final -E 'test(/^cell_journal::tests::temporal::mixed::/) | test(=cell_journal::tests::temporal::typed_trace_cold_reopen_replays_without_model_and_next_encoder_consumes_state) | test(=cell::tests::updates_are_next_generation_bounded_candidates_and_do_not_mutate_live_state)'
just test --locked --retries 0 -p codex-hepta-neuron --lib --success-output final -E 'test(/^cell_journal::tests::temporal::mixed::successor::process::coordination::/)'
just clippy --locked -p codex-hepta-neuron --no-deps -- -D warnings
just clippy --locked -p codex-hepta-neuron
```

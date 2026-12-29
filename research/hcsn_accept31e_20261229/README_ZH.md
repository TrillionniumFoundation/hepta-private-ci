# U31E 三档语音读出子代的独立进程试用和撤销

**451 项 Rust 测试通过，原 450 项和原调用轨迹全部保留。** 0.1B、0.5B、1B 各生成一个新的私有候选，文件哈希与 [U31D](../hcsn_accept31d_20261229/README_ZH.md) 一致。每档使用独立的试验版本目录和两个文件日志。三个试验都结束于选择纪元 3、父代 1。生产配置和授权未变。

## 从文件读取的证据

每档试验启动 20 个独立的选择控制进程和 8 个 Rust 子进程。Rust 子进程包括产生候选、损坏日志拒绝、4 次实际提交和 2 次收据重放。三档合计 12 次真实推理提交和 6 次重放。进程号只在本地用于检查进程确实不同，不写入发布收据。

| 选择纪元 | 所选代次 | 文件 owner 序号 | 动作和核验 |
| ---: | ---: | --- | --- |
| 1 | 1 | 0 → 1 | 父代收到第一条真实语音投影，提交后关闭进程 |
| 2 | 2 | 0 → 1 | 子代从独立日志开始，第一次提交落盘后进程退出，未发成功回执 |
| 2 | 2 | 1 → 1 | 新进程重放已提交请求，推理端口调用为零，日志与见证保持原字节 |
| 2 | 2 | 1 → 2 | 又一进程读取子代权重，对下一条投影推理并提交 |
| 3 | 1 | 1 → 2 | 撤销后的进程读取父代权重，从暂停的父日志继续处理第二条投影 |
| 3 | 1 | 2 → 2 | 再次重开父代，重放返回原收据且不调用推理端口 |

两个特征来自同一份无标签投影的前两个前缀。Rust 先核对从目录读出的原型表、母模型流、参数包、绑定定义和代次。实际 NeuronInferenceControlPort 使用所选版本的全部 40 行权重，驱动经 prepare、infer、decide、commit 写入原有文件 owner。对已确认的操作，重算所选版本与另一代在相同特征上的距离，确认第 0 行结果不同、另 39 行相同，再核对已提交驱动、检查点和角色证据。提交丢回执的那一步由下一进程读取原记录完成这个对照。仅用类别相同无法识别读到了哪个版本。

## 隔离边界与上游接口

- 复用 U31D 的角色封印、BatchCandidate 提案、独立编辑进程和零授权返回。使用第 0 行六个支持样本中的首个样本做留一改写，父子表各 81,920 字节。三档各自共用同一个未经更改的母模型流。新版本只改变读出，未重建主干。
- 复用 hepta-types 的 CellRoleTransitionV1、SameRole 和 CellRoleStateTransformV1::Reset。角色均为 Perception/Representation。父子代参数包、定义、原生配置、代次和证据分别绑定。第 2 代独立初始化，显式允许丢弃父状态，信息损失上限登记为 1,000,000 ppm。父日志和见证原样保留，撤销时继续使用。测试校准配置沿用夹具并同步到各自的代次，没有重新取得生产校准资格。
- 所查主线的 hepta-neuron/cell_split.rs 面向 DecisionCell 的 Q24 向量分区。hepta-runtime/cell_split.rs 管理多子节点候选状态，不选择模型权重。hepta-agentd/cell_split_owner.rs 依赖真实外部所有者、独立信任与签署回执。此处是同角色读出的一对一版本切换，Q30 检查点不跨代复制。没有构造虚假拆分节点或生产凭据。检索与所读源码范围见 [SCOPE.json](SCOPE.json)，该检索不保证覆盖任何动态调用。
- 实验使用 observer 作为测试证据拥有者，proposal 无选择权。选择器只允许父代基线、试用子代、撤回父代这条有终点的路径，拒绝推广请求。两代推理配置均为 InferenceOnly，效果权限为 DENY_ALL。身份为本地测试约定，不能替代真实凭证或防御与目录同权的写者。

## 进程中断与冲突验证

[试验收据](TRIAL.json) 为每档保存完整试验事件及选择记录。SQLite 使用本地回滚日志和 FULL 同步。每次选择或推理都在单写者事务中验证目录、记录链及预期纪元、代次、前序收据。推理期间保留事务锁。

| 故障 | 各档结果 |
| --- | --- |
| 试用选择提交前强制退出 | 重新打开仍为纪元 1、父代 1 |
| 两个写者竞争同一旧状态 | 同时等待事务锁，解除后恰有一方成功，另一方过期 |
| 选中表首字节损坏 | 读取原型表时拒绝，Rust 推理进程未启动 |
| 子代日志头损坏 | Rust 拒绝打开，未调用推理端口 |
| Rust 提交后未回执 | 已提交结果在下一进程可重放，不重复派发 |
| 撤销事务提交后强制退出 | 新进程看到纪元 3、父代 1，旧子代请求及最初父代选择均过期 |
| 独立数据库副本的选择指针被回退 | 与记录链不符，拒绝读取 |

损坏注入只涉及隔离试验文件。故障后由夹具按原字节恢复输入，没有证明自动修复。覆盖的是进程退出和本地并发，未模拟机器断电、磁盘故障、跨机共识、整库恶意回滚或持续在线升级。SQLite 选择与 Rust 日志没有跨存储原子提交，本试验在已有选择下用操作重放解决丢回执。

## 核验与复现

[CHECK.json](CHECK.json) 重算六个参数包、选择记录链、旧测试集合和事件顺序，另拒绝 12 种损坏收据。[DISK.json](DISK.json) 为全部进程退出后只读检查原数据库和损坏副本的结果。三档各代的日志均为 7,278 字节，见证均为 560 字节。每档活动指针都指向最后一条父代记录。[运行记录](RUN.json) 的单线程编译和完整回归用时 85.305 秒，目标目录为 131,222,195 字节，构建及测试子进程最高 RSS 为 641,884 KiB。未将工程耗时作为服务时延。

前两条核验命令只需本仓库。完整复现需基于 U31D 的三包目录和私有输入、Linux、支持 SQLite 的系统 Python 3、Rust 1.96.0 及离线依赖。U31E 和 TRIAL_DIR 都须是未存在的独立路径。仅向隔离工作区写入试验文件，私有目录、原型和日志不发布。

```sh
set -eu
T="$PWD/tools/hcsn/accept31e_20261229"
D="$PWD/research/hcsn_accept31e_20261229"
P="$PWD/research/hcsn_accept31d_20261229"
sha256sum -c "$D/SHA256SUMS"
python3 -IBS "$T/verify.py" "$P/TEST.log" "$D/TEST.log" "$D/TRIAL.json" "$D/CALLS.csv" | cmp - "$D/CHECK.json"
python3 -IBS "$T/stage_trial.py" "$U31D" "$U31E" "$D/SOURCE.json"
export HCSN_TRIAL_ROOT="$TRIAL_DIR" HCSN_PRIVATE_SPOKEN="$PRIVATE"
export RUSTUP_TOOLCHAIN=1.96.0 CARGO_BUILD_JOBS=1 CARGO_INCREMENTAL=0
export CARGO_PROFILE_TEST_DEBUG=0 CARGO_NET_OFFLINE=true CARGO_TARGET_DIR="$U31E/target"
export TMPDIR="$U31E/tmp"
mkdir -m 700 "$TMPDIR"
(
  cd "$U31E"
  cargo test --locked --offline -p codex-hepta-neuron -- --test-threads=1 >TEST.log 2>BUILD.raw
  grep -E '^(HCSN31C|SPKCALL|SPKROW),' BUILD.raw >CALLS.csv
)
python3 -IBS "$T/verify.py" "$P/TEST.log" "$U31E/TEST.log" "$TRIAL_DIR/TRIAL.json" "$U31E/CALLS.csv"
python3 -IBS "$T/disk.py" "$TRIAL_DIR" "$PRIVATE" | cmp - "$D/DISK.json"
```

**收益仍未证明。** U31D 的无标签对照显示三档末步决策均未改变。本试验不读取标签、不评价准确率，未提供跨任务增益、生产授权或自动采纳证据。

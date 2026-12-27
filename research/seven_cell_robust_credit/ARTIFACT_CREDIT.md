# 单个对象的信用现在能否进入训练

**在限定的账本上可以。** [此前的终端通道](TERMINAL_CREDIT.md)能记录并查回分配。原终端模型的数值目标始终来自观察到的结果，追加信用不会改变这项定义。现在新增 [ArtifactCreditCellV1](../../codex-rs/hepta-bellman-operator/src/owner_credit.rs)。在同一训练集上可以分别估计动作的终端结果和指定对象的平均归因。两项新接口只返回离线估计，输出权限全部关闭。

## 能识别什么

在固定的传感器状态内，以实际选择的动作为分组，以分配给对象 t 的记录值为目标。每组均值是相应平方损失的最小点，定点实现仍受 Q32 的表示和取整约束。目标按对象分开，样本对应分配批次的原始记录和证据。若每个样本的分配守恒且无残差，实数域中对所有对象的分组均值求和等于该组终端均值。实际信用可能带残差，且对不同对象分别取整也会有误差。分配来自指定分配者，这个恒等式不能证明去除对象会令任务收益改变相同数量。

复用终端模型对当前决策、单位、目标、动作全集、样本下界与精确冻结成员的检查。逐例要求恰好一批分配，且对应活动结果、观察值和指定对象。不得把缺失当零、跳过失败样本或选择第一个重复项。明确记录的零可以使用。推断时重新验证冻结记录仍有效，拒绝早于拟合时点的调用。旧模型的公开行为保持原定义。

## 能否从磁盘重建

[Agentd 测试](../../codex-rs/hepta-agentd/src/shared_terminal_credit_fit_tests.rs)使用四个测试主体、真实签名检查、同一个学习写入方、持久账本、共享队列和真实拟合。两条轨迹各包含决策、终态、信用三项。两种动作的观察终态都为 1，read 的分配为 (1,0)，abstain 的分配为 (0,1)。原终端模型仍预测 (1,1)。对象 a 与 b 在两动作上的估计分别是 (1,0) 与 (0,1)，训练配置和证据可区分。测试还覆盖不完整训练集、目标不存在、动作不覆盖、过早查询和同值更正后旧证据失效。

独立的父测试按序运行写入进程与重读进程。前者完全退出后，后者使用同一持久账本重新冻结、重拟合四个值。比较 324 字节，含账本头、数据集、四项配置和证据摘要及四个已断言为零或一的值。模型表没有传给子进程。测试不检验真实任务如何产生正确分配，也没有把估计送入生产选择。

## 原生记录

ROG 使用同一个隔离 Git 索引。新旧两个 codex-rs 子树和五个源文件的摘要、日志、CLI 和 JUnit 记录见[清单](artifact_credit_native.json)。信用模型和终态模型在同一分支共存。变更测试注册文件后同步更新[终端通道清单](terminal_credit.json)，重跑队列有限模型通过。

|尝试|Bellman|Agentd|说明|
|---|---:|---:|---|
|初次开发构建|67 通过|405 通过，21 失败，13 跳过|两项信用测试已通过，21 个失败记录均提示找不到 codex|
|加入进程恢复后|未计|三个定向测试通过|仅运行信用拟合过滤器|
|最终源码 c04c5526|67 通过|427 通过，13 跳过|CLI 在 signedcheck 配置下从本候选构建，两个包都使用同一配置|

最终两包在编译后的执行时间为 0.048 和 35.043 秒，不能作为服务时延。Clippy 检查副本成功，日志有 134 行 warning 开头。just fix 和 just fmt 在独立副本执行，只取范围内文件。只对 Bellman 和 Agentd 两个包作本轮测试。没有把此前账本的包级结果算成本轮重跑。

全包编译过程中一度核对过工作树与索引相同。完成后复核发现多个实验副本中部分旧文件消失，原因未确认。最终副本有 10371 个跟踪路径缺失，未发现其他类型的变更，五份目标源文件全部存在且摘要相符。Git 索引的 10470 个不同对象完整，新目录从原对象重建 10599 项，逐项核对 Git 内容标识及整树差异通过。保留最初副本及记录。最终执行日志摘要与命令结束时一致，JUnit 另计 427 个执行用例，零失败、零错误。**这些是本次实际执行记录，不能证明测试期间全部路径始终在场。** 新目录首次只恢复了 Rust 树和 justfile，因缺少 scripts/just-shell.py 未启动测试。补回同一索引的脚本后，Bellman 67 项已再次通过。Agentd 新一轮独立构建取原 CLI，单独记录结果。

## 重检

按仓库方式使用锁定依赖。在单独目录的 .cargo/config.toml 中定义 signedcheck 配置，继承 dev，优化等级 2，debug-assertions 和 overflow-checks 开启，incremental 关闭，debug 为 0，codegen-units 为 16。依赖已在本地时可离线。以下从本目录执行，HEAD 包含本次提交和父提交，当前工作树需与相应源码清单一致。

```bash
REV=$(git log -1 --diff-filter=A --format=%H -- artifact_credit_native.json)
python3 -B -S artifact_credit_check.py "$REV"
node credit_check.mjs
node terminal_credit_replay.mjs
cd ../../codex-rs
cargo build --locked --offline --profile signedcheck -p codex-cli --bin codex
just test -p codex-hepta-bellman-operator --cargo-profile signedcheck --locked --offline --test-threads 4 --retries 0
just test -p codex-hepta-agentd --cargo-profile signedcheck --locked --offline --test-threads 4 --retries 0
```

[核对程序](artifact_credit_check.py)的 --logs 和 --cli 参数供保有原始日志与命令行文件的主机复查。省略时只做提交结构和源码检查。

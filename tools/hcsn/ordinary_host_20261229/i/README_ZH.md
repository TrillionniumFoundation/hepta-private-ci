# INT-02 的提交回执与观察者证据

**保持 OPEN。** 以 `26686f182825bc04f05d9030b76ac55ed90c1e3a` 上的 H 候选为起点。保留原有物理结果、写账回执、历史查询、调用方签名和信任配置。现有 CLI 没有自动启用这条路径。整个试验没有接入实际业务、生成授权或取得独立任务评分。

**实际测试结果** 三版均在同一隔离目录核对源码身份，两个库和带测试目标的类型检查均通过。I 的 worker 6 项和 Agentd 20 项通过。J 为 8 项和 20 项。K 为 8 项和 23 项，总共 31 个精确名称全部通过。K 的 3 个新增用例覆盖读失败、未变化和 31 种非空变化掩码。测试只执行局部逻辑，没有提交真实签名。此处的计数不包含历史重复运行。

## 具体改动

| 增量 | 相对上版 | Rust 树 | 实际作用 |
|---|---:|---|---|
| I | 4 文件 | `64f99d4cdff6bc9a02f4abb438c0754248c04976` | 在本次执行中区分正常确认、已写但复核失败、独立见证未确认、现场观察者拒绝与等待 |
| J | 2 文件 | `e7d2f9fe39936604cd0802c74712ec70fc7b8550` | 将幂等重放与本次新写分开，区分更正与原观测 |
| K | 1 文件 | `8d884e5fa044b50a5550c563399eca3fbc724026` | 写入后读取 Replay 完成时再次检查准入并从实际运行所有者读取绑定 |

K 相对 H 共修改 5 件，相对固定主线共 22 件，其中 6 件新增。没有更改依赖、账本编码及权限。各版源码树通过 Git 目录证据重算。所有补丁都已在隔离的相关源码子集上执行正向、逆向核验。增量安装程序也检验重复运行能保留相同源码状态。这里的逆向验证仅限源码。完整根目录的 56 项对象存于 `root.tsv`。`trees.json` 给出各版的预期全仓树，前提是 `codex-rs` 之外均未再修改。

## 宿主如何读取

原宿主仍可调用 `serve` 或 `run_next`，它们保留原输出，主动丢弃附加信息。部署方若需区分提交细节，应使用 `OrdinaryNativeWorkerV1::serve_detailed`。接收器依次接收原始 `OrdinaryNativeReportV1` 和当次 `NativeAppendTraceV1`。逐个消费可用 `run_next_detailed`，驱动层可用 `run_intelligence_with_durable_learning_detailed`。同一个任务只选一个入口。所有入口共享单次底层执行，未增加模型调用、观察者提交或账本重试。现场跟踪只存在于当前进程，不能脱离原始记录单独作为证明。

| 情况 | 跟踪值或恢复数据 | J 和 K 的新增观测摘要 |
|---|---|---|
| 当前响应为等待或拒绝 | `LiveObserverPending`、`LiveObserverRefused` | 无 |
| 取消、断开、历史查询等未取得本次 Commit 肯定回执 | `NoFreshAppendReply`，保留原始状态 | 无，写入情况可能未知 |
| 已写入但独立见证未确认 | `CommittedWitnessUnconfirmed` | 无 |
| 已收到写入确认，随后来源或准入复核失败 | `AcknowledgedPostcheckFailed` | 无，保留原恢复凭据 |
| 其他恢复性确认 | `OtherRecoveredAcknowledgement` | 无，防守性分支 |
| 本次普通应答通过复核，写入处置为 `IdempotentReplay` | `AcknowledgedAfterChecks` | 无 |
| 本次普通应答通过复核，写入处置为 `Appended` | `AcknowledgedAfterChecks` | 返回可与原回执核对的标识、摘要及签署者所报终态 |

I 的普通应答尚未显式区分重放，处置仍保留在原始回执内。J 和 K 的 `disposition()` 单独报告当前写入处置，`observation()` 只在最后一行情形提供关联信息。摘要中含运行与 Decision、输出、账本、观测和关联载荷的标识或摘要，也保留单位、终态、Outcome ID 和更正前驱。观察者主体验证依托真实准入与账本。接收器应将这些信息限定在既有授权域内，避免记录原输出或直接身份。确认不表示当前仍可使用，也不构成恢复时再次执行的依据。

K 在 `native_terminal_capture.rs` 的写后复核中移除对准备期 `run.clone()` 的重用。在读完 Replay 后再次调用 `require_admission` 和 `native_terminal_capture_run`。读取失败或运行的终态修订、代际、权限纪元、围栏摘要、截止时间任一变化，均按原有 `AdmissionChanged` 返回已确认的写账凭据。不得回滚账本或自动重试。跨存储复核仍是离散采样，不能保证发送回执之后的状态。

## 独立性与反例

1. 生产写者先检查当前信任状态、签名、角色、实际主体和目标，再使用 `ensure_independent_from_decision`。生成者与观察者的主体、控制者、凭据链、签名密钥四项中任何一项相同都会阻止该写入。账本重建也核对四项。另一路通用 `verify_independent_roles` 只有三项。若只有控制者相同，通用三项比较不排斥，生产四项会排斥。用通用函数替代生产证据会高估覆盖。
2. 观察者分别签署 Outcome 和关联证据。两份证据的主体和控制者必须一致。观察者和生成者之间则须满足上述独立性。历史 Outcome 查询核对记录和见证，不重建当前关联准入。
3. 同一原始确认类型可以来自正常完成，也可以来自写后复核失败。见证补齐还可能确认过去的幂等写入。只看 `KnownCommit`、只看 `LedgerAcknowledged` 或只看当前回调次数都可能错计。
4. 新写入也可能是 Pending、Censored 或同一事件的更正。Terminal 只表明记录含有效时间和数值，值可以为负。例子为两次具有相同终态、不同取值的评价，两者可同样完成写入。观察日志无法代替外部评分依据。正式评价仍需查验经授权的观测内容、单位、修订链和独立真值。这里没有自动导出 Credit、奖励、权重更新、部署或采用资格。

`analysis.py` 把这些约束定位到原源码，独立复算账本包的 Git 树。它检查 16 组身份相等关系和 36 组提交状态组合。后者包含仅用于测试严格性的反事实组合。I 的 6 组普通确认在 J 中只有 3 组可作为新记录，其中 2 组尚无终态数值。以上数量都是逻辑分支计数，没有测试样本频率含义。

写后复核另有 396 种抽象赋值，由 Replay 相同、不同或不可读，读后准入是否通过，运行记录缺失或 32 种字段变化掩码，外层准入和取消检查是否通过组合而成。假定写入已经获得独立见证，J 实际检查的必要条件在其中 66 种为真，K 增设的条件使它收窄为 1 种。在内外准入都通过、实际运行可读、来源相同时，31 种非空变更都被 K 排除。这里没有声称所有赋值都能在实际调度下到达，也不把前后差值当作线上错误率。

## 复算

在本目录的上一级运行。前四个检出沿用上一级说明，CURRENT 为固定主线的干净检出。使用新的绝对输出路径。常规核验无需访问服务。

```sh
python3 -B i/review_ij.py "$MAIN" "$ROBUST" "$RSI" "$LATEST" "$CURRENT"
python3 -B i/postrun.py "$MAIN" "$ROBUST" "$RSI" "$LATEST" "$CURRENT" --direct "$K_DIFF" --after-h "$HK_DIFF" --after-j "$JK_DIFF"
git -C "$CURRENT" apply --check "$K_DIFF"
python3 -B i/export.py "$MAIN" "$ROBUST" "$RSI" "$LATEST" "$CURRENT" "$K_FILES" "$K_INDEX" --stage K
```

实机复跑需先按 `h/README_ZH.md` 得到已核验的 H26 隔离试验目录。以下命令仅作用于该临时副本。每个构建日志都用独占创建防止覆盖。每版按顺序检查两个库、含测试的类型，再执行精确列举的 worker 与 Agentd 单元用例。不会调用服务。若任何一步失败，停止该组命令并保留已生成日志。

```sh
set -eu
python3 -B i/check.py "$MAIN" "$ROBUST" "$RSI" "$LATEST" "$CURRENT" "$I_JOB"
python3 -B i/replay.py "$MAIN" "$ROBUST" "$RSI" "$LATEST" "$CURRENT" --job "$J_JOB"
python3 -B i/postrun.py "$MAIN" "$ROBUST" "$RSI" "$LATEST" "$CURRENT" --job "$K_JOB"
for job in "$I_JOB" "$J_JOB" "$K_JOB"
do
    for mode in apply check tests suite regress
    do
        python3 -I -B "$job" "$mode" "$NEW"
    done
done
```

每版记录见对应的 `*-receipts.json`。三个版本各有五份已核对记录，`not_recorded` 均为空。各轮重复用例不累加。确切测试名称见 `I.json`、`J.json`、`K.json` 和上级 `g/G.json`。这些单元测试检查映射、分支及本地元数据的变化，没有构造真实授权、真实账本交易或独立用户证据。

## 独立调用方

`consumer.rs` 是独立 Rust 库示例。它接收已经完成合规绑定的宿主和唯一的控制日志所有者，调用公开的 `serve_detailed`，将物理和观测状态按顺序交给进程内有界接收器。接收器退场或通道已满时回调返回错误。它不保存原文、标识、签名、摘要、错误详情或数值，信息不足以对单个事件作业务归因。接收器状态无法替代正式日志，宿主必须独立保留持久证据。

在已完成 K 的隔离试验目录中复算外部调用方。该检查使用 Cargo 为三个公开依赖实际选取的元数据，核对来源后调用 `rustc --emit=metadata`。只产生临时类型检查结果，不进行最终链接，不启动宿主。

```sh
python3 -B i/consumer.py "$MAIN" "$ROBUST" "$RSI" "$LATEST" "$CURRENT" "$CONSUMER_JOB"
python3 -I -B "$CONSUMER_JOB" consumer "$NEW"
```

`consumer.json` 已记录 K 上独立调用方的实际检查。Cargo 与 rustc 均返回 0，元数据已生成，三个直接引用的库均与固定构建匹配。没有执行接收器或投递实际消息。

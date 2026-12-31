# ClockOrgan 持久 owner：已发布协议下的完整中途恢复

本模块给冻结的双细胞 `ClockOrgan` 增加完整状态持久化、预测锁定、事务事件账和幂等重取。**唯一正式机械运行通过：152 项检查全部为真，实际 116 次 `Stem.step` 返回，包含提交前被杀死而丢弃的 2 次计算。** 连续运行、三个新进程分段恢复和故障恢复链保存了相同的完整回执及最终状态。本次没有修改 fast/slow 权重，也没有新增随机任务、准确率评估或设备权限。

正式预注册七文件先发布于 [221562eb2de129fc513cae91e96b9c840f1ee4aa](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/221562eb2de129fc513cae91e96b9c840f1ee4aa/tools/hcsn/clock_organ_owner_20261230)，再从 GitHub 重新检出的隔离 checkout 运行。协议、四个 Python 源文件及两份预审在运行前后 SHA 完全相同。结果见 [QUALIFICATION.json](results/QUALIFICATION.json)，完整字节档案见 [INDEX.json](results/INDEX.json) 和 [RAW_EVIDENCE.tar.gz](results/RAW_EVIDENCE.tar.gz)。本 README、归档和事后审阅属于运行后的证据整理，不是预注册输入。

## 1. 此次关闭的工程缺口

此前 ClockOrgan 的冷消费从初态重放完整输入，不能据此声称支持跨进程的中途恢复。这里在观测序列中间关闭或杀死进程，新进程从已提交 checkpoint 继续，保留了两 core 的连续状态、在线组合器状态以及尚未消费的预测。

`forecast` 先把完整预测和 pending 状态提交到数据库，再返回给调用方。随后 `observe` 只能消费这个已锁定预测。恢复时校验 pending 的影子算术，但实际消费恢复的原存值；不会把新算出的预测替换进去。terminal query 只推进既有协议规定的零输入查询，重复请求直接取回已存回执。

此处“完整状态”包括：

- 两个独立 core 的 b、ready、theta memory、core ID、cursor、physical time、receipt 和 receipt cursor。
- margins、EWMA、固定 decays、last、total、observations、closed 和已提交语义调用数。
- 两组 gate 的 **log weights**、专家累计损失和混合累计损失；不只保存可能下溢的指数权重。
- 12 个 HMM 候选的固定次序、p/h、log odds、log weights、候选与混合损失及观察数。
- 顶层 12 种方法的累计损失，以及 pending 内全部专家概率、权重、混合概率、HMM prior/log±/mixture log 和公开预测回执。

每份 checkpoint 绑定 owner 源码、冻结 Clock 源码、两个 NPZ、model/core/runtime ID 和协议提交。校验 shape、有限性、数值域、阶段、计数、重复损失及原运算顺序下的保存读出。restore 会做读出及影子预测验证算术，**零 `Stem.step` 不等于零计算**。当前每个事件重新载入并验证源绑定状态，以恢复正确性为目标，尚无端侧性能优化结论。

## 2. 事务与去重合同

实现使用 SQLite WAL/FULL。事件以 `(session, seq)` 唯一标识；seq 是事件序号，示例为 forecast 0、observe 1、forecast 2、observe 3、query 4，而非单独的观察计数。

`BEGIN IMMEDIATE` 后重新读取和校验持久状态及事件账，再计算 proposal，写入事件、完整回执和完整新状态，并用 revision/state SHA 做条件更新，最后 COMMIT。预测和观察都在提交成功后才返回。请求输入先取得自有连续 F64 副本，后续校验、记录原字节、摘要和模型消费使用同一份副本，避免等待数据库锁时被调用者改写。

相同 seq、相同 kind 和相同规范输入取回原回执，不再次执行 core；同 seq 的不同输入或 kind 拒绝。复数在转换为 F64 前拒绝。READY/PENDING 的两 core cursor/time 等于已提交观察数 n；CLOSED 为 n+1；HMM 观察数仍为 n。MAX 边界拒绝再锁定一个无法消费的 forecast，允许已 READY 会话 terminal。

这些保证针对本地事件和状态提交。它们不自动覆盖外部设备操作的 exactly-once，也没有授予电脑、手机或网络服务操作权限。

## 3. 实际执行身份

| 项目 | 保存的实际值 |
|---|---|
| wrapper UTC 起止 | 2026-12-31 03:52:28.577730 → 03:52:46.014360 |
| 美国东部时间 | 2026-12-30 22:52:28 → 22:52:46 |
| harness UTC 起止 | 2026-12-31 03:52:29.386080 → 03:52:45.861287 |
| wrapper / harness 用时 | 17.436807049998606 / 16.474849162001192 秒 |
| wrapper / driver PID | 5 / 7，运行命名空间内编号 |
| Python / NumPy / SQLite | 3.12.16 / 2.3.5 / 3.55.0 |
| 平台及线程设置 | x86_64；OPENBLAS、OMP、MKL 各 1 |
| 子进程 | 19 个，16 个 exit 0、3 个预期 SIGKILL exit -9 |
| 最终退出 | exit 0；未超时；stderr 为空 |
| 检查与拒绝 | 152 项检查全真；22 项预期拒绝 |

原命令、工作目录、PID、UTC 和结束回执完整保存在 [EXECUTION.jsonl](results/EXECUTION.jsonl)。这里只把原运行事实写入文档，没有为了归档补跑任何模型。

## 4. 实际工作账与故障结果

| 工作项 | 实际 core 返回数 |
|---|---:|
| driver 完整直接参考 | 26 |
| driver 竞争胜者参考 | 4 |
| driver 输入别名控制 | 2 |
| 子进程连续 owner | 26 |
| 三段新进程恢复 | 8 + 10 + 8 = 26 |
| 完整故障恢复链 | 28 |
| 两轮并发竞争 | 4 |
| **总计** | **116 = driver 32 + 子进程 84** |

各 checkpoint 的 `forward_calls` 只表示已提交语义链。故障提案已经做过但回滚的工作，仍在外部原始遥测中计账。故障链内 28 次包含 26 次完整语义更新及 2 次提交前丢弃计算，不能把后两次当成零成本。

三处受控终止覆盖不同窗口：forecast 已提交后杀死进程，锁定预测在新进程恢复；observe 两 core 均已返回、SQL 写入后而 COMMIT 前杀死，事务回滚并在重试重新计算；observe 已 COMMIT 但完整外部响应丢失后杀死，重试取回原回执，零新增 core。关闭后的 terminal 重取也零新增 core。

同输入并发竞争只由一个进程执行两 core，另一个取回相同回执。不同输入竞争中，variant 1 实际获胜并执行两 core，variant 0 因冲突被拒绝；此胜负只是本次调度，不是统计性能。输入别名控制则在 caller 改写数组后仍消费先前自有副本。

22 项预期拒绝包含异输入/异 kind 重放、闭合后观察、越序、复数、core/runtime 身份、shape、非有限值、状态域、时钟、HMM 候选和计数、margin、重复累计损失、pending、重复 JSON key 和 checksum。具体消息及发生阶段保存在原结果。它们是固定的机械负例，不是通用异常或安全性穷举。

## 5. 完整状态和独立审阅

连续、三段恢复、故障恢复三条主链均有 25 个 forecast/observe/query 回执；拼接后的完整 payload 相同。三库最终 revision=25，observations=12，CLOSED，无 pending，两 core cursor/time=13，committed forward_calls=26。完整最终状态 SHA 均为：

```text
9a64855a6c687a4a24de84e695b648d30ebf9a8fd34085244265053aecb775c3
```

SQLite 文件字节会因写入历史不同而不同；上述一致性比较针对保存的完整规范状态及回执，并没有声称三个数据库文件本身相同。另有 `races.sqlite` 的 READY n=2、`alias.sqlite` 的 PENDING n=1，以及仅故意改坏 state SHA 的 `corrupt.sqlite`。最后一项是负例材料，不能当作可恢复 checkpoint。

[POST_RUN_REVIEW_ZH.md](POST_RUN_REVIEW_ZH.md) 与 [INDEPENDENT_RECORD_REVIEW.json](INDEPENDENT_RECORD_REVIEW.json) 对原日志、19 个进程、82 条数据库事件、身份及真实工作账完成 **931 项记录检查**。对应独立脚本为 [independent_result_review.py](independent_result_review.py)。

[STATE_RESULT_REVIEW_ZH.md](STATE_RESULT_REVIEW_ZH.md) 与 [STATE_RESULT_REVIEW.json](STATE_RESULT_REVIEW.json) 对 **47 份完整 checkpoint 实例、16 个 PENDING 实例**完成 **19,998 项有限检查**，其中 1,595 次为无容差规范 JSON 比较。实例含重复前沿，不能计作独立任务样本。对应脚本 [state_result_review.py](state_result_review.py) 还用标准库独立重算保存概率和损失，固定绝对诊断容差为 2e-12；最大观测误差 5.329070518200751e-15。完整跨进程回执相等没有使用这个容差。

两位 reviewer 都未导入新 owner、未执行模型、未生成新样本。刚回滚后尚未重试的临时 snapshot、以及竞争胜者单独直接参考的 checkpoint，原 harness 当时比较过，但未另存完整独立文件。事后可读的中间回执、摘要、前后状态和保存检查支持本轮流程；不写成 reviewer 重新读到了这些不存在的临时正文。

## 6. 归档、辅助失败和环境重连

原正式目录 **50 个文件 / 1,630,500 bytes**，加 wrapper 三件，共 **53 件 / 1,631,546 bytes**。全部原字节进入确定性 tar.gz，包括六个 SQLite 主库、19 组 stdout/stderr、driver 遥测、直接参考、部分检查和完整结果。tar 固定条目时间/uid/gid，gzip 固定时间且不带 filename；[archive_results.py](archive_results.py) 仅用标准库归档，没有模型依赖。

| 发布文件 | 字节数 | 用途 |
|---|---:|---|
| results/RAW_EVIDENCE.tar.gz | 225,548 | 53 个原件的完整原字节 |
| results/INDEX.json | 20,294 | 原路径、名称、长度、SHA 和归档映射 |
| results/QUALIFICATION.json | 412,099 | 便于直接读取的原结果副本 |
| results/EXECUTION.jsonl | 877 | 便于直接读取的原 wrapper 副本 |
| **results 合计** | **658,818** | **4 个文件** |

第一次辅助归档操作因目录出现两个事后 SQLite sidecar 而拒绝，exit 1、零 forward，没有生成目标目录。详情连同当时归档脚本完整源码保存在 [ARCHIVE_OPERATION_FAILURE.json](ARCHIVE_OPERATION_FAILURE.json)；该次 stdout/stderr 未单独重定向，记录明确说明证据来自工具返回，不伪造一份日志。

sidecar 来自正式运行后的普通 `mode=ro` 审阅探查：空 `continuous.sqlite-wal` 及 32,768-byte `continuous.sqlite-shm`，六个主 DB 的原摘要未变。修订后的归档助手按首次记录的 50 个原件名称和 SHA 封存，单独记录两项辅助文件，不把它们混进首跑原件；没有删除或修改原件。后续独立数据库审阅改用 `mode=ro&immutable=1`，并要求 WAL 不存在或为空。

作者在 RAM 原件仍可读时已把 53 个成员解压后逐字节与原件比较，结果保存于 INDEX。独立 931 项审阅也在重连前实读原件、保存了独立摘要清单。之后执行环境重连，RAM 原始目录消失。工作区归档仍完整；[INDEPENDENT_ARCHIVE_REVIEW.json](INDEPENDENT_ARCHIVE_REVIEW.json) 随后将归档全部 53 个成员的 SHA/长度与此前独立实读清单比较，**118 项检查通过**，两个便读副本与包内字节相同。后一次核对的强度是“与独立历史原件摘要匹配”，不是重新逐字节读取已经消失的 RAM 原目录。

独立记录审阅另有一次只读脚本开发失败：错误预期 NPZ backend 名称为 `numpy-f64`，核对实际 metadata 后改为 `numpy`，重新执行的是记录审阅，不是正式模型试验。机器收据与事后报告均披露了该问题。

## 7. 源码、权重与复核入口

依赖的冻结 Clock 算法来自 [8085f98a61193c461fbe61a5786c77d794d374f8](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/8085f98a61193c461fbe61a5786c77d794d374f8/tools/hcsn/clock_organ_20261230)，包含结果的发布为 [50e89500d0c1b33963646dd19b5f794614865ff4](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/50e89500d0c1b33963646dd19b5f794614865ff4/tools/hcsn/clock_organ_20261230)。两个已发布 NPZ 来自 [7df9370e0c632f2ddf4288cd02ab5cccf7231c2b](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/7df9370e0c632f2ddf4288cd02ab5cccf7231c2b/tools/hcsn/evidence_cell_20261230/results)。

| 身份 | SHA256 / ID |
|---|---|
| 正式 QUALIFICATION | bf70e86ae044723e1ee80fb3903d8c49cc6734bd9abb882b534eefe42ad189ea |
| 原字节归档 | 4ab01ee8ff6df51205bfd40d1cf501c8e7efd091b9e4e9e1fe36fb7cdc179594 |
| fast NPZ | 2a6eb28a552bd271ba29e3ef900fb633ddc42a9fa2ccd104740c776025f66187 |
| slow NPZ | 7ddbc98a68bbb62259c8e8c4e1810e382b0ef2b9505729e82855ed96b580d316 |
| 共同 runtime_id | 2ac2d077c6faab3a94c1a9724e9db7ed2f0501d6200e196984524bbb378b5ed0 |

model/core ID、所有七个冻结文件及本模块新增材料的完整 SHA/字节数/Git blob ID 见 [MANIFEST.json](MANIFEST.json)；清单排除自身摘要，避免循环身份。

只核对已存归档可在仓库根目录执行以下标准库代码，模型调用为零：

```bash
python3 - <<'PY'
import hashlib, json, tarfile
from pathlib import Path
p = Path('tools/hcsn/clock_organ_owner_20261230/results')
index = json.loads((p / 'INDEX.json').read_text())
archive = p / index['archive']['path']
assert hashlib.sha256(archive.read_bytes()).hexdigest() == index['archive']['sha256']
with tarfile.open(archive, 'r:gz') as bundle:
    assert set(bundle.getnames()) == {item['path'] for item in index['files']}
    for item in index['files']:
        raw = bundle.extractfile(item['path']).read()
        assert len(raw) == item['bytes']
        assert hashlib.sha256(raw).hexdigest() == item['sha256']
print('53 archived originals verified; 0 model forwards')
PY
```

归档助手的原调用为 `python3 tools/hcsn/clock_organ_owner_20261230/archive_results.py --source <RAW_DIRECTORY> --destination <NEW_ARCHIVE_DIRECTORY>`。它针对本次固定证据清单，需原 50 文件和相邻 wrapper 三件；现 RAM 原路径已不可用，应先从归档恢复到新的目录并按 INDEX 重建 wrapper 布局。独立审阅脚本的参数见各自报告及 `--help`。重新运行 qualifier 必须使用全新目录，会额外执行模型；新增文件不能称为本次原件。

## 8. 结论的适用边界

本轮关闭的是固定版本、固定运行时、固定机械输入下的完整中途恢复、事务失败与幂等重取缺口。输入只有预定 12 个 ±1 观测和确定干扰，并非新泛化样本。3 次 SIGKILL 没有穷举进程调度、资源耗尽或系统故障；tmpfs 上的试验不验证断电和主机重启持久性。源码/runtime ID 也不绑定所有 BLAS、libm 和 CPU 二进制差异。

数据库没有抵抗整库敌意回滚、多个字段共同篡改或任意伪造历史的证明；40 位提交字段本身也不证明已发布，发布事实来自运行前的独立 GitHub 检出与字节核对。跨版本迁移、持久权重编辑采用和外部设备动作账需要各自合同与实际检验。

两个 cell 仍是每个 520 个 F32 槽的手工微型滤波程序。保存在线 gate/HMM 状态不等于训练通用语义模型。本次新增的是器官执行基础设施的有限工程证据，不能据此声称 foundation model、全模态任务能力或 RSI 原目标已完成。

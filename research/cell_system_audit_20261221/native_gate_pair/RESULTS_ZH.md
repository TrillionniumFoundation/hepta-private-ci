# 原生门控到持久记忆 pair：连续执行结果

日期：2026-12-21；cold 阶段完成于 **2026-12-21 20:19:28 EST**。表格由原始 JSON 字段生成，操作数按独立检查器的逐轨迹汇总核对。

**结论：一份完整原生执行完成；首轮独立检查器 FAIL，公开修正一处 schema 判断后，对同一批保存证据的独立检查 PASS。** 原始 FAIL、原冻结检查器及修正记录全部保留。修正和复核新增原生执行为 **0** 次，不能表述为首轮无失败或重跑后通过。

## 1. 输入冻结与执行边界

实验固定源提交为 `cbae9bf26407225452148539dc1cacf6b4ceea1c`；源冻结 SHA-256 为：

```text
ee35199b63e8ac6efa62d07682ccf28817cbc1f9fd46596bc162d9e01bb97cb0
```

源冻结包含 **163** 个从固定 Git blob materialize 的文件，以及 **42** 个原持久记忆归档文件，使用其中原有的 head／MEM 原生库。原科学数据 MANIFEST SHA-256 为 `472b4f4bf3ef9919918840d3d5ea703144eca15e5940a62f46b96f5f939ef414`。新拟合 **0**，新 HIA 构建 **0**，新科学 seed **0**。

选择原 `seed_index=0`、`episode_index=0`，六条件各完整执行 **512** 个事件。门控只读 `obs_q24`，payload 仅进入记忆动作；真事件和理想记忆不进入门控。`learned_q24` 与 `learned_margin_hold_q24` 使用同一冻结 head 的真实输出，在两条独立 pair／SQLite owner 状态上执行。每条件的 head 调用在两策略间共享，实际总数为 **3072**；若两策略单独部署，各自需要 **3072** 次 head 调用，不把这个反事实成本计成已执行调用。

驱动与检查器的发布关联为 [PR #8781](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8781)：冻结驱动首版发布点 [c4727d0](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/c4727d0)，审计与协议发布点 [bbd2f54](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/bbd2f54)。修正后的检查器与本结果、原始证据在后续结果提交共同发布；实验身份以固定源提交、冻结清单和文件哈希为准。

## 2. 全部操作与成本

下表来自 [RUN.json](summaries/RUN.json) 与 [VERIFICATION_CORRECTED.json](summaries/VERIFICATION_CORRECTED.json)。

| 项目 | 实际数量 |
|---|---:|
| 固定观测序列 | 6 |
| 策略轨迹 | 12 |
| 共享 head 原生调用 | 3,072 |
| MEM 原生调用 | 15,233 |
| 全部原生调用 | 18,305 |
| owner 宏事件 | 6,144 |
| owner work units | 36,610 |
| 冷重放 | 12 |
| 冷重放新增原生调用 | 0 |
| 原保存动作核对 | 6,144 |
| 两槽来源核对 | 12,288 |
| head 输出行核对 | 15,360 |

每行是一条 **512** 宏事件轨迹。`affine` 表示 `learned_q24`，`margin-HOLD` 表示 `learned_margin_hold_q24`；H/W/R 分别为 HOLD/WRITE/RESET。`first 接受` 只计算空 first 槽实际接受的写入。MEM 调用包含每个宏事件后的两槽读取；owner work units 是原合同计量单位，不是 FLOPs 或硬件能耗。MEM 计时来自实际 native 观察记录，仅描述本次插桩执行。

| 条件 | 策略 | H | W | R | first 接受 | MEM native | owner work units | MEM 计时 / s |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| hold_suffix_iid | affine | 511 | 1 | 0 | 1 | 1027 | 2566 | 0.039865485 |
| hold_suffix_iid | margin-HOLD | 511 | 1 | 0 | 1 | 1027 | 2566 | 0.053865266 |
| hold_suffix_shared | affine | 511 | 1 | 0 | 1 | 1027 | 2566 | 0.101616443 |
| hold_suffix_shared | margin-HOLD | 511 | 1 | 0 | 1 | 1027 | 2566 | 0.254214559 |
| mixed_iid | affine | 348 | 133 | 31 | 25 | 1377 | 3266 | 0.058076735 |
| mixed_iid | margin-HOLD | 348 | 133 | 31 | 25 | 1377 | 3266 | 0.049054112 |
| mixed_shared | affine | 348 | 133 | 31 | 25 | 1377 | 3266 | 0.031157086 |
| mixed_shared | margin-HOLD | 348 | 133 | 31 | 25 | 1377 | 3266 | 0.042629473 |
| noise_shift_iid | affine | 335 | 139 | 38 | 30 | 1408 | 3328 | 0.035681478 |
| noise_shift_iid | margin-HOLD | 348 | 132 | 32 | 24 | 1376 | 3264 | 0.032860580 |
| noise_shift_shared | affine | 320 | 143 | 49 | 38 | 1446 | 3404 | 0.030580374 |
| noise_shift_shared | margin-HOLD | 344 | 133 | 35 | 27 | 1387 | 3286 | 0.034440741 |
| 合计 | 两策略 | 4783 | 1083 | 278 | 223 | 15233 | 36610 | 0.764042332 |

对每条轨迹，独立检查器验证 `MEM calls = 2×events + 2×RESET + first_accepts + 2×WRITE`，以及 `owner work = events + 2×MEM calls`。这分别对应每步两槽读、双槽 RESET、首次写入，以及 latest 的 reset/write。合计 **3072 + 15233 = 18305** 次真实原生调用；**6144** 个宏事件及其成本均有 owner settlement 与原始帧对应。

## 3. 两进程连续执行与冷恢复

warm 进程执行到事件 **31** 后退出；cold 进程从事件 **32** 继续到 **511**。两个进程的退出码分别为 **0／0**，它们共同组成一次完整执行。

| 阶段 | 事件索引 | PID | head | MEM | owner 宏 | owner work | 墙钟 / s | CPU / s | max RSS / KiB |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| warm | 0–31 | 13 | 192 | 984 | 384 | 2352 | 51.941202544 | 7.817884045 | 31032 |
| cold | 32–511 | 22 | 2880 | 14249 | 5760 | 34258 | 428.643875888 | 78.540800319 | 34408 |

冷进程对每条原轨迹重放已结算请求，共 **12** 次；复用保存的 receipt，owner sequence、预算和状态不发生额外推进，head／MEM 新增调用合计为 **0**。随后继续原序列。原 receipt 内的历史操作数与本次重放的新增调用数分别记录，避免把返回旧 receipt 误计为再次执行。

## 4. 实测资源口径

| 测量项 | 秒 |
|---|---:|
| 总运行墙钟 | 481.409812812 |
| 两子进程 CPU 累计 | 86.358684364 |
| 日志 I/O 计时 | 318.690588282 |
| owner 往返计时 | 313.065088694 |
| SQL 检查计时 | 21.642333079 |
| head 原生计时 | 0.156498687 |
| MEM 原生计时 | 0.764042332 |

最大 RSS 为 **34,408 KiB**，取两个 Linux 子进程各自峰值的最大值，不是它们的和。环境记录为 `Linux x86_64`、Python `3.12.16 (main, Dec  8 2026, 22:30:23) [Clang 23.1.3 ]`、NumPy `2.3.5`。

日志 I/O、owner、组件及 SQL 检查存在嵌套与重叠；JSON 已明确 `log_time_is_nested_not_additive=true`。**这些耗时不能相加，也不能据此宣称 HIA 吞吐、速度提升或完整端到端推理性能。** 总墙钟包含子进程启动和汇总开销，CPU 是两子进程累计；检查器耗时另计。本轮成本还包含逐事件日志、同步写盘和审计插桩。

## 5. 首轮 FAIL 与单点修正

原 [VERIFICATION.json](summaries/VERIFICATION.json) 状态为 `FAILED_INDEPENDENT_VERIFICATION`，失败信息为 `original frozen memory cell owns the settlement`，耗时 **0.274808213 s**。它错误地要求 `population.trainable` 是布尔值；固定原合同 `CellSpec.trainable` 为字符串 `frozen`，`PopulationPolicy.annotate()` 原样保留该字符串。

修正只替换这一处判断：

```diff
- receipt["population"]["trainable"] is False
+ receipt["population"]["trainable"] == "frozen"
```

| 文件 | SHA-256 |
|---|---|
| 原 verify.py | `70d8319f8908770430fc0b09fbbda081a178141560107dc74ed15e2542f19031` |
| verify_corrected.py | `4b070f52f9f841a1c81ab31ddb80fa891eb6481d76ec335e98d09b1f3358aaca` |
| 原失败报告 | `e8b286ee36fabff48656904055a3b7565c8343ee4df5f7cff2b04d21a0d50afa` |
| 修正后的验证报告 | `8123a29d16d743252798e5e148b76372206d266d3b74bc1439faf0f1a78a646f` |

归档中的 `run/VERIFIER_CORRECTION.json` 登记了 **1368** 个原件修正前的大小与哈希。另一次独立只读审计确认这些原件未增删、未改变字节；原 **3** 个冻结驱动文件及原失败报告保持原样。对修正前后代码的字节比较确认，只有上述一次替换，数值、动作、状态、成本及恢复检查没有变化。

修正后的 [VERIFICATION_CORRECTED.json](summaries/VERIFICATION_CORRECTED.json) 状态为 **`PASS_INDEPENDENT_NATIVE_GATE_PAIR_QUALIFICATION`**，耗时 **4.214368711 s**。两个 checker 的新增原生调用分别为 **0／0**；都没有生成新科学数据或拟合参数。producer 的原状态仍保留为 `COMPLETED_PENDING_INDEPENDENT_VERIFICATION`，最终通过记录单独保存。

## 6. 完整证据与离线复核

摘要原样复制为：[SOURCE_FREEZE.json](summaries/SOURCE_FREEZE.json)、[RUN.json](summaries/RUN.json)、[PHASE_warm.json](summaries/PHASE_warm.json)、[PHASE_cold.json](summaries/PHASE_cold.json)、[VERIFICATION.json](summaries/VERIFICATION.json)、[VERIFICATION_CORRECTED.json](summaries/VERIFICATION_CORRECTED.json)。

[evidence_v1/ARCHIVE.json](evidence_v1/ARCHIVE.json) 指定完整归档 `Hepta_Cell_Gate_Pair_Evidence_20261221_aaa23.tar.xz`：**3,338,760 bytes**，拆为 **13** 片，单片上限 **262,144 bytes（256 KiB）**；末片 **193,032 bytes**。归档 SHA-256：

```text
e60a4afc2bc6ac23aafa82613a20f3c3aa70f0944f368f5e9d910c5838a41d6e
```

`FILES.json` 列出 **1,589** 个原始文件、合计 **100,414,356 bytes**。解包目录为 `source/`、`code/`、`run/` 及 `FILES.json`：包含原固定输入、MATERIALIZATION 清单、原生库、冻结驱动、原检查器、修正检查器、全部原始帧、原 SQLite owner、两进程日志、冷重放以及 FAIL/PASS 报告。归档完整性按每片、合并归档和 `FILES.json` 三层核对。

在本目录中，可将分片还原到一个不存在的新目录：

```bash
python - <<'PYRESTORE'
from pathlib import Path
import hashlib, json, tarfile
base = Path('evidence_v1')
meta = json.loads((base / 'ARCHIVE.json').read_text())
dest = Path('review_native_pair')
dest.mkdir()
blob = bytearray()
for item in meta['parts']:
    raw = (base / item['path']).read_bytes()
    assert len(raw) == item['bytes']
    assert hashlib.sha256(raw).hexdigest() == item['sha256']
    blob.extend(raw)
assert len(blob) == meta['archive_bytes']
assert hashlib.sha256(blob).hexdigest() == meta['archive_sha256']
archive_path = dest / meta['archive_filename']
archive_path.write_bytes(blob)
with tarfile.open(archive_path, 'r:xz') as handle:
    handle.extractall(dest, filter='data')
for item in json.loads((dest / 'FILES.json').read_text())['files']:
    raw = (dest / item['path']).read_bytes()
    assert len(raw) == item['bytes']
    assert hashlib.sha256(raw).hexdigest() == item['sha256']
print(dest)
PYRESTORE
```

进入该解包目录，以独立输出名复核保存证据：

```bash
python code/verify_corrected.py --source-root source --run-root run --output NEW_REPORT.json
```

这条命令读取保存数据，不执行原生核。若另行进行新的完整原生执行，使用匹配的 Linux x86_64／Python／NumPy 环境，并要求 `NEW_RUN` 不存在：

```bash
python code/run.py --source-root source --output NEW_RUN
python code/verify_corrected.py --source-root source --run-root NEW_RUN --output NEW_RUN_REPORT.json
```

新的执行生成自身冻结清单与时序记录；当前代码目录含修正版 checker，因此新冻结哈希可以不同于原 run。原 `run/`、原报告和原冻结均保留，不能覆盖。这里提供的是后续复现命令，本报告没有执行第二次原生 run。

## 7. 完成范围与后续工作

此次通过覆盖原协议中一个固定 seed／episode、六条件和两策略的连续功能资格：真实 HIA head 输出接入原持久 pair，经原 Python／SQLite owner 结算并跨进程恢复。独立科学 seed 单位为 **1**；十二轨迹不能改称十二个独立总体实验。

生产 Rust owner 的 composite admission 与消费、七类细胞共同学习、未见任务泛化和 RSI 仍需各自的实现及独立实验。原八 seed 中 shared 保持条件与 mixed／shift 的负面科学结果继续保留；本次数值和恢复一致性不改变这些结果。后续有状态风险门控研究见 [GATE_CONTROL_RESEARCH_ZH.md](../GATE_CONTROL_RESEARCH_ZH.md)，新的收益判断必须使用独立冻结的未来评估。

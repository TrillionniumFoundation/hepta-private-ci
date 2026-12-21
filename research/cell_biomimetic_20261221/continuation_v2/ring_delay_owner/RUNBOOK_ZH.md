# 固定源码与一次性实际资格入口

当前状态：**SOURCE FROZEN / NATIVE OWNER NOT RUN**。没有重编译或重复原 2185/2048 次数值资格；9 个纯 codec/preflight 测试通过，审计钩子观察到 SQLite connect=0、动态库加载=0。源码 AST 检查覆盖 9 个新增或修改 Python 文件。完整本地检查命令与原输出在 `LOCAL_CHECKS.json`。

## 来源与文件范围

本地隔离投影：

```text
/tmp/hepta-ring-owner-8250-source-v1/workspace
```

计划运输到的独立 ROG 来源目录：

```text
/home/qian-qi/hepta-cell-8250-ring-owner-source-v1/workspace
```

本次 SOURCE_FREEZE.json SHA256：

```text
f00230d1bc23b5b8d820e722cc9d8fc5923ca94d275aa31ebec6dcb9d32d1cb8
```

冻结记录包含 112 个资格 source 输入，以及原 delay_line 的 12 个源/预检文件、原数值 freeze 和两份原实际数值 receipt。112 是本切片的文件数量，不能与旧 pair 的另一个同数量冻结清单混用。121 个原复制文件中仅独立投影的 `population.py` 和 `population_owner.py` 增加路由；另外 119 个原文件逐字节未变。原 `lifecycle.py`、旧持久 MEM/pair、原 ring 数值源全部未改。路由的完整差异见 `preparation/ROUTING.diff`。

新增 runtime 与 component 分别为 136 和 242 行，都是独立文件；没有 Rust、Cargo 或既有 owner pending 规则修改。原 pair 的 `/home/qian-qi/hepta-cell-8250-pair-source-v1/workspace` 与证据归档不作为本次写入或执行位置。

## 实际资格命令：需 root 审阅本冻结版本后执行

复用旧的 build 和 qualification 目录，只读核身份再加载原 `.so`：

```bash
/usr/bin/python3 -B \
  /home/qian-qi/hepta-cell-8250-ring-owner-source-v1/workspace/research/cell_biomimetic_20261221/continuation_v2/ring_delay_owner/run_four_phases.py \
  --build /home/qian-qi/hepta-cell-8250-delay-v1/build \
  --numeric-evidence /home/qian-qi/hepta-cell-8250-delay-v1/qualification \
  --expected-source-freeze-sha256 f00230d1bc23b5b8d820e722cc9d8fc5923ca94d275aa31ebec6dcb9d32d1cb8 \
  --output /tmp/hepta-ring-owner-8250-qualification-v1
```

建议由原 durable process 工具使用稳定 idempotency key `hepta-ring-owner-8250-four-phase-v1`；如工具状态未知，查询原 job，不换 key 或自动重跑。新的 output 必须不存在，任何意外阶段退出都会停止后续执行并保留 FAIL/日志。四阶段计划 exit 为 0/0/79/0，native 为 25/4/1/0；29 次进入 committed receipt，1 次只保留 pending proposal。预期 committed work=193、pending reservation=16。这些是待验证计划，不是已发生的结果。

本入口还会在中断后、pending-cold 打开 SQLite 前保存原 main/WAL/SHM 文件，随后执行原只读 checker。实际证据应包括 `RUN_RESULT.json`、四阶段日志、`SOURCE_*`、原数值 receipts、所有每宏记录、真实 SQLite 和关闭后 snapshots、`PENDING_*`、`CRASH_STORAGE.json` 与原 crash 文件。归档、分片与发布不得覆盖源码或旧实验。

## 独立的只读核验

在实际四阶段完成并封存证据后可运行下列命令。它不加载 HIA 库、不构造 CellOwner、不写原 DB：

```bash
/usr/bin/python3 -B \
  /home/qian-qi/hepta-cell-8250-ring-owner-source-v1/workspace/research/cell_biomimetic_20261221/continuation_v2/ring_delay_owner/check_owner_evidence.py \
  --evidence /tmp/hepta-ring-owner-8250-qualification-v1/evidence \
  --output /tmp/hepta-ring-owner-8250-qualification-v1/INDEPENDENT_CHECK_SECOND_PROCESS.json
```

只有原实际 exits、PIDs、frame/receipt/DB 对账、pending 保留和费用总账全部通过后，才能报告本研究 owner 生命周期已实际接通。该结果仍不等于 Rust owner/生产采用、学术任务增益或 RSI。

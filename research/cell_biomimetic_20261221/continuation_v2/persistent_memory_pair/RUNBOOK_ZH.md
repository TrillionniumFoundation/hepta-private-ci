# 固定输入与一次性执行入口

这是执行计划，真实 pair HIA/owner 尚未运行。`SOURCE_FREEZE.json` 固定本轮 Python、合同、协议输入及原九份数值源；`LOCAL_CHECKS.json` 只记录本地纯 codec/规划、旧路由回归和语法检查。

执行器从仓库投影根目录启动，保留 freeze 中所有相对路径与字节。复用既有 Python/NumPy/SQLite 和已资格 HIA 库，不修改 Rust、Cargo、Agentd、旧 runtime 或原 lifecycle，不再拟合学习模型。新输出全部放到新的隔离 `/tmp` 目录；重复文件/目录会拒绝。

## 1. 只读固定40个既有科学输入

```bash
python3 research/cell_biomimetic_20261221/continuation_v2/persistent_memory_pair/fair_inputs.py \
  --source /home/qian-qi/hepta-cell-8250-fair-budget-20261221-v2/run/evidence_v1 \
  --output /tmp/hepta-pair-8250-input-pin.json
```

这步读取8个原 `test_raw.npz`、32个原首序列 trace，检查4096行精确事件语义，输出 size/SHA pin 和 projected native count。原件不变，native=0、生成数据=0、fit=0。原科学目录不需要被补写最终 MANIFEST。

## 2. 四个新进程与真实原 owner

```bash
python3 research/cell_biomimetic_20261221/continuation_v2/persistent_memory_pair/run_four_phases.py \
  --build /home/qian-qi/hepta-cell-8250-mem-v2/build \
  --numeric-evidence /home/qian-qi/hepta-cell-8250-mem-v2/qualification \
  --fair-inputs /home/qian-qi/hepta-cell-8250-fair-budget-20261221-v2/run/evidence_v1 \
  --fair-pin /tmp/hepta-pair-8250-input-pin.json \
  --expected-fair-pin-sha256 ACTUAL_64_HEX_FROM_PIN_STEP \
  --output /tmp/hepta-pair-8250-owner-v1
```

将占位符替换为第一步实际输出的 `pin_sha256`。这一步真实执行 HIA＋SQLite，不能用作语法检查。固定退出序列是 `0 / 0 / 79 / 0`；任何异常都停止并保留原目录，不自动重跑。

四阶段成功后，入口自动执行纯只读 checker。它不构造 owner、不加载 `.so`，只按独立整数规范核逐事件状态、实际 SQLite intent/receipt、原科学输入及中断前四次真实返回。

## 3. 保留执行原件

保留整个新目录：`RUN_RESULT.json`、四阶段日志、`evidence/PHASE_EXITS.json`、所有阶段 JSON、原 `owner.sqlite`、各次关闭后的 SQLite snapshot、64个逐事件 JSONL 分片、源与输入 pin、`PENDING_INPUT.json`、`PENDING_NATIVE_RETURN.json` 和 checker 输出。保留失败和中断证据，不只留下 PASS 汇总。

大数据库与日志留在隔离执行目录。归档建立逐成员 size/SHA 清单，由 root 选择封存或分片；下载后的独立核验只读，不重复 native/owner。

新增验证针对两个实例、一次 owner settlement、冷启动/restore 和指定中断边界。它没有因此闭合 Rust/生产消费、学习门控、整个多细胞 agent 生命周期或 RSI。

建议分三个审阅切片提交：组件/两个最小路由/纯测试；数据 pin/fixture/合同；四阶段执行与只读 checker。实际执行之前必须统一冻结全部输入。

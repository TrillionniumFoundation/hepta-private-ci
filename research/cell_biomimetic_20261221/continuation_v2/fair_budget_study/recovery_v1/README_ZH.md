# 保存数据恢复：原进程失败与独立恢复通过分开记录

## 1. 真实故障及处理边界

2026-12-21 的 v2 主实验在 ROG CPU 单次执行。八 seed、十个 base 候选、80 次拟合、全部 12800 行指标，以及四个聚合 CSV 已经写出；随后 `run_fair_budget.py` 的尾部主候选筛选失败。

冻结协议把 `primary_candidate` 写成 `pred6_mem2; fixed 8 numeric slots, with reduced PRED basis and explicit metadata/costs`。代码将这段描述当成 `model` 的精确 ID，得到空集，随后 max 抛出 ValueError。这里没有根据结果选择候选：候选表、正文和配对列表都已指定唯一 `pred6_mem2`。

原 v2 源码与失败包保持不变。原 capsule 状态仍是 FAILED_OR_INCOMPLETE、returncode=1；本目录的 PASS 只属于**保存数据恢复与独立校验**。原失败归档 SHA256 为 `d9ba9e25e777936ed83de257bed0bd5e7209d153e2c8a8dd4ba14a8771d08394`，20,798,214 B，保留在 ROG，不能把超过 Git blob gate 的整包直接加入 Git。

恢复没有生成新随机数据、没有重新拟合、没有换 W、没有修改原始文件，也没有 native 调用。252 个原始数据文件共 23,541,055 B，在恢复前后全部 SHA 一致；原源码目录也逐文件核验未变。

## 2. 已完成的实际核验

ROG 恢复 job 为 `1a2993bf93f-d253-4358`，工具权威状态 succeeded、exit_code=0、输出完整持久化；这是新的只读处理任务，没有重复派发原训练或原 Colab coupling job。

原封不动的 v2 `verify_fair_budget.py` 在新的 evidence view 上验证了 3,612,672 个特征标量、215,040 个标签、3,760 个 ridge normal-equation 坐标、12,800 行指标、43,200 个成本字段与 4,096 个保存 MEM trace 事件。最大独立特征差为 2.22e-16。800 个保存 MEM 检查点与标签完全一致，pred8_mem2 前八 fast 坐标与 pred8 完全一致。

恢复 wall 为 4.996 秒；`recovery_cpu_ns` 来自恢复父进程的 process_time，不含两个 subprocess 的 CPU，因此不能当整条恢复流程 CPU。原主进程没有写出 wall/CPU/RSS，仍为 unknown。主任务提供的 2.6335 秒仅是原失败 outer capsule 墙钟，不能变成主科学程序 CPU、RSS 或恢复时间。

## 3. 结果与不能关闭的缺口

主候选 pred6_mem2 的 256 个逐 seed、逐长时程首/最新 cue 指标全部低于冻结的 1e-4 门槛，最大 9.2158e-7。all_long 首 cue 平均从 pred8 的 15.5306 降到 3.7535e-7；最新 cue 从 10.1753 降到 4.5617e-8。擦除两个寄存坐标后，同一已冻结读出头的两项误差回到约 0.9934/0.9963，支持实际使用了 MEM。

代价也明确：同为八数值槽，pred6_mem2 的低通 NMSE 从 0.007944 升至 0.009203，八 seed 全部变差，平均增加 0.001259。振荡平均 0.007829、延迟 1.752709；后者仍很差，普通 history 的延迟约 1.1e-8。diag6_mem2 的低通为 3.5195e-5，但振荡为 0.2334。没有一个基底同时赢得全部目标；不能用 MEM 通过掩盖 PRED 的延迟失败。

十槽 pred8_mem2 的 fast 状态虽未改变，联合读出也并非自动保持原动态风险。预先冻结的 routed 控制保留原 pred8 的动态头并直接读取 MEM，两项 cue 为零误差，动态结果保持原值；它是已知字段语义的固定路由，不是学得门控或路由。

完整正负结果见 [RESULT_ZH.md](products/analysis/RESULT_ZH.md)，预算见 [BUDGET_SUMMARY.csv](products/analysis/BUDGET_SUMMARY.csv) 和 [ACTUAL_OPERATION_TOTALS.json](products/analysis/ACTUAL_OPERATION_TOTALS.json)。[独立校验](products/metadata/INDEPENDENT_CHECK.json)与[恢复状态](products/RECOVERY_RESULT.json)各自保留原进程失败标记。

## 4. 原始证据和恢复元数据的布局

ROG 目录为 `/home/qian-qi/hepta-cell-8250-fair-budget-20261221-v2/`：

- `run/source`：原 v2 冻结来源，保持不变。
- `run/evidence_v1`：252 个原始科学数据文件，提交时只保留这一份。
- `run/CAPSULE_RESULT.json`、`stage_0.stdout.txt`、`stage_0.stderr.txt`：原失败回执和日志。
- `recovery_v1/products/metadata`：另外写出的决策、MEM 检查、恢复来源、RESULT、PROTOCOL_USED、SOURCE_FREEZE_USED、合并 MANIFEST 与独立校验。
- `recovery_v1/products/analysis`：只消费保存数据的分析报告与预算总账。
- `recovery_v1/products/view`：只用于核验的绝对 symlink 视图，**不要提交这些主机绝对 symlink**。

完整原始文件留 ROG，由主任务在 ROG Git 工作树中复制/提交，避免把约 20 MB 归档逐块拉到容量紧张的本地盘。各科学文件均低于冻结的 480000 B；完整 tar.gz 仅作保留失败包。

取得原始 raw 与 recovered metadata 后，用下列命令构造临时视图，并使用未改的冻结 verifier 再检查。路径是参数，需替换成实际克隆布局；验证报告必须用新文件名，避免覆盖原校验。

```bash
python -B make_evidence_view.py --raw /path/to/original/evidence_v1 --metadata /path/to/recovered/metadata --destination /tmp/hepta-fair-budget-review
python -B ../verify_fair_budget.py --evidence /tmp/hepta-fair-budget-review --expected-freeze-sha256 361b718992128f3d90cf4fdfca97b7faafe66bc6e8898fabc5d00855d72916bd --report /tmp/hepta-fair-budget-review-check.json
```

## 5. 未来执行的最小 schema 修复

[future_schema_fix.patch](future_schema_fix/future_schema_fix.patch) 只供新的独立版本采用，不覆盖保留的 v2。它将 `primary_candidate_id="pred6_mem2"` 与描述分开，并在创建输出目录、生成数据之前检查精确 ID、非空/无重复候选表、非空对照列表及其合法引用。

[SCHEMA_GUARD_RESULT.json](future_schema_fix/SCHEMA_GUARD_RESULT.json) 验证合法协议通过，并拒绝原错误“把描述当 ID”、缺失/未知 ID、空/重复候选、空/未知/畸形对照，共八种反例。检查直接从拟议补丁源码 AST 提取 guard，不导入训练程序，不拟合。原 v2 的种子、数据划分、候选、目标、超参数、权重与指标均未修改；未来新版本仍需自己的新冻结身份，不能继承 v2 为它背书。

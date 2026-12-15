# v2：适配云时长上限的执行拆分

第一版科学方案和源码已在 `b18a92df4cfe73b6f84b3d4ebf7bc61ab3347e51` 远端预提交。随后 Colab 的 plan 阶段以 `COLAB_PROFILE_WALL_LIMIT_EXCEEDED` 拒绝了 3600 秒请求；没有进入 execute，也没有正式选择或审核数据。这次修改只解决单任务时长上限，不修改 `model.py`、候选程序、种子公式、代数、训练/选择段数、12 个条件、随机分派、512 段分母或 220 项误报预算。

## 选择按条件拆分

`--conditions` 接受明确、非空、无重复的登记条件子集。内部总是按原登记顺序执行，不接受任意名称；不能同时使用 `--include-lesions`。每个条件的根种子、训练种子、选择种子和变异种子都不含批次号，批次改变不改变随机输入。

建议每批两个条件，共六批：

| 批次 | 条件 |
|---|---|
| 00 | adaptive、fixed_author |
| 01 | direct_search、fixed_dictionary |
| 02 | handwritten、no_perception |
| 03 | no_memory、no_specialist |
| 04 | no_differentiation、no_author |
| 05 | no_margin、no_learning |

每批都执行相同的十段根预训练。产物记录 `condition_subset`、`seed_namespace`、`root_snapshot_digest` 和本批实际 `physical_root_cost`；每个学习条件也记录其费用中已包含的 `root_cost_included`。手写策略自身仍不训练。

两个学习条件的一批物理 episode 上限是 10+2×4×4×24=778，CartPole 最多 389000 个环境步，MountainCar 最多 155600 步。开发全包实测 31031 个计费环境步约 6.76 秒；按约三倍裕量估算两任务批次约 255/102 秒。这是估计，不是执行时长保证。控制器应按已验证的 provider profile 设定合法 timeout；若实测仍过限，可用同样显式接口改为每批一个条件，记录额外根执行，不改变算法和总审核样本。

两个示例：

`python payload.py jobs/cartpole-rep0-b00.py --phase selection --profile registered --task CartPole-v1 --replicate 0 --conditions adaptive fixed_author --artifact result.json`

`python payload.py jobs/mountaincar-rep0-b00.py --phase selection --profile registered --task MountainCar-v0 --replicate 0 --conditions adaptive fixed_author --artifact result.json`

收集同任务/replicate 的六份文件后，使用 `python merge.py selection batch00.json batch01.json batch02.json batch03.json batch04.json batch05.json --output selection.json`。重组器检查完整十二条件、无重复、共同根摘要、相同数值版本和完整工作流源码摘要，并重新核验每个快照。缺一个条件就不能封存为完整选择结果，不允许把缺失条件替换为另一条件。

物理重复根不能假装不存在。六批比整包多执行五次根预训练；跨八个任务/replicate，最坏增加 140000 个环境步，选择总上限变为 11995200 步。重组结果给出 `physical_root_cost` 的全部实际总和与 `execution_overhead.repeated_root_cost`，研究总费按“各条件费用减去各自包含的根，再加全部物理根”计算。按模型比较时的原预算上限不变；云调度带来的重复成本另列，不能通过去重日志抹掉它。

## 审核按原计划区间拆分

八份完整选择结果仍须全部远端封存，之后才生成和封存一次新随机计划。v2 没有在分批时生成新的 coin 或 seed。

审核支持 `--trial-start START --trial-stop STOP`，使用原计划数组的左闭右开区间。它先验证完整原计划，包括全部条件、512 段计数和交错顺序，再执行这一个区间。验证计划和快照后、第一段前写出同 execution 的空 checkpoint，此后每 64 条写入一次 partial 产物；每次先写同目录临时文件再原子替换；产物带原选择与随机计划摘要、区间、原计划总数和实际完成记录。某一批 `complete=true` 只表示该区间完成，不意味着整个审核完成。

例如，在同一封存计划下，第一批用 `--trial-start 0 --trial-stop 256`，第二批用 `--trial-start 256 --trial-stop 512`。每份原计划共有 5632 个 trial，256 为一批时共 22 批；这是执行分区，不是新的统计样本划分。每批 CartPole 最多 128000 步，按上述三倍裕量估计约 84 秒。

使用 `python merge.py audit part00.json part01.json ... --plan audit-plan.json --output audit.json` 合并。重组器验证每条回执的 trial 位置、coin、seed、比较条件和摘要。每个进程创建一个独立 `execution_id`；同一次物理执行的多个 checkpoint 只取最长一致前缀，不重复记费。不同物理执行可以声明重叠区间；如果报告了同一 trial，其稳定字段（排除计时）必须完全一致，统计只保留一份。所有物理重跑的已报操作费全部计入。

例如原批 [0,1024) 超时只落盘 [0,64)，保留它，再运行 [64,1024)。这不会重抽 coin 或 seed；此前未报尾段的真实消耗未知，费用下界为已报各 attempt 之和，上界再加各未报尾段数量乘原单 episode 计数上界。产物明确给出 `physical_cost_lower`、`physical_cost_upper`、`physical_executions` 和未知尾段数。不能把每次重跑的输出当成新独立样本。

缺失逻辑 trial 仍在原计划中，输出 `complete=false` 和 `missing_planned_trials`；credit 模块继续按原 512 段分母保守计分。逻辑 trial 全部补齐时可以 `complete=true`，但物理费区间仍可能未收窄，不能把逻辑完成误称成本已完全查清。不得对表现差的段另换种子或把已完成段数改成新的总样本数。此恢复方式依赖本轮环境与学习器可从封存快照/种子重复计算，不能直接迁移到具有未确认外部效果的真实动作。

220 项统计保持为一次逻辑完整 episode 的基础净效用差，单次价格上界不偷偷扩成多次重试。重跑、失败尾段及重复根作为研究和执行附加成本单列；即使基础净效用通过，也不能直接宣称部署总净收益或已经回本。费用汇总与条件回本公式必须同时列出额外开销区间及未来分布不变的假设。

## 等价性与版本绑定

`python batch_verify.py` 运行同一开发数据上的完整十二条件，再独立重跑六个两条件子集。十二个最终快照和 110 条逐代选择记录必须精确相同，时间字段除外；开发根实际额外执行五次，共 215 个环境步。这是资源拆分的真实等价性检查，不是把输出文件复制六遍。

同一检查还对照 v1 保存的五个条件快照和选择记录，确认适配没有改变原算法结果。审核合并检查使用明确标记的人工回执夹具，不产生任何正式审核奖励；它检查乱序批次恢复、保留原分母、缺失计分，以及合并同执行 checkpoint、重跑只记一次逻辑样本但计全部物理费，以及拒绝不一致重放或篡改 coin/seed。完整结果在 `batch_checks.json`。

`sources` 现在绑定 `model.py`、`experiment.py`、`prepare_audit.py`、`payload.py` 和 `merge.py`，包括执行适配器本身。v2 产物不能与 v1 产物混合。旧的整包 payload 可从原预提交恢复；当前 `jobs/` 使用带批次号的文件名，以免误提交已知超过时长上限的旧执行方式。

控制器还必须保留所有真实启动 job 的台账。进程在首 checkpoint 之前失败、或产物完全无法取回时，不能从文件集合中把该物理执行删去；按其预先声明区间及单段上界单独列费用区间。当前目录只对能取得的回执做精确重组，不能仅凭下载文件声称所有物理费已查清。

# Pocket4 原只读请求对账与独立评估证据补充

日期：2026-12-18。本补充回收已有作业的保存输出，并用普通只读文件接口核对当前候选的评估登记；新增远端 launch、模型 forward、参数编辑和交易均为 0。

## 1. 原 inventory 的完整输出已经取回

原会话 `dpty-1c980c854e4823742963e2f896802e7bdaca9ddb7aa9e14b59cc6abb32108da5` 的实际终态为 exit 0、output_complete=true。使用工具返回的原 archive_path，经版本固定的 9 段读取恢复全部 572,600 字节，每块和整文件 SHA 均已核验。

原始时间为 2026-12-18 08:38:57.997513 UTC（纽约 03:38:57）。全文件 SHA256：

`38c9164f85d1565bbb892aff48bc29862a963afb1b3b3b70d7405e675bbbd05c`

**内容本身是不完整的有界目录调查。** 原程序达到 2,500-entry 上限，返回 complete_within_declared_depth=false、errors=[]；2,489 项为目录，仅 11 项为普通文件。第一个 resident state root 记有 candidates 117 项、control 13 项、evaluation 120 项、input 2,249 项、seed.json 1 项；第二个上层 root 尚未遍历。上述分类包含目录本身，不能直接改写成训练 job 数、独立样本数或模型数。

这闭合了“原输出没有成功取回”的问题，没有闭合“全设备是否存在独立评估集”的问题。大量 input 子目录及受截断的深层文件仍不能被解释为已完成评估的样本。

## 2. 原 SQLite metadata 请求仍没有可取回的终态

原会话 `dpty-9fed65d7a502006a7febed38c224cc096741b16c532549e7e393b0d2b5b5a462` 最初启动为 unknown。最新按同一 ID 只读查询返回：

`ValueError: unknown terminal identity`

没有更换 ID/key 或重新 launch。这个当前 daemon 的查找结果不能证明原命令一定执行过，也不能填为 SQLite 查询得到零行。保存了原请求、原 unknown 启动、历次读取错误和这次实际查找结果。

原 inventory 观察到 scheduler.sqlite 及非空 WAL/SHM。没有把单独复制的主数据库文件当成一致 SQLite 快照；也没有为了补输出启动新查询程序。

## 3. 当前候选的实际评估目录已独立核对

对已观察到的当前 job 目录进行深度 1 的只读列表，返回唯一文件 `no-forward-trial.json`。通过完整 UTF-8 文件读取取得原 8,567 字节，SHA256：

`a99f5fd676bb3b686d856de926e699dcd5a3b75ea71c692b1f6c97db5bbfcffe`

文件明确绑定：

- job `c216bbf84a164b52050b719f352e5c5e4f4feab18de2015af1cfd1ed00aab286`；
- candidate manifest `4e394fc98e2cce78629ca38f024b403f9fbcf236f5c521167a1dd6861e0ca6a9`；
- 当前 adapter `94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0`；
- state=NO_FORWARD_TRIAL，trial_allocated=false，performance_assessment=false；
- reason=NO_CONTINUOUS_OPEN_WINDOW_FITS；
- PRICE training_rows=32，same-calibration comparator additional_independent_rows=0，future_value_proven=false。

**这是今天读回的历史登记，不能写成今天刚发生的市场或日历判定。** 文件 checked_at_ms=1793879520349，即 2026-11-05 11:52:00.349 UTC；其 candidate validation window 也是该历史窗口。新读取证明该已绑定候选当前所见评估目录仍只有这一份未分配 trial 的登记，没有观察到同目录的 plan/prediction/outcome 试验产物。

由此可以确认：这份当前候选登记不是独立的质量通过或失败，没有产生可直接用于严格编辑对照的评估证据。该结论仍不排除其他历史目录存在待核验数据；需要行级暴露台账、时间/目标成熟绑定和真实表示合同，才能认定它们可作本轮独立对照。

## 4. 设计 161 恢复的独立保存情况

在 workspace 重连前，原 501 个输入、483 个 world 文件及 index/manifest/old33 equivalence 已逐文件匹配后期 master SHA；总计曾恢复 801/2490 个科学目录文件，Actor/solver/DP 均为 0。后续 /tmp 被清空，**这些数值是已完成恢复的历史核验结果，不表示该 /tmp 目录目前仍存在**。没有重复整套本地恢复。

相应 workspace receipts 保留，本包附带其原件。原先读取成功的 8 个缺失 UTF-8 源文件也已从 functions store 保存到 workspace，并逐字匹配同一后期 manifest；没有 import 或执行。剩余的真实保存数据缺口为 161 个 migration 文件，以及 BP4 replay 的 160 个 NPZ、120 个 values 文件和 1 个其他记录。独立旧 H49、旧 P/R q 不能改名为原 target-platform migration；其原因见另附静态预算说明。

由 root 串行保存本包到 Library 并发布选定 UTF-8 载荷。完整 inventory 与传输 base64 保留在私有归档，不需要进入 Git。


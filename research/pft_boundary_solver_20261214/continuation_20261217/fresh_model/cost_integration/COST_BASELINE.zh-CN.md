# 原拟合与 Newton 训练的独立成本基线

原 B 九候选搜索成本完整保留为 **701.2246339134872 秒**，D 为 **27.204157505882904 秒**，共享特征、统计和序列化合计 **19.604227519826964 秒**。N 九候选训练为 **3.754110587295145 秒**；它没有包括原特征获取、后续真实 head 校准、最终推理或全部运行开销，不能当作端到端训练时间。

本轮只读本地恢复原件，核对 SHA、候选合计和计时包含关系。没有载入模型或缓存、运行测试、发远端作业或修改 Git。后续阶段在本快照中仍待真实回执。

## 主要计时与包含关系

| 项目 | 秒 | 处理方式 |
|---|---:|---|
| 原 B 九候选搜索 | 701.224633913 | 已包含于 `old_worker` |
| 原 D 九候选搜索 | 27.204157506 | 已包含于 `old_worker` |
| 原共享成本（仅计一次） | 19.604227520 | 已包含于 `old_worker` |
| 原载入与内部资格计时 | 0.220134061 | 已包含于 `old_worker` |
| 原数值控制实验 | 2.537093155 | 已包含于 `old_worker` |
| 原 worker 未单列余量 | 3.615119922 | 已包含于 `old_worker` |
| 原 fit 内部 worker | 754.405366077 | 已包含于 `old_child` |
| 原 fit 外层墙钟 | 756.572633423 | 独立窗口；范围见下文 |
| 原 selection 审计内部 | 4.681341085 | 已包含于 `old_audit_wrapper` |
| 原 selection 审计包装计时 | 4.833970246 | 独立窗口；范围见下文 |
| N 九候选训练 | 3.754110587 | 已包含于 `N_worker` |
| N 缓存重构与 parent oracle | 0.922233159 | 已包含于 `N_worker` |
| N worker 未单列余量 | 2.167811849 | 已包含于 `N_worker` |
| N 训练内部 worker | 6.844155595 | 已包含于 `N_child` |
| N 训练子进程墙钟 | 7.655841813 | 独立窗口；范围见下文 |
| N 独立训练审计窗口 | 0.708315356 | 独立窗口；范围见下文 |
| N 16 项资格内部套件 | 0.382827978 | 独立窗口；范围见下文 |

B 含共享归属视图为 720.8288614333142 秒，D 为 46.80838502570987 秒。二者都含同一笔 19.604227519826964 秒，因此不能直接相加。原 fit 外层 756.572633423144 秒已经包含整个 fit worker，不再叠加其 B、D、共享、模型载入或控制成本。

原 `load_hash_qualification_seconds` 计时在模型和 config 文件 SHA 检查之后开始；0.2201340610627085 秒不能解释为全部哈希开销。候选 JSON 写入及其 SHA 发生在候选总计时结束之后，仍包含于完整 worker/子进程。无法拆分的差额保留为未单列余量，不自行归因为传输或哈希。

N receipt 的 7.655841812957078 秒涵盖子进程启动、import、训练、报告和封存；wrapper 先决检查、部署、传输另列。N 独立审计的 0.708315356168896 秒从 NumPy import 前到读取、重算与最终 pin 核对；进程启动和输出序列化仍在该窗口外。

## 全部候选与失败成本

| 方法 | 候选 | 收敛 | 校准合格 | 候选合计 / 秒 | 拟合 / 秒 | 校准 / 秒 |
|---|---:|---:|---:|---:|---:|---:|
| B | 9 | 0 | 0 | 701.224633913 | 674.082370942 | 23.965958121 |
| D | 9 | 9 | 6 | 27.204157506 | 0.024495056 | 24.772469430 |
| N | 9 | 9 | 尚未校准 | 3.754110587 | 3.233116898 | 待回执 |

原 B 九项没有通过原梯度收敛门，选择回退到 parent，全部失败搜索时间保留。D 选中 `D_rho1e-06_beta16`。N 九项训练收敛并不自动证明校准合格、FP32 安装后同等收敛或最终质量；第一候选的 1.2355445912107825 秒也完整保留。每候选执行顺序、来源 SHA、组件耗时见 [CANDIDATE_COSTS.csv](CANDIDATE_COSTS.csv)。

## Oracle、token 与其他资源

原 B 拟合 objective evaluation 为 19818 次，加 postfit 18 次，共 19836 次。N 核心类别为 objective/gradient 50、HVP 85、directional projection 32、line difference 32，合计 199；加原 CE 训练 postcheck 9 为 208。独立候选审计另加 9，为 217 次已发生候选工作。未来安装保留的 9 次只是预算；独立审计共享 parent 1 次另列。不同类别单次代价不同，19836 与 226 不能当作等成本调用次数比。

原训练和校准科学 backbone token visits 为 **376832**，原 loader 合成资格探针另为 **32**。N 训练与独立审计新增前向为 0，复用已付费的原训练缓存。后续阶段的真实 token、失败 attempted 计数和 loader 探针待回执补齐。CPU user/system 秒与墙钟分别报告；各阶段 RSS 峰值不相加。

## 已覆盖窗口与尚缺范围

只取不重复记账的原 fit 外层、原 selection 审计包装、N 训练子进程、N 独立审计内部四个窗口，合计 **769.770760838175 秒**。这只是已覆盖窗口之和，不是整个项目 elapsed wall 或完整端到端成本。N 16 项资格内部套件 **0.382827978116 秒**另列；其进程外开销尚未知。

| 待补阶段 | 当前值 | 所需证据 |
|---|---|---|
| `Newton_calibration` | 未知，JSON 为 null | NEWTON_SELECTION_FROZEN or failure + wrapper receipt; all 9 candidate costs; attempted/completed head rows and loader work |
| `original_four_arm_final` | 未知，JSON 为 null | FINAL_RESULTS + per-example SHA + wrapper; 4 arm counts and actual generation tokens |
| `Newton_two_arm_final` | 未知，JSON 为 null | NEWTON_FINAL_RESULTS or failure + per-example SHA + old result SHA + wrapper; completed and attempted work; parent/cross-arm gates |
| `wrapper_hashing_and_transfer` | 未知，JSON 为 null | pre/post hashing scopes and overall wrapper; measured deployment/archive/readback if available; no inference from RPC wait |
| `earlier_setup_preparation_research` | 未知，JSON 为 null | actual separate records before a project end-to-end claim |
| `Newton_audit_startup_and_serialization` | 未知，JSON 为 null | outer receipt if available, no rerun |
| `qualification_process_overhead` | 未知，JSON 为 null | outer receipt if available, no rerun |

新 calibration、原四臂和新两臂最终评估会复制历史成本；复制值只作溯源，不算新工作。新阶段须按 wrapper 总窗口、pre/post 哈希、内部 worker、逐臂/逐候选、completed/attempted 对账。归档字节不是传输秒；状态轮询等待不是进程墙钟。失败时保留耗时和尝试计数，未知部分保持 null。

## 来源与复算

[COST_BASELINE.json](COST_BASELINE.json) 保存每指标源文件完整 SHA、字节、JSON pointer / 计算式、包含关系和对账结果。[COST_BASELINE.csv](COST_BASELINE.csv) 是完整指标表；[PENDING_STAGE_LEDGER.json](PENDING_STAGE_LEDGER.json) 列出尚未覆盖阶段。主要来源：

| 原件 | SHA256 |
|---|---|
| [pft-original-fit-recovery/original_fit/SELECTION_FROZEN.json](../pft-original-fit-recovery/original_fit/SELECTION_FROZEN.json) | `b903770e3d9222eb1700563d1f2c2380af3c85a6741f57f65997953ee6cf7ad8` |
| [pft-original-fit-recovery/audit/SELECTION_INDEPENDENT_AUDIT.json](../pft-original-fit-recovery/audit/SELECTION_INDEPENDENT_AUDIT.json) | `c581e783745f207d29c3d5dc966894c16d65acb7eec6f614a04614726e8e6007` |
| [pft-cost-baselines/original_fit_recovery/AUDIT_EXECUTION_RECEIPT.json](../pft-cost-baselines/original_fit_recovery/AUDIT_EXECUTION_RECEIPT.json) | `4b4ec37146db22a622deb87de516e754496f95604cc6aa7c2d3e38812c672af3` |
| [pft-cost-baselines/ORIGINAL_FIT_STDOUT_COMPLETE.jsonl](../pft-cost-baselines/ORIGINAL_FIT_STDOUT_COMPLETE.jsonl) | `de3ef98171f81060ec83e8592d5c8e89658fe9960143ed1a626984227ece49c8` |
| [pft-newton-target/NEWTON_TRAINING_FROZEN.json](../pft-newton-target/NEWTON_TRAINING_FROZEN.json) | `72fd3223a840b26ee5c46737a07a1a0b5f37ec712214cd2f2451eabed9eca774` |
| [pft-newton-target/EXECUTION_RECEIPT.json](../pft-newton-target/EXECUTION_RECEIPT.json) | `acb166e7365239194c2caf38ae295f62cfb71b738ab7db2012ec1a9a527f89f8` |
| [pft-newton-target/NEWTON_TRAINING_INDEPENDENT_AUDIT.json](../pft-newton-target/NEWTON_TRAINING_INDEPENDENT_AUDIT.json) | `d76227f97755da4fce98d9a3765b5f61f91da284a65066360522977157ffccc3` |
| [pft-newton-target/QUALIFICATION.json](../pft-newton-target/QUALIFICATION.json) | `2a437f88bf17527f9c88762c9966121495d6157c211bf22721a431df760d5b21` |

本地运行 `python build_cost_baseline.py` 可重复生成这份历史快照。脚本只读 JSON/JSONL 和计时范围源码字节，不执行被读源码。候选 NPZ 本轮没有载入；其物理字节核对引用已完成的独立审计，不把 metadata 对账写成新模型验证。

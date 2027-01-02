# HCSN 当前入口公共源审计说明（2027-01-02）

本件固定本次入口维护的依据；持续状态以 [README](README_ZH.md) 和 [机器台账](BLOCKER_REGISTRY_20270101.json) 为准，人读 [blocker 摘要](BLOCKER_REGISTRY_20270101_ZH.md)同步。四份总入口前像来自 main `f77277696007462888bb1880ec41c938d67c3683`，与已有保存快照逐字相同。历史科学结果始终绑定各自实际受测源，不重新记到该 main。

## 覆盖与限制

保留的公开主仓分区以 `27944c924debe7f03289d15b506e1bbffbb9ceaf` 为基线：tools 树 6,173 个条目、HCSN/cell research 分区 5,329 个条目，合计 1,308 个 Git tree 身份重算匹配。tools/hcsn 有 217 个顶层模块；旧 207 模块清单所选 205 份进度源的 blob 全部连续。新增模块、变化目录和选定来源已逐项区分，元数据覆盖不等于 217 模块的全部证明、源码或应用已语义验收。

跨仓和分支索引只能证明所见仓库、refs 与路径的覆盖，不构成全仓语义闭合。本件不发布私有仓内容、执行主机身份或私有输入闭包。先前全仓临时 tree 分片部分丢失；当前可复核保留范围是上述分区及固定来源，不能把曾观测的全局路径总数冒充完整归档。

## 当前状态校正

| 子范围 | 当前证据 | 必须保留的边界 |
| --- | --- | --- |
| 连续单 Cell 包络 V4 | [原审阅](../../tools/hcsn/stateful_linear_operator_20261231_r19/fixed_budget_feedback_20270101/bounded_actuator_20270101/continuous_enclosure_20270102/v4_b691c3bc/runs/github_v4/RESULT_REVIEW_ZH.md)：2,584 单元、34 层，风险 [0.2766203919635275,0.3243182328966097]，通过固定 .35 门 | 固定单 Cell、全观测、单事件；同风险 Newton 微小收益未分辨。原 [V2 宽界](../../tools/hcsn/stateful_linear_operator_20261231_r19/fixed_budget_feedback_20270101/bounded_actuator_20270101/continuous_enclosure_20270102/RUN_ZH.md)继续保留 |
| 森林整数预算，本地面板 V5 | [规范入口](../../tools/hcsn/stateful_linear_operator_20261231_r19/forest_budget_20270102/README_ZH.md)与 [原 SUMMARY](../../tools/hcsn/stateful_linear_operator_20261231_r19/forest_budget_20270102/runs/local_v5/SUMMARY.json)：32 小案例、16/64/128 Cell 三路径、16 拒绝、3 根拟合、5 计时对，2,110 断言通过 | 独立 pocket4 同面板与 102 项完整原件读回已通过；GitHub 新 run 的单次观测仍为排队；V4 原 1,977 项有限通过及后续发现的极小 dual 中间下溢均保留；非连续多 Cell 风险、原生/设备或真实任务收益 |
| causal belief | [独立审阅](../../tools/hcsn/causal_belief_readout_20270101/runs/github_v1/review/INDEPENDENT_REVIEW_ZH.md)：旧 637→643、新 153→156，零观察回退，4,602 保存数组检查 | 新 192 是 96 镜像 seed 对且已暴露；同信息纯 Bayes 事后 172/192 及 markov 50→48 必须按原目标/保持合同比较 |
| F2 独立 V2 研究链 | [实际资格](../cell_system_review_20261231/composite_real_v2_binding_r0/F2_REAL_V2_QUALIFICATION_ZH.md)：三 producer 阶段、18 原件绑定、三个冷进程和采用/重试/回滚 | 复用原 12,000 历史、72,000 概率标量差 0；新增独立样本、训练、HIA/native 均为 0，不能覆盖 F1 或生产采用 |

森林 V5 的活动源码 SHA256：`budget_messages.py` 仍为 `8816306fbc60bb81ebe223bc8bfe9f1daa6984af18a9612defff1d8e2756068a`，`forest_budget_feedback.py` 更新为 `8a4b7079a7075e6a89c6da577c862827231e41d4b23bb13781c634f06e2300c9`。本地 V5 SUMMARY 的 SHA256 为 `b186b9c1599ca7f624c4386fb6c2a5f99e5599fe8a0f46fc6207791c62406aa0`。通常容差 `2e-10` 类别中的最大 scaled 误差为 `4.740999259844614e-15`；含边界逼近类别的全部记录最大误差为 `8.425351004498976e-7`，相应边界容差为 `5e-6`；候选评价 69、旧枚举 41、独立枚举 32、独立路径 transfer 3。原 V4 SUMMARY 的 SHA256 `8dc12b6e87c37eec0e50f9ef9db33f942f0e43304ae973567287b9172d1a499b` 及其 1,977 项通过不变。断言、计时及重放不计为独立任务样本。

针对性独立 430 位审阅在 V4 正常 fee=.2 的原面板之外发现极小 dual 导致中间下溢；V5 修复后扩大到上述 32 小案例和 16 拒绝。原实现 `f7727769`、资格 `173981a`、理论 `fd2c02fd`、V4 原结果 `239b202a` 的发布身份保留。旧 GitHub run `53278052494` 绑定 `173981a`，在本次更新接收的观测中已排队超过 10 分钟且没有产物；不能当作 V5 新源码资格。新冻结需独立 run 确认，历史 UNKNOWN 和排队状态均不改写为完成。

## 固定原文身份

| 公开路径 | 读取提交 | Git blob |
| --- | --- | --- |
| 连续 V4 `RESULT_REVIEW_ZH.md`（上表链接） | `27944c924debe7f03289d15b506e1bbffbb9ceaf` | `c3f7ffa24ce3c1a30de019577168ffd05f91e8ea` |
| causal belief `INDEPENDENT_REVIEW_ZH.md`（上表链接） | `27944c924debe7f03289d15b506e1bbffbb9ceaf` | `8893b2c87f6e2c3cabeb1c310f7238c8d2462939` |
| F2 `F2_REAL_V2_QUALIFICATION_ZH.md`（上表链接） | `5be885e8dd2ab7aa4e1e90c202dc28e2cdf5badb` | `5e550d9f96246061597c8b54567d2e0f876ce8e5` |
| [共同核原 Colab 结果](../../tools/hcsn/stateful_linear_operator_20261231_r19/common_core_compatibility_20270101/RUN_ZH.md) | `27944c924debe7f03289d15b506e1bbffbb9ceaf` | `3a5fd4c6f1887ce0ff127a3c3d6256fe4cfa50bb` |

上述公共科学来源仅作入口整合，没有重复科学求解。森林本地新实验按本身原件单列，不与共同核原四面板 56,989 检查相加。

## 去重与 FBSDE 决策边界

entropy_control、coupled_entropy_control、rate_edit 与小图 fixed_budget_feedback 已存在；普通树控制在共同核冻结归档中有原执行依据。森林整数资源消息是明确的新控制求值范围，继续复用原物理核和依赖，不是首次引入熵控制，也不能证明必须整体替换 HCSN。

本次归并当前导航、来源和后继关系，保留 35 个原工作包及原失败/UNKNOWN，新增 4 个有限范围；没有删除冻结文件、替换 wire/profile 或批量整枝覆盖。234 组非空同 blob 涉及 12,034,659 逻辑额外字节，Git 已复用内容对象，不能声明等额物理空间回收。具体整理规则见 [整合记录](CONSOLIDATION_ZH.md)。

原双字消费者全事件失败、终端投影新 192 的 150→148 失败、B6 五库失败、历史云 UNKNOWN、缺失原件和未确认释放均保留。当前仍不声明所有 blocker、所有证明语义审计或持续 20 小时工作已完成。

当前森林 V5 源已发布于 [a543b6bc](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/a543b6bc613d00a302ebdaf8d91d63e56b502595)，2,110 项原结果与独立下溢复核已发布于 [18e2911c](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/18e2911c183741c4e47b5ee1a1d3a1f06731defe)。9 份冻结依赖的远端 Git blob 与本地冻结内容全部一致；源码发布与独立运行资格分别登记。

## 后补固定文本与执行范围

固定 18e2911c 的[新增十模块补审](audit_increment_20270102/HCSN_New_Module_Semantic_Review_20270102_ZH.md)完成 53 份全文、1 份完整差分、1 份当前总表相关节、1 份历史标题扫描；56 个文本 blob 重算一致、18 个声明 pin 一致。它补齐本批新增模块的明确阅读范围，不把全部 217 模块升级为全依赖/证明验收。ACT R3 与 retention native 的有限通过已经纳入后续衔接，原失败继续按身份保留。

同一 V5 冻结输入在独立 pocket4 完成 2,110 项断言；本地 Python 3.12.16、远端 3.12.14，NumPy 2.3.5 / SciPy 1.17.0 / mpmath 1.3.0 一致。9 项冻结文件及完整 10 文件输入包前后不变；102 项读回核验无失败。详细来源见[公开资格](../hcsn_fbsde_review_20261231/forest_budget_20270102/remote_readback/PUBLIC_QUALIFICATION_V5_ZH.md)。

## 最终理论补充与本任务资源关闭

两条件环境的共同根风险对偶已在[观察准入第 9 节](../hcsn_fbsde_review_20261231/forest_budget_20270102/OBSERVATION_ADMISSION_ZH.md)补齐二次闭式解。它要求环境行动前揭示，或所求固定对偶的条件最优反馈可共同观察实施；没有增加科学运行、任务样本或一般部分观察资格。

本任务 pocket4 临时根目录已限定清理，原删除任务 succeeded/exit 0，另一次只读请求确认根目录不存在。[公开资源关闭记录](../hcsn_fbsde_review_20261231/forest_budget_20270102/remote_readback/PUBLIC_RESOURCE_CLOSURE.json)绑定删除前身份、一次删除与独立缺失读回；完整私有原件已事先保存。原历史 UNKNOWN、GitHub 排队观察及其他任务资源保持各自原状态。

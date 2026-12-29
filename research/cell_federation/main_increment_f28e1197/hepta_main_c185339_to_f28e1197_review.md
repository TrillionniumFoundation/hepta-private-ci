# Hepta main 新增 10 提交只读复核

日期：2026-12-27，America/New_York。

**这段 main 更新补充了真实的数值组件和归档证据，但没有关闭 provider、生产 owner/CAS 或完整 Cell 在线学习闭环。必须修正旧报告中的一项版本范围：c185339 缺失的 compact checkpoint 与比较 JSON，在 f28e1197 已经入树。**

审计固定范围为 `c185339f0bdc1cfcd72ea3b63c2d217d32781984` → `f28e1197b52d6351b4fd90cd3e5409912c761b93`；head tree 为 `3759b95bfe7f26f850c49a5f215482721d3d2dff`，提交时间为 2026-12-27 17:37:32 UTC。GitHub compare 返回 ahead 10 / behind 0、104 个变更路径，merge-base 等于 base。全部路径均位于 `research/hcsn_foundation_20261227/` 或 `tools/hcsn/`；这段差异没有修改原生 provider、owner、journal、生产 CAS、启动组装或依赖文件。

来源：[固定 compare](https://github.com/TrillionniumFoundation/hepta-private-ci/compare/c185339f0bdc1cfcd72ea3b63c2d217d32781984...f28e1197b52d6351b4fd90cd3e5409912c761b93)。配套 JSON 保留 104 项清单，以及 22 个主要读取对象的 commit、Git blob 和链接。

## 1. Compact 的缺失文件已发布，性能结论仍需保留口径

新 tree 增加五个 NPY chunk、manifest 和 `results/compact_smoke_comparison.json`。manifest 记录 1,438 个 F32 参数、163 个非零参数、6,392 字节物理 NPY 文件。这里核对的是固定树的文件与归档报告，没有在本轮重新执行模型或下载全部大权重。

归档的 17:05 UTC 运行结果如下：

| 实现 | 字段通过 | 轨迹通过 | 字段中位 µs | step 中位 µs |
| --- | ---: | ---: | ---: | ---: |
| analytic | 1,694/1,694 | 56/56 | 54.741 | 787.253 |
| compact | 1,694/1,694 | 56/56 | 38.4015 | 739.398 |
| smoke | 300/1,694 | 8/56 | 2,183.184 | 3,089.424 |

compact 最大字段误差为 5.3644180431e-8，最大状态误差为 9.5676703449e-8。归档协议保持原字段 abs/rel=0.002、轨迹 abs=0.01/rel=0.005，保留 smoke 负结果。计时在完整文件校验与预热之后，未清操作系统缓存，包含 Python/模型开销。

此前本审计另行实际执行的 17:20 UTC 新实验具有相同正确性结论，但 step 中位数为 analytic 686.530 µs、compact 759.948 µs；新实验 report SHA-256 为 `9fd2a83309b93a78dec9cbc49cbe3753948518a8f22568670bee494b27691726`。这是独立新运行，不是历史原件复原，且两次的 step 胜者不同，因此不能把一次中位数优势升级成稳定端到端加速或训练加速结论。

来源：[manifest](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f28e1197b52d6351b4fd90cd3e5409912c761b93/research/hcsn_foundation_20261227/compact_checkpoint/manifest.json)、[归档原始比较](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f28e1197b52d6351b4fd90cd3e5409912c761b93/research/hcsn_foundation_20261227/results/compact_smoke_comparison.json)。此前新实验的运行事实来自已完成子任务，本轮未重新读取离线工作区。

## 2. 数值参数规模增加与任务收益是两件需分别验收的事

新增三档 manifest 和结果记录 99,550,567 / 498,550,119 / 998,191,653 参数的四坐标数值场。作者报告三档均通过固定数值资格，并保留实际编辑、回放、恢复结果；约 6.385 GB 的大权重保存在 AI MAX，未作为完整数组提交到这段 Git tree。本轮没有重哈希这些远端权重。

新的闭环任务是独立的模拟二阶物理系统，具有延迟、噪声、隐藏扰动和真实扣减的有限冲量预算。作者七臂实验中，零动作成本为 0.1711360163，三档 structured drive 为 0.2012160320 / 0.2012109351 / 0.2012090022，structured phase 为 0.3259447426 / 0.3259402922 / 0.3259385482。成本越低越好；当前这些读出都未胜过零动作。实际控制费用和外部模拟状态比自报数值一致性更有意义，但这仍不是用户 agent 的真实任务收益。

来源：[RESULTS.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f28e1197b52d6351b4fd90cd3e5409912c761b93/research/hcsn_foundation_20261227/RESULTS.md)、[任务协议说明](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f28e1197b52d6351b4fd90cd3e5409912c761b93/research/hcsn_foundation_20261227/CELL_TASK_BENCHMARK.md)。此段数字标记为作者归档结果，本轮没有重跑三档。

## 3. 新的稀疏规则和预算策略有可复用价值，也保留了失败

稀疏程序给 compact 增加三个明确编写的局部规则，共 60 参数、9 buffer，合计 1,498 参数。归档 1,974 输入资格最大误差为 2.22e-16，保留 support 外/其他 role 的精确原值、冷加载和显式撤回。源码核对 base identity 后再更换局部规则版本。其 activation/rollback 明确是研究操作，未接生产 owner admission，也不是跨进程 CAS、单调采用或质量批准；局部字段保持不能当作全部旧任务保持。

预算策略另外增加 324 参数和一个 horizon buffer，合计 1,762 参数。它从已知 plant 的常值命令有限时域二次成本加 L1 费用解析得到系数，使用实际存储值及因果观测；没有把标签拟合或搜索隐称为直接赋权。新冻结 16 场景中，其平均成本 0.1680906696，零动作 0.1689762863，均值约改善 0.52%；但配对结果为 **4 胜、12 负**，中位成本差 **+0.0306118456**。因此尚未关闭“稳定有用”门槛。

报告 `quality_gate` 为 none，完整执行不等于质量通过。候选进程 CPU 0.725436 秒、spawn-to-exit 0.768723 秒；五臂 CPU 总计 5.420619 秒、编排至报告 5.615753 秒，含载入、校验、轨迹和证据写入，未控制 OS 缓存。

来源：[稀疏源码](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f28e1197b52d6351b4fd90cd3e5409912c761b93/tools/hcsn/foundation_20261227/sparse.py)、[稀疏资格](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f28e1197b52d6351b4fd90cd3e5409912c761b93/research/hcsn_foundation_20261227/sparse_qualification/qualification.json)、[预算源码](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f28e1197b52d6351b4fd90cd3e5409912c761b93/tools/hcsn/foundation_20261227/budget_controller.py)、[预算原始结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f28e1197b52d6351b4fd90cd3e5409912c761b93/research/hcsn_foundation_20261227/results/budget_controller_result.json)。

## 4. HIA 状态应升级为“已有有界完整 phase step 原生证据”

新增 HIA wrapper 和固定 Q24 ELF 归档，把边界松弛、Call/Risk 表访问、32 次隐式二分、恢复更新和 typed 输出放入 native phase step。Python 负责输入量化、buffer/FFI 和明确标注的可选 sigmoid 预处理。wrapper 固定 Linux x86-64、二进制/profile/table 身份与有界整数域。

归档资格报告 7 条 × 256 步，共 1,792 次 native 调用；最大 x 误差 8.98232947795e-4，v 误差 2.90014215915e-4，b 误差 2.32736541372e-7。它比“只有插值小核”前进了一步。本轮读取源码和保存的回执，未独立运行 ELF。

同时必须保留报告自身的边界：baseline 与 candidate 是同一 ELF；outcome=unchanged，adopted=false，net_optimization_benefit_proved=false，independent_native_refinement_proved=false，full_foundation_model_native=false，runtime_slot_changed=false。有限轨迹数值资格不是全输入原生精化证明，也不证明 HIA 训练加速或全模型生产替换。

来源：[native wrapper](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f28e1197b52d6351b4fd90cd3e5409912c761b93/tools/hcsn/foundation_20261227/hia_phase_operator.py)、[evaluation receipt](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f28e1197b52d6351b4fd90cd3e5409912c761b93/research/hcsn_foundation_20261227/hia_phase/EVALUATION_RECEIPT.json)、[native summary](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f28e1197b52d6351b4fd90cd3e5409912c761b93/research/hcsn_foundation_20261227/hia_phase/NATIVE_SUMMARY.json)、[trajectory qualification](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f28e1197b52d6351b4fd90cd3e5409912c761b93/research/hcsn_foundation_20261227/hia_phase/LOCAL_TRAJECTORY_QUALIFICATION.json)。

## 5. 更完整的事件骨干已经被承认；新直接赋权变体还不能宣布完成

主线说明现优先复用既有 RSI 分支 `143a05e75e0c2bc3bb2b7d23196316dff5968eb0` 的事件/latent HCSNStem，纠正了把四标量数值场作为全仓唯一基座的判断。它有 input projection、逐层 drive/time/gate/out、boundary/ready 两状态扫描、完整 hidden 和 typed raw heads；它与三状态 x/v/b 相位核的方程、资格和性能不能互借。

本轮直接比较固定 RSI 源码与 main 新增副本：config Git blob 完全相同（`2d8cece354840fc1aa952d3d54ea67e97fe9d892`）；model 唯一文本差异是删除 `from __future__ import annotations`，主体没有新构造算法。main model Git blob 为 `20f95ea5f7994ef2093e98267bae7ecf9dfd8b7e`。

还发现一个应明确登记的范围缺口：在 f28e1197，`tools/hcsn/direct_stem_20261227/` 的目录 API 只列出 `upstream/`，最新提交只新增该目录中的三个源码。初始化说明指向 `program.UPSTREAM`，但当前目录没有 program；ARCHITECTURE 第 0 节提到的纯解析赋权事件版本/报告，不能凭这三个上游文件视为已完整发布。这不否定其他 RSI 分支的既有权重与历史研究；这些历史成绩也不能直接移给新赋权版本。

来源：[ARCHITECTURE](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f28e1197b52d6351b4fd90cd3e5409912c761b93/research/hcsn_foundation_20261227/ARCHITECTURE.md)、[分支补审](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f28e1197b52d6351b4fd90cd3e5409912c761b93/research/hcsn_foundation_20261227/BRANCH_FOLLOWUP.md)、[main model](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f28e1197b52d6351b4fd90cd3e5409912c761b93/tools/hcsn/direct_stem_20261227/upstream/model.py)、[固定目录](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/f28e1197b52d6351b4fd90cd3e5409912c761b93/tools/hcsn/direct_stem_20261227)。本轮独立读取了固定 RSI config/model，但没有重跑分支中的大模型与角色任务。

## 6. Provider、CAS 与完整学习路径仍是独立 blocker

104 项差异没有改变原生生产路径，且新模块明确保留 local research / no owner admission / no runtime change。因而这段更新不能关闭真实 provider 组装、跨进程 owner/CAS/journal、实际 outcome 到 credit、不可变 candidate、独立验收、采用/拒绝和下一次冷用的完整链路。

广泛语义前端、持久记忆、长期跨任务保持、多用户并发学习净收益，以及同质量总成本上的无 BP 训练优势，也没有由这些数值组件得到证明。最应保留的更新是：**新增了可检视的数值实现和更诚实的负结果，闭合了部分文件可得性；生产在线学习和通用 foundation 的验收状态没有因此变成完成。**

来源：[Cell requirements](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f28e1197b52d6351b4fd90cd3e5409912c761b93/research/hcsn_foundation_20261227/CELL_REQUIREMENTS.md)、[独立架构裁定](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f28e1197b52d6351b4fd90cd3e5409912c761b93/research/hcsn_foundation_20261227/INDEPENDENT_ARCHITECTURE_VERDICT.md)。它们的早期生产源码引用有自己的旧 snapshot；这里的“不闭合”以本次生产路径没有变化及新模块显式 scope 为依据，不将旧报告当作全仓最新重跑。

## 7. Dependabot 观察保留为未获取元数据

parent 实际观察的 GitHub push 提示为 59 项：4 high、17 moderate、38 low。GitHub connector 对 Dependabot endpoint 返回 400 INVALID_ARGUMENT（不支持该 endpoint）；Mac ProfHepta 的只读 gh 调用第一次 TCP i/o timeout，唯一有界重试 exit 124。没有收到 HTTP 权限响应，所以不能断定仓库权限不足，也不能列出包、已装版本、修复版本或 Cell/Runtime 影响。

另存 `dependency_alert_observation_reconstructed.json`，明确标为从实际工具观察重新整理，不是原工作区 5,404 字节文件的原字节恢复。原文件已报告 SHA-256 为 `fcb48fcf567c9d2c03ff47b4a7d80ce04e2a110720383376d3c379e7c00a313f`，仅保留作历史索引。没有继续查询、改依赖或复现攻击。

## 复核边界

本轮执行 0 个新的模型、Rust 或 native 测试；没有重跑大权重，没有修改 main 或发布分支，没有发 issue/消息。工作区 exec-server 离线后，全部新增读取经 GitHub connector，恢复文件仅写入 parent 指定的 Mac 独立 recovery-reviews 目录。不能把本次 104 路径导航和关键源码/报告复核称为全仓所有历史逐行审计。

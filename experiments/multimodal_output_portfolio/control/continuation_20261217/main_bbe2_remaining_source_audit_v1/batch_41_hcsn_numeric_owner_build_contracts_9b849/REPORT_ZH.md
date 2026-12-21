# Batch 41：有限数值实现、owner 消费与构建合同全文审计

## 结论

本批完整阅读 50 个固定源码/构建/说明文件，共 370,990 B、7,550 行。已有代码确实包含数值 critic forward、有限 cell 状态传播、局部自动微分、NeuronModelPort 调用和 owner 冷恢复，不能把项目描述成只有接口。但这些具体入口仍以有限 schedule/金融核/cell fixture 为主；本批没有确认四模态 encoder→同一全局 NDU→数值权重更新→真实 checkpoint loader→生产推理已连成闭环。

新增两项普通功能修复均已给精确原文、postimage 与补丁：F41-01 为原记录接收器补独立固定菜单，F41-02 为 Wine/Windows-cross 外层测试继承原本已选的 timeout/tags。另记录 F41-O01 的 fixture prior 参数没有进入实际 frame。没有运行项目、科学或测试，没有修改引用，也没有据此改写旧结果。

## 固定版本与覆盖状态

固定 commit：9b849ab60cb26677831b3fcac409317093e9585e；tree：87bc796d1993c52fb13ebd1a45edd7b0cc446af2。全树有 12,636 blob 路径。

ROOT 最新正式接收截至 B36：固定版本 1,793，DD25 快照 1,795，ROOT_REVIEW Git ae801034864bc22fbda509ac240188d6e87338ab。本批起始时的 B35 正式观察原件保留，更新记录另存 FORMAL_PREDECESSOR.updated_B36.json。

B40 冻结候选有 1,993 路径；B41 的 50 路径与它完全不交，候选并集为 2,043。B37–B41 仍待 ROOT 独立验收。固定树余 10,593 路径，全仓审计未完成。DD25 候选同为 2,043 而非 2,045：两个旧 prompt test blob 在固定版本后续批次才被读到，但 DD25 的不同新 blob 已在此前正式增量审计中计入，不能重复增加。当前 main 7e606 的另外四文件变化未在本批迁移，DD25 只能称快照。

类目计数只给部分可分配剩余：原 classifier 未恢复，累计 25 路径保持未分配，其中本批新增归档 numeric_run.py 一条；路径与 blob 覆盖事实仍完整。B41 semantic_role 为 37 实现、5 测试/支持、1 构建、7 文档；按沿用路径类目记 38 实现、3 测试、1 构建、7 文档、1 待原合同。此前 progress 中的角色标签保持原文，规范说明另存，不能凭分类重计源码。

## 全文证据质量

50 原件均来自正常 Git 完整 fetch 并校字节/Git 身份。93 次显示尝试中，91 段完整可见，恰好逐文件从首行覆盖到 EOF；2 次被工具截断的尝试记 0 credit，并由精确同范围的新完整段 b41r092、b41r093 替代。没有用已下载、摘要、元数据或截断文本冒充全文。

50 个逐文件语义注释见 SOURCE_READ_NOTES.json；原读取记录、拒绝历史、完整范围与身份分别独立保留。最后 metadata 输出截断只影响输出展示，不是源码重读或新的 source credit。所有本批交付以正常 immutable Git create→完整 fetch 相等保全；未声称已写回本地 Library 目录。

## 关键语义结果

1. calibrated_operator 的 policy.rs 有 67→24 tanh→4 真实矩阵 forward，port.rs 把 cell.query、critic.predict 和合法动作接到 NeuronModelPort。公共双 job schedule 与五维 cell 状态是实际输入；配置里 encoder/head digest 不等于在此调用四模态编码器。grid 的 Bellman 备份也只是有限网格任务值。
2. round8 native owner 的 Cell 保存有限物理/RNG 状态，Owner 按外部 ack 与 witness frontier 冷开，真实调用 NeuronRuntime.tick 并持久双 checkpoint。ndu_snapshot_digest 只作 request/snapshot 身份绑定，本行没有求递归 utility。常量 resident/transient 字段或向量容量估计也不等于 OS RSS。
3. calibrated 金融核的 Dual AD、continuous_task 的固定网格 13 参数 tangent、unified_cell 的 Torch first AD 都是实际数值实现。后两者保留 reset/jump、active-branch 和局部不可微边界；本批未证明全类最优、连续 HJB、全部神经参数可微或新训练收益。
4. planner/continuous 的 record checker 是证据接收层。记录一致性通过不表示成本、科学梯度或模型质量门通过。原 gradient failure、后继独立菜单和图表无确认增益必须共同保存。
5. 七份 Hepta 产品说明区分 pinned bytes、数值 predictor、tabular train、局部 eligibility、owner durable state 与 live production admission。SOURCE_READ_NOTES 与 TRAINING_CONSUMER_CHAIN_ZH.md 给出逐路径证据。它们没有授权用类型名或协议字段补齐未见的产品调用。

## 新增修复与兼容边界

| ID | 证据和最小改动 | 状态 |
|---|---|---|
| F41-01 | record_check.py 23–28/40–46 的 expected 菜单取自结果自身；新增 record_check_fixed_menu.py，独立固定 13 参数与完整唯一 profile×mesh 集合 | 新增源 Git a835775928668c96ae04bb733c4f6b67be052e8a；旧源、失败、SOURCE_FREEZE 不变，未执行 |
| F41-02 | defs.bzl 568–583/694–752 的跨平台外层未继承已选 timeout 与逐测试 tags；仅传递原选值 | postimage Git 38c6f1f4c28292ac0c1f2fbb6c295bae80735159，3 hunk；未应用/执行，不归因旧 timeout |
| F41-O01 | native_kernel/verify.py 135–158 声明的 prior 未被消费 | 仅维护建议；当前不推断原门失败，不改冻结科学菜单 |

完整设计、源身份、上下文及普通 gate 见 MINIMAL_FIX_REVIEW_ZH.md、FINDINGS.json、GATE_PLAN.json。可选同伴 review 未完成；不预填通过。AGENTS 要求的 just test 等入口保持，不能把文本 patch 重建写成项目测试成功。

## 下一批

NEXT_SCOPE_PLAN 固定 50 个未读路径、518,015 B，集中于 UI ledger、agent graph store、model provider、rollout trace 的实际消费与 reducer，以及 10 份 Hepta 运行/评估/记忆/协方差合同。其语义信用为 0，仍以相同固定树选择且不与 2,043 路径候选重复。后续要继续追查真实数值和生产消费者，同时保持现有修复、当前版本迁移、ROOT 正式接受与研究执行证据分别可核。

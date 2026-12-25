# hepta-private-ci 当前研究结构与低成本控制独立审阅

日期：2026-12-20，America/New_York。只读审计；本备忘录不更改既有实验、冻结协议或结果。

## 固定来源与完整清单

- main：`dd25ea192c1be82044066706d38d894f74865ee6`；tree：`7dbed7e359f00a64af682449c248624fe734c2d7`。
- 根及全部 23 个一级目录均重新递归读取，全部 `truncated=false`。完整机器清单保存在本目录 `repository_observation.json.gz` 解压后的 `main_inventory.json` 字段。
- 14,307 个路径，包括 12,636 blobs、1,671 trees；逻辑大小 176,528,579 bytes；6,918 Rust 文件、239 Cargo.toml、0 .hepta/.hia。
- 当前研究工作区 Cargo.toml 有 190 个显式成员，其中 52 个名称含 hepta；该数字与既有 main 报告一致。没有用文件数量替代语义完成度。
- #8660 固定 head：`c11481263abbf48c01b4b5ae5c928df5b2810f0b`，分支 `research/ndu-completion-control-20261219-ec2b`。相对上述 main 为 ahead 226 / behind 10，merge base `a7c6c37848ffaddba8f4addd808c4a97945b3975`。比较接口只给有限文件窗口，不代表完整改动清单。
- #8583 固定 head：`17de552305d46948e6972db31704e5ca3237a398`，分支 `research/ndu-output-control-20261214-3179`。
- #8570 固定 head：`82d44572686960429ed0a941ca6ea93dbded197d`，其最新 API 当时返回 changed_files=0；不据此推断所有研究进入 main。
- #8679 已合并到 completion 研究线，merge commit `da3f05d402d6946f52cc1aab73c442e5a0a50633`，不是 main。
- HIA product #8733 首次 API 读取 head 为 `fc610a229202cd7f1e33146ef9c4c2af95250c8b`、open/draft、mergeable_state blocked；本轮稍后完整 refs 读取其分支又前进至 `4fe21d2b97134904548da4c2fa271dcf477c457e`。未把首次 PR 状态自动继承为新 head 的验证状态，不能沿用早前 ec0748d4 的最新状态。
- main 的 required checks 为 `CI required` 与 `Architecture required`。
- 另以保持 TLS 验证的 Git `ls-remote --heads` 完整读取 5,833 个远端分支名称、5,808 个唯一 head、25 个额外同 head 别名；名称含 hia 的 371、含 ndu 的 491。同一压缩原件的 `remote_heads_tsv` 和 `remote_heads_summary.json` 字段保存原始清单与统计。它不代表已审阅所有 head 的独有内容。

研究树完整列表保存在同一压缩原件的 `pr8660_research_tree.json`（2,203 条）与 `pr8583_experiments_tree.json`（566 条）字段。主线及研究树的完整结构读取不是逐行语义审核全部历史分支。

## 任务相关源码事实

主线 `codex-rs/hepta-ndu/src/modality_portfolio.rs` 为固定 MP1 profile 的外部值比较与执行确认 owner。它固定总预算 351,232 MAC、初始化 3,584 MAC、最多两次 refinement、五动作菜单；不求 Bellman、不调用神经 kernel。主线 `feedback_generation.rs` 同样由外部有限求解器提供 continuation value。

#8660 已有可运行的有限 `generation_control.rs`、completion/feedback/execution 路径、条件文本生成、原仿射训练与一般递归理论。其 finite control 给定模型/菜单/成本，不能自动替代真实内容的条件模型。该源码分别采用 expectation 或 nested entropic profile，不能统一称为一般 learned FBSDE。

#8660 新增 `research/ndu_completion_20261219/joint_control_digits_20261220/` 已完整训练 encoder、数字 token head、8×8 image head、refiner 和 actor。其机制、训练、成本与报告已经存在，不宜从零重复同一个 demo：

- 三个 seed、四个 arm，共 3,600 次更新；
- 15,735 个参数，320 个终端叶子；
- Joint affine-NDU 相对 supervised+controller 的测试期望净效用 +0.018399；
- 12/12 动态策略均输各自 validation 选中的 static route；
- joint 动态 J=0.565405，静态 T J=0.583673，差 −0.018267；
- joint 的像素误差比 supervised arm 更差；
- HIA 实际驱动 8,628 轨迹 / 17,256 次选择，全部观察到 T→STOP，有限接口一致不能当作普遍路由覆盖或加速。

已读 `model.py`、`train.py`、`data.py`、`FIVE_ROUTE_COST_AND_ADAPTIVITY_ZH.md`、`adaptivity_bound.py` 和报告。没有发现必须通过更改原实验目标才能修复的确定逻辑错误。320 叶目标同时保留路径概率与连续图像依赖；STOP 保存当前候选；预算预留和静态路径去 actor 费用的口径有源码支持。

动态 T 路线支付两次 actor，合计 3,072 MAC，即 0.01536 utility；静态 T 不付 actor 费用。旧 joint 动态终端质量也约低 0.000495，故“更好的 generator”与“更好的动态配置”必须分别比较。仓内已有 Dπ − actor_fee 无标签上界，重算该公式不应记成新的通用理论。

## #8583 的真实状态反馈增量

100 参数 residual 在 #8583，而非 #8660：

`experiments/multimodal_output_portfolio/control_20261219/actor_feedback_zero_v1/`

已读取并暂存 `feedback_actor.py`、`run_zero.py`、`tree_builder.py`、`frozen_boundary_support.py`、协议与容量/表示诊断。

它在保留旧 generator、encoder、flow 与 actor 参数的基础上，加 5×20 无偏置 residual，输入为已执行动作 one-hot 和实际已发出的 payload 反馈。旧 h 的 F32 alias 合并 24 对不同公共历史，原反馈能将固定 40 类恢复为 64 类；增加不变 encoder c 不能解除这些同 context alias。

该源码当前是零初始化等价与四个 continuous backward probe，明确 0 optimizer steps、0 parameter updates，不能称已训练成功。D16 Hamilton 后的真实目标对参数分片常值；softmax 梯度只能形成候选。tanh 限幅、D16 法则及共享参数仍约束可实现策略，公开历史放松上界不证明 residual 可达到上界。

## 下一低成本 actor 设计的独立审阅

拟议实验：冻结三个已训练 joint generator；96 维可观察状态经 Linear96→3，288 MAC；添加当前 token 概率、最大概率、top-two margin 三个已有 logits 派生信号。比较完整置信度、置零置信度、全部内容置零仅保留 used/budget 三个同成本 arm，原 1,536 MAC actor 与五 static routes 作基线；同 600 步、固定 Adam、仅训练集训练；validation 冻结 stochastic/greedy 选择，先输出测试 law 再评分。

这个设计可推进“真实控制收益是否覆盖控制费”问题，前提是：

1. 状态预算按 288 MAC 的实际新路径逐节点重算，不能沿用旧 actor 的 remaining-budget feature。
2. 当前 token 概率和其余置信度来自该节点当前 text_logits：T 后用 refined logits，I 后保留原 logits。
3. 全局解析梯度包含每个状态的真实占用权重：dπ(s)·p(a|s)·(Q(s,a)−V(s))。Q 需包括本次和后继 actor 费以及 refiner/decoder 费。
4. 同成本消融保留完整 96→3 运算，初始化与训练样本次序相同；禁用特征不得改变模型费用或旧 generator 输出。
5. 已缓存生成 law 的输入、checkpoint、路径和模型源码绑定固定。训练可用 train label/target 形成 Q；部署特征和输出导出不能读取它们。
6. NumPy F64 actor 是明确的新数值 profile。不能把此前 F32/HIA 选择器的验证自动继承给它。
7. 原 actor 是已有冻结基线，新 600 步对原 240 步不是匹配训练预算；改善可归因于本次低成本新控制系统，不能单独断言线性结构优越。
8. Linear MAC 之外的排序、激活、概率计算和 IO 可另记实际 wall；不据 MAC 降低宣称真实端到端加速。
9. 已经看过的 test cohort 是后续开发评估，需明确复用，不能称新盲测或总体保证。
10. 对实际 selector / rollout 比较，应检查动态法则质量、硬预算、STOP 同候选语义、有限差分梯度、同一输入上缓存与逐路径 rollout 一致。不能仅凭训练 loss 降低报告闭合。

随后已逐段读审 `frozen_generator.py` 和 `linear_actor.py`，并在 train 前两条（seed 1103）执行一次独立有限路径/全坐标导数检查。固定被审源码 SHA256：frozen_generator `1c013d4acff9b264255ca790c2ee1a6ca0b7c24d2b731778502409c23c5f7e2b`；linear_actor `24182d21bd64614252b035e427d6d99b370f7dc5c3785f57b35f59be8dc3c621`。

独立单样本循环重建 640 个终端叶子，token 无差异，image 最大差 2.220446049250313e−16，静态路径概率最大差 3.3306690738754696e−16；直接 terminal-law 求和与 Bellman 值差 2.220446049250313e−16。全部 291 个参数的中央差分最大绝对误差为 1.7217306400030274e−10。只读 train、0 次训练或更新、未读 validation/test，前后源码身份一致。检查源为本地审阅工作区 `inspection/independent_low_cost_review.py`，结果为 `inspection/independent_low_cost_review_v2.json`；独立审阅源和结果随本目录的 `independent_review.tar.xz` 保留。首次检查在所有断言通过后的最终 JSON 输出因 NumPy int64 不能序列化而退出；只补显式 int 转换后完成第二次检查，没有改被审源码或删断言。

此结果检查 F64 实现，不是 Torch F32 等价或训练收益。当前实现连冻结 encoder/refiner 一起提升为 F64，需要将原 actor、静态路线和新 actor 在同一 F64 profile 上重新对照。旧 actor 必须使用 `actor_macs=1536` 的 tree 以保留它自己的预算特征；不能直接输入 288 MAC tree。

另对 `feedback_belief_20261220` 的理论和全部检查器做只读独立审阅：加权过滤 B5、仿射 Bellman B6、B7 的固定合法菜单限制、物理支持保留和 4/25/676 条策略数一致。预先算例 353/800 与 83/200 的差为 21/800，代码对应。建议明示观测 y 必须包含所有真正公开的收益/折扣字段，不能把已观察字段重新边缘化。没有运行该检查器，也没有把待运行结果标为通过。

## 仍独立存在的工程阻断

旧 v4 Colab 请求处于 RECONCILIATION_REQUIRED：当前已知 assignment 精确匹配 0 不证明历史训练未发生、无费用或释放完成。不得用新 idempotency key 重跑未知业务。固定来源原件、checkpoint、历史效果与费用终态需要独立核对。

普通 canonical provider 的真实七 owner 材料、同一候选每步绑定、完整资源结算仍未全部装配。HIA 原生控制核与张量/GPU训练后端是不同交付。旧四个原生 timeout 和后继必要测试不能被新的科学实验结果替代。

## Primary source URLs

- https://github.com/TrillionniumFoundation/hepta-private-ci/commit/dd25ea192c1be82044066706d38d894f74865ee6
- https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8660
- https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8583
- https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8733
- https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c11481263abbf48c01b4b5ae5c928df5b2810f0b/research/ndu_completion_20261219/joint_control_digits_20261220/REPORT_ZH.md
- https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c11481263abbf48c01b4b5ae5c928df5b2810f0b/research/ndu_completion_20261219/CURRENT_RESEARCH_STATUS_20261220_ZH.md


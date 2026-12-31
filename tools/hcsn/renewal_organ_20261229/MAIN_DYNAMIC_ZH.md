# 主仓新增动态核心

从 [150d8673](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/150d86734f323326bdee2cc64099614ad49a31c8) 到 [6d341283](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/6d341283fb8c4eda5b147f77b4c8fb09c7e305ef)，按树差异递归枚举新增 231 个文件路径、216 种新侧 blob，无旧路径替换或删除。按本次固定提交逐件核对 Git 对象、长度和内容 SHA256，[路径清单](results/lease/delta.json)按相同顺序给出三列。[34 个固定来源](results/lease/sources.json)对应本批采用的完整 26 件动态消费者文件及原清单中 8 个依赖。这是两次主线快照的净差，不能替代全部中间提交和其他分支的逐件审阅。

- 205 件来自 [精确有限信念实验](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/6d341283fb8c4eda5b147f77b4c8fb09c7e305ef/research/ndu_portfolio_continuation_20261229/exact_finite_belief28_local_actual_v1)。原包记录 8 个功能例、20 个拒绝例，只涉及精确有理数合成模型，不能算作新的模型自编辑或真实设备验证。
- 26 件来自 [leased_stem_20261230](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/6d341283fb8c4eda5b147f77b4c8fb09c7e305ef/tools/hcsn/leased_stem_20261230/)。本地已从归档 NPZ 用原样 Stem.loads 加载，消费身份为 e83a67a5ec847e38e0595704aff7414819d22361c7f9149effc23916045c0173。宽 64、两层、四路各 15 个 theta 模态，输入 32 维，七组四维输出。显式事实槽由第零维更新。ACT 直接读取事实槽、缺失标志和常数。原任务的 180 个新实例全对也可由状态机完成。换核心重放、按会话租用版本和 HIA 实际状态通路比单纯存一份补丁更适合作为动态生命周期接口，暂不替换三档大模型的执行核心。

需要单独验证连续部分是否真能承担新任务。为此冻结 34 个来源，保持第零维恒零，输入选择事件后给相同的空白读取事件，直接构造可回滚的子代读出。必须分别核实旧通路、动态状态依赖、theta 消融以及相等功能的简单基线。表格题面和标签不参与记忆权重求解。

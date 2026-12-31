# 源映射与真实未闭合接口

状态：只读完整源审阅。八个原件逐字保存在 SOURCE_ARCHIVE.json；本表的 ref 分为两组，不能合称同一仓库快照。新候选未执行，也未改任何普通 ref。

## S1. 完整读取的精确身份

| 路径 | 固定 ref | Git blob | 字节 | SHA256 |
|---|---|---|---:|---|
| codex-rs/hepta-ndu/src/modality_portfolio.rs | 63a8004c3a25760d1a34908b1155b79f01bfd2b8 | e048db83f5c5e8bcb81cbd8c19244aee20c6f3df | 11938 | a189b52286dcb132c8205e3c00ca9e964baa2df6a7dbbde04cd93d6275b6ff40 |
| codex-rs/hepta-ndu/src/modality_portfolio_protocol.rs | 63a8004c3a25760d1a34908b1155b79f01bfd2b8 | 1fd6e1bd012eef1b2d95913a97a76cdc2aa79d8d | 8582 | a56a38cb0536f8ce471fc4ab4d805ed4ea92085d0285f3fee66bf941438e9462 |
| codex-rs/hepta-ndu/src/modality_portfolio_joint_protocol.rs | 63a8004c3a25760d1a34908b1155b79f01bfd2b8 | f331c23fc0684cb283995355b51fa4f51fb98386 | 10156 | 36f95464df324f9f67809f886de8e95f3b64f2e5a8d3ff0b1918c568fc3331a8 |
| codex-rs/hepta-bellman-operator/src/lib.rs | 63a8004c3a25760d1a34908b1155b79f01bfd2b8 | 076d476809c805972c693da4772b0a827975cce8 | 13264 | 4a81773c728d8cc3567665a34de514b3f5c60672a5c4f5b9ad07e14ec87dff55 |
| codex-rs/hepta-bellman-operator/src/joint_entropic.rs | 63a8004c3a25760d1a34908b1155b79f01bfd2b8 | 95c1739f70cd8a1baeb2be15a8c8cd9574be668c | 11877 | 0fdad4530183906fb251080e5b1435f301988f108c67946204c04995f8d25d75 |
| codex-rs/hepta-bellman-operator/src/joint_world_model.rs | 63a8004c3a25760d1a34908b1155b79f01bfd2b8 | b3e75d934696908cd8b9e52403d2678bc10c040a | 12961 | 22924a3054339c5d75058c4ce634e72d322ddfba898c42774fc868a140e8468d |
| research/ndu_portfolio_continuation_20261229/joint_training_portfolio_update_v2/README_ZH.md | 014bd327fe8df5fcff06cce6970ba37529949e21 | ac97298c0d6fb0d3f1ff7941232b28be1a7ea063 | 1288 | 462c20cff6129bee45ffbe9597a1f72501818fc56447b0ea8a9beea9266f1a82 |
| research/ndu_portfolio_continuation_20261229/joint_training_portfolio_update_v2/THEORY_AND_VERSIONED_UPDATE_V2_ZH.md | 014bd327fe8df5fcff06cce6970ba37529949e21 | 2977b5833a5c367891d7f60c3242b1e3fcd52a0b | 12235 | aec223686f561fbf55ef4b3263c6743175d137b8d83275a7215f8972d200e302 |

## S2. 已有实现怎样接入

modality_portfolio.rs 的 SessionV1 保存四模态 latent 版本及固定 MAC 预算；动作只有 EMIT 和对四模态之一 REFINE。配置固定总预算 351232、初始成本 3584、最多两次 refinement；四 decoder MAC 为 6656、69632、53248、200704，单次 refinement 为 8704，最终四模态一起 EMIT 为 330240。它在下发 refinement 前扣款，真实确认后才更新该模态版本。这提供了预算/动作所有权接口，未定义本新模型的连续 simplex 资源分配，也没有证明 latent digest 是完整 Markov 状态。

modality_portfolio_protocol.rs 提供 MP1INIT/CHOOSE/REFINED/EMITTED 的有界行协议，拒绝未完成 EOF，并在完整命令成功后才提交克隆 owner。这是执行事务边界，不能把命令成功当作预测 law 的总体正确性。实际执行下一状态必须从真实确认进入，不用预测最可能状态抢先提交。

modality_portfolio_joint_protocol.rs 已要求成对的 next_state/outcome/evidence 事件，限制 samples<=32、continuations<=16，并覆盖所有当时合法的五动作。它走 fit_joint_count_model 和 FrozenJointEntropicTargetV1。固定 state id、context digest 和 133 个结构单位上限不是神经计算 MAC 计量，也不是对连续动作及完整状态空间的统一误差界。

joint_world_model.rs 的真实实现是经验 joint(next-state, FixedQ32 outcome) 计数模型；质量为 count/N，Q32 展示值另经量化。未见过的状态/动作拒答。它保留了 next-state/outcome 配对，这是正确接口起点；但当前样本计数没有提供总体 law、真实时长、reset、innovation 或连续 action 的统一覆盖。新 finite_joint_kernel.py 定义一套新的完整有限总体 law，不把旧 count/N 直接当作已识别真 law。

joint_entropic.rs 的实际目标是 −log E exp(−eta*(net_reward+continuation))/eta。它不是原 square-root variance NDU，不是新 chi-square 单调扩展，也不包含这里的 H^{-1}。该源明确 numerical_error_bound=None、population_error_bound=None；其倾斜权重只处理冻结 counts、reward、eta 下的 continuation credit。不能把该权重当作参数化生成 law 的完整梯度，或用已有 entropic 资格替新 profile 宣告通过。

hepta-bellman-operator/src/lib.rs 的 train 名字在该位置只是确定性 target builder；基础 target=reward+gamma*已给 next value，terminal 时不接 continuation。不能从 train 名字推出模型已训练、整段误差已受控，或者外层策略已全局优化。

原 joint_training_portfolio_update_v2 理论 §4 的 h(U)=F_0(Y)+Delta*r 和 §6 的确定递归链/独立 setup 给出新递归结构的准确映射；详见 OBJECTIVE_IDENTITY_ZH.md。把 F_0 换成 \bar F 是明确的新目标扩展，只有已证明的逐节点等值域才能接回原目标。

## S3. 最小新增接口及验收条件

| 接口 | 当前可复用事实 | 新增条件/验收 |
|---|---|---|
| 完整初值 | 原 owner 有 latent 版本、预算、上下文身份 | 真实 encoder 对所有同编码历史与全部合法动作满足充分性或统一误差；随机费用、STOP、age/reset 不得遗漏 |
| 联合分配动作 | 原有五个离散动作及预算事务 | 预注册联合资源 simplex 的真实计算与成功 law；不能把模态抽签概率当同事件组合 |
| 联合后继核 | 原经验模型保留 next-state/outcome 配对 | 完整 P(next-state,cost,terminal,budget|state,action)，含全动作模型误差；有限参考从精确表定义它 |
| 递归 target | entropic 与原 NDU 理论各有明确式 | profile id、费用层级、H、STOP、折扣/时钟逐项固定；不得跨 profile 继承资格 |
| 反馈选择 | 原 owner 比较有限提供值 | 网格 Bellman 与实际选中策略分开递推；连续动作需要同一完整 continuation 盒上的 action cover |
| 执行提交 | 原协议有确认/完成顺序 | 预测状态不能代替物理确认；现实规划/setup 费用与失败进入同一策略合同 |
| 完整误差 | 原 entropic 总体/数值界为空 | encoder/law/cost/numeric 误差有共同事件或确定上界；缺项保持未知 |

真正有限状态与固定完整模型可以给模型内部的全局反馈策略比较。真实神经 decoder law、encoder 充分性和模型误差仍需新增实际证据；参考代码不生成这些证据，也不把它们置零。

## S4. 路径查找边界

历史上下文的 research/ndu_completion_20261219/continuation_theory/GENERATIVE_PORTFOLIO_PROTOCOL_ZH.md 与 conditional_bridge_20261219/DYNAMIC_PORTFOLIO_ZH.md（以及加 hepta-private-ci/ 前缀的变体）在固定 63a8004c… 的查找返回 404；这只记录该路径/ref 的结果，不断言历史文件从全部版本消失。本轮不把未取得的旧全文列为已读，也不重复宣称最初的 Merton 类比、已有 KKT 或一般 Bellman 原理具有新颖性。

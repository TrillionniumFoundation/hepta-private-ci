# 当前 hard-law 梯度与已有实现：复用范围

固定研究 head 为 `38a12d6bd2631c18ff9316236b129301fe766b10`。本次读取了 continuation 目录的 339 个一级条目索引及以下直接相关全文/源码；目录索引不是全仓语义审计，下面“未实现”的判断只覆盖这些已读链条。

| 原件 | 已有内容 | 当前可复用范围 |
|---|---|---|
| `candidate_law_scaling_v1/CANDIDATE_LAW_SCALING_ZH.md`，blob `a304f223abb5b70921a745a92230a83d44054ab0` | 完整离散事件严格分支区域内，实际字节、count、CE与32条件均值局部常值；明确 softmax score 不能替代 D16 law 导数 | 直接引用已有命题，不重复宣称新发现 |
| `feedback_parameter_feasible_step_v1/FEEDBACK_PARAMETER_FEASIBLE_STEP.md`，blob `989e4e606ab911b82bb437daacbe95710465aa78` | 输出方向需属于共享参数 Jacobian 像；retraction/二阶条件仅在所声明光滑域成立；明确硬事件目标不能套 soft 梯度 | 条件推导与最小验收接口；正文明确未执行模型/优化器/候选，不是完整 actor cell 求解器 |
| `memory_consistent_training_v1/prepared/model_memory.py`，blob `fc39ac08d7fadf8fcb9d11e5c3ab8cb710e2ca7c` | 训练图纠正为 text 初始 c 路由；仍对 continuous soft policy/soft feedback/soft quality 调 autograd；metadata 的 `actual_serialized_objective_gradient_claimed=false` | 自动微分验证针对已声明 surrogate，未冒称真实 D16 字节 CE 梯度 |
| `policy_coordinate_inner_v1/policy_coordinate_inner.py`，blob `1aa2b4939347819ecc38388c1aa908db726eac60` | 真实 115 个共享 F32 policy 词；逐坐标、四种幅度、正负方向的920候选；在固定全树状态上 actual F32 actor forward，重算整数law与原区间 | 已实现有限共享参数提案和 exact-law 筛选。不能说项目只有soft梯度，也不能把固定候选网格称作完整cell可行性/全局求解 |
| 同目录 `METHOD_CONTRACT_ZH.md`，blob `50b9a72d825a21c3214500ace783c025dde6102e` | 保留原 TF.linear→1.5*tanh→softmax、D16及strict gate；冻结generator；旧全部候选相对同一baseline | 可复用原 policy 仅执行/缓存树再加权结构；当前677d/32floor必须另建后继输入合同，不能直接改旧基线 |
| `POLICY90_NEAR_ZERO_LOCAL_DESCENT_ZH.md`，blob `dd2f53b9c36127662aabf6d016ab83dce506321e` | 旧四态连续动作彩票中，固定Q的共享90参数下降方向与有限步界 | 其真实law为连续混合，不是当前五动作Hamilton D16；旧微步结论不可移植为当前离散law提升 |
| `f32_word_cell_v1/CONTRACT_ZH.md`，blob `81daac9649a1604e06d01987f39d16ba8ae5ba29` | 生产 Cell owner 的原F32输入、Q24编码与control接口绑定 | 这里 Cell 指运行时owner，并非 Hamilton配额单元求解器 |

当前接受模型的 functional identity 绑定 legacy model blob `281650ab9c84f747bf87d44b771c5837e12ae51b`（SHA256 `4a171e8563d4b87ebf1557560a1a6c6b737e8ee1908a8d7685bb9f99c63d61f8`）、tree `ae8ae423f7811f6b896e9da2039fe07a426b9b0f`，其 actor 形式不因后继训练 surrogate 的文字路由修正而改变。

## 尚未闭合的最小方法增量

固定 generator、encoder adapter、完整公开历史的状态和所有 payload/scorer 后，policy 参数只重分配整数叶质量。当前完整 H2 已覆盖所有合法历史，因此可复用保存状态与 payload 评分；改变共享115参数后仍须执行真实 F32 actor，不得直接指定一张各节点独立概率表。

已有920单坐标网格完成的是有限实际候选比较，已读链条中尚未找到覆盖当前共享115参数的完整 Hamilton cell 跨越/可行性求解器。可以先做更窄的后继：固定少量共享偏置/权重方向，用配额 floor 与关键余数排序边界产生有限步候选，明确这是提案规则；对每候选实际 F32 policy 重放全部训练节点，重建其完整 law，用原当前 CE∧32floor 选择。当前 κ 沿用已冻结的95899来源，不能因677d新起点而降低门。只有选择结束后再做开发集观察。

边界提案使用理想实数近似时，需要保留近似与实际 F32 的差别；没有误差/单调性证书时，不能把二分搜索或预测交点称作完整实际F32 cell定位。所有尝试均需固定预算并保存，包含HOLD。选中候选后，应对完整模型重新执行真实生成树，核对 payload/state 不变、actual count/费用/评分一致和原 CE∧32floor；之后才形成新的接受权重。

一个更小的首步是只选择现有第二个 budget 特征的五个共享系数，即 `policy_w[:,17]`。它在根节点为 0、在一次 refinement 后为 1/2，因此可把候选限制在后继策略层，并用实际 F32 重放验证根 count 不变。根分布固定时，末层分配对已保存指数支付分区值及各模态均值都是线性的；这使候选的 exact-law 筛选与32floor约束更直接。相对原四幅度网格，新增工作应是有固定上限的配额边界提案及原词邻域核对，不是再次把同一网格包装成新方法。这仍是一维/少维有限搜索，不能由此声称状态充分性、全共享参数解或有收益候选一定存在。

这一步改进的是已经存在的真实共享 actor 参数内层。它不证明共享 NN 全局最优，不改变已完成的音频 decoder 更新事实，也不替代尚未进行的预训练 encoder 端到端更新或新的独立最终测试。

本增量的实际数据只覆盖固定8个训练及8个已反复观察的开发上下文；尚未取得新的已准入输入包、encoder转发或独立dev/test。旧920候选的实际严格B门为false，不能把其CE收益当作当前32floor已满足。后继即使在原κ下有新接受候选，也仍只闭合这份固定训练分布上的有限改进。

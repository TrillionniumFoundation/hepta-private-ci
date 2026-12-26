# Full885 保存值到固定生成器策略诊断的映射

## 身份与读回范围

原训练使用提交 `d8fcb268b3808063ef5a65f6ea039cef2dcfe999`，科学清单 `8ce46c060c7be0b053b8b3d2fd88993b930eb6e9a715219b33dc0de08f05ba84`，实际训练任务 `1a2b0d76295-d253-2c9c6`。本次只读脚本为 Git blob `9ea0c9232cb7a68b59e4ea63192530a699643a0b`；它不导入模型或重算前向、反向、系数映射、候选输出和反事实策略。实际成功与否应读同批 RESULT / PROCESS / 完整原件清单及正常 h 终态，本说明不替代运行收据。

原完整外层清单是 blob `94e8794051e37887105e0b3d77c857bfc5679685`，科学清单是 blob `620f6458a902214788ca26136851a5b619cef81c`。二者均为原文件全文，而不是成员摘要。最终九块 NPY 从已保存 CHECKPOINT_16 解码索引直接提取原始字节，未调用 np.save 重新序列化、未重新计算权重。

## 保存位置与数学含义

| 所需量 | 原始保存位置 | 允许的解释 |
|---|---|---|
| 九块固定参数 | CHECKPOINT_16.parameters；与最终 Tree.parameters / Objective.tree.parameters / ExternalObjective.tree.parameters 交叉核对 | 885 个原 F64 词，原参数身份域和九块顺序不变 |
| 17 项初值 | qualification_snapshot/science/COHORT/INDEX.json 及其原 NPY | 同一已通过资格的两个既有开发 context；不调用 fixture、不生成新样本 |
| 21 个可能 Emit 节点 | Tree.nodes[path] | 根 1、深度 1 的 4、深度 2 的 16；每个节点均有原完整 400 状态和 head 输出 |
| 每叶 gross CE G | Objective.leaves[path].value | 尚未扣当前路径费用的原终端评分值 |
| 每叶指数矩 | Objective.leaves[path].log_moment / component_log_moment | 仅保留原 log moment。原线性 moment 未保存，本读回不新增 exp，也不声称得到历史线性矩原字 |
| 原可见事件概率 p | Tree.nodes[path].signals[action].probability_plus | 条件于当前 A/B 动作的可见 innovation 概率，不是未观测目标 Y 的后验 |
| 原 actor | 每节点 actor_features / policy / log_policy | actor 的 15 输入与实际 floor 分布原字；深度 2 只有 Emit 合法 |
| C0 的完整输入 | Objective.implicit_steps[(path,action)].features / full_state_words | 每个内部节点保存 8 个 C0 特征和同一 400 状态；A/B 的原特征字须一致 |
| 原 C0 系数 | 未作为 StateStep 或 Step 字段保存 | rho / cubic / amplitude / raw 明确缺失。未来若调用冻结系数函数，必须作为新的有计数计算另行保存 |
| 已执行的非熵备份 | StateStep.steps / values | 只属于当时子值和 actor 的解与导数，不能当作新策略子值下已算好的解 |
| 当前备份费用 | StateStep.current_fees | 当前 refine 费用；不能再次把未来 child 费用扣入该层 |
| 原完整物理路径律 | path_law 返回及 ExternalObjective 的 paths / log_path_mass / physical_values | 原策略、两 context、各 21 叶的已保存输出；未求新策略律 |
| 原独立 CE | independent_ce 返回与 ExternalObjective.external_ce | 原同一策略评估的相互核对，不是 19/243 新策略评价 |

全部保存字由 typed reader 检查 graph、前驱链、pack 长度、SHA、NPY dtype/shape 和记录边界。只读视图不构造任何模型类或反序列化 pickle。class 字段片段的完整引用关系以原 pack 为准；每个旧 Step 同时导出可读的完整字段值。

## 动作集合的三个不同层次

**19 个执行等价确定策略**去掉了原 actor 的每动作 1/16 下界。根立即 Emit 只有一个行为；根选 A 或 B 时，两个 innovation 分支各有 Emit/A/B 三种下一动作，因而是 1 + 9 + 9 = 19。这是放宽基准，不能标成原带 floor 的可实现策略。

**243 个 floor-corner 表**保留 π = 1/16 + (13/16) w，w 位于三动作 simplex。其三个角点把一个动作设为 14/16，另外两个设为 1/16。由于当前 innovation 的正支持及正动作下界，五个内部 history 均可能被访问，必须为全部五个节点分别指定角点，得到 3^5 = 243 张完整表。不能借用确定策略的“不可达节点”删成 19。

**共享神经 actor 的实际可实现类**仍需满足同一 15 维特征映射、共享 actor_w/actor_b、参数盒和有限 softmax logits。前两种集合都不证明共享神经网络可实现性；有限 logits 也不直接达到 simplex 边界。对整回合混合策略的诊断还必须声明彩票何时抽取、哪部分信息对控制器可见、如何聚合非熵 NDU，不能把物理律的线性混合自动等同于原递归目标的线性混合。

深度 2 的 action_values 保留三个原数组列，但 A/B 是未执行的零占位，只有 Emit 合法。本次导出明确记录 legal_actions，避免把占位零当成真实候选值。

## 费用和基线

冻结动态 profile 是 `hepta.qvi.weighted-visible-control.v1.h1.eta4.floor1_16.cap40`。独立固定 Emit3 的总工作为 3；动态路径的工作为 4 + 18 × depth，即 4、22、40。递归备份中 Emit 扣 3 × PRICE，refine 的当前层扣 18 × PRICE，根的初始化再扣 1 × PRICE。PRICE 固定 .0005。

独立 Emit3 始终使用资格保存的初始参数。训练后的根 Emit 输出已受新 encoder/body/head 等影响，不能凭“少一次控制费用”把它替换成固定 B3 或沿用其评分。训练中完整树的枚举、反向与全部拒绝提案都有实际算子账本；它们不按一条部署路径的费用免费计入推理。

## C0 缺失边界和数值解释

每个生成器快照有两个 context × 五个内部状态，共十组不同的 C0 原输入；每组在 A/B 两次备份中相同。原 archive 保存的是这些输入和原 Step 结果，未保存 Coefficients 对象。后续若只为新策略诊断重算 C0，可按冻结函数对十组输入各调用一次，并保存新执行环境、libm、输入、输出及真实调用计数；这是新计算，不是恢复历史缺失原字。当前读回的这类调用数为零。

原 F64 p、原 Step.weights、已存 log path mass 和已存线性 path mass 的舍入来源不同。后续精确有理数或区间诊断必须预先声明使用哪一组保存词及归一化规则，不得把一个新归一化实数律的值冒充原 NumPy 图的逐字输出。

C0 的网络权重为固定 state-dependent 映射；driver_raw 是 QVI 输入执行器，属于物理控制参数，不是可训练偏好权重。状态改变使固定偏好函数的取值改变，与更换该函数不同。

## 解释限制

这次全 885 坐标接口已经包括 encoder/body/adapter/driver/actor/head 的完整反向，但在固定 masked 输入中，encoder_w 的 160 个坐标具有结构零梯度。885 是参数词数，不是可辨识维度，也不是在两个样本上可估计 885 个独立方向的声明。

16 次实际接受全部处于外部 CE 恢复阶段；NDU 的保存值变化不能被表述为已经进入可行后的 NDU 改善阶段。最后是否过固定 B3，必须使用原完整收费后的 CE 与原菜单规则。

本批只有两个此前暴露的合成开发 context；没有读取 517 confirmation，没有新增自然文字、图像、音频或视频样本。后续固定生成器策略诊断既不增加样本外证据，也不证明全神经网络最优性。

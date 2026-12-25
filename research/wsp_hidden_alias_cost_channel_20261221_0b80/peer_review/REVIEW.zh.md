# 隐藏别名与费用通道：独立只读审阅

审阅者：weight_space_literature。仅阅读上述两份保存工件及其已保存字段，没有重跑 Actor、public_features、隐藏层、DP、随机生成、统计分析或拟合；下列有理算式是纸面数学复核。

## 结论

未发现阻断性数学或范围错误。六组精确最优集合冲突已经被正确限定为局部、确定性、共享 H48+mask 的表示约束；极小的 minimax regret 不能据以归因为主要端到端性能瓶颈。文稿没有将可自由挑选共同动作的最优结果冒充现有读出的实际结果或根收益界。

## 保存字与口径

RESULT 明确记录 6 组、13 成员、8 对、384 个精确线性形式；每对的 x85_word_difference_indices 与 exact_value_difference_indices 都是 [3]，mass33/bank9 差异列表为空，W1_dx_nonzero_rows 为空，保存最大绝对差分为精确 0。development_077 三个成员为 30、31、37，完整三对保留。development_000 两组还记录 history.source_tick 差异，正文已区分完整状态与实际编码，没有将完整状态一概称为只有 charges 不同。

保存的 minimax_local_regret 依组为 2^-54、2^-54、2^-56、2^-56、2^-54、2^-55，达到值的动作与表格一致。其定义 min_a max_i g_i(a) 适用于一个共享合法动作的确定性决策。它同时是这种决策的局部必要损失以及任意共同动作均可选时的可达到最小值；不保证所有组的选择能由一套网络参数同时实现。随机化决策、根占用加权或完整回报约束都不是这个量，正文未作这种外推。

特别是 tiny unavoidable regret 不能推出当前网络实际动作损失也 tiny；原文只否定这些冲突足以证明主瓶颈，结论恰当。development_174/state18 的 continuation 归因在本审阅中仅作为已发布上游结论引用，本次没有重核其完整因果分析。

## Producer 边界

RESULT.profile.original_full_model_profile_claim=false；本地 Python 3.12.16 / NumPy 2.3.5 只用于已固定 public_features，保存 H48 与原行动没有被本地重算替代。精确分数 W1ΔX=0 是保存权重/输入的代数性质，不是重新执行原 BLAS 或全部浮点路径。正文对此区分正确。所有输入已曝光，0 新模型/hidden/output/DP/fit/world。

## 风险费用反例

固定同一根阈值 eta=2/25、lambda=2、p=18/25；令 x=f-eta，a=(x-1)+，b=(x+1)+，c=x+。相对 STOP 的正确方向提交效用为 A(2p-1)-rho，其中 A=1+lambda(b-a)/2，rho=lambda((a+b)/2-c)。

当 f=2/25：x=0，A=2，rho=1，故 2*(11/25)-1=-3/25。

当 f=1/4：x=17/100，A=217/100，rho=83/100，故 (217/100)*(11/25)-83/100=78/625。符号反转计算正确；另一方向提交为 -A(2p-1)-rho，均不会推翻该 STOP/正确方向比较。

该例证明固定 hinge 目标可以要求费用依赖的动作，不证明 eta 是全局最优、不证明当前六组实际存在可观风险增益。若每个状态单独重选 eta，会变成另一目标；原文已固定根任务阈值。均值目标忽略已付费用的平移不变性须依赖相同剩余随机过程和真正共同常数；正文已保留 F64 增量费用/潜势的单独验证要求。

仅改固定 H48 上的 147 continuation 读出参数不能区分相同 H48+mask 的两个成员；外部解析费用读取或新增表示均是新候选家族。正文没有将新增家族称为原参数族等价修复。

## 输入身份

- `/workspace/scratch/0b80cd98f64f/representation_collision_audit/Hepta_Hidden_Alias_Cost_Channel_Diagnosis_20261221_0b80_ZH.md`：8586 B；SHA256 `57417bb228d40292d6a123c9040fdbd611d6e66d5eb55033d319ffa8a3ebfe06`。
- `/workspace/scratch/0b80cd98f64f/representation_collision_audit/run_v1/RESULT.json`：118941 B；SHA256 `71475e1aa24fb5b2f538745dd63a8bed6c40fd27379f4f9eb6149bca7c178778`。

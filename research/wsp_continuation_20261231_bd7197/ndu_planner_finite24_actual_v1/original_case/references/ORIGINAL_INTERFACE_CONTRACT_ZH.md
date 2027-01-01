# planner_bounds.py 的条件算术接口合同

状态：source-only；没有 parse、import、Fraction 求值、模型、样本、求解器、H、SDK、VM 或 native 调用。

## 1. 来源、算术、权限分开

来源层固定完整收益、真实/代理环境、信息状态、策略/参数类、费用、Reset、所有误差和共同有效事件，其真实性必须由外部已审证据承担。本模块只做 exact-rational 合成；SHA 字符串标识来源，不证明其数学命题。

停止和严格增益是条件结论。scientific_execution_admitted、production_adoption_admitted 恒 false，AlwaysRestore_changed 恒 false。本接口不签发真实收益误差或新采用权限。

每个有理数是 {"n_hex":"0x1","d_hex":"0x2"}：分子可负，分母正、约分、规范小写 hex，分量各至多256 bit。禁止 bool、float、NaN、Infinity 和未约分同值写法。未知使用 null。最多4096项之和的中间分母可能远超 u512；256 bit 只是输入限制，未证明 native 位宽/性能。

scope_binding 固定完整问题；objective.binding 包含 beta、Delta、L、U、完整收益和单位；family_binding 与 family_subset_premise_binding 固定实际受保护族及包含关系。子项 scope 必须相同，但模块不自行读取摘要指向内容。beta=0 或 R=U-L=0 不走双标量接口，须独立退化处理。kappa_upper 必须精确满足 kappa_upper^2>=1+beta^2 Delta。

## 2. 外层覆盖与 Bellman 字段

coverage.cell_ids 必须与非空 cells 的唯一 id 集合相等；ESTABLISHED 须绑定、UNKNOWN 不带绑定。集合相等不验证几何覆盖。代表点、盒坐标、无理 lambda_min 的向外处理、导数有效域应由覆盖证据明确。

h_lambda、h_b 是到代表点的最大距离，不是含糊的格宽；rho=R^2 h_lambda+beta R h_b。

nominal_initial_value 严格指 **报告的初始期望 zhat_0 加同一 theta 的常数 C_theta**，不是裸 E[Vhat_0]。常数的向外数值误差放入 upper_rounding_error，或已被该标量定义吸收，不可漏记/重复计算。代码点上界是
nominal_initial_value + sum(bellman_residuals) + initial_expectation_error + upper_rounding_error。

bellman_residuals 有 T+1 项，含 terminal 误差，每项对同一完整 Bellman 算子的全可达信息状态统一成立。只在训练行观测到残差小不够。任一 null 使相应总和和点上界未知。已知零也需证据绑定。

gamma=V_full-V_family。缺失显式 gamma_lower 时仅由包含关系使用 gamma>=0，即不扣松弛；并非 gamma=0。gamma_upper 从不用于减小完整反馈上界。有效下界才给 u_family<=u_full-gamma_lower；direct_protected_upper 是同点同代理族的独立上界，可取 min。全域 gamma 上界需完整覆盖和 max(gamma_upper_i+2rho_i)，保持独立报告。

## 3. 真实与代理完整收益

uniform_payoff_error.full_feedback 覆盖全部完整反馈策略，protected_family 只覆盖受保护族。它们是同策略对应下完整收益的 L2 或 law W2 统一上界。完整反馈误差可通过包含关系覆盖子集；反向不成立。

候选 payoff_error 只覆盖该实际候选，不能替代未搜索策略的 uniform epsilon。当前接口保守要求其显式字段；若从 uniform 界派生，调用者应明写并绑定该推导。

代理全域界或 uniform epsilon 未知，proxy_to_true_*_transfer_upper 为 null。独立真实支持界仍给 J<=U：true_upper_basis 标记 SUPPORT_ONLY；更紧有效转移界标记 DUAL_PLUS_UNIFORM_MODEL。没有把未知 epsilon 设0。SUPPORT_ONLY 仍要求真实完整收益统一处于 [L,U]，样本范围不够。

## 4. 候选与共同事件

只有 in_protected_family=true 且有 feasibility_binding 的实际候选参与下界/接受。绑定应包括原 parent、F32/container 字节、保护预算、动作和信息可行性；此模块不重新执行 guard。

proxy_interval 是同一 J 的向外区间，通常来自固定 K 候选的 cluster 两矩区域。numeric_error 只补区间未吸收误差；payoff_error 给真实区间
[ell-eta-kappa epsilon, u+eta+kappa epsilon]。
必要项未知即不形成候选真实界。所有已知数值均需相关来源绑定。

joint_guarantee=ESTABLISHED 须共同事件绑定和失败概率 [0,1)，范围包含所有当前使用的统计、模型、Bellman、覆盖和数值前提，或说明确定性部分。union bound 无需各事件独立。UNKNOWN 时停止和增益返回 null，算术条件值仍可显示。

预固定有限 K 的同时事件允许从 K 中后选；若候选/目标/参数由该批评估拟合，或不断追加候选和时间点，需要样本分割、统一类界或序贯保证。本接口不从摘要自动推断统计有效性。

best_lower_candidate 按最大真实下界取，等值按 id 排序；其身份不必等于指定 child。停止要求目标上界减 best lower<=epsilon_opt；接受要求指定 child lower-parent upper>gain_margin，等号不算。二者可以分别成立。负全局 gap 返回 BOUNDS_INCONSISTENT，不截零。

未知 gamma_upper 不必阻止保守的事后 full upper/feasible lower 间隙，因为该差已经容纳实现限制。它阻止的是依赖 gamma 或 chi 的特定先验推导。任何判定仍无正向采用权。

## 5. 两个辅助接口

bellman_policy_loss 输入 residuals(T+1)、Q_errors(T)、argmax_losses(T)，返回
2 sum(residuals)+sum(2 Q_errors+argmax_losses)。
任一 null 返回未知。它不证明残差统一性或真实头的 Q 语义。

apriori_regret_bound 输入同一固定格/候选对应的 rho_i、e_i、chi_i、eta_i，完整反馈 uniform epsilon 和选中候选 epsilon，返回
max_i(rho_i+e_i+chi_i)+kappa(epsilon_full+epsilon_selected)+2 max_i eta_i。
任一必要项未知即未知。选择必须是固定候选集中的最大报告代理值且 eta 同时有效；不能替代最大可信下界的事后规则。

## 6. 当前未建立项

本包不填实际金融收益 L/U/beta/Delta、真实 epsilon、全可达 Bellman 残差或神经族实现 gap。负 Brier、logit、权重距离、Q32 标量、digest、native 算术成功不能替代它们。

83-case moment/control 核验保持独立、尚未科学执行；旧 NDU 16 输入及其 native 实际记录不被重用为本接口的执行记录。本模块未来有限核验只能验证条件组合语义。

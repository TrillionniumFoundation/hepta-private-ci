# 原函数、参数及新输入链映射

| 项目 | 原固定函数 / 对象 | 新适配中的含义 |
|---|---|---|
| 七参数 | finite_ndu.PARAMETER_NAMES | theta 全部共享；没有逐输入自由参数 |
| encoder | finite_ndu.solve 内 x=tanh(theta[0]) | 原函数接收 eta=Axi theta，所以 x=tanh(shared_phi*xi) |
| 输入面 | 原 solve(theta, initial_budget) | 新 Context.map_theta；默认 xi=1 原样返回 |
| 状态 / 候选 | State、Candidate、transition | 原图结构、标识、质量和梯度原字节 |
| 输出可行性 | feasible_actions、valid_delivery、stopping_options | 原 budget3 菜单与 STOP/组合完整保留 |
| 概率及反馈 | event_probability | text/image logit 与 feedback_strength 仍共享；不漏 gap 对 encoder 的链 |
| 非线性递归 | admit、event_operator、unique_root | 原 alpha/beta/c 和噪声 z 正规化不改 |
| 原梯度 | reverse_adjoint | 局部 eta 的七梯度；Axi transpose 转成共享 theta 梯度 |
| 完整固定策略 | hg.original_policy / fixed_value | 每个公开输入独立 namespace，真实 history/delivery witness |
| 根最优值 | hg.optimal_value | 只取 value interval 算 delta，绝不返回 max 梯度 |
| 共同域 | hg.DomainAlgebra / gb.implicit_lift | 先界每个 eta 盒，再按 ||Axi||² 传播到同 theta |
| 单个提案 | 原 step_math.propose | 对完整批次精确平均梯度/误差调用一次；旧 mask/rho/hex codec |
| 默认回归 | default_face.verify | 首轮 xi=1 已必需求解的五字段对旧原件逐 Float hex 比较，无额外求解 |
| 批次接受 | batch_math.aggregate_transfer | primary=LB−delta_bar0−delta_bar1；逐输入负值保留 |
| 研究迭代 | run_batch.run | 接受才同时更新 theta/policy；拒绝保留，两者都不是生产 commit |

xi 是公开固定输入，weight 是固定非负均值权重；它们不是 NDU 的物理概率，也不是递归 sensitivity。原历史图内对 p、z、反馈状态以及共享偏好参数的所有混合导数继续由已核原语承担。

原 solve 的七维 theta 并没有区分样本和参数。本适配只允许预先声明的 Axi 对第 0 坐标做乘法，不能把任意不同的七维向量改名为样本。后三 raw driver 值先输入不变、后迭代冻结；不能以偏好变化制造质量未变的改善。

对稠密固定仿射映射，需分别使用行绝对值和范数控制域像、谱范数平方控制 Hessian，并按矩阵 transpose 传播梯度。当前实现故意只支持可精确审查的对角子类。更复杂或可训练 T 需要额外 Jacobian/Hessian 项，未自动覆盖。

六个引用均来自固定 science commit 66f6d3b1f8a3b35c37bd25a89ba196a27d255790；默认入口能精确回到原 source contract。这一代码映射不等于新外部输入程序已完成实际运行。逐件身份见 SOURCE_BINDINGS。

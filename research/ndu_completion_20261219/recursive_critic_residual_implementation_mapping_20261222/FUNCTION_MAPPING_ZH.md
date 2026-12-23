# 从残差递推到原仓 aggregator / critic：函数定位与缺失上界

## 本次读取边界

本表固定本地 Git 快照 `e188958e6638321b17688c3ebb94f00f0c862fc9`。九个文件的工作区字节均与该提交的 Git blob 完全相同；完整长度、SHA-256、Git blob 与 Python 函数位置见 `SOURCE_IDENTITIES.json`。这是已保存快照的定点只读分析，不是对最新 main 的再次全仓审计。未 import 模型、解码数据、运行算子、求导或训练。

新理论固定为 `reviewed_v2/THEORY_ZH.md`，SHA `4c0a978e91346cdf4116be6bc551be4ce012f09611245b7867d7f9f4f7ef42db`。本次八例资格仍限 scalar `M=1` 的显式有理数例子；下列原仓函数尚未由八例自动获得对真实 critic 的误差上界。

## 可直接定位的接点

下表路径均相对仓根，`R = research/ndu_completion_20261219`。函数名、代码行位置是本固定快照的定位辅助，实际身份以完整文件 SHA / blob 为准。

| 接点 | 具体文件与函数 | 已有计算 | 需要补的接口 |
|---|---|---|---|
| 隐式递归事件算子 | `R/conditional_bridge_20261219/discrete_recursive_20261220/finite_ndu.py` 的 `driver`、`admit`、`unique_root`、`event_operator` | `tanh` driver、正根导数分母、二分根、七个局部一阶偏导、数值 residual | 在同一声明域内导出 `A_v`、`A_theta`、`A_vv`、`A_vtheta` 的可靠包络，以及算术 / 求根误差 |
| 共享状态和概率链 | 同文件 `event_probability`、`transition`、`solve` | encoder、feedback state、`p(theta)` 与 driver 参数的七维链；成本和动作菜单；STOP / delivery 选择 | 显式固定所比较 policy / 活动分支，或提供可信策略间隔；不能在 tie 上把选中分支导数当全局梯度 |
| 反向敏感度 | 同文件 `reverse_adjoint` | 分开累计 `adjoint × A_v` 与 physical `probability × p`，保留两种缺项诊断 | 把真实 critic 的 `vhat/ghat`、残差和每条边的上界输入同一账本；保持共享节点的全部入边 |
| 已有逐节点近似 critic 账本 | `R/recursive_critic_qualification_20261221/node_ledger.py` 的 `local_fields`、`local_operator`、`construct`、`ledger_case` | 三个有限 profile 的 `alpha/k`、局部范数、显式指定的 critic 误差、价值与梯度递推 | `construct` 是手工有限 critic 快照；常数只属于该固定域，不能直接复用为神经 critic 的全域常数 |
| 独立显式参照 | `R/recursive_reach_adjoint_20261221/finite_oracle.py` 的 `Dual`、`reference` | 共享 hidden 状态递推的显式有理表达式和前向导数 | 可作为新有限实例的独立参照形态；不提供未枚举模型上的 critic 误差保证 |
| 已训练条件矩 / 均值 critic | `R/generative_controller/critic.py` 的 `moment_value_gradient_hessian`、`fit_log_moment`、`fit_expected_value` | 七维特征上的凸拟合、Newton / ridge 梯度、训练目标 Hessian 和优化残差诊断 | 这些导数关于 critic 权重，不等于递归值函数对生成器 / encoder 的梯度；需增加状态 / 参数输入链和 held-fixed continuation 语义 |
| critic 使用与选择 | `R/generative_controller/critic_inference.py` 的 `features`、`dot`、`decide`；`fit_critic.py::fit_suite` | 初始文本特征、F64 固定次序乘积、clip / strict compare；train 拟合、calibration 选 ridge | 仅两动作 continuation head；clip / token / 文本离散特征有不可微边界，不能直接作为 C² 的递归 aggregator |
| Rust 递归效用 | `codex-rs/hepta-ndu/src/recursive.rs::evaluate_recursive_utility` | `project(instant + discount × continuation)`，Q32 rounding、有限路径、来源 digest、返回 `DENY_ALL` | 先定义其理想实数 profile 与舍入 / 投影边界；当前函数没有 learned critic 或参数导数输出 |
| Rust 聚合 / shadow | `evaluator.rs::aggregate_values`；`shadow_system2.rs::suggest_ndu_shadow_v1`（同 crate） | 多 owner 轴的 Sum / Max / Min / RequireEqual；固定 shadow 深度建议 | 这些不是一般递归 `A_n(theta,v_children)` 的光滑导数接口；`critic_digest` 只是绑定字段，不证明 critic 误差或授权实际更新 |

## 原有限隐式算子的精确数学接线

令 `s=sqrt(p(1-p)/h)`、`z=s(v_plus-v_minus)`。`event_operator` 对应

\[
F(y,v,\theta)=y-pv_+-(1-p)v_- -h[\alpha\tanh y+\beta\tanh z+c]=0.
\]

`admit` 的分母门给 `F_y >= 1-h|alpha| > 0`，续值单调门另外保证两个 `A_v` 非负。它确实不能把 `A_v` 直接替换为 `(p,1-p)`：源码中二者之和是 `1/(1-h f_y)`，且 `z` 的概率归一化还进入 `A_p`。这正是新理论 C1 / C2 所防的两类缺项。

在固定公开历史、固定动作 / delivery 分支、固定 child 槽时，隐函数的可靠包络可从以下恒等式构造：

\[
A_i=-F_i/F_y,\qquad A_\theta=-F_\theta/F_y,
\]
\[
A_{ij}=-[F_{ij}+F_{iy}A_j+F_{jy}A_i+F_{yy}A_iA_j]/F_y,
\]
\[
A_{i\theta}=-[F_{i\theta}+F_{iy}A_\theta+F_{y\theta}A_i+F_{yy}A_iA_\theta]/F_y.
\]

这里 `F_theta` 必须包含源码已有的 encoder、feedback state、概率、driver 系数链；如果后继把持时 / 费用参数化，也要加入它们。child 槽导数与参数 / 状态导数不可双重计算。上式只是恒等式，不是已经算出的区间常数；根分母的逐点正值也不能替代整条 `vhat` 到真值连线上的正下界。

`unique_root` 保存的 `abs(residual)/den_margin` 是该 F64 求根例程的局部数值诊断。它没有包含所有 `math.tanh`、乘加、残差相消的严格误差，不可直接放进新理论的严格 `delta` 槽。

## 下一步必须补齐的界与记录

| 所需量 | 实际应绑定的对象 | 目前具体缺口 |
|---|---|---|
| 共同定义域 | 固定参数 / trust region、公开 state、概率支持、child 值矩形以及全条插值线 | `solve` 只检查本次参数 shape / finite 和预算范围；未输出包含 critic 真值 / 预测值的共同验证域 |
| `a_ni >= sup |A_vi|` | 每条实际 continuation 边的导数；共享节点有全部入边 | `event_operator` 只给本点值；`node_ledger` 的三个有限常数不能推广到神经网络 / 新 profile |
| `b_nj >= sup ||A_vj,theta||_(M^-1)` | fixed-child 的混合导数，包括概率与 encoder / state 链 | 原事件算子没有二阶混合导数或其全域误差预算；不能把拟合损失 Hessian 代替这个量 |
| `c_nij >= sup |A_vi,vj|` | 所有对角和交叉 child 二阶导数 | 当前一阶 partials 不足；乘积、非线性 implicit / CE profile 的 cross 项不可省略 |
| `H_i >= ||ghat_i||_(M^-1)` | 与 `vhat_i` 同 checkpoint / state / 参数语义的 gradient head 或真实 VJP | 现有七特征 critic 只保存线性 head 权重 / 优化诊断，未提供递归参数梯度快照及共同度量 M |
| 价值残差 `delta_n` | `vhat_n-A_n(theta,vhat_children)` 加可靠数值误差；terminal 同样检查 | 训练 / calibration 均值误差不是所有 reachable history 的残差上界；终端 payoff、费用和误差口径须一致 |
| 梯度残差 `eta_n` | `ghat_n-A_theta-Σ A_vi ghat_i` 的 dual norm，加所有 VJP / 舍入误差 | Newton 的优化梯度残差针对权重拟合目标，不等于该递归残差；不能借同名 residual 互换 |
| 参数曲率 L | 最终原目标 J 沿整个实际提案 segment 的 Hessian 算子范数 | R7 的根梯度误差本身不提供 trust-step 曲率；仍需旧 T5 的独立全段上界 / 采用门 |
| 活动策略与概率事件 | 同一 legal menu、STOP / 吸收、公开信息集、policy 支持和 branch margin | `solve` / `decide` 的 max / clip / strict compare 存在边界；选中分支导数和随机 baseline 的求值顺序须另定 |
| 统计共同覆盖 | 明确训练 / 校准 / 评价用途，所有被使用节点与上界的联合事件 | 独立有理八例没有建立 learned critic 在真实样本总体上的覆盖率，也没有消除选择后偏差 |

递推实施时保留 `local / carried / mixed / cross` 四个非负账项，先得到叶上界，再按依赖 DAG 反拓扑累加；不能为了缩小数值把 physical reach 概率误作 adjoint。多个输入采用已声明固定非负权重；均值要求权重和为 1。

## 建议的最小后继接口

可以新增只消费固定保存快照的 `ResidualNode` / `BoundEnvelope` 数据层，不改变现有算子或学习器。每节点含：profile / source / checkpoint 身份、公开 history、child IDs、`vhat/ghat`、held-fixed `A/A_theta/A_v`、共同域、`delta/eta/a/b/c/H` 与逐项算术误差来源。独立账本只做上述 R6 / R7 累积，返回值误差、梯度误差和完整失败项。

第一版接 `finite_ndu.event_operator` 的固定活动分支，补显式二阶导数及整域有理 / 区间包络；独立参照仍应直接对原隐式表达式求导或解根，不能调用同一包络函数来“证明”自己。然后才把真实训练 critic 的输出 / VJP 接入，保留其误差尚未有界的节点为拒绝 / 未决。无需为了接线重跑旧有限资格。

原 affine NDU 仍使用自己的 flow、discount、形成控制和终端效用定义。一般 `tanh` driver、终端 CE 和 Q32 projected path 都是各自明确的 profile；本映射不允许以其中之一静默替代原 affine 目标，也不把当前八例或生产 digest 接口称为完整端到端训练已闭合。

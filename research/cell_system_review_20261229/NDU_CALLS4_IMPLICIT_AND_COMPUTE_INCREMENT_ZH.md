# 主线 0994c51b 的新增审计：TAIL 恢复、隐式导数和规划成本

## 固定版本与实际审阅范围

本增量固定主线 `0994c51b266e705eb1a9a6b07e2168c19358c9ea`，相对上一快照 `57d41979821e437f08befe4de4116fc9aca30744` 前进 32 个提交。GitHub compare 只返回上限 300 个文件，不能据此声称完整文件差异恰为 300。另用两端和本工作分支的六份未截断 Git tree 核对对象身份，主线变化仅在 `research/ndu_portfolio_continuation_20261229` 子树；生产 Rust、工具和工作流对象没有随这次主线增量改变。

本次完整读取三个主题的 README，以及 `implicit_ndu.py`、隐式梯度误差证明、计算—执行控制证明、`derive_thresholds.py`、Calls4 的 `controller_state.py`、`qualification_fault.py`、`qualification_child.py`；另外读取原始资格、监督回执和精确派生结果的相关字段。未逐行重审全部封存依赖、日志和模型快照，未读取私有 Tensor 内容，未重跑任何已有实验。下述数值属于被审阅的主线原执行，不能加入本工作分支的新实验计数。

## 1. Calls4 确实补上了一个 TAIL 恢复场景

原件：[Calls4 README](../ndu_portfolio_continuation_20261229/natural_inputs/four_modal_ndu_tail_calls4_v1/README_ZH.md)、[QUALIFICATION.json](../ndu_portfolio_continuation_20261229/natural_inputs/four_modal_ndu_tail_calls4_v1/actual_rog_v1/results/QUALIFICATION.json)。后者 Git blob 为 `c78d3cb6ed72c5ef848b1f55fadb67142bb37636`。

新配置仍有 36 个实际槽，但将神经调用上限从原配置的 28 改为事前冻结的 4，并绑定新的目标、支持和控制器身份。真实原生表选择语音初始化、语音读出、图片初始化、图片读出，再进入 TAIL。没有将 TAIL 强行写入求解器返回表。

`qualification_child.py` 在真实 `owner.complete_batch` 返回后读取数据库 BLOB，要求它与该提交 payload 字节一致，再在 bridge 返回前执行 `os._exit(75)`。崩溃时数据库 slot=5、tail=true、剩余31；本地 bridge slot=4、pending=true。新进程核对原数据库和绑定，五个成员同事务 epoch 递增，然后真实提交剩余31个 WAIT。恢复阶段原 raw 文件实际缺失，另有进程启动与 raw 访问观察；原结果中新增 raw 读取、神经根调用和 native 启动均为零。

| 原实际记录 | 数值／状态 |
|---|---:|
| 正常路径 WAIT | 32 |
| 崩溃前提交／恢复后提交 WAIT | 1 / 31 |
| 恢复后新增 owner 操作 | 35 |
| 每条完整路径 owner 操作 | 45 |
| 两条完整模型路径神经根总数 | 8 |
| 两条完整路径 MAC 总数 | 2,477,056 |
| 原生启动 | 2 次成功、1 次已准入失败 |
| 总拒绝案 | 20 |
| 新配置 coverage_complete / tail_recovery_observed | true / true |
| training_updates | 0 |

真实失败路径损坏版本头，执行方返回非零退出。owner 消耗一次已准入操作且保持 failed，原位重试与恢复均拒绝。未得到可靠完成工作数，工作量和成功效用保留 null。WAIT 虽没有神经前向，仍按原声明支付 holding/dispatch 费用。

**范围更新：**“尚未看到任何 TAIL 提交后恢复”已经不符合最新主线。准确状态是：新 Calls4 场景已覆盖；原 H36 完整预算配置的 `coverage_complete=false` 和 `tail_recovery_observed=false` 保留。Calls4 最终进度为 `(0,2,2,0)`，文字与视频没有初始化；`all_modalities_executed_claim=false`、`common_semantic_context_claim=false`、`new_quality_claim=false`。提交前执行状态不明的 pending 崩溃、任意掉电与外部交付 exactly-once 仍没有由此全部证明。

## 2. 全局 NDU 已有可微数值原语，内容学习路径仍需接通

原件：[V3 README](../ndu_portfolio_continuation_20261229/implicit_ndu_autograd_v3/README_ZH.md)、[冻结核心](../ndu_portfolio_continuation_20261229/implicit_ndu_autograd_v3/frozen_source/implicit_ndu.py)、[原资格](../ndu_portfolio_continuation_20261229/implicit_ndu_autograd_v3/actual_rog_v3/results/QUALIFICATION.json)。

核心 Git blob 为 `1dbd1e2f1a2c53b5c91ac08be323028d7bf48dd8`。这是 `research/` 内固定支持、CPU float64 的参考原语。它解精确隐式方程对应的近似根，反向实现该方程对 continuation、softmax logits 和 rate 的一阶偏导。它没有逐条微分80次二分的比较分支，也没有支持 profile 参数、二阶导或离散 argmax 切换。

对 $s=\sqrt{1+\operatorname{Var}(y)/\Delta}$、$D=1+\Delta\rho+\Delta\lambda\tanh U$，源码实际计算

$$\partial_{y_j}U=\frac{p_j[1-\beta(y_j-m)/s]}{D},$$

并保留 softmax 概率路径。后者对共享参数的重要性已在实际依赖检查中体现；断开的路径返回 null，不被当成内容梯度。

| 原 V3 资格字段 | 实际值 |
|---|---:|
| 固定单步案例 | 7 |
| 共享参数链长度 | 3 |
| 独立参考比较梯度分量 | 172 |
| 标量值比较 | 8 |
| PyTorch gradcheck | 7 |
| 预声明拒绝 | 10 |
| 独立 Decimal 参考求根 | 366 |
| 原算子 trace 记录 | 185 |
| 神经模型／native／参数更新 | 0 / 0 / 0 |

最大原报告梯度与值绝对差分别约 `1.2210e-16`、`1.8959e-16`。64原子案例没有运行 gradcheck，其 null 字段保留，但进行了独立梯度参考比较。监督回执确认科学进程退出0、子树静止，原科学入口14.36655秒、监督子树14.85658秒。逐进程地址空间上限与整树内存保证分别报告。

### 梯度证明的实际含义

[有限图一阶误差证明](../ndu_portfolio_continuation_20261229/implicit_ndu_autograd_v3/gradient_error_proof/THEORY_SOURCE_ONLY_V1_ZH.md) 固定有限支持、参数邻域、profile 与离散动作分支。在 $\rho>\lambda\geq0$、$\beta M\leq1$ 等条件下，continuation 导数非负且总和至多

$$C=[1+\Delta(\rho-\lambda)]^{-1}<1.$$

对可信的真实实数根残差上界 $\tau$，根误差至多 $C\tau$；仅由根位置误差导致的局部导数误差含 $\Delta\lambda C^3\tau$。完整 DAG 递推还保留后继值误差、共享参数、直接 logits/rate Jacobian 和局部算术误差。

源码的 float 残差诊断与 gradcheck 没有给出这些全部严格前提。直接模型 Jacobian、浮点算术误差和训练质量不能填零。这里已经能讨论“接入一个正确的一阶 NDU 目标原语”，仍不能写成“全局 NDU 已训练了完整 HCSN”或“已替代所有 BP”。本次主线只改研究子树，也没有把该 Python 参考自动接入 Agentd 的生产 CellUpdatePort。

## 3. 规划费用有了明确、可执行的开发目标

原件：[成本控制 README](../ndu_portfolio_continuation_20261229/compute_execute_control_v1/README_ZH.md)、[完整推导](../ndu_portfolio_continuation_20261229/compute_execute_control_v1/THEORY_SOURCE_ONLY_V1_ZH.md)、[DERIVED_THRESHOLDS.json](../ndu_portfolio_continuation_20261229/compute_execute_control_v1/actual_rog_v1/DERIVED_THRESHOLDS.json)。

先前 27 策略比较的完整启动成本负结果没有翻转。原 NDU A 的生成效用较好，包含声明 setup 后仍输给三个简单优先级基线、胜过另外23个。最新新增执行仅以 Fraction 读取封存端点作精确派生，不新增模型、求根或策略执行。

共同严格递增 setup 映射下，$U_\pi=g(J_\pi-c_0-W_\pi/S)$。因此完整效用改善等价于 $J_\pi-J_b>(W_\pi-W_b)/S$。此处 $S=10^{10}$ ticks/CU，每个原定义的 completed native work 收费1 tick。源码将 binary64 端点按实际位值变成有理数，对严格整数条件使用 `ceil(x)-1`。

| 同问题、同计价下的原派生 | 收费工作单位 |
|---|---:|
| 保持已选生成路径时，保证严格正收益的最大额外工作 | 416,211 |
| 同条件下的必要整数上界 | 416,211 |
| 原实际额外工作 | 2,313,211 |
| 到充分上界至少需要减少 | 1,897,000 |

进一步把原同问题最优性 gap 纳入后，“任意可行生成策略”的必要整数上界也为416,211；这依赖原 gap 和同问题映射，不由某个已选策略的上端点单独推出。它不表示已经实现该工作量，更不等同 CPU/GPU 加速比或硬件价格。

这使 CTRL/LEARN 的下一工作从泛泛的“继续优化”变得具体：在保留原生成目标、合法动作和计价的情况下减少已收费规划工作，或实现有完整成本的计算—执行控制。理论中的计算边不再随意套一次 NDU 逆函数，因为那会改变原目标。元控制器的计算、加载、验证、通信及已发生失败成本也需要计入。

## 4. 对七族与本分支的实际影响

- **CTRL、ACT、MEM：** 可复用新 Calls4 的持久 tail 游标、同事务 fencing 和真实 WAIT 费用路径；原 H36、pending 未知状态和外部交付边界继续单独验收。
- **PRED、LEARN：** 隐式 NDU 一阶原语可以接到明确的内容参数路径；下一步必须给真实内容效用、完整参数依赖和新鲜未来评价。上述原资格没有参数更新。
- **VERIFY：** 用原报告和数学前提分别核对数值一致性与误差保证，保留失败 trace、null 和实际 gate；避免把有限差分一致性提升为整个网络的训练定理。
- **整体 framework：** 这三个增量继续支持现有 owner／journal／next-generation 边界。它们没有消除本分支识别的普通 provider、通用 CellUpdatePort、候选字节物化和可识别改进器实验缺口。

本次新增的 paired rare-transition 推导与精确枚举另在 [paired_rare_transition_verification_v1](paired_rare_transition_verification_v1/README_ZH.md) 中独立记录。主线原实验与本分支新实验的执行计数不合并。

# 后继设计：原 coupled-state 目标与冻结偏好诊断

状态：**仅设计，未实现、未执行、未预填结果。** 原 e668、11826、R1 账目及其最终 owner 不修改。

## 1. 精确问题

原 J(W) 由 W 产生输入、实际 400-state、物理支路和硬输出；冻结函数 psi(state) 产生 rho/kappa/A；随后计算原费用位置下的 C0、action CE、context CE。WEIGHT/BIAS/BASE/SCALE 冻结，psi 输入 state 随 W 变。本批所有 native mean 词下降、所有 y 词上升；rho/kappa 下降的精确代数正项超过 mean 负项。

下一问题是“当前 J 上升对状态偏好通道依赖多大”。不能先把 J 上升等同输出质量提升，也不能用 E 合项直接制造一个固定偏好的反事实端点。

## 2. 第一阶段：相同真实端点上的 shadow 诊断

新 profile 与原 frozen objective 并存，禁止修改其模块常量或 monkeypatch。

| 诊断 | 子值、law、费用和 cohort | 偏好词 | 输出含义 |
|---|---|---|---|
| C：coupled-state | 每个真实端点的原保存值 | 该端点实际 psi(state) | 原实际 y/J，保持原来源 |
| F：freeze-preference | 同一端点的原保存子值和 law，原费用 | 预先绑定 current 的 2 row / 8 组 rho/kappa/A | 新命名 shadow y/J，不是原端点已经返回的值 |

F 要做新的有限 scalar/CE 求值，必须另有冻结源码、输入 manifest、固定预算、记录与独立 reader。当前报告没有这些 actual。即使用保存值、不重跑 encoder，也不能把 F 冒作已有科学结果或新生成的物理端点。

F 输入绑定 current source/run/owner、全部三个 scope、同一目标摘要、原费用、完整 native primal tuple 和 conditioning。冻结实际三系数词；不能重新算 sigmoid 后称所得词为原 current 系数。原媒体、目标与原 archive 不改。

F 只固定偏好，候选的 event/action law 仍可变化，因此 F 的差额也不是纯质量效应。如果要固定 law，须另注册不同诊断，并明确 event/action/context 各切口；不得把不同切口相加后叫无重复的全因果分解。

## 3. 第二阶段：真实候选生成的配对方法

固定相同 current W、tower outputs、旧 observation、已暴露 target、两步 1/512 与 1/8192、F32 位移及 input-trust 门。只把以下 proposal 语义分开：

- C proposal：原 coupled-state 完整 J 条件伴随，含 psi 的 state 通道。
- F proposal：current 三系数词冻结，对 state 的该局部偏好导数为零；native child/probability、物理 state、生成 raw/output、readout、initial/input 的其余链继续完整计算。

F 是新方法，不能假称原冻结梯度全部不变。新 adapter 应有独立 source/profile/receipt。原 `ModalNativeAdapter.pullback` 的 full_state 包含 psi 局部链；新 adapter 显式输出零 psi-state 项，但不能把整条 physical carry 或所有 full_state 都清零。

所有最终接受仍使用**原 coupled-state 完整 J**。可继承原五词比较与 finite-set selection 规则，但新候选集合、预算和 normal 必须预先冻结。shadow J、梯度点积、较小 mean 罚项或局部 H 改善都不能替代原端点验收。

为保留原 proposal 资格，F 方向产生的实际 F32 位移还须通过原 coupled-state g_J 的精确 word-dot 正性门。未通过则真实记录 HOLD，不跳门。历史候选可以做第一阶段诊断，但不追写原选择。

## 4. 最小验收矩阵

| 结点 | 精确测试条件 | 来源/实现入口 |
|---|---|---|
| current 同点 | 同 W、同输入、18 硬输出与原五词先匹配，随后才产生新 bar | 新 outer 继承原 `iw_endpoint.run` 同点约束 |
| 偏好绑定 | C 用各自 root.state；F 的 8 组三词逐字等于 current 保存值，绑定 owner/cohort | 新独立 adapter，显式记录 frozen coefficient source |
| 反向差分 | C 含 psi-state 一次；F 仅该项为零，其余 child/probability/physical/input 完整 | 对照 `modal_native_adapter.pullback` 与 `gc_reverse` |
| proposal 资格 | 两固定步、同一 current、393216 项 word-dot、有限 F32、8×768 完整 input-trust | 原 `iw_proposal` 数字门保持 |
| 原完整 endpoint | 每候选 18 bundle / 72 payload、原 target-release 顺序、8 native forward、47 CE、五值 | 新源绑定原完整科学路径，不拿 shadow scalar 代替 |
| 接受 | 只按原 coupled-state actual J-word 严格提高及原有限集合规则 | 原接受 schema，不增加外部采纳 |
| 解释 | J、四 H、18 硬 joint 升平降、文本 descriptor、law/偏好/费用变化分开 | 新 saved reader，保持可失败 |

不能增加无限回退或自动改步长。新增 gradient/native context、内存、归档及绝对截止均需在新版本预声明；本设计不假设现有预算足以容纳所有对照，也没有授权运行。

## 5. 定理条件与可证伪预测

若偏好、费用及所有 law 固定，C0 在共同域对 children 单调，那么叶硬 joint 逐项不升会沿有限拓扑传播为 J 不升。固定正 law 与 eta>0 下，raw/normalized CE 都对 child value 单调。这个结论不覆盖同时改变 law 或偏好的当前比较。

固定 rho/kappa/A 的标量 F(y)=(1+rho)y+kappa*y³ 有 F'(y)>=1。`Δmu+A*z0²<0` 足以使新 RHS 严格小于旧 RHS，因为 `tanh²(z1)>=0`、`tanh²(z0)<=z0²`。这是实数充分条件；机器词结论还需各次求根的严格误差界。本次未执行它对应的新反事实求值。

具体可证伪预测：固定 current 偏好后，至少部分原 y 上升可能消失。若所有 y 仍上升，应检查实际 law/z 与新求值记录，不能继续把 rho 变化当单因解释。若原 J 仍提高、硬 joint 仍不升，action/event law 的重分配和其他原目标项仍需单列。任何结果都不会自动给出硬质量训练保证。

当前可交付状态只是设计完成；原目标和历史实际验收不改。

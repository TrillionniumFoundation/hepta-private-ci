# P15 可观测混叠：独立数学与源码范围审阅

本次只读固定理论/协议和 network.rs、direct.rs。没有训练、模型调用、回归、分组重算或读取 run-2 全部组成员；实际正组成员→sample/time 映射由 joint_review 独立完成。本稿不从“2529组/2560行”推断正组身份或数值。

## 1. 精确命题成立，但观察域必须固定

对同一 Cell、同一固定模型，在声明输入 X 的完全相同字节组 G 内，确定性预测只能为同一值 c_G。令组均值为 ȳ_G，则

\[
\sum_i(y_i-f(X_i))^2
=\sum_G\sum_{i\in G}(y_i-\bar y_G)^2+
 \sum_G n_G(c_G-\bar y_G)^2
\ge B_X .
\]

保存 binary64 输入/目标解释为精确 dyadic 数时，组方差与均值可以精确计算，公式没有浮点容差前提。正下界适用于任意只依赖同样 X 的非线性基 Z=h(X)，包括 P15；不是仅对八维线性模型成立。约束/正则可以另增加误差，但不能消除组内冲突。

原协议保持 +0/−0 不同、拒绝非有限值，属于保守的字节分组；不能把近似相同混成精确相同。零 B_X 不证明 P15 足够。固定候选是同一套参数和观察规则；逐行改变参数、使用额外隐藏状态、历史、随机上下文时，不能不重定观察域就套此分组。

## 2. 合法新消息到底可以减少什么

若保留原 X 并追加在预测时实际可得的合法 Z，联合观察 (X,Z) 将粗组 G 细分为 H，则

\[
B_X
=B_{X,Z}
+\sum_G\sum_{H\subseteq G}n_H(\bar y_H-\bar y_G)^2.
\]

所以新观察最多消除被分开的子组之间的均值差，子组内目标分散仍保留。Z=h(X) 不细分组，故 B 不变；真正额外上下文可能严格降低 B，原 B_X 不能继续当作扩大观察域模型的下界。

这个分解只是同一保存数据上的容量条件。它不保证该 Z 合法可得、不保证消息能产生这些子组、不保证有限参数模型能实现各子组均值，也不证明 free-forward/任务收益或泛化。样本编号、未来目标或 y 本身可以人为分开行，不能据此取得有效在线模型资格。若新表示丢掉 X 而不是追加，分组未必是细分，也不能直接沿用上述单调性。

## 3. 实际代码中的 X、y 和状态

- direct.rs:121–134 从 desired boundary 计算 v、q，再由 logit(q) 得到目标 drive y；没有预先扣除 phase/self/lower 项。
- direct.rs:136–158 的八列是 1、normalized self、四个 normalized lower、negative Call、Risk；随后才覆盖 upper velocity 并调用 reflected_law_step。
- network.rs:169–190 的 upper drive 正是 bias + 固定 gains 的 Call/Risk + self/lower 耦合。五维外部 input 只在 cell<4 时直接使用。因此当前 upper controller 在固定参数下确实是这些 X 列的确定性函数。
- State 包含 boundary、active、age、escape。Call/Risk 已是 Fields 对旧状态的观测，但它们不等于完整原生状态。相同 X 不能一般推出完整 State 相同；扩大到额外状态变量的模型属于新观察域。
- y 是目标 drive，不是 CE、最终 feature 或整条动力学误差。实际 velocity 还结合当前 boundary，随后 population law 更新整个 State。drive SSE 下界不能直接转成全动力学、任务损失或任何训练算法的不可能性结论。

## 4. 首步同步信息边界与可行方案的条件

generate 在 direct.rs:220–247 仅生成一次 initial，然后每个 force_example 在第112行 clone同一初态；Network::initial_state:143–155 只依赖固定参数。Network::step:158–192 明确所有 Cell 同时读旧 State，全部 drive/velocity 算完之后才进入 law 更新。

因此在该固定源码下，每个 example 的 forced 首步共享完整初态；lower 当步读取的外部 input 尚未通过“新 lower state”进入 upper。该源码事实不依赖组数。是否实际正 alias 恰发生在32个首步、各项贡献多少，仍须核保存组成员与行序，本文没有替 joint_review 做这一计算。

对同一 Cell 的相同首步，仅追加 time/Cell ID 不会提供区别。可能的改动包括真实 pre-step encoder 上下文、上下文初始化或分阶段 lower→upper 调度；每项都须明确预测时可用性、时序、来源/schema 和成本，并重新建立观察分组。没有证明任一方案必然提供足够信息。

**零新增系数 parity 要分情况。** 追加 encoder 分支若零系数时保持旧状态读取、归一化和求和路径，才有机会实际验证旧 profile parity。若改为 lower→upper 新调度，原有 upper/lower 耦合也会从 old lower 改读 new lower，即使新增系数全零通常也不等于旧轨迹。无条件上下文初始化同样改变初态。这两类结构变化不能自动继承“零新系数保持旧模型”的资格。

## 5. 原理论/协议的范围判断

已读 alias addendum 的方差分解及 fixed-model/额外合法状态限制正确。P15 协议将增广固定为旧五个 boundary 的15个二次项，正 alias 时不事后更换特征族；这符合预冻结解释。原投影/Schur/保护集公式另区分未正则容量、正则分摊和有限集保护，没有把新参数或 ridge 目标下降直接等同任务收益。

本次建议是把本稿的“追加合法消息细分组”恒等式及调度 parity 区别带入下一新 profile 设计，未要求改变已执行协议。原开发样本不能重新当独立确认；新增 feature 的闭包/授权、有限参数可实现性、真实自由轨迹和公平 BP 总成本仍需各自资格。原同 schema g4 owner/source 合同不会因保存矩阵增加列而自动扩域。

## 6. 固定读入身份

精确路径、字节数和 SHA256 列于 SOURCE_READ_PINS.json，七份原字随包：network.rs、direct.rs、coordinates.rs、P15 protocol、alias addendum、feature derivation、SOURCE_BINDINGS.json。主要源码 SHA 为 network 249e799bd92716d00b1717f381a1773a24f57e8a137894bb54f991a8acbf4d93、direct 091bd113cd087a0b788e1bcc3713f202f7f8431a8c88b0606306f3705ec72be0；alias addendum 46bc7cb5ff8c06feb1fe4f909d2ae70f6ee5552fd03b1e90499e50f9e25eb15a。没有用变动中的 main 替换这些固定版本。

## 7. 给下一 profile 的具体接口约束

Network::step 的外部输入确为 `[f64; 5]`，forward 接 `&[[f64; 5]]` 并逐步传入。force_example 不接这五维输入，仅接固定 net、共同 initial、cached primal、delta、Templates、position；lower velocity 来自 primal，upper velocity 被目标覆盖。现 COLLOCATION_ROWS 没有原五维输入，追加上下文不能从九列文件凭空补造。

coordinates.rs 的八个 effective系数逐项为 raw[24+upper] bias、raw[48+upper] self、raw[52+4*upper..56+4*upper] lower，以及两项 softplus(raw[36+2*upper]/raw[37+2*upper]) 正 gain；因此直接对应完整的 −Call/Risk 列，不依赖它们为常量，也没有在目标 y 上预扣这些项。此文件 SHA256 为 `1411219527ac31c24d6b63ea5d843e360eb1263990eef014392456027fa635df`。

这批固定19源输入不含 encoder/data.rs 和 Fields 实现的完整原件。本审阅没有给五分量擅自命名，也没有声称某个外部任务上下文已满足在线来源授权；joint_review 将按其持有的原执行源码补齐具体字段、维数、原样本与时刻映射。此处的5×binary64=40 B只是单步数值载荷宽度，不是实际队列/序列存储或通信协议成本。

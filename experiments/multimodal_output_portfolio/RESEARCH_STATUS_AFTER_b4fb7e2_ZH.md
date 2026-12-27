# 完整 NDU 反传、递归值域与七视频前瞻计划：新增实际进展

本片续接已推送提交 `b4fb7e2f41dad512a4c87a6e1333cd2a8f449cbc`。实际实验与源代码保持分别可辨，原先的 SOURCE_ONLY 标签保留；新增实际记录明确列在下文。主干此前审至 `beab161a409ec0c621d016065c632a7af905cae3`，没有将此时点冒称未来持续变化的 main。

## 1. 完整 NDU 反传已有一次实际纯资格

`positive_kernel_finite_horizon_v1/full_ndu_pullback_v1` 提供负风险 C0、action/context CE、共享参数有限 DAG 反传、MM4 向量端口与原 11 块训练 ABI 接口。源码清单 SHA256 为 `9418cd0e759feff6ca87ee32eacedd28d0c78715d483e46ea8076376e3f3e113`，13 份源、128389 字节。同行完整审阅保存在相邻 `full_ndu_pullback_source_peer_v1`。

固定纯资格首次执行 exit 0：10 组、133 项检查、89 个命名请求、80 个完整返回、9 个预期拒绝；69 个严格 C0 point、59 个 C0 forward、37 个 CE forward、22 个方向/坐标有限差分比较，与预先冻结矩阵一致。child wall 17.299336526 秒、CPU user/system 16.318191/0.352143 秒，峰值 RSS 20732 KiB，两流 498/0 字节。没有重试、改变步长或放宽阈值。

完整 `ACTUAL.original.zip` 为 2955183 字节，SHA256 `634431c9a4a5bd48213db6bdae48a8cdee2e835ecc552d41fae798283867aa31`，2619 个成员已逐件核原字、SHA、CRC 和 ZIP EOF，源前后相同。执行用独立 tmpfs 满足原 512 MiB 空闲门；结束即导出 ZIP、实际状态及控制原件到持久 workspace。tmpfs fsync 不被解释为重启持久性。

### 数学与实现变化

二原子核采用 `m=q*v_minus+p*v_plus`、`Z=(v_plus-v_minus)/(x_plus-x_minus)` 与

`(1+rho)*y+kappa*y^3 = m-A*tanh(Z)^2`。

完整反传保留 child values、两个原权重、两个 increment 和 rho/kappa/A 的九个独立坐标。权重规范化、增量尺度和风险项均进入导数；外置费用在原位置相减。共享生成参数既影响 child/value，又影响动作 logits 时，两条梯度必须累加。

原风险厌恶 CE 的符号为 `-log(sum(pi*exp(-eta*Q)))/eta`。如果同一个 Q 同时作为价值和 softmax(alpha*Q) 的 logits 来源，全导数为

`posterior + (alpha/eta)*(prior-posterior)`。

这说明固定策略下的正性与非扩张性不能直接推广为反馈策略全图性质；纯资格包含 alpha=eta 的精确恒等式及 alpha>eta 的反例构造。该构造不被称为实际 critic 的参数设置。

MM4 新端口实现 34 块、845542 个参数字的组合路径，并将一次更新映射回原有 11 个新块；旧 23 块保持原端口约束。每行 input/initial/readout 与跨帧 carry 的余切合并一次，保留费用、fixed support、raw log mass 和 context CE。纯资格未执行向量/native 路径；下一阶段仍须以真实 owner、新鲜 native tape 和独立方向导数核验。固定 hard payoff 的 output bar 为零属于条件目标，不能用作硬解码器可微性的依据。

## 2. 递归值域 profile 首次实际通过

`recursive_domain_profile_v1` 的固定资格首次 exit 0：7 组、50 项检查、39 请求、33 返回、6 个预期异常；wall 0.981922322 秒。完整 600808 字节 ZIP 的 SHA256 为 `b3db7cc95425bb7077029b548f5ccfb31148c36dfa53c3be6664ea8a36fcbb99`，104 个成员均已原字核验。

它把名义实数下界 `-2/5` 与实际 F64 字 `bfd999999999999a` 对应的精确实数 `-3602879701896397/9007199254740992` 分开。边界字在前者拒绝、后者接受，避免把十进制写法与保存字节的数值域混为一体。

原两原子正质量与尺度门给出 `K>=49/60`；在 rho/kappa/A 原 box 内，扩大值域保持正 margin、固定策略上界 `lambda<=20/21`。所有四个 current 动作、动态 root、Stop 和终端 gross/net、以及原费用逐一进入判定；费用预算 `c<=b/21` 对应本片推得的 Vcap 26357。该 profile 已用原 B2 的 baseline/shared 两行共四个节点合同完成两种值域解释下的八次准入。

这项实际结果仍是明确模型合同与保存输入的资格。新的值域尚未接入 live MM4 adapter；raw mass 和整张 IEEE 图的向外误差项保留未知，未来全图生产准入未打开。

## 3. 七视频实际计划已生成，尚未选窗

`prospective_modal4_20261227/public_plan_actual_v1` 保存 ROG 实际 normal `1a2b8648098-49c7-b5` 的请求、exit 0、完整两流、10 份产出原件，以及 163 份源前后相等的核验。

实际 `PREPARATION_PLAN.json` 为 2136 字节，SHA256 `c11fb2349a1cefd9e9118669e96d4449f7e1dbd4c049a8a48854620256bd9141`；其内部计划身份为 `fd694da956c63607a8a129b0a88496b89c0d7338768ceb0b04fbeab894bceac8`。文件 SHA 与内部 identity 各有用途。原 encoder lock 的 454845 字节及 SHA `93db30c583ed5b22ea5394308315c2fa9f77d6997e4c65b4ac6992c8bcd6d538` 不变，原 null 反向计划字段不改。

冻结模型、七视频 inventory、完整 window SOURCE_MANIFEST、原 window PROTOCOL 和已准入 CPU encoder lock 共同绑定该计划。这个阶段只读元数据，没有新窗口、encoder、生成或 target 调用。首次 selector publication 必须在选窗前固定上述 plan identity 和原 lock 描述符，并由其原 normal request 绑定。

桌面 checkpoint receiver 原 job `1a2b790494a-d253-3db68` 的实际请求、源码、PLAN、终态已恢复；四份运行产出的 transport receipt、binding、RESULT、PROCESS 也已原字读回。selector 中 exporter job 仍使用原 `1a2b742e59a-d253-3d4b6`，receiver 仅证明运输。完整原 checkpoint ZIP 没有重新导出或重新执行。恢复过程及当时未解字段的历史版本保留在 `selector_binding_recovery_v1/v2`，最终新绑定另行追加。

下一实际链为七视频选窗与 28 份观测输入、固定 CPU28 encoder、生成 G、独立回读 R、受控目标交付 T、评分 S。各阶段的源、次数和资源合同保持原冻结身份；出现失败保留原件，不补换视频。

## 4. 当前研究判断与剩余关键距离

Encoder 初值加连续生成状态、NDU 递归效用和动态输出资源控制的组合有可实现的数学对象；当前工作已提供有限实例、严格局部算子与可组合反传。Merton 的类比应落在受约束控制、继续/停止与资源分配上，不能从金融组合解析式直接推出全模态大模型的全局最优解。

原 B2 shared 的递归 NDU 为 0.7401673022938778；相同外部 CE 下 shared 为 0.8021760374608686，最优静态 mask9 为 0.8164151459538317，差值为 -0.01423910849296306。该实际结果仍未证明动态方法端到端胜出。新方法必须补足真实向量完整反传及同容量 Direct 比较，再观察固定七视频结果，才能讨论收益。

仍开放的实质工作为：真实向量/native VJP 资格、固定效用与可学习系数的目标区分、完整训练端口实测、7 视频前瞻链、全模态模型规模和跨任务外推。HIA 有助于以明确 ABI 实现与审计底层动态、解析核和 VJP，但语言本身不替代这些数学与实验任务。当前没有据此宣称所有 blocker 闭合、生产可用或持续运行时长达标。

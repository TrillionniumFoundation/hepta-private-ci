# 源级提案：独立语义残差与真实读取点

本文件是尚未执行、尚未安装的结构提案。没有生成系数、sidecar 参数工件或新模型；没有调用 NumpyPolicy、HIA、Actor 或 native owner。其依据是已经绑定的 Q147 原任务源码和 V78/V79 保存结果，适用模型是 `joint-policy-v1` 研究任务，不是 Pocket4 的 A[4,768] 工件。

## 1. 保持原模型表示的显式扩展

原 `NumpyPolicy.predict(public,state)` 在 `represent` 后计算四维 out，随后将前三维用作 WAIT／READ／REPAIR continuation，最后一维经过 sigmoid 生成 Belief 和两个 SUBMIT 得分。原函数结尾是明确的接入位置：

\[
q_1'=q_1+z_1^T\phi(public,state),\qquad
q_2'=q_2+z_2^T\phi(public,state).
\]

其余 q0、q3、q4、q5、Belief、logit、mass、bank 和整个原 represent 程序保持原值。实现时应把残差分支放在独立的、源身份固定的 wrapper 中；原 `joint-policy-v1` 仍由原 loader 装载，wrapper 自己验证扩展合同。直接向原 JSON 增加一个字段不会让旧 `predict` 自动读取它。

这里 Q1=WAIT、Q2=READ；Q4/Q5 是 SUBMIT_0/SUBMIT_1。不能把这个双 continuation 分支直接称作 Pocket4 的 Call/Put 价值头修复，也不能将其称作已经优化终止动作的风险通道。

## 2. 参数布局：十个逻辑槽位，八个可编辑槽位

为保持 V78 的五特征×两通道对应关系，可以定义一个独立 F32 tensor `semantic.q12`，shape=[2,5]，行顺序 `[WAIT, READ]`，列顺序与 V78 TAP_NAMES 完全相同。具体映射不能依赖自然语言猜测：

| V78 特征 | WAIT/Q1 的 tensor flat index | READ/Q2 的 tensor flat index | 系数状态 |
|---|---:|---:|---|
| remaining_ticks | 0 | 5 | 两项可编辑 |
| information_age | 1 | 6 | 两项可编辑 |
| completion_next_boundary | 2 | 7 | 7 固定为 F32 +0 |
| broken_remaining_ticks | 3 | 8 | 8 固定为 F32 +0 |
| remaining_latency_charge | 4 | 9 | 两项可编辑 |

V78 的报告顺序是 feature-major；上述存储顺序是 head-major。必须由这张固定映射转换，不能直接把报告的十个 μ 按顺序写进 tensor。

两项固定零来自源级语义，而非只从 129 个状态上观察到的零：`joint_task.legal` 明确 READ 合法要求 pending=None 且 broken=False；而 completion tap 判断“现有 pending 在下一边界完成”，broken tap 判断当前 broken。因此在任何合法 READ 得分比较中，二者必为零。省去这两个自由度保持合法动作语义，不声称任意非法动作输出的十参数表示等价。

八个可编辑槽位不是对所有可能修复的最小维数定理。若目的仅是突破这一条保存的对偶障碍，information_age→Q1 的单一新增系数已经有非零 μ，V79 给出的支持子系统严格阈值为负方向幅度超过约 0.00497388559425；这仍不保证 full18545、原预算、数值实现或 NDU 收益。完整八槽结构的价值是忠实容纳本轮已测的所有非结构性零列，而不是先假定它们都需要被使用。

## 3. 五个特征及 producer 字段

设 t 为 state.tick，T=6，ℓ 为已完成 history 的最大 observation_tick，空 history 时 ℓ=0：

| 特征 | 精确定义 | 当前真实 producer 字段／形成点 |
|---|---|---|
| remaining_ticks | (6−t)/6 | Owner state 的 tick；`successor` 每次 continuation 增加 1 |
| information_age | (t−ℓ)/6 | Owner 成功完成读取后向 history 写入 observation_tick；使用完成时间，不是 source_tick |
| completion_next_boundary | 1[pending≠None 且 due_tick=t+1] | 当前 state.pending；只描述已经存在的 request |
| broken_remaining_ticks | 1[broken]·(6−t)/6 | 读取失败使 broken=True；REPAIR 使其 False |
| remaining_latency_charge | latency_price·Σ duration[k]，k=t,…,5 | 已公开的确定时钟 duration[6] 与 latency_price |

`joint_task.Owner.step` 在 due boundary 才调用 content adapter，并经 `successor` 更新 history/pending/broken。wrapper 使用调用时已经传入的 state，不新增内容读取动作。选择 READ 后才会生成的未来 pending，不属于当前 completion tap。若要研究“候选 READ 的下一边界完成”，必须另行命名和冻结不同特征，不能沿用本轮列。

原 public36 已包含 tick/6、budget/3、elapsed/9、charges、broken、pending 标志及剩余 delay/2、最后符号／可靠度、费用和六段 schedule；joint public43 再增加六个 drive 和 prior_distance。新分支使用这些公开量和已有观察历史，不依赖 case_id、state_id、原 witness、target、Oracle Q、真实隐藏状态或 raw_laws。

## 4. 已保存数据与候选数据的角色

| 数据 | 合法角色 | 不应承担的角色 |
|---|---|---|
| 固定 parent artifact 及 producer 源 | 保持原表示和输出口径、验证完整父身份 | 不能用 caller 自报的 SHA 代替实际 owner 持有的工件 |
| public + policy-facing state | 纯 causal tap 输入 | 不能从 pending payload 或 teacher 值补出新观察 |
| packed IDs、分组成员、target/competitor | 离线构造完整约束、确认比较方向 | 不能作为在线 feature 输入或按已知目标开关残差 |
| 原 λ、g、V78 μ | 诊断指定表示范围和必要幅度；规划待评价方向 | 不能替代 full18545／完整行为质量检查 |
| raw_laws 和保存基线 value | 后续独立 evaluator 使用 | 不进入 wrapper 的 feature 或 coefficient 读取路径 |
| 未来 8 个系数 | 必须在正式参数工件中显式保存并单独绑定预算 | 本次尚未选值、拟合、写入或生成工件 |

恢复的 `COMMON_REST.zip` 中原 `SHARED_R3_MODEL.json.gz` 可以作为已知 R3 lineage 的字节来源；它不自动等于后续想比较的 E6 parent 或 Pocket4 生产模型。候选前必须冻结实际选择的完整 parent、baseline policy、参考几何中心和原字节，不能在 R3 初始化、E6 行为基线与生产 parent 之间切换称谓。

## 5. 数值实现合同必须先明确

本轮 V78 将原 JSON 数字先解释为 binary64，再独立按位解码为精确有理数；time/age 使用整数除以 6 的精确定义。真实 `Owner` 传入的 public 对象已经含普通 float。诊断 `prepare_public` 只接受原 JSON NumberToken/int，不能不加说明就把在线 float 塞入该接口。在线实现需从实际 public binary64 word 做精确 lift，并绑定与原 JSON 解释相同的位型。

一个清楚的待实现数值 profile 可以是：读取八个 F32 系数并精确 lift；按上述定义得到五个精确 tap；对每条通道作精确有限点积；将原 q_r 的 binary64 word 精确 lift 后相加；最后按声明的 RN-even binary64 一次舍入。精确零残差应直接保留原 q_r 字节，避免改变 signed zero。这个 profile 在此只是明确规格，尚无已发布的 HIA kernel 或当前 runtime 资格结果。

若改用普通 F64 求和，应另行冻结顺序、是否 FMA、underflow/fenv 和误差界，不能声称与精确 profile 相同。原 Q147 的 RN32 reserve 只覆盖旧 147 个坐标；新系数、特征解释、残差累加和最终加法产生的误差必须进入新动作裕量条件。

新增 tensor 的 40 B 参数负载也不意味着只需 40 B 工件。它还需要版本、父工件身份、shape/dtype、tap 源、numeric profile、read-set 与新参数预算的真实装载合同。原 196-head radius 未分配新增八槽预算；V79 的 raw H=I 系数几何不是自动的模型有效权重几何。

## 6. 对接现有 HeptaRuntime 能力的具体界线

现有 cohort3072 是“既有 F32 tensor words 替换”，可在一个已存在并由真实 owner 装载的固定 shape sidecar 上承载八词编辑；它不能完成首次创建 semantic.q12 或把该 sidecar接入旧 policy。首次结构创建／注册和后续参数替换应有各自可验证的实际返回与 owner generation，不能把前者隐藏成后者。

现有离线 Q147 CommitPlan 检查可以借鉴 parent/generation/return-bits 的绑定方式，但其 `publish_atomic` 回调不是一个已经存在的生产接口。HIA 的 retained-read 也不自动证明 wrapper 正在被实际 owner 使用。发布所需的具体缺口是：新 envelope loader、固定残差执行器、实际 parent+sidecar ownership、候选 evaluation 返回位型与事务式切换／回滚的同一 generation 绑定。

在这些接口明确以前，下一项实质工作是源级完成该最小 wrapper 与其 numeric profile，再用现有 177-world 原件进行完整约束及保留行为评价。无需重新训练 body；也不能因采用了新分支就免除独立质量验证。

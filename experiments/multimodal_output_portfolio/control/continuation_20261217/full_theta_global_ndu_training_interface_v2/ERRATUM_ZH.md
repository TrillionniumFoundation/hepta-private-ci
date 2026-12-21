# global NDU 接口 v1 的静态补充

本补充保留已发布 DEL 3aac94cc8522e1f5103e81f055ddb6c6b4309976 的六件原字，修正未来可执行化的接口歧义；没有改变原科学门或执行任何模型/测试。T 全文静态审阅提出的具体问题在此逐项采纳。

1. **reference capture 计费。** ArchiveAnchors 只读实际档案，不跑forward。八个已计费 quality build 各自产生一次 detached SoftReferences；八个 objective build 复用它们。不能从head SHA或离散payload恢复未量化soft值，也不能偷偷额外跑八次capture后仍记十六graph。为 canonical alias 准备首层反馈时，先收集八个首refine head，再按原payload索引消费；总head仍76/context，但这个新顺序/commitment映射要独立功能验收。
2. **全局平均一次。** 最小per-context接口返回不含1/8的root值/梯度，24目标VJP按臂累加八项再除8一次；quality约束VJP不平均。如果未来采用已经含whole-cohort mean虚拟根的GraphSpec，其cotangent已含根类prior，绝不能再除8。
3. **formal logits边界。** floor-mixture的(11/16)p_k(s_k−p·s)是实数/声明lift下p=softmax(logits)的导数。实际F32 policy还含1.5*tanh(linear)与保存F32字重新归一；真实theta链另含1.5(1−tanh²)、head/flow Jacobian及数值舍入语义。data-only真实DAG测试不因此变成硬F32→theta导数证明。
4. **cold receipt 数据依赖。** ActualCandidate、FrozenSelection与selection调用显式绑定完整九候选cold receipt；独立receive同时消费warm/cold receipt。正文的“先验全部cold”不能只靠调用者口头承诺。
5. **text feedback ≠ text分支全部零。** v1“text class导数为0”只指固定feedback项（及受保护c/head0），不指该分支后续flow、policy和非文字head对自由参数的导数；这些必须继续回传。
6. **名称和非光滑项。** COMMON_PLAN.unimplemented的cold_three_role_verifier更正为cold_complete_nine_candidate_verifier。joint min的已声明超梯度不是每个方向的真正方向导数；后继FD应选unique-min点、保持tie的方向，或独立比较min的方向导数，不据普通中央差分误判。

INTERFACE_SPEC_v2.py 是完整接口后像，仍只有Protocol/dataclass，不是训练实现。调用计数、三臂、48列、72 VJP、2448收缩、3次LP、9warm+9cold家族及全部原门均保持。共同thetaF与资源合同仍未绑定，ready_for_dispatch=false。

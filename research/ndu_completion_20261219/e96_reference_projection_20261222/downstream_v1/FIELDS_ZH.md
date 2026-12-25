# E96 保存输出到稀疏求解器：字段、符号和尺度

## 1. 交付范围

本包给出 112 行纯抽取函数、薄保存数据调用器与明确位长预算，不建立新 owner，不在本次源码工作中运行 rank、LP、模型、梯度或端点评测。新的端点混合合同另交，不阻塞本次保存数据诊断。已从实际三份 projection 读取字段/位长，未求新 γ/z；不选择新块半径 ρ。

上游科学来源仍是已冻结的 core_v1 与 driver_v2。下游直接复用已发表且 15 个有限案例实际通过的 sparse-nullspace 实现；该有限资格不等于已经在真实 E96 矩阵上求解。SOURCE_BINDINGS.json 区分已读源字节、已发表身份和未来实际结果的必要绑定。

## 2. 四组导数的唯一对应

令旧坐标为 image_refiner.2.bias 的 64 个参数，新坐标为 image_refiner.0.bias 的 32 个参数。输出字段已经按以下顺序排列：

| i | E96_PROJECTION.json 字段 | 本文记号与单位 | 下游用途 |
|---|---|---|---|
| 0 | old_rows[0] / new_rows[0] | a₀ / b₀；全局 root net CE 每参数单位 | 最大化的根目标 |
| 1 | old_rows[1] / new_rows[1] | a₁ / b₁；mean quality 每参数单位 | 非负辅助方向 |
| 2 | old_rows[2] / new_rows[2] | a₂ / b₂；**负** mean pixel error 每参数单位 | 非负表示像素误差下降 |
| 3 | old_rows[3] / new_rows[3] | a₃ / b₃；**负** mean expected MAC 的 anchored 参考导数 | 非负表示参考 MAC 下降 |

因此稀疏 API 的矩阵必须是 B=[b₁;b₂;b₃]，根行是 b₀。不能再次对第 2 或第 3 行取负。E96_COST_EXTENSION.json 的 new_cost_gradient 是正成本 c_new，故必须逐项核 new_rows[3]=−new_cost_gradient；old_cost_gradient 同理。

BIT_BOUND_ZH.md 根据实际行位长证明返回值上界，并显式提出 raw 输入 4096 位、返回/保存证明 32768 位的新预算。原已资格两数学核不改；新 profile 未执行，不继承旧 4096 位溢出案例的结果。

这些是原单位的导数。它们没有除以 L1 范数、κ、半径、t 或任何旧对偶权重。max-min 严格方向中使用的行归一化属于另一份证明；不能把归一后的行冒充这里的原目标导数。风险参数 5、严格方向 κ、稀疏见证 γ_z 是三种不同量。

## 3. root 梯度不是条件 CE 的平均梯度

固定 core/e96_projection.py::Aggregate.finish 对 512 行返回的浮点参考量作确切有理聚合。记每行 moment 为 M_x；其定义已经含原 net reward 和风险参数 5。则

a₀,b₀ = −(Σ_x ∂M_x)/(5 Σ_x M_x)，
a₁,b₁ = (Σ_x ∂quality_x)/512，
a₂,b₂ = −(Σ_x ∂pixel_x)/512。

不能把第一式换成 −(1/512)Σ_x ∂M_x/(5M_x)，也不能从 mean conditional CE 的变化倒推出它。new_dual_projection 是 b₀+Σ_j λ_j b_{j+1}，不是 b₀；new_projection_L1 也不是新增块的可实现收益。

core/e96_cost.py::CostExpansion.finish 的新成本导数来自全部 5120 个 I 前缀的固定锚定延拓；其中包括 3200/512、原 p0/actor0 的整数权重、固定输出权重 W、隐藏 tanh 因子以及已定义的 normalized actor2 锚点。它不是对 q+ 整数阶梯求导。固定 W 必须来自同原 STEP600，不能仅凭旧 c 切片相等替代其来源核验。

## 4. 抽取函数的输入与输出

e96_sparse_fields.py::extract(projection,cost,strict,observation) 只返回以下三个键：

    {"schema":"hepta.sparse-nullspace.input.v1","B":[3×32 pairs],"b0":[32 pairs]}

每个 pair 是规范 Python 整数 [numerator,denominator]；分母正，已约分。元数据保存在独立 observation 中，不能加入 solver 的严格 wire 对象。函数用原 hex 字段精确转码，不使用 float、Fraction、行重标度或求解器。

完整路径需要 736 次规范 record 读取：projection 256+128，旧 strict 192+64，cost 64+32。单次 record/输入位上限 16384；新 wire 的 128 个分数还必须逐一通过**现有 sparse API 的 4096 位上限**。成功观察为 mapped_only，绝不叫方向已验证或科学已完成。

若新数据超过 raw 输入 4096 位，函数明确拒绝；不得默默扩大输入域、舍入、归一化或将拒绝记为 inconclusive。新返回位 cap 的理由和证明独立写出，原时间/运算门保持；任一预算触发仍是 incomplete/rejected/failed，不是 Γ=0。三种子完整映射共 2208 record 读取，0 新 Fraction；整数解析/GCD 的位操作不冒充已逐条计数。

## 5. 抽取器没有替代的实际来源门

调用前须保留并核对实际 E96 H0/三终态/双 EOF、完整 owner/driver RESULT、每个 seed 的输出 SHA 和实际源身份。只检查 JSON 中 complete=true 不构成来源证明。原数据是保留的 512 训练行，不是未暴露 holdout。

以后形成候选时，每个 seed 的 strict 原件和槽必须继续通过原 backtrack_math.admit、margin_certificate.verify_saved、strict_slots.verify；本函数只核旧 64 原始有理行精确相同，不重算完整 primal/dual 证明，不核旧候选字值、RNG 或实际模型角色。它也不重新计算 E96 的 AD 或 dyadic 矩阵累积。

成功后按现有 sparse_nullspace.solve(document) 与 check_saved.check(document,saved) 分别执行、保存实际结果及各自费用。独立 checker 通过不能替代 constructor 的实际费用凭据；constructor/checker 未完成时不得形成候选。本次源码封存不调用这两个 API；仅在 Root 审阅发布并实际派发后，薄运行器才按固定请求调用它们。

## 6. 稀疏结果的分类

| 保存结果 | 可用结论 | 不能推出 |
|---|---|---|
| constructor complete/positive 且独立 checker complete/passed/positive | Bz=0，b₀z=γ_z>0，||z||∞=1，support≤rank(B)+1≤4 | 新端点五门已过、全局最优、该稀疏方向在整个盒内最优 |
| complete/inconclusive 且独立复核行空间表示 | b₀ 在 B 行空间内；本纯新块零空间方法没有正根见证 | 扩大旧+新空间无收益、所有旧最优 dual 被消去、Γ=0 |
| incomplete/rejected/failed 或 checker 未完 | 保留原失败/部分费用，未获该方法见证 | 零收益、不可行或实际五门拒绝 |

已保存旧 λ 的新块投影非零也不证明收益。旧对偶面消去/切锥 Γ 是另一个诊断，不能混入当前 E96 请求或本纯映射函数。

## 7. 原始参数字与 activated hidden 必须区分

E96_COST_EXTENSION.actual_fixed_weight_binding.full_model_identity 绑定全部 21 角色的 shape/dtype/SHA；其中新可编辑角色是 parameter::theta.image_refiner__0__bias。该输出**没有**保存其 32 个原始参数字。

候选形成前必须从同一已 pin STEP600 checkpoint 的 parameter::model.theta.image_refiner__0__bias 读完整 shape=(32)、binary64 原字节，并核同角色 SHA。原 64 字来自已验证 strict 原件。两者必须来自同一原 STEP600；不能从先前接受的 64 维候选起算新的导数基点。

E96_REFERENCE_VALUES.npz 中 hidden 是 512×10×32 的激活值，不是参数偏置。不得用 atanh(hidden) 或隐藏数组重构参数。尤其 h=±1 的锚点按已定义常值延拓处理，不能计算无限 atanh 后假定得到原 bias。

## 8. 当前可直接复用与仍须冻结的部分

现有求解器的输入格式、原 raw 输入 4096 位和 10 s / 50000 Fraction / 200000 operation 门不改；返回/证明读取的 32768 位 profile 是明示的新候选。本包不新增 owner/资格框架。实际 E96 JSON pins 已由原完整 MANIFEST 固定，薄调用器须重新全读核验；仍待下一阶段独立冻结的是新参数字读取、ρ、96 维候选/余量记录与预算，以及原五门执行器的两个允许改动角色接线。这些必要数学合同将另交，当前薄调用器不会形成参数候选。本包没有声称这些实际执行条件已经完成。

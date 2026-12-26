# full885：现有原件的最小诊断解释表

只绑定科学源 c0717866a4927851fc741f32d57443da53e2be7ef1909dbd9575c26a70c2dfd3 / 执行器 c2bcb9d7d4c208aa45f8795df4b6d9f45f44a9d2c3fe397ebecdb16208c9f848。本文仅静态核查可读字段，未读取新实验数据、运行模型/ROG、修改源、增加日志或改变选择规则。下列派生量只能在原件完整性核验后按实际保存值填写。

## 1. 九块及“全885”的准确含义

| 参数 | 形状 | F64词数 | 接线 |
|---|---:|---:|---|
| encoder_w | 64×5 | 320 | 可见输入减固定mean后的编码 |
| encoder_b | 5 | 5 | tanh前偏置 |
| body | 76 | 76 | 物理动力学及初始8边界 |
| adapter | 8×6 | 48 | encoded5→初始8边界残差 |
| driver_raw | 2×5 | 10 | QVI held-input执行器 |
| actor_w | 15×3 | 45 | 边界8、编码5、时钟2→动作 |
| actor_b | 3 | 3 | 动作偏置 |
| head_w | 8×42 | 336 | 共享token10+缺失像素32输出 |
| head_b | 42 | 42 | 输出偏置 |
| **合计** | **九块** | **885** | 全部进入统一梯度与提案 |

**160个结构零词**：32个masked输入位置的observed与mean都固定0。因此centered相应列为0，encoder_w梯度=centered.T@raw_bar的对应32×5=160词结构上为0；它们不更新不是断链或退回78维。两context也不可能独立辨识全部885坐标。

现有RESULT没有逐块更新统计，但保存了完整当前参数、九块梯度、三个提案、每轮CHECKPOINT。每块只需读回：gradient L2/maxabs、其平方范数占全885比例、proposed与accepted Δ的L2/maxabs、数值非零/原字变化词数、±16盒面词数。字节变化与数值变化分开，避免把正负零算成收益。全局scale=max(1,||g||₂)共用；某块步小可能由其他块主导归一化，不代表它被固定。

## 2. 四类接线的判别

| 类别 | 已有字段与只读比较 | 可解释的现象 | 不足以推出 |
|---|---|---|---|
| **Encoder表征** | 同context的forward.encoder_raw、encoded；encoder两块梯度与实际Δ。输入/mean保持原身份。 | 参数是否改变了当前两条输入的编码；raw改变但输出原字不变；结构零或当前输入不可见方向。 | 两样本的表征不变≠全类无容量；接近tanh端点不单独证明精确零导数。 |
| **初态、first-passage/reset** | root.state四数组；每segment保存的16个Step之boundary、drive、target、velocity、observations、events。reset质量是该步旧state.age[:,:,0]；escape增量从相邻保存状态相减。 | adapter/body是否改变初态；边界、首达通量、FIFO释放是否响应；是否主要改变边界readout而通量变化很小。 | body梯度非零不证明首达机制带来净收益；累计events可含重复reset，是通量计数而非“至少一次命中概率”。 |
| **Actor与可见核** | node.policy/soft_policy、signals[action].probability_plus、path_law.mass及work；反向actor_score_norm、actor_input_norm、visible_kernel_input_norm。 | 真实depth分布、边后代mass及平均费用如何变；政策变化与净CE是否同向；保存的相关反向链是否非零。 | NDU action_posteriors、external.terminal_weights、context_posterior是风险信用，不能当执行频率。全树counterfactual算力不能充作一条部署路径成本。 |
| **共享Head** | node.readout/outputs；Terminal.probabilities、target_probability、mse、conditional、target_posterior、value；head两块梯度/Δ。 | token正确类概率、图像MSE、终端CE各自变化；相同readout强制相同共享仿射输出；改善是否被路由/费用抵消。 | 自由终端oracle不证明共享盒内head可达；单看MSE或梯度不能分解完整NDU收益；本片不是实际PNG或自然四模态codec。 |

物理质量按每cell分别核active.sum+age.sum+escape，保留原1e-9准入容差，不做隐藏归一化。八cell各自质量1，总和8不是错误。reset沉积分布还依赖boundary；只看释放质量不描述全部沉积形状。body可用原切片分组：0:20输入权重，20:28偏置，28:44观测gain，44:52自身反馈，52:68跨cell耦合，68:76初始边界；无需新反向。

当前每图2context×21nodes共享同一head的9列增广特征与42输出列，不是每叶独立头。原件可直接验证相同feature/相同输出或训练前后变化；不需要、也不在本说明里新增rank/oracle求解。

## 3. 停滞先归到实际接受门

先读baseline_ce、initial/final_dynamic_ce/ndu、restoration_iterations、ndu_iterations、stop_reason，再按每轮三个trial_decision归类：

1. **model_rejected**：定位对应call_failed/failure_prefix和attempted/completed。没有完整返回图就不补造终端评分、完整轨迹或零费用。
2. **提案零变化**：比较保存的实际proposal与当前参数，区分梯度零、盒面投影、F64分辨率、160结构零；本stage仍执行三个提案，不能退款。
3. **Phase I无接受**：三个完成提案均未超过current CE+1e-10；正增益≤margin与真正下降分开。只说明这三个固定步长不合格，不证明没有下降方向、全局最优或整个模型类不可行。
4. **Phase II无接受**：逐项区分CE跌破固定Emit3、CE合格但NDU未超过current+1e-10、两者皆不合格。Phase I改善不能当作Phase II收益。
5. **没有Phase II**：实际训练使用的是external梯度；资格的NDU反向不等于已做可行后的NDU更新。达到16轮也只是固定上限，不是收敛证明。

动态路径费为4+18*depth，独立Emit3为3；非终点A/B各有1/16 floor，Stop至多7/8。输出/状态改善仍可能被额外费用或被迫refinement抵消。外部CE不能用gross CE减平均费替代，使用原完整path law及已保存外部CE。当前共同NDU函数C₀(h)的权重固定，数值系数随真实状态改变；driver_raw不更新偏好权重。

所有块共同改变，现有结果能作变化定位，不能作每块独立因果归因。聚合梯度很小也可能是context/路径抵消；未保存逐边余切或逐context参数梯度，不能声称已把原因唯一分解。

## 4. 原件定位，不新增证据格式

按events的before_call/after_call/assessment_validated/trial_decision，结合ITERATION_XX、step_result*、CHECKPOINT_XX内的parameter_id和operation_ids绑定同次返回。算子原件在call{operation_id:05d}_{name}/RETURN.json；typed结构用dict_items/fields/tuple与本RETURN内object_ref，数组在arrays/<SHA>.npy。先核清单/SHA/shape/dtype；不能跨RETURN把object_id当同一个owner。

forward保存完整树和每条Rollout的全部Step；ndu保存Terminal、action_values、implicit_steps等；external保存外部风险信用；path_law保存真实路径mass和费用。reverse三元组保存九块聚合梯度、输入余切、诊断字典。Python float原hex与数组原字为依据，不用报告小数倒推。

仅对完整返回图做全图诊断。失败只使用已持久化前缀，硬杀/缺失原件不能从源码重建为测量。本文不预填实验数值，不把两开发context或旧16/517重标为新holdout，不声明自然训练闭合。

## 固定源码依据

桥文件均由c071清单绑定：fg_parameters.py、fg_engine.py、fg_retention.py、fg_step.py、fg_scientific_stage.py、fg_inputs.py、vendor/external_objective.py和external_adjoint.py。

原closure Git blobs：weighted_control_core=a78706833a65a63560d5a4f7dffdb537f041a3c9；weighted_control_objective=fe2858e7834bccdca8fff6a1f4bff2f792c48400；weighted_control_adjoint=50a91e344afe653aee14cc38217c61400f672ffd；all_boundary_core=41f5ef7f0e655c21642974e721c5d7180b1b06e6；controlled_qvi=df6aa785c4f14135ee46108f8dcd638b41baa36d；qvi_batch=740f0f1cb1ce7e3231e62ab99c062a9fcda50e8a；conditional_terminal=210f1f51933a7fe2ac750dd5944350fc6ac79ebd；path_law支持=d7d75c262fadfafa75b846c3924369e938be9fa2。固定C₀说明包c1684ae8befe4dbba8635f8a7e724ab7937c9711不增加新数值证据。

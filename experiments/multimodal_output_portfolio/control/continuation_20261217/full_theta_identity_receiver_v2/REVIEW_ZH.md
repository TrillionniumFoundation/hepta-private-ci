# 身份接收器 v2：保存包层级修正

## 失败归属和原件

v1实际失败是我编写的接收器把 PAIR_FROZEN.candidates[arm] 错当成 proposal record。ROOT唯一原接收执行 session24322 正常 exit1；保存 FAILURE 的 error_type=KeyError、error='objective'、2488224 independent checks、137080467 B 已读。这个数量是失败前缀，不是完整验收通过。

原 producer 已正常保存正确结构，不能把接收器缺字段异常说成原实验失败，不能修改原 PAIR_FROZEN 或 RESULT 迎合接收器。v1源码e114fa…、DEL d3a168…、actual_one/FAILURE.json全部保留；本包复制其167B失败原件并固定SHA，绝不覆盖v1输出。

## 从真实源和原件逐字段核对

已完整重新读原 driver 546–585 和 PAIR_FROZEN全部12589B（598dc0正常exit0），并在9ba9bd纯元数据读中核两臂的真实对象。driver 565–574 先将 proposal的checkpoint、layout、gradient、gradient_layout写为文件，然后保存：

PAIR_FROZEN.candidates[arm] =
{ checkpoint: file_pin, layout: file_pin, gradient: file_pin,
  gradient_layout: file_pin, proposal: original_step_record }。

RESULT.checkpoint_pins[arm]同样是这个五字段wrapper。PROGRESS_FINAL.proposal_progress.completed_candidates[arm]则是wrapper内部的proposal。两臂原件元数据比较都逐项相等。

wrapper内部21个proposal字段均已重新逐字段核对。source现有数值规则对这些字段正确，错误在取错层级：

| 类别 | 实际proposal字段 | v2如何使用 |
| --- | --- | --- |
| 目标与共同初值 | objective、baseline_sha256 | 与固定arm、同一677d完整初值一致 |
| 完整checkpoint | checkpoint_bytes、checkpoint_sha256、parameters、trainable_blocks | 与完整827123词和16块原件一致 |
| 完整gradient | gradient_f64le_bytes、gradient_f64le_sha256、gradient_layout、gradient_accumulation | 与原F64LE文件、布局及固定8次平均声明一致 |
| 原更新规则 | fixed_steps、post_step_repairs、nominal_step、nominal_norm_cap、parameter_projection、gradient_ascent | 保留一步、无修复、1/8、cap1、box4、ascent |
| 原norm和scale | gradient_l2、scale | 保留exact S与条件性norm一致性；scale=1/8的逐词软件RNE不变 |
| 导出和公平范围 | selected_or_adopted、shared_forward_with_other_arm | 不冒称部署或改变两目标预算 |
| 精确修改统计 | exact_f32_edit | 所有16块和总修改数、平方距离保持原重新计算 |

## 唯一源码差分

SOURCE.diff共+10/−7，五个hunk：

1. 读取wrapper并要求完整五字段，然后record=wrapper["proposal"]。
2. RESULT发布映射的proposal取内层原record，同时要求 RESULT wrapper = 独立从manifest构造的wrapper = PAIR_FROZEN wrapper。
3. final progress的completed_candidates与两臂内层proposal字典比较。
4. 仅新INPUT schema v2、独立输出目录full_theta_identity_receiver_v2/actual_one、独立收据schema v2。

其余F64/F32算法、24M checks上限、CPU90/wall150、RLIMIT95/96/alarm155、原111件输入、全部80ZIP/32cold菜单完全不变。WORK_BUDGET.json与v1逐字相同。没有增加重试、跳过检查、宽松.get默认值、改变原科学代码或扩大资源。纯文本diff已前向应用到v1完整源、再逆向还原，均逐字相等；没有执行Python候选、AST或compile。

## 调用和仍保留的边界

PROCESS.json给出新目录下的实际一次调用。ROOT完整审阅后唯一执行；已有v1失败目录绝不删除、覆盖或被当作可重放成功。无新science、模型前向、VJP、优化或H调用。

完整范围沿v1 RECEPTION_PLAN（Git328bb904e2106ca19a6b9cbac660961271fef379）继承：VJP、未保存head tensors、raw target评分和strictCEexp/log不在这个身份接收器的独立证明范围；阶段2另核有理NDU证书和原门槛。

补充失败收据边界：普通Python异常在可行时写FAILURE，默认硬signal或OS kill不能保证进入异常处理。因此ROOT始终还要保存原同一session终态与stderr；“没有FAILURE文件”不能作为通过。本补充不改变v1/v2任何signal或预算。

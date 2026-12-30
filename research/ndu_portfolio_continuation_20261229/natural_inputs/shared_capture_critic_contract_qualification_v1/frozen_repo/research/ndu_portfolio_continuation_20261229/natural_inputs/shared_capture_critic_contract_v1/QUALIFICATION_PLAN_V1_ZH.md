# 固定后继元数据资格计划 V1

状态：SOURCE_ONLY_NOT_EXECUTED。本轮只冻结实现与计划，未写运行授权、未导入候选、未运行case。未来须先根审完整资格入口，再由runtime唯一执行。不要把本文件的expected列当实际结果。

## 输入与范围

使用原train_bank.json的35,193字节，SHA256 146a33b838aa7f639e7778a4d2f8e22a4e1c61116c4d8781cf15558be5db63b0。精确原路径由已读INPUT_LOCATIONS_V1.json绑定：continuation-20261229/execution/shared_capture_conditional_scorer_actual_v1/results/train_bank.json。不读取未来原像素、Tensor、checkpoint或ELF。

其他输入为新6源、原5份纯metadata依赖、原实际bank receipt/清单的必要小型身份元数据。旧原件只读。用于模拟新model/critic的fixture摘要必须明确标作METADATA_FIXTURE，不冒称已经训练、重收集或产生真实owner ticket。原bank字节案例与合成版本链案例分开记。

## 固定8个正例

| ID | 实际调用路径与预期 |
|---|---|
| P01 | from_frozen_catalog构造当前任务；修改descriptor返回副本不改变task.identity。 |
| P02 | verify_supplied_bytes核原21行bank的字节、canonical、模型、split与source链；统计界仍null。 |
| P03 | target_for与VersionBundle连接一致的task/model/bank/critic和十项Binding；不声称critic已拟合。 |
| P04 | 四成员fixture、原PaidQuery、完整可行10计划与有限预测；validate_response仅返回DENY_ALL。 |
| P05 | critic_only更新：同task/model/bank、新critic artifact；只允许新请求。 |
| P06 | model_rebuild元数据fixture：正确父子record、新bank/collector/scorer/critic receipt与target；输出改善null。 |
| P07 | 新鲜owner epoch已不同的独立查询与对应新响应通过；不是给旧已付运行换代许可。 |
| P08 | 请求预算令catalog仅剩无输出计划，完整单项响应通过，不伪造十项都可行。 |

## 固定44个拒绝例

| ID | 拒绝原因 |
|---|---|
| N01 | 非有限profile F64字。 |
| N02 | 精确beta*M>1。 |
| N03 | rho<=lambda。 |
| N04 | delta不等于本接口支持的1。 |
| N05 | 价格为bool而非整数。 |
| N06 | 保守槽费或setup费超过固定rate域。 |
| N07 | 两个各自合法bundle的beta偏好不同，same-task比较拒绝。 |
| N08 | 两个各自合法bundle的价格不同，same-task比较拒绝。 |
| N09 | 原bank字节SHA错误。 |
| N10 | raw身份正确但逻辑canonical身份不符。 |
| N11 | bank仍是旧模型行，却宣称新model_generation。 |
| N12 | 训练bank混入validation/test行。 |
| N13 | 21行capture顺序/集合不符。 |
| N14 | bank collector/scorer源身份与manifest不符。 |
| N15 | critic target任务摘要过期。 |
| N16 | critic target模型世代过期。 |
| N17 | critic target bank世代过期。 |
| N18 | critic target训练split不符。 |
| N19 | 原BindingSet的conditional_law_digest不等于当前bank。 |
| N20 | CriticArtifact提供非null uniform_error_bound。 |
| N21 | live epoch改变、revision相同；完整live摘要同步更新后旧响应仍拒绝。 |
| N22 | live revision改变。 |
| N23 | live state_digest改变。 |
| N24 | 真实四成员Binding集合摘要不符。 |
| N25 | capture/past/features与context_digest不符。 |
| N26 | PaidQuery未来目标暴露位不是False。 |
| N27 | live剩余预算改变。 |
| N28 | 原PaidQuery可变features在快照后改变；旧CriticQuery原字节保持且新验证拒绝。 |
| N29 | 响应query_digest错误。 |
| N30 | 响应critic_generation错误。 |
| N31 | 响应target_digest错误。 |
| N32 | 响应缺少一个可行计划。 |
| N33 | 响应重复计划。 |
| N34 | 响应计划顺序错误。 |
| N35 | 预测NaN/Inf的F64字。 |
| N36 | 预测值超出[-M,0]。 |
| N37 | 响应authority不是DENY_ALL。 |
| N38 | 响应给出非null误差界。 |
| N39 | model_rebuild复用旧bank原字节身份。 |
| N40 | model_rebuild复用旧collector receipt。 |
| N41 | model_rebuild复用旧scorer receipt。 |
| N42 | model_rebuild复用旧critic训练receipt。 |
| N43 | ModelUpdateRecord父模型不匹配。 |
| N44 | 请求active-run迁移或未知transition模式。 |

每个拒绝例先封存完整输入与预期拒绝点，重建非目标字段的合法摘要，以便真正到达该拒绝路径。必须核具体函数、异常类型和消息，不能用任意更早错误冒充成功拒绝。记录输入前后摘要；唯一故意改变的N28输入另存两版。模块内部不做owner事务，因此该资格不覆盖真实付费/数据库并发或Tensor状态真实性。

## 后继执行预算和验收

拟定纯stdlib子进程1CPU、AS128MiB、10秒，外层1CPU/256MiB/20秒。只做上述52个固定元数据案例、原bank身份读取和源前后哈希。0Torch、0神经前向/反向、0native/求根/训练/新provider请求由候选发起。

输出计划为52条逐案JSONL、最终资格JSON、源/输入前后身份和实际资源回执；每件1MiB上限，总计4MiB。部分失败、已写记录和原异常保留，无自动重试或阈值调整。通过条件为8正例符合全部字段合同、44例在预定路径拒绝、所有权威字段仍DENY_ALL、所有未知误差/真实改进为null、原源/原bank字节不变。

该计划尚无执行入口和RUN_FREEZE，不能直接作为科学执行授权。将来真实critic训练和付费执行仍需要独立的真实quote/hooks、输入/失败和模型验收；本模块只闭合版本与响应域的可审契约。

# 数值失败尝试的实际成本（PRETEST）

父线审查发现旧新读出 draft 只在成功 `Measurements` 保存实际工作，中途 current/deadline/numerical 失败会只剩错误字符串。本阶段把数值函数改为总是返回 `NumericalAttempt { model: Result, progress }`；错误不会抹去已发生的算术。

Progress 分别记录真实 protected start（正常入口提供；人工测试显式 null）、从原训练事务起算的单调 offset、数值段真实耗时、失败阶段、当前 step、已完成参数更新步数与通过下降诊断步数。还逐段累计实际完成的特征归一化、Hessian square、logit MAC、梯度 MAC/bias、正则梯度/平方和、参数标量更新计数。只报告明确计量的算法算术类别，不冒充总硬件 FLOPs；墙钟包含未细分的所有工作。

若参数已改而随后诊断失败，完成参数步数仍增加，完成下降检查步数不增加。若下一步权限检查拒绝，保留此前完成的步数和 MAC，同时 model 保持 Err；不会将中间参数包装为成功模型。正常 capture 的原 RETURN 始终保存 progress，包括数值失败场景。

新增人工负例在恰好一个完整数值步后拒绝第二步检查，要求 completed_parameter_steps=1、completed_descent_checks=1、current_step=2、精确已付 MAC 和非零实际耗时。尚未执行 Rust gate。

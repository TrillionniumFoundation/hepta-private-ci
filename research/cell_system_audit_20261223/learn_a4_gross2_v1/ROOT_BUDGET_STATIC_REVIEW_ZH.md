# A4 全程计费修订：根代理静态审阅

本记录审阅实际源码，没有导入协调器或运行模型。正式科学实验仍须绑定原始共享费用投影、完整输入清单和实际执行资格。

## 精确源码

| 文件 | 字节 | SHA256 |
|---|---:|---|
| unit_envelope.py | 9088 | 0db32eda7491d0ed0ac6e91fe690904bf9a2520d952572406d38d76bbba59b0e |
| shared_costs.py | 2421 | 4b569da0fdb8d9632d70f76b7e4ab11aff9f036aa256daf354ef015ec9e154fd |
| study_driver.py | 11681 | e55318734a3b5b53ffff5c916a3362b2e085afd3d038dea4719050dceee542fc |
| study_terminal.py | 4565 | f916216f1d02529b3d52e351c849219f868e48b46f637334c4419c86aabeeae7 |

## 预算合同

记固定单元数 N=56，每单元上限 M=1200000000000 纳秒，单元实际 gross 区间总和 G_i，所有共享科学工作 S。最终要求 N G_i + S <= N M。这个整数条件等价于 G_i + S/N <= M，避免共享摊分向下舍入导致漏计。

新准入使用 M-G_i-ceil(S_known/N) 的保守整数余额。由于 G_i、S_known 为整数，ceil 的唯一差额小于1纳秒；它不创造额外预算。将该余额加入本次实际单调时钟得到原绝对截止，UnitSession 沿原接口核同一 original_used_ns，不需要修改原固定20案例的接口。

将来产生的共享成本尚不可知；因此准入不能保证最终所有单元仍合格。实现必须在 E 放行前、后续各次准入与最终完整 S 形成后继续判定。当前源码已设置这三处判断。最终科学结果先标记 RECORDED_PENDING_GROSS_BUDGET_AND_OUTER_TERMINAL；实际共享终点采样完成后，只有全部56行满足整数条件才可形成等待外层权威终态的完成状态。

phase active 与包含这些 phase 的 gross 是两个观察尺度；当前最终门使用 gross 加共享摊分，不把内部 phase active 再加一遍。phase ledger 仍用于原始调用、未知状态和局部范围核对。

## 失败与留存

fail_active 将观察前缀记回原单元并推进共享区间起点。其后的共享区间只能从该观察点开始，不能从旧单元起点重算。任何仍在工作的原 child 使 unresolved_owner_tail 保持，禁止 begin/finish_shared 将其后续影响解释为共享零调用。

close 第一次采样非静止、第二次已静止时，结果仍为 UNKNOWN，标记采用两次非静止观察的析取。原未知不会被较晚的静止观察消除。失败可能使最终正常结果无法形成；原 BEGIN、FAILURE 和外层任务状态仍是结果，不要求为了写出成功摘要而伪造完整计量。

科学核验、结果和chain写入在最后共享科学终点之前。该终点之后的有限计量账本及最终不超过8192字节记录属于明确报告的仪器开销。最后记录的精确写耗时由原外层任务覆盖，不能称为零成本、掉电原子写或自包含的无限精确计量。physical_write_bytes 保持未知。

## 仍需实际核对的输入

shared_costs.admitted 要求明确非空原共享收据表、一对一完整 phase、原件字节绑定、COMPLETE 和无 unresolved，并要求含 build/prepare_data。它验证结构和固定身份；不能单独证明归一化 phase 的数值来自原件。根代理仍须逐项审阅最终 prior_shared_cost_projection 与原始时间/来源，确认科学与工程分类及无重复覆盖。

本静态结论不替代新增两个边界案例、原20案例、正式数据上的56单元执行或任务收益。原初稿的共享漏计和失败重叠发现已保留，不会重写为早期实现已正确。

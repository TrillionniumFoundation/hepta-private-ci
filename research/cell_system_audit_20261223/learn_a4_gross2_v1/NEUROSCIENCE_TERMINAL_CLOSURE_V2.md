# A4 成本修订静态闭合补记 V2

## 结论与范围

已完整只读审阅下面五份稳定源码，并再次逐项核对实际文件身份未变化。对 V1 记录中的两处具体计费缺口及 sticky 条件，当前修订在源码层已经闭合。这个结论是对他人实现的独立静态审查；不等于整个 A4 已资格，也不是正式研究执行 GO。

原 V1 审阅保留在同目录 NEUROSCIENCE_TERMINAL_REVIEW_V1.md（7164 B，ab5a433220980d2212729293be8e62ec9fa195c3c5adc41c0b6e7685e4eef5ce）。两处发现的来源仍分别为本审阅的失败区间问题、根代理首先指出的共享预算遗漏；没有重写历史。

| 文件 | 字节 | SHA256 |
| --- | ---: | --- |
| unit_envelope.py | 9088 | 0db32eda7491d0ed0ac6e91fe690904bf9a2520d952572406d38d76bbba59b0e |
| study_terminal.py | 4565 | f916216f1d02529b3d52e351c849219f868e48b46f637334c4419c86aabeeae7 |
| study_driver.py | 11681 | e55318734a3b5b53ffff5c916a3362b2e085afd3d038dea4719050dceee542fc |
| shared_costs.py | 2421 | 4b569da0fdb8d9632d70f76b7e4ab11aff9f036aa256daf354ef015ec9e154fd |
| session_runtime.py | 6745 | b91abdec80f28b4a99bd8b056c7a7e44009aa9be173cfe68b84de4fe80fffb11 |

源码根：/home/alex/work/cell-fcf2-learn-a4-coordinator-v3-20261223/source/。

## 1. 共享预算与原绝对截止时间

allocated_budget 使用非负整数输入，None 不可进入；最终条件是 56*G+S<=56*M。准入使用 ceil(S/56)，没有向下舍入损失。begin 同时检查所有已存在单元的已知 allocated budget，并要求当前单元有严格正的保守剩余。

新 envelope 将纯 unit gross 与共享预扣分别存入 unit_gross_used_ns / shared_allocated_ceiling_ns；original_used_ns 是两者之和。因此旧 session_runtime 的原截止时间等式仍成立，不需要改变原 20-case 的 session 源 guard。close 与 fail_active 都只累加纯 gross；下一 envelope 重新使用当前共享总额，不把先前预扣重复累加。

shared_costs.admitted 要求非空、无重复、完整原 receipt 集合与 projection 一一绑定；逐行通过原 ledger schema，拒绝非 COMPLETE/未知终态，并用原 audit 得到已知 active_ns。build 与 prepare_data 两个共享阶段必须实际列入。shared 原记录同时进入统一成本账本，但最终 gross 预算只使用独立共享总额一次，不把 unit 内部 phase 总和再加到 gross 上。

这里仍依赖明确的可信输入边界：normalized projection 是根代理离线审阅并由 exact GO 绑定的原件映射。helper 验证绑定及结构，不自行从任意外部 runtime JSON 推导真实性。字段 caller_owned_projection_not_runtime_authority 已如实表达这一点。未知原成本不能被根代理投影成零；后续真实执行输入审阅仍不可省略。

## 2. E 放行与最终判定

driver 在唯一 E 放行前 capture_shared，要求固定 56 个 budget 均有效且有正剩余。E_RELEASE 的剩余字段现在明确是该采样点在共享分摊后的剩余；写 release 原件后，又按同 clock 的新增共享前缀复核，才调用原 release_e。没有刷新原科学 deadline 或新增选择机会。

terminal 先把科学结果标为 RECORDED_PENDING_GROSS_BUDGET_AND_OUTER_TERMINAL，随后 finish_shared 覆盖最终科学核对及留存，再以完整 56 个 allocated budgets 决定终态。不是在最终共享采样前就宣称完成。

这种准入只使用当时已知费用，不能预知未来共享尾部。最终共享增长若导致超限，仍须 INCOMPLETE/非零返回。修改后的程序保持这一保守边界。

末端预算汇总和仪器记录依然明确单独报告，最终小回执自身写出由原 h 权威终态覆盖；这里未证明物理写入全量测量或掉电原子恢复。

## 3. 失败区间与不确定子进程尾部

fail_active 把原可见前缀加到纯 gross，last 推进到同一原样采样。后续允许的共享区间从这个端点开始，不能再覆盖已经归入失败单元的区间。

close 对第一次 after 与第二次 final 的非静止状态作 OR，任一出现即保留 unresolved_owner_tail。begin、capture_shared、finish_shared 都拒绝该标记，不能等后来观察到静止便恢复为共享零调用。失败或未知原件继续保留；不能为了写出一个正常 terminal 而清空该标记。

## 4. 最小新增资格已写，尚未执行

按根代理的新增授权，原 20-case 不变，另写两组 finite 人工资格：

- gross_plus_shared_boundary：真实共享准入、原件端点、1199s+112s/56 超限、未知 prior 拒绝、实际 final terminal 返回 INCOMPLETE。
- failed_interval_and_sticky_tail：实际 BEGIN/END/FAILURE 与独立区间并集核对、纯 gross 不重复预扣共享、两种原始非静止路径持续拒绝。

新目录：/home/alex/work/cell-fcf2-learn-a4-gross-qualification-v1-20261223/。两源由本审阅者实现，其自查不叫独立 peer review；须根代理另审完整冻结。人工 clock/owner/结构片段均明示，不创建 A2 PASS 或任何正式 T/V/E 数据，不替代真实双 PID 认证。

此补记的所有结论来自源码。0 Python import、0 资格执行、0 Reader/HIA/优化器、0 正式数据或训练。

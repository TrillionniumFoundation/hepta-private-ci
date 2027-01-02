# QVI 同源成本价值与前后向配对

日期：2027-01-02，America/New_York。

## 阅读顺序与当前结论

[初始源码审计](QVI_FORWARD_BACKWARD_AUDIT_ZH.md)保留当时尚待核实费用的条件；[后继费用与反向价值推导](QVI_DISCRETE_COST_BACKWARD_ZH.md)已补齐费用来源、49 状态成本合同、严格反例与误差预算。两份来源清单分别为 [SOURCE_MANIFEST.json](SOURCE_MANIFEST.json) 和 [QVI_COST_SOURCE_MANIFEST.json](QVI_COST_SOURCE_MANIFEST.json)。

原 QVI 的 Call/Risk 是分类特征。冻结实际边界/速度路径后，40 active、8 FIFO age 和 escape 构成49状态离散链；使用同一转移的转置，可以配对事先声明的运行、事件和终端费用。完整网络的速度依赖当前概率 law，因此该固定路径价值不能替代全反馈 Bellman，也不能替代已有参数 reverse。

费用溯源区分 hit 时一次支付和等待中连续支付，两种约定在完整等待入口可有相同现值，已进入等待后的条件值不同。旧年龄半格特征与原一步释放/B3 读出存在严格差异；这支持新增明确成本接口，不否定旧分类特征，也不转移旧 checkpoint 的任务资格。

escape 总质量守恒不能约束遗失续值。有限网格下事件间隔至少12步、80步至多7次的结论保留其 FIFO/B3 适用域；连续物理 Call 的域外误差另外需要续值或尾矩界。

## 审阅与实现状态

root 已全文阅读两份报告，核对原 QVI 固定源码及关键时钟、成本对偶和尾界条件，并验证四份报告/清单的本地字节与远端 Git blob 一致。本交付没有新科学执行、测试或生产代码修改。后继成本适配器作为独立工作包推进，不从本静态报告推断它已经实现、通过或采用。

主要源码基线：`33b3d2757b91f142b76acc3d07b2e3d780238778`；QVI blob `2494aed61430e9b3b712dd669d8b1e8de253cc67`。来源清单保留每项全文/选段范围。本结果归入现有 B2 的具体前后向与截断误差子门，不新增重复父级 blocker。

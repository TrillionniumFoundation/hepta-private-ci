# 共享控制与事件桥：本轮实际增量

## 已推进的两条主线

全局 NDU 的受约束动态组合必须同时有合法的条件 law、实际生成状态和一个可执行共享策略。当前原有限树、原 32 条质量底线和原评分来源均保持。控制松弛已有严格正余量；共享网络实现仍在继续构造。事件桥保存回放已补齐最后 22 列，前后两个正常结束的独立作业需要再经只读程序统一复核。

## 全局根耦合 LP 的独立结果

[只读复核原件](../continuous_policy_root_coupling_audit_v1/actual_one) 和 [ROOT 正常记录](../continuous_policy_root_coupling_audit_v1/ROOT_NORMAL.json) 已保存。程序 cce8b8d75c3223359df25930fb1524209153d4cd 从原 F32 特征独立解码为有理数，重新建立 280 条根差异必要约束，逐字比较整个矩阵，再检查 232 等式、2112 不等式、24 活跃质量行、360 个对偶列、乘子归一化和弱对偶恒等式。

唯一实际 cd4c35 → 92158 → 67dfef 正常 exit0。3 文件 100306 B，54395 项检查，65309 次受计数有理运算，CPU 1.099970784 秒、wall 0.9748878179962048 秒。没有调用求解器。原矩阵、数值建议和精确重建的所有身份均核实。

由此获得的是更紧外松弛的严格正余量，约 0.008494442287787427，上界约 0.008494442289766936。它仍不是 115 个共享参数的构造，余量也不是原始质量提升百分比。上下界的精确分数及约 1.97951e-12 的间隙见 [原全局报告](../continuous_policy_slack_highs_v1/ROOT_REPORT_ZH.md)。

## 真实共享头的第一个有限子类

[常数头源码与方法](../continuous_policy_constant_head_v1) 令 W=0，各节点共同使用五动作概率 q；只保留四个自由概率和共同余量 tau。两步树占用精确化为根 q_b、子 q_a q_b / 2，所以全部原质量约束成为二次多项式。P19 的充分概率范围保证存在 box4 内的实数 bias：
p=(16q-1)/11，居中 log p 后以 atanh 映射回 bias。

这个实数表示结论没有代替实际 F32 参数。三次固定 SLSQP 仅提出候选，随后以精确有理数重新检查原 E/F、全部 32 质量行和 binary64 1e-10 的精确分数层；数值 success 标志不参与准入。

唯一实际 c405ec → 11770 → 063a6e 正常 exit0。7 件 217065 B，CPU 4.814472185 秒、wall 4.675481218997447 秒；三起点共 31 次迭代，6 个精确检查候选、42867 项检查。无新模型 forward/backward。

| 候选 | 原32质量行通过 | 最小归一化余量 tau |
|---|---:|---:|
| 均匀 seed | 11 | -0.09982283742010084 |
| 普通常数票表 seed | 31 | -0.04312865467759327 |
| 根耦合 LP 根均值 seed | 29 | -0.07000748086269351 |
| 三次优化返值 | 各19 | 最好 -0.008845825946068699 |

没有可采用的候选。这是有限搜索负结果，没有证明常数类或一般共享头不可能。下一步已转向依赖剩余步数的两阶段共享头；原质量门保持不变，不把数值目标上升当成可行。

## 事件桥分阶段保存结果

[80 CPU / 90 wall 配置](../recursive_event_promise_completion_budget_v1) 保持原 D/R 模块的 100 秒 guard、原起始时钟以及全部科学输入/检查，未 monkeypatch 时间门。其唯一实际 06eff6 → 92713 → cc2864 正常 exit2，CPU 80.007005491 秒、wall 87.63819055 秒，19 件 5087709 B 全收。

该次完成 4 个 catalog、返回 70 列 / 8890 事件，但只有 66 列 / 8382 事件写成完整回放 bulk；另 4 列未保存，不能计为可复核制品。7 个 gzip 的完整物理大小 4881375 B，解码 31490450 B。原程序的 UNKNOWN_PARTIAL、exit2 和资源限制原文保持。

[后缀独立执行](../recursive_event_promise_visible_unknown_suffix_v1) 只重算 visible-J 两个 catalog 和最后 unknown-rate 的 22 列，旧 19 件只用于身份与原字比较，不继续旧的可变中间状态。19 个源增量逐步正反还原、6 个依赖模块原字不变。两 catalog 在回放前均与旧完整原件逐字一致，解码身份与编码元数据也一致。

唯一实际 cb8403 → 86953 → aa40f8 正常 exit0，16 件 2427537 B 全收，CPU 16.315156951 秒、wall 16.52938153300056 秒，22 列 / 2794 事件、894 次 aggregate、11092 个 driver 检查。输出明确只表示 suffix 单元完成。

| 保存范围 | 来源 | 完整回放列 |
|---|---|---:|
| hidden-J / declared | 原80/90作业完整bulk | 22 |
| hidden-J / unknown rate | 原80/90作业完整bulk | 22 |
| visible-J / declared | 原80/90作业完整bulk | 22 |
| visible-J / unknown rate | 新suffix完整bulk | 22 |

独立 assembler 正在准备对 4 个 catalog、88 列、11176 事件进行跨作业内容核验。此前失败作业没有变成单次成功，也没有重用其四列未保存返回值。实际 T 生成器还未在新 promise 代码下运行；公开未知错误率仍是参数化区间，不被标成已知单点概率。

## 源码覆盖与运行时状态

[composition/canonical/CI](../main_bbe2_remaining_source_audit_v1/batch_04_composition_canonical_ci/REPORT_ZH.md) 与 [topology/Circuit/migration](../main_bbe2_remaining_source_audit_v1/batch_05_topology_circuit_consumers/REPORT_ZH.md) 各增加 22 个全文文件。固定 bbe2 的累计 230 个全文文件中，Neuron 实现 50/50 已读，其独立测试 51 个与例子 4 个仍未读。完整 tree 清点和源码阅读、测试运行是不同覆盖层。

实际 topology proposal 有 runtime apply/recover consumer；Cell migration 运输已经选定的状态；Circuit qualification 使用保存 feature。已有真实流程不能据此等同完整四模态条件 law、所有动作分布、实际成本测量或新共享头已部署。此轮没有执行 Rust 测试，没有从 commit 自述继承测试通过结论。

main 的后继 a7c6c37848ffaddba8f4addd808c4a97945b3975 已正常读取。完整递归 tree 差分显示 24 新增、8 修改、0 删除；已有 230 个已读文件中 224 字节不变、6 有变化。变更正文正在补审，旧 bbe2 语义结论不直接覆盖改变部分。

HIA Core 原请求 bf84 再次同身份观察仍 HIA_OPERATION_UNKNOWN；512 案例 workload 80713 B 超过 65536 字符 inline 上限。原生候选/验证还未启动，没有降低案例或修改 provider 限制。Colab 原训练身份仍需恢复其确定状态，未以新身份重复提交。

## 接续目标

下一执行顺序是完整保存菜单的独立核验、两阶段真实共享头候选、实际 T 生成器的 promise 接线，然后重新验证原质量与输出。编码器表示充分性、真实费用、浮点误差及更大新任务仍是实质研究项，不能用当前保存树检查替代。检查计数是算术/身份谓词数量，不是独立样本数，也不表示全仓完成。


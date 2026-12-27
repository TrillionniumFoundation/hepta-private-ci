# Hepta WSP V47：区间价值规划与真实事务修复

## 实质进展

本轮把单坐标权重族的动作单调性推进为区间价值规划方法：两个端点确定每个状态可能采取的动作集合，精确 DAG backup 给出整个参数区间的价值上下界。保护状态的上界低于原 floor 时，可以整段排除；全部下界达到对应 floor 时，整个区间通过这些固定价值门。松弛上下界跨越门时继续细分，不把逐状态独立最优动作误当作同一个参数能实现的策略。

完整推导 [Hepta_Weight_Interval_Value_Bounds_20261221_ZH.md](Hepta_Weight_Interval_Value_Bounds_20261221_ZH.md) 已经独立数学复核。它落实了真实 m/R 归一化、完整参考闭包、域内 incumbent、零正则系数的择同、额外参数门、有理数位复杂度和增量祖先集合的条件。当前是源码与方法进展，没有执行新区间 DP、搜索内点或生成优化候选。

HIA 实际事务暴露的残差方向缺陷已经定位：upper 图的负残差是正确结果，消费器却沿用了 lower 图的禁止负值检查。原测试失败，但一次正向编辑和一次逆向恢复均真实返回，完整 R3 checkpoint 原字恢复。修复源码已发布；随后构建捕获新增测试的模块路径错误，测试尚未执行。两次失败及各自成本保留，继续按实际模块树修复。

## 1. 如何减少无效权重搜索

此前 e6 已通过原 46,686 条结构比较、R4、外盒和原 49 世界的 11 项价值谓词。但扩展 IID64 在两个 law 下仍有 6／5 个退化根；全 177 世界仍有 446／440 个退化状态。平均价值改善不等于全部保护条件通过。

设固定 F32 单坐标族为连续 rank 区间 I。固定表示、mask、其他参数与顺序 RNE 头下，被编辑分数单调，first-legal 动作至多切换一次。两端点动作的集合包含区间内所有可能动作。对固定非负系数、有限 DAG 反向执行最小／最大 backup，就得到整个参数族的 L 和 U。

| 区间事实 | 可得结论 | 下一步 |
| --- | --- | --- |
| 某保护状态的 U 低于 floor | 整个区间均不能满足该门 | 排除整段 |
| 全部保护状态的 L 达到对应 floor | 整段满足这些价值条件 | 检查其他结构及 NDU 门 |
| L、U 跨越门 | 松弛尚未判定 | 细分，或预算结束时保留未决 |

原 value core 保留 m/R 归一化，费用也用相同权重。raw-mass 检查是将等价不等式乘以正的行质量，没有改变原价值过程。对子区间，只需沿父允许动作并图更新动作集合改变状态及其潜在祖先；仅使用某个端点的策略图会遗漏祖先。两种 law 分别维护依赖和价值。

对预先固定、坐标单调的全局价值函数 F 和非负正则系数 λ，区间目标上界为 F(U) 减去区间内最小的 λ 倍完整参数距离平方。返回域内最优时，incumbent 必须来自搜索域；域外 R3 只能作为改善阈值。λ=0 时保留冻结的择同规则，不能静默添加距离偏好。

当前 NDU 实现仍先做可行性、必要器官、硬上限，再做 Pareto、可选 Q32 标量化与弃权。研究均值和任意 F 不能代替这些合同。策略恒定也不意味着其他参数相关门自动通过。详细证明、树节点界与复杂度范围均在正文；这不是全 95 族已经覆盖或速度优于训练的实测结论。

## 2. iid17：方法资格完成，原启动未知已封住未来执行

唯一预定对象为已曝光的 `exposed128_iid_17`，425 状态、root 0、坐标 56 的 4,339 个 F32 值。两个端点固定为 `bbddf92c` 和 `bbdde83a`。34 件原始输入、8 个模块、entry、独立 parent 和三个运行时身份均已核验；80 成员预备包已正常传到原 ai395 环境并逐字校验。

预定科学工作只有两条 law 的正质量参考闭包、两个完整 gzip 探针、两次原生保存 H 读出以及与原参考动作的比较。没有 Actor、tanh、DP、梯度、内点搜索、参数选优、新世界或 Fresh6 读取。只有两端点在完整参考闭包上均等于参考动作，并且原负根身份通过，才能得出该族无法修复这一固定 floor 的结论。

唯一请求已发送，但返回 `launch_unknown`。原 job 为 `1a29779b631-d253-2bee`，请求摘要为 `b4cd88b7e5614e322e3e46f7790a9ce6ea634fb043c3f8491c2e6a7dccf40e4b`。后续只读查询观察到原任务目录、精确科学 claim 和执行目录不存在。没有由这些观察推定历史执行次数为零，也没有换 key 重跑。

专用 `process_retire_unobserved` 已在原请求摘要和原 launch lock 下完成管理清算：`future_original_launch_fenced=true`，`historical_execution_outcome=unknown`，`state=retired_unobserved`。它没有证明历史业务效果被撤销或当前所有进程静止。817 字节不可变 fence 的 SHA256 为 `bb161f99e30d5b69d9b8c988694b751a9ee6ce9f8894e7df7b752ce714573b19`。原请求不得重放。

因此本次不发布 iid17 两端点成功或整族排除的实际结论。最终源码独审见 [Hepta_IID17_Closure_Two_Endpoint_Final_Independent_Static_Review_20261220_ZH.md](reviews/Hepta_IID17_Closure_Two_Endpoint_Final_Independent_Static_Review_20261220_ZH.md)。其他区间规划研究不借用这个缺失结果。

## 3. HIA 真实失败、完整恢复与修复

原五补丁事务测试外层 exit 1，Rust child exit 101。实际发生 1 次 forward 和 1 次 inverse，其余 3 次计划调用未发生。两个原生调用均正常返回，逆向恢复的完整 gzip 与原 R3 的 162,023 字节逐字相同，SHA256 为 `90bfccc4a25c7facf56fa960f6cd613ee994602a7ed7cc97b3e9ec8ea80b1aff`。

原生保存未经方向翻转的残差 T(W)−W。lower 要求非负，upper 要求非正。原第一张 upper 图具有 319 个负分子、0 个正分子、0 个拒绝行，是正确上界；消费器却对两方向都要求 `negative_numerators=0`。它因此返回 UNKNOWN 并恢复原模型，未完成预期的已知严格负根消费。完整恢复成功与功能测试失败同时成立。

修复按方向选择禁止的符号，核三个 u64 计数 checked sum 等于状态数、拒绝数为零且 first_refused_row 为 u64::MAX。新增元数据分支预定为 22 项（6 接受、16 拒绝），不增加原生调用预算。原 OUTPUTS.zip 的全部 40 成员、39 payload 已由根节点完整读回核验。

修复后的源码进入新的 723 文件副本，只改变消费器与测试文件；旧源码、59 件失败／实现原件、360 个离线 crate 和 8 个工具链文件均前后相同。唯一 no-run 构建实际返回 Cargo 101：新增测试错误地访问不存在的 mcp::weight_saved_rawmass_value_gate，实际模块由 `#[path] mod rawmass_value` 挂在 f64_gzip 下，与 tests 同级。

现在的一行源码修复为 `super::rawmass_value::qualify_directional_residual_counts()`。完整测试文件变为 35,419 字节、SHA256 `a8cf877699b22bf9668c5b21a27ebe84e4dbd7f893fec685b4bb2ede42154f9b`；生产消费器 d5087e… 与 12 源 implementation 9573c4… 均未改变。新构建和新功能终态仍待完成，不能把编译失败当作功能成功。

| 实际运行 | child CPU | child wall | 完整 cgroup CPU | 新 native |
| --- | ---: | ---: | ---: | ---: |
| 原失败的事务测试 | 4.324517 s | 7.1248216801323 s | 5.545821 s | 2 |
| 方向修复后的失败构建 | 70.577693 s | 78.03214575210586 s | 77.919016 s | 0 |

构建完整 stdout 为 380,201 字节，包含 398 条 Cargo JSON；826 字节 stderr 保存 E0433。root 独立核验了日志完整 SHA、build-finished=false、全部前后输入身份。两次失败分别保存，没有重新投入原请求。真实 MCP transport、crash recovery、全 Actor／Reset 和生产指针恢复仍不在这次实际覆盖范围。

原方向修复和完整事务失败已发布于 Runtime [8b0e71e6f9214a2c01cbfe14573a50e54c845323](https://github.com/TrillionniumFoundation/hepta-runtime/commit/8b0e71e6f9214a2c01cbfe14573a50e54c845323)；后续编译修复独立发布。原 [FAILURE_REPORT_ZH.md](https://github.com/TrillionniumFoundation/hepta-runtime/blob/8b0e71e6f9214a2c01cbfe14573a50e54c845323/experiments/weight/hia_saved_rawmass_value_owner_direction_fix_20261221_v3/original_failure_v2/FAILURE_REPORT_ZH.md) 保留真实成本与恢复边界。

## 4. Pocket4 最新只读状态

纽约 2026-12-21 02:07–02:08 的三个完整状态文件仍记录 114 completed、2 failed、0 running、0 admitted，候选 ID 不变。控制器因资源／数据源条件拒绝新训练。新行情段从 01:48 开始，记录 236 次 SOCKET_CONNECT_FAILED、0 条 QUOTE。它与前次 00:42 的 275 次失败不是同一段，不能用计数下降推断改善。

三个状态文件不是原子快照。评估器没有活动预测 worker、没有晋升；NO_FORWARD_TRIAL 是原登记状态，不是新增的未来质量失败。此次没有重新读取 adapter、启动训练、调整资源门、编辑生产权重或发出订单。完整范围见 [Hepta_Pocket4_Readonly_Refresh_20261221_0208_ZH.md](pocket4/Hepta_Pocket4_Readonly_Refresh_20261221_0208_ZH.md)。

## 5. 原目标剩余距离

| 目标 | 本轮推进 | 尚缺结果 |
| --- | --- | --- |
| 权重级端到端缺陷 | 从单点退化推进到整个区间价值界 | iid17 原实际证据未取得；其他族的有效共享修复 |
| NDU 权重规划 | 区间界、严格剪枝与增量祖先证明经独审 | 真实区间 DP、完整硬门和当前 NDU 接口 |
| HIA 编辑／验证／恢复 | 整模型原字恢复，方向缺陷与测试路径定位 | 修复构建、新五补丁终态、统一运行时能力 |
| 编辑与训练比较 | 固定 177 世界四端点与不利结果全部保留 | 同目标、修改域、选择预算及总成本的独立比较 |
| Pocket4 实际收益 | 明确当前无训练、无新报价 | 数据源、新成熟标签、独立未来窗口 |

原 177 世界全部已经曝光，Fresh6 保持未读取。方法证明、来源资格、实际功能和模型质量分别记录；当前不宣称全局最优、总体速度优势、生产可部署或全部 blocker 闭合。

## 完整保存入口

- 区间价值推导：[Library](https://chatgpt.com/library?file_id=libfile_fde3_f-a319307a2b8c81918d5496171a649d62_8da960a3c0b48191a74898256d846263&account_id=personal)。
- 最终区间独审包：[Library](https://chatgpt.com/library?file_id=libfile_fde3_f-990fe79accec819196219e5ea87fbcda_8da960a3c0b48191a74898256d846263&account_id=personal)。
- iid17 最终源／协议独审包：[Library](https://chatgpt.com/library?file_id=libfile_fde3_f-4f2a698ae6088191848718bc6d57f8ba_8da960a3c0b48191a74898256d846263&account_id=personal)。
- iid17 80 成员预备包：[Library](https://chatgpt.com/library?file_id=libfile_fde3_f-f1d5e5b6d69081918c844f3ccb7eb6b3_8da960a3c0b48191a74898256d846263&account_id=personal)。
- iid17 原启动未知及不存在观察：[Library](https://chatgpt.com/library?file_id=libfile_fde3_f-6fc90caceff481919abc11fc2a6cb537_8da960a3c0b48191a74898256d846263&account_id=personal)。
- HIA 事务真实失败与完整恢复：[Library](https://chatgpt.com/library?file_id=libfile_fde3_f-f62d40d68778819199335fc5acd02cac_8da960a3c0b48191a74898256d846263&account_id=personal)。
- Pocket4 02:08 完整只读原件：[Library](https://chatgpt.com/library?file_id=libfile_fde3_f-2b141054c8188191880f03d67a8e466c_8da960a3c0b48191a74898256d846263&account_id=personal)。

报告记录本次发布时取得的证据；后续真实结果单独追加，不覆盖失败或未知记录。

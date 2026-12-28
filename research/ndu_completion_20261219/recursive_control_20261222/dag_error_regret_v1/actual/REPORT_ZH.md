# 有限 DAG 区间与 regret：首次固定验证报告

## 结论和边界

固定源码全文封存并回读后，唯一数学入口完成。5 图、20 个完整视图、1,143 项独立语义断言全部通过；没有修改输入、期望或预算，没有重跑旧 Q48 48 向量或旧 adjoint 入口。

当前 Rust Q48 后端的部署资格、owner 原子性和真实五菜单仍由原生产实现负责。本结果不把数学 Q96 reference 当作已准入的 Rust refinement，也不表示调用了生产 owner、Reader 或模型。

源包：d7d40e8c3a0b0805f0f5caddd36a0e94cd12a032，115,793 B，SHA256 b59633a00c7bcf91d626f9c0bbc273ad3927665c8500dc72401e436b12e74ddf。12 个成员均在入口前固定，Q48 核和原精确 Taylor 核逐字不变。

## 实际区分出的边界

1. 六个同 held-P 的时长 1 服务接续，单点终值 -1，根 Q32 区间实际宽度为 7 tick。它包含独立的同 profile 时长 6 semigroup 包围。单步至多 2 tick 不能被报告为全图至多 2 tick。

2. shared-child diamond 的 leaf 正确权重为 1。若用最后的 2/3 incoming 覆盖前一个 1/3，会小于实际 leaf 的 1/Q 区间变化。实际代码正向使用加法，反向根预算与全部 weighted defects 精确相等。

3. 五动作中两个真实值为 -1-1/(64Q)、-1-2/(64Q)。Q48/Q32 给相同区间，仍必须返回 ambiguity。原数学 Q96 对照将它们严格分离，action 0 胜；固定 incumbent action 1 的真实 regret 是 1/274877906944。此结果只证明可细化性的数学示例，production_admitted 仍为 false。

4. 两个 singleton exact tie 的 action 在两级后端都保持 ambiguity。该 strict gate 没有借中点或默认索引伪造唯一最优，也没有把值相等称为全部操作状态等价。

5. TV≤1/64 的 law 例在提高精度后仍有 [-33/16,-31/16]。安全 action 为 -2；两个允许 law 的真实最优动作相反。参考模块保留 robust root upper 与兼容 incumbent lower，返回 ambiguity，并明确不调用 exact same-law secant regret 恒等式。

## 实际工作

- Q48：2 个指数返回，其中 d=0 无 Taylor 项；40 个 Taylor term；12 个未舍入 conditional mean/flow；0 次旧四槽 chooseStrict。
- Q48 守卫 3,314，unsigned wrapper 运算 688，signed range 检查 104；最大无符号中间量 122 位、signed magnitude 49 位。
- 原数学 Q96：13 个 flow 调用/返回，其中 12 个图服务、1 个独立 semigroup 对照；16 个 mean atoms。3 个指数缓存项、144 Taylor terms、8 次 exp cache hits、2 次 flow cache hits。
- exact arithmetic：72,586 守卫，7,339 个有理结果，99,639 次 GCD 步；最大 reduced 507 位、intermediate 1,010 位。
- DAG：5 admission，20 evaluation，10 fixed-policy views；24 个 service cache entries、24 个 same-input hits；38 条正向运输边、6 次 refinement requests。
- 独立 checker：20 个 table、10 个 transport view、1,143 语义断言。语义断言与算术守卫分别计数，未相加冒充更多独立案例。
- H / Rust / Reader / 模型 / owner / 新参数 / 旧 fixture 调用均为 0。
- 缓存端 wall 记录为 45 ms，仅记录这次数学入口耗时，不作为硬件、模型或生产性能结论。

原 RESULT 为 220,692 B，在预定 2 MiB 输出帽内；每项原返回、完整图视图、cache key、局部缺陷、全局根界与 actual counters 都保留。first_error 为 null；首次入口未失败，因此不存在被隐藏的失败重试。

## 哪些内容仍是接口提案

源中五菜单是有限参考图，不是实际 MP1 owner 的费用实验。新增 Rust 返回类型、snapshot 提交路径和更精细生产后端没有在此实现或编译。数学原型的统一 incomplete 只保留已返回前缀；这里没有额外注入算术耗尽故障，也没有声称验证所有 Rust 故障路径。

完整证明明确事件时钟的 filtration：服务开始已知 P 和 d，服务内无新的可见信息，完成时才更新 child law。若改为连续可观测 Brownian 学习，旧 F_E(mean) 不能无条件继续使用。

具体 Q48 预算和既有 same-pair secant/adjoint 理论接合后，固定策略根界为全部路径 incoming 汇总的 weighted defects；Bellman 全菜单仍需 max 覆盖，完整费用状态仍必须进入 key。局部 interval width、真实 regret、共享策略可实现性、physical risk 和实际 owner 资格分别保留。

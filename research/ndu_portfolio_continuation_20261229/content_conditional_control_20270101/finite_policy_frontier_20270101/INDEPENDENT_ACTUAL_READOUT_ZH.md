# 有限策略集合资格：实际原件独立读回

绑定科学冻结 `16da8b169173013069a61bad8d5ceeebc994ae9f78fc6fbdcc2e574c441ec654`。本次读取保留的 RESULT 与外层 EXECUTION_RECEIPT，不导入候选或重跑任何策略求解。

原 RESULT 为 458897 字节，SHA256：
`c5ee61d9a7fe31c13e5a9c432c194cd57daa26110dc7ad4209e63e98f9ce85ee`。

独立脚本 `read_policy_original.py` 通过 251 项原件身份、精确 Fraction 恒等式、区间包含和策略兼容检查；完整读回在 `INDEPENDENT_ACTUAL_READBACK.json`。没有新点根、enclosure、sqrt 函数或模型调用。对 shadow 的核查是验证已报告值满足原线性 H 方程的乘法恒等式，没有调用参考逆解。

## 实际结果

| 预声明案例 | 原件选择 | 独核要点 |
|---|---|---|
| β=3 非单调 child | 选局部较低的 child | 根值约 −0.41987841495959816；JVP 约 −0.02888675399829920；两组 512 位有理平方夹逼和严格根 gap 成立 |
| 精确 tie | 两个值分支均 −1/2 | 原 Fraction/shadow 证明 tie；右方向 max 为 1/2，不能称值分支唯一 |
| 同 F64 的真 gap | 选 A | 两个点提议均 −0.5；真实有理差为 2⁻⁵⁶，完整区间严格分离 |
| 重复 marks 指向同 child | 选共同 child 的 A | 三 atoms 共享候选，随机 fee 方差 1/32、方向 1/512 保留 |
| 两 child 共享 decision_key | AA、BB 精确 tie | AB、BA 在数值前冲突拒绝且计费为零；共同值 −1/4、方向 0 |

另一次比较把第一例已取得的两个根证书放宽为 [-1,0]，确实返回 active derivative hull，没有新增根或 enclosure。

11 个原始精确叶的值/方向身份以及每个父候选的 child U/Z 都逐字段连回已有输出。14 条有理 shadow 均从原叶、原 profile、Euler 概率、fee/dfee 生成；未发现把返回 F64 当作精确叶的链路。所有父完整区间和误差门保留，18 个合法候选全部完成后才做对应根选择。

## 实际工作与身份

20 次组合中 2 次共享 key 冲突在数值前拒绝；相容候选 18 个，各执行 1 次点提议根及 1 次完整区间 enclosure。18 根全部首次 guard 通过，提议迭代 0；这现在是原件实际结果，不只是预算。

- point：18 roots、18 H guards、18 JVP guards、308 word 转换、38 atoms；
- interval：18 enclosures、18 H guards、18 JVP guards、296 word 转换、22 pairs、16 同 child 抵消、11 零概率 pair 访问；
- 两类后端合计：120 次 exp 端点评价、192 次 ln 端点评价、28 次 sqrt 端点评价；point 另有 18 次提议 log(2) 点计算；
- 有理 shadows：14 条 value、14 条 tangent；独立平方证据 2 个；
- 失败、未完成 point roots、模型/native/owner/HIA/历史参考逆解均为 0。

源前后身份等于冻结清单；外层回执 exit0、reaped_child=true。原件科学段耗时 0.44204162299865857 秒，外层 0.7869589409965556 秒。嵌套 call/root/guard 时间不能相加当总墙钟。

本资格闭合的是给定有限信息图及确定性 shared-key 策略类的根预承诺最优值与相应方向资格。它不自动提供局部 NDU 时间一致性、未知真实条件律校准、生产 owner 权限或多模态内容能力。

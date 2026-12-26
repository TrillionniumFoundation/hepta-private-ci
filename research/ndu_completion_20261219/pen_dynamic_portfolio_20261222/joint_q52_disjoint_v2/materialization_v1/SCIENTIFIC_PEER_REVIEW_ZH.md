# Joint Fraction V2 科学核心独立静审

结论：在 fresh_work、父 _ridge/原 gate 已按既定契约运行、freeze 回调确实完成 create-only/fsync/全字节读回的前提下，本次全文静读范围未见确定的正常路径阻断。未运行 Python、8例、ridge、模型、PEN/CAL/UJI 或任何 H；这不是实际资格通过。

## 范围与定位

全文读取 CORE_INDEX 48f5dbd1…、核心 d3e163ff…（19944 B/378行）、8例 b0dca0e3…、PREREG 197fca9d…、数值边界8f139d03…及科学PLAN405567bd…。父 _ridge、gate 的泛型实现沿用 Root 已完成审阅，不把本次范围扩大到新的 outer/运行时/真实数据身份。

## 核验结论

- 核心95–143行：有限原F64先精确转Fraction，按稳定原cell顺序降序，选择最后满足 z_(j)>(S_j−1)/j 的rho；max(z−theta,0)后精确核总和1。Hamilton以同一精确投影的小数余数排序、原cell打破平局，余量0..3，各坐标误差严格<1/Q。没有先把raw值RNE成Q52。
- 145–158行：四格顺序00/10/01/11；moment、左风险、右风险全部从同一Q52 law计算。side0只有在两预测风险均不高于side1且moment严格较小时被选，平局取side1。它只产生提案，不把预测风险叫置信上界。
- 237–247行：真实两个错误bit经 e0+2*e1 生成一格one-hot；没有独立clip三个分数后假装联合law。
- 257–326行：suffix64/46各只拟合前128行（global256..383），两个最终stage分别freeze并重载后，才在另64行（384..447）用这两份相同部署suffix产生root targets。64侧的side映射到arm0/1，46侧映射到arm1/2；root再单次solve。没有随后全B refit。
- encode/Stage/Dynamic：224均值+224scale+8×225参数=2248 doubles；stage18152 B、bundle54112 B；三stage切片/重新拼接及全部原字节核同。新magic明确不兼容旧wire。
- 329–378行：内部64行只用于该冻结候选的唯一筛选。64条两步路径完成后才调用validation labels回调；共享根μ的原gate、两输出门不变，失败park。CAL后续与实际接线仍由单独outer负责。
- 数据边界：完整256行features在训练入口被核pin，不等于从物理内存隐藏了后64特征；但ridge的归一化/标签目标按128/64/64永久角色使用。B和CAL历史已暴露，不因该分段产生新的总体置信保证。
- eight checks：手核45断言、15 projection调用/9返回、3 choose调用；包含4顶点、三等分Hamilton平局、无效域/类型与fraction cap的失败前缀。未调用这些检查。
- 显式算术上界：每4格projection最多32 Fraction ops、25 comparisons；一次8分数predict的两projection+两law_values+choose最多78 ops/53 comparisons，与PLAN一致。GCD/分配/BLAS/物理费用不由此计成零。

## 与新的18-limb候选的关系

当前Python source保持原字，不替换其Fraction profile。新的D=2^1074整数方案若另行证明和资格，只能作为该精确投影/Hamilton的候选实现；不能沿用此前“raw先RNE到Q52”的i128近似profile结果，也不能声称已经编译、HIA执行或获得性能收益。拟合的TARGET_WORDS仍是固定F64提案常数；最终真实质量验收仍需原exp区间gate。

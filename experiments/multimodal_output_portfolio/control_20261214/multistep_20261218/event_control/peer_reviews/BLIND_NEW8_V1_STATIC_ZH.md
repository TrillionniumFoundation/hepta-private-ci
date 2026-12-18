# 新8封存策略读者独立静态复核

审阅人：event_control；审阅对象 manifest 5372e28abff7649cfa73ffe75c3c700a247c311a。此记录是源码与数学审阅，没有导入或执行候选模块，没有读取新8的观察数值、target、端点或质量，没有策略重放、拟合、模型或 native 调用。

## 结论与精确范围

在所审源码和固定两阶段合同内，没有发现阻止冻结的一项数学、费用或质量信息泄漏问题。全文审阅 decision_audit.py、metric_audit.py、evaluate_new.py、decision_seal.py、DESIGN_ZH.md、PROTOCOL.json，并沿调用链审阅 decide_new.py、observations.py、score_new.py、io_bound.py；另对照冻结 c55224ab 的 policy.py / policy_math.py 及 replay.py。上述十个新文件的实际读取字节、Git blob 与 manifest 一一相同。run_phase.py 与实际输入目录准入由根审阅，本记录不代替其 I/O、运行环境或原件数据 schema 样本验证。

## 数学与预算

1. replay 逐步更新 eta *= D(actual_selected_increment)，所有已接受节点满足已花费 2k，FINISH 另付2。独立读者用 70 位 Decimal 的 eta0 exp(-ln(2)*spent/32) 核对风险时钟与完整物理路径；16预算才容纳0→1→7→FINISH，4预算的k1必须FINISH。近并列分支只允许固定容差内的高精度/原浮点排序差，仍需原保存分数比较、整数mask、逐步总预算全部成立，不能替换动作。
2. 每图质量先形成八图平均q；完整路径R=r(c)+D(c)q使用根eta0求g_eta(R)，随后对三个完整批seed求经验CE。没有把风险网格、八张图或未来节点当作独立风险样本。计算费用满足 r(c1)+D(c1)r(c2)=r(c1+c2)，因此直接完整回报核验与递归时钟一致。
3. 常量可行域随budget明确为2→FINISH0；4→FINISH0/1；16→FINISH0/1/7、Euler8、Heun4。树的hindsight先逐cohort在可行FINISH端点取max，再求跨seed CE；五方法hindsight单独计算，也先逐cohort max。它们是描述性事后上界，不是训练动作或可部署策略。
4. 60端点×8图=480个metric_pair，60个q，144个已封存路径，48个CE单元，1个源/输入身份项，共733。完整624 batch NFE采集成本没有被所选2/4/16反事实费用抵扣；旧144全FINISH0和768子FINISH1也没有被重新调参。

## 信息边界与核验限度

决策函数仅接当前state、context、初始noise、node、剩余预算、eta及固定系数。观察包装器对每次实际请求节点读取并缓存；replay调用序列与保存访问序列相等，未将cohort标签、hash、未来端点或质量传入特征。完整manifest及身份元数据可见，不等于目标质量可见。决策逐项fsync，完整JSON须与JSONL相同，独立根seal绑定源commit、参数、protocol/input binding及四个决定原件；评分入口先验证seal与这些原件，之后才开启完整evaluation目录。此边界依赖已冻结可信源码和根实际发布流程，不声称对任意恶意Python构成安全隔离。

metric_audit 用保存float32数值的精确二进制值作为Decimal输入，独立重建raw特征与MSE/cosine/q；原fsum模块的binary64中间舍入由固定误差阈值比较。未定义目标cosine或非有限数据保留为失败，不删除样本。70位Decimal是独立高精度核验，不是全域区间误差证明；三个固定seed与非iid新8压力内容也不提供总体泛化或全局NDU最优证明。

## 本次实际读取的关键 Git blob

| 文件 | Git blob |
|---|---|
| decision_audit.py | debdfc17a823e6e854144e489218654c4a474fdc |
| metric_audit.py | 321294a5edb3b053c71a88b9b8f34a4ca88bdcdd |
| evaluate_new.py | 122e4cd9c6b1c0fc4e23fab8abc4359c3837c0c6 |
| decision_seal.py | 3764cf30bf4937a91de3f4e948703fee5226b40e |
| DESIGN_ZH.md | c8140052c57185d1668045706192c3ffed588d64 |
| PROTOCOL.json | 0eb311eb4bccb9aea01da5dc0854b7458c8191f6 |
| decide_new.py | 7108cdf6f6ce1674ff28b23b252cfddecc621640 |
| observations.py | dd94a3371c9cb36a98511dc63bba179f72f9ff31 |
| score_new.py | 9cefdcba86fd8c9f7e5a31e8b1d1c81643e3cb90 |
| io_bound.py | 557e427001479475d33e7b81575eec41cd9d88db |

本审阅不报告任何新8实验结果。实际运行及733项通过与否须由冻结后的原始执行账本另行给出。

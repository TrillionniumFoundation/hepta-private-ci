# PFT 权重编辑：整数全前缀包络、KL 锐界与运行阻断复核

本次增量包含两项经独立静态审阅的数学结果，以及 Runtime 正常合并门和 Colab 依赖诊断的实际记录。它保留提交 246c5a6a 中冻结的科学源码和已通过的 producer/auditor 资格；未重新运行这些资格或旧科学实验。

## 两项数学进展

对三条实际存储 head 更新和 outside 零行的六个 pair，分别将原、新 F32 位值解码成以 2^-149 为单位的整数，再取精确差。整数 A=Σub、C=128Σ(ug)^2−(Σug)^2 给出 M_pair=(|A|+√C)/2^298。六次 isqrt 得到 L/2^298≤M≤U/2^298、U−L≤1。输入核心是四份共4096B的参数；实际取参、完整来源/不变性核验和执行成本另计。当前这是已审设计，尚无实际 M。

只知道温度缩放后的 logit 振幅 r 时，两方向 KL 的最小通用上界是 Φ(r)=log((exp(r)−1)/r)−1+r/(exp(r)−1)，Φ(0)=0。完整证明从指数弦界和一维严格凹极值出发；两方向分别可由两点分布达到。Φ 严格递增且≤r²/8。它可接到整数包络为 Φ(U/(2^298 τ))。固定 checkpoint 不一定达到该最坏情形。

并发提交 aaec41de 已给相同公式的有向exp/log实现与一次有限标量运行；根线程取得12份文件、核10份manifest payload，并全文静态审阅相关源码/理论/peer，未重跑。新增接线说明处理U/2^298可能超出该API的256bit输入域：可预先向上取较粗的二进制有理上界，或直接用已验证的反函数lower做整数比较。实际参数尚未绑定，不把标量结果替代模型结果。

两项结论都保留理想 LayerNorm/精确 softmax 范围。实际候选行、gamma/beta 参数和全前缀原生误差 η 尚须绑定；没有把有限保护集或哈希字符串当成这些值。全部 outside 行不变与 outside 非空分别核对。序列链式界明确共同 prompt、有限时域和各方向前缀律。

## 真实运行状态

PR766 的 source push CI 已成功。新的正常 PR 观察显示两个 explicit product slice 均已成功，audited complete-pipeline 已成功；Rust exact/prospective tests 和 audited native route 仍在执行。原 Worker formal gate 已失败；其权限拒绝、AppArmor窗口证据及原 false/unknown字段全部保留。没有合并或部署，也没有降低任何策略或资格门。

Colab 的唯一 import-only 诊断已正常退出0：colab_cli.client 与 google.auth.transport.requests 两个直接目标均导入成功，五份源的前后身份一致，stdout270B、stderr0，完整持久终态。其脚本elapsed为0.647760952997487秒；CPU/RSS未单独测量而保留null。正常dispatcher另有 -X pycache_prefix=/dev/null 和 account launcher，所以该诊断不证明两种导入策略等价，也不证明后续认证/缓存的传递依赖满足。已有 normal plan 的 dependency_missing 仍未闭合，新的 KL 科学 execute 尚未发生。

## 文件与可复查边界

integer_design/ 和 integer_peer/ 保留公式、接口、输入要求及独立审阅。sharp_kl/ 和 sharp_peer/ 保留完整解析证明、scope修订和同行复核。runtime_pr766/ 保留已审正常门的公开报告和固定来源；新的 followup JSON 单独记录后续状态，不覆盖早期快照。Colab公开结果只含有限诊断状态；原请求和完整回执留在私有Library材料。

这些进展关闭了具体解析子问题和证据缺口。实际新 KL 对照、多运营商物理净收益、原生HIA生产执行、全模型无BP的普遍效率优势仍需各自实验与证明，未登记为完成。

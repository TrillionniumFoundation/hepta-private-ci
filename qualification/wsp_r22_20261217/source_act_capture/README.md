# Source94 的四态实际 ACT 捕获与参数预算绑定

本目录在已发布、已审阅的 LOCK/capture/19 项 PATCHES 上完成唯一一次 source94 全图捕获。模型是 source94 的全部六个因子，configured parent 是52adec；这补上了先前仅捕获父模型 ACT B=0 的身份缺口。最新训练目录的只读盘点与角色范围见 [current_source_refresh](../current_source_refresh/README.md)。source94 是该时点最新已完成训练产物，不据此宣称已被部署为交易权重。

## 实际执行与输入门

正式 job 为1a2835fa38d-774e-150c，权威终态 succeeded/exit0，输出 durable/complete。仅4次尝试、4次成功；15.846216105856001秒，峰值2,797,170,688字节，原 CPU 两线程、逐行输入与4GiB上限。CUDA未初始化，没有 optimizer、额外神经头调用或生产写入。rocSHMEM 的 libnuma 警告110字节保留在 EXECUTION.json，未隐去。

四态仍是旧 PRICE 训练输入。每态原 marker features、source PRICE hidden/logits/probabilities、token/mask、parent pooled 均按冻结原件逐位核验；其余764个 scorer 隐层通道不变。ACT首层及base末层的所有参数与父捕获一致；父因子保留快照和源六因子在捕获期间不变。没有使用标签，不是新的 holdout，也没有NDU结果。

## 源与父的实测差异

| 状态 | 父 raw ACT margin | source94 raw ACT margin | source/parent PRICE 概率最大差 |
|---|---:|---:|---:|
| 0 | 2647.30615234375 | 2644.463134765625 | 0.0004285871983 |
| 1 | 2620.660888671875 | 2617.846923828125 | 0.0004762709141 |
| 2 | 2634.4500732421875 | 2631.617919921875 | 0.0004725456238 |
| 3 | 2676.6680908203125 | 2673.7908935546875 | 0.0009661018848 |

ACT首层实测变化最大约6.10e-5至1.22e-4，体现 PRICE confidence 到 ACT 的真实依赖；最终 ACT logits 还受到已变化的ACT末层权重影响，不能把全部最终变化归因于 PRICE。ACT raw argmax 均为0，但这不是系统的推荐门：实际推理使用冻结温度与5/6阈值，四态实际推荐见 [act_threshold](../act_threshold/README.md)。

pooled L2 为2345.56–2395.65，ACT preactivation L2为5403.87–5533.28，hidden L2为4865.37–4977.71。父模型首层 pooled 仿射项 L2 为5403.88–5533.29，而三个 confidence 项仅0.3052–0.3136，尺度比约17234–18061。源模型尺度接近。这是固定四态的 F64分解诊断，不能单凭幅值认定 action 错误、因果重要性或最优归一化方案。

## 传输、完整数组与预算

原私有NPZ为757949字节，SHA-256：
1b1e62af65cbc5f050278ecd9a624b3e676d89c1314ffd8009e1697b9185b73c。

12个正式 binary_read 分片均绑定同一版本，逐片与整包SHA通过。随后用NumPy2.3.5在本地只读核验全部33个数组的shape、dtype、原始C序字节SHA与有限性；原始权重、tokens和激活不进公共Git。TRANSPORT_AT_DOWNLOAD.json保留下载完成时的“数组核验待做”历史字段，后续 VERIFICATION.json给出已完成状态。

source ACT完整2×256 merged矩阵按原base与实际B@A重构，逐字节等于旧Torch capture：00b394aa141ee1855fe604116181a788ab18e44690ddf83bf676db83b164e3b0。parent全矩阵SHA为1c6eb4f79ccd9167befead4ee916584039d2a58d9551c4965eb01c815d7baff3。不能用64列LoRA参数范数替代完整parent有效矩阵的预算分母。

源ACT相对parent范数0.001662790762447248，精确整数0.005门通过；同一不可变源/父/base的旧完整三层捕获中，scorer.1为0.00030844949277052493，scorer.3为0.0046883841286958555，global为0.00033133503415104575，三层及global的附加精确有理门均通过。此次只重新构建ACT全矩阵；其他两层没有重新执行模型。

verify_snapshot.py是实际已执行的传输/数组/完整ACT矩阵核验源码，依赖本目录原RESULT、下载分片、已发布FACTOR_AUDIT和NORM_REFERENCE。执行0.328秒、exit0、零forward；它是核验，不是新的训练或质量比较。

## 文件身份与范围

ACTUAL_RESULT.json保留原33743字节输出；EXECUTION.json保留正式job身份、请求摘要、权威终态、日志摘要与资源；BUDGET_BINDING.json区分新ACT核验与旧两层引用。原 LOCK.json、capture.py、PATCHES.json、PLAN.md 和 MANIFEST.json维持已发布字节不变；旧MANIFEST是准备阶段快照，最终新增文件由 ACTUAL_MANIFEST.json列出。

这组结果证实实际源权重、实际ACT前向依赖与预算身份，没有证明ACT正确率、价格预测、交易收益或NDU改善。未经逐算子浮点范围/归约证明，也不把F64分解升级为整个自由A/B因子族的FP32证明。

# WSP speech：独立绑定审查与真实 checkpoint 回放

日期：2026-12-30。审查范围是本轮固定 original_ndu 父模型、三 split 缓存、原 128 原子 NDU 与已批准的两个末层拟合臂。本文在源码审查与独立回放完成后形成；算法/预算按运行前冻结协议执行，未因 development 结果修改。

## 1. 冻结身份与审查结论

| 对象 | SHA256 |
|---|---|
| runner.py | `78b8b4df185d36c9b7972cd69befaca5809c6ed3487bfeb9cbb586d083312fd1` |
| PROTOCOL.json | `d8e3c5002c889a2c29373edc47b57c5140a3ebba9049f33cd9c0d3347c80cb40` |
| WSP_SPEECH_EDIT_PROTOCOL.zh.md | `45d680fb649544ca866d704440e2ad99f19f3a292394f7a11a90348e4aef9aa7` |
| 独立完整模型回放脚本 | `cac77bbb53af767c0d9170a5398340d282b265fe4cabb7e25ff202cd6a670c1d` |
| 原父 CURRENT.original_ndu.pt | `712e4f2632e4a0efa78ad1b3cf5f2d199baaaff5ddf7a43e20872db5f48701ed` |
| 原 cache.npz / manifest.json | `107cdf99d7271091256b23d65f25c85cd44422311078da270e82d5f079552a5c` / `9b986220869f21e3cbdda99636c55c928f42d582808f363cda7a1883c6c3b9da` |

冻结实现与 [协议](WSP_SPEECH_EDIT_PROTOCOL.zh.md) 的核心绑定一致：唯一父模型、末层 H=[64,64]、W=[4096,64]/b=[4096]、B8 布局、原 targets/mask、固定 image 原子和 full-128 NDU 均有身份链。三份原 NDU 源码按 SHA 导入，使用原 profile 与 root；没有另立目标或把 batch8 当作八个独立 NDU 分布。[runner](../../tools/hcsn/wsp_speech_line_20261230/runner.py)

ridge 正则缩放与协议一致：lambda_R=2^-10、对 4096 个输出平均后的线性系统对角项为2^-22；weighted SVD 是 parent-centered atanh proxy 的求解，并非原 tanh MSE/NDU 的闭式最优解。GD 对完整128原子 F 求梯度，只更新同一末层，使用相同方向归一化、slab、25点网格及保留零步规则。有限网格和8次梯度预算没有被报告成全局最优或等算力。

两臂与两个无状态基线的训练结果先锁定，再读取 development 指标用于评价。锁定身份在评价后再次检查。候选序列化保存8个数值数组，包含全 padding 预测和原有效 MSE，未写源 CURRENT。

源码审查指出的三项问题已在冻结版本中解决：公开协议改用私有根别名；head 调用逐 batch 记录尝试/完成而非预加8；候选 logits 非有限时先拒绝，避免 NaN 进入失败日志。原 NDU 根的部分迭代也在 finally 中计数。

## 2. 原目标及费用计数

实际原接口是 `ndu_backup(y, zeros_like(y), scalar_zero, profile(.1), trace)`，三源导入顺序为 implicit、cotangents、law。固定 delta=1、rho=.02、lambda=.005、beta=.1、rate=0、p=1/128；原 bracket[-4,0]和80次二分保持不变。该路径使用原 Torch CPU 实现，不依赖额外自定义共享库。[原目标合同](NDU_SPEECH_FEATURE_CACHE.zh.md)

trial 只调用原 training_law.moments 的 F；parent/final/baseline 才调用 U root。读取已冻结 [v1 原始结果](WSP_SPEECH_RESULTS.v1.json)，确认其 SHA 为 `c86a33dd51547e8402a0121466c82b767636e784980d8e2f5b5776b1a8e00d2f`，原拟合任务实际有15次 root、1200次二分。独立真实回放另外发生12次 root、960次二分，不能混记成拟合任务原计数。

原 MSE 的 tanh slab、F 的凹性/坐标单调性、h 的递增凸性及 h 的逆的递增凹性支持协议所述实数受限问题。实际量化/搜索接受另按浮点规则检查；8e-12 接受裕量和根残差诊断都不是向外舍入预算证书。

## 3. 独立完整 HCSN 回放已经执行

对两个候选，先核对 NPZ/sidecar、协议、runner、父 generation、来源、support 和逐数组 SHA。只替换父快照中 speech decoder.2.weight/bias，其他42件参数逐SHA保留。生成独立 candidate generation，序列化后以 weights_only=True 安全回读，再使用原冻结代码及原 Torch 环境恢复完整 speech 模型。

每候选实际执行 train/validation/test 各8个B8 batch，共24 batch；两候选合计 **48 batch、384条样本**。H 与原缓存逐bit相同。所有六组的全坐标预测差、逐例 MSE 差、缓存预测重算 MSE 差均为 **0**；预测比较包含 padding。

这次没有只依赖“MSE相等所以U相等”的推论：每组都对真实完整模型的 MSE 和候选缓存的 MSE 分别调用原 NDU，合计12根/960次二分，六组 F/U 差全部为 **0**。[ridge](WSP_SPEECH_REPLAY_RIDGE.json) [GD](WSP_SPEECH_REPLAY_GD.json)

| 臂 | train Delta F | train Delta U | 实际 train max abs Z | 其余参数不变 |
|---|---:|---:|---:|---:|
| ridge | 0.0002397501753205189 | 0.0002353630223511649 | 0.3433861991628684 | 42/42 |
| GD | 0.00015202069138975371 | 0.0001492389164715613 | 0.06974637163599681 | 42/42 |

实际 train max abs Z 均不超过 b_safe=0.34657263660565624，非零候选通过预声明 Delta F≥8e-12、Delta U≥0。每臂改变262,144个W元素和4,096个bias元素；没有优化或反传发生在本回放阶段。[全部44件参数的父/候选SHA映射](WSP_SPEECH_PARAMETER_IDENTITY_AUDIT.json)

## 4. 新私有 checkpoint 与身份

| 臂 | checkpoint bytes / SHA256 | candidate generation |
|---|---|---|
| ridge | 2,842,143 / `7ebcbe0ec6b62e0881ad5809248b1dd9514e385acfcf7f3da9490ef97f819d7c` | `1de699358abc9e205a3e932012cd9ef42e2c55a01367d644a675fa534a7830ac` |
| GD | 2,842,143 / `fc77fa2cca3d8c358efca1c79ae1033cf06920b72f3acf58d2d61f12e3bc58b6` | `22138295a7f8c79a5fe4c436e06bdc65095dee0273588ff3a7eeee8f6e6f7c92` |

两份产物只写入新的任务私有目录，别名为 WSP_REAL_REPLAY_RIDGE / WSP_REAL_REPLAY_GD；目录0700、文件0600。候选 generation 根据父字节身份、协议、方法和全部参数身份派生；原 accepted_steps=6 作为父历史保留，不冒充本次优化计数。源 CURRENT 在回放前后均按原完整SHA核对，未覆盖或部署。

四件私有 checkpoint/sidecar 的落盘大小与SHA另外经文件服务核验。完整 job 状态、门槛、字节身份及计数见 [执行回执](WSP_SPEECH_REPLAY_EXECUTION.json)。ridge 内部CPU0.83802198s / wall1.178689590000431s，GD内部CPU0.869520357s / wall1.3386471900012111s；wall之和2.517336780001642s不包含MCP调度/传输，也不能代替外层任务elapsed。

## 5. 回放通过保留了方法的负结果

回放确认了候选可以在真实完整模型中复现，质量比较仍以冻结 v1 结果为准。其 development MSE 如下：

| 方法 | validation speech MSE | test speech MSE |
|---|---:|---:|
| ridge | 0.00039507179757345854 | 0.0002508411348762631 |
| GD | 0.00038785258862208337 | 0.00024352007716475343 |
| 零输出 | **0.00030650454992974256** | **0.0001626565077991375** |

零输出的原 NDU F/U 也优于两条编辑臂，不能删除这个比较。所有数据都是已有开发支持；本次不能宣布新确认集泛化、全模态优势、胜过 Transformer、训练优势或 HIA 收益。[完整结果解释](WSP_SPEECH_RESULTS.zh.md)

本轮闭合的是“固定父模型—真实缓存—固定目标候选—真实完整模型回放”的可追溯实现链。原始 tensor、私有路径和模型权重不进入公开报告；公开材料只保留代码、hash、计数和聚合。

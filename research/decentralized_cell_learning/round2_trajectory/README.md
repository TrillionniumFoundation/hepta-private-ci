# 可见 Agent 轨迹、局部权重编辑与实际后续使用

本目录记录2026-12-27第二轮持续研究的完整过程。它接续已发布的
`research/decentralized_cell_learning`，把可见工具轨迹接到原生CellHead求值、
冻结的parent/candidate比较、真实冷进程和实际工具执行。所有版本的失败均保留。

## 已实际完成的路径

1. 冻结八类数值工具、输入特征、训练/未来/保留/后续使用拆分、成本与选择规则。
2. 独立启动一个不接收答案表的协作agent，由它选择工具请求；实际执行8个
   smoke和64个训练请求，保留公开请求及结果。观测方只处理可见事件。
3. 受理器核对任务、命令、实际退出状态、工具源码、参数、结果与样本身份，
   从观察到的动作形成目标。原始CLI捕获失败和恢复尝试也保留。
4. V1用实际原生ridge程序拟合parent/candidate；V2/V3用明确记录的NumPy
   闭式求解；V4直接构造精确整数补丁，并保留同表示的ridge对照。
5. Chain读者把完整冻结head交给原生求值器。求值请求没有期望标签；parent、
   candidate和被选中的后续head分别由三个不同冷进程执行。
6. 原始输出逐项按整数参考重放，检查所有身份、动作顺序、成本与选择条件。
   被选head的后续动作进一步交给真实数值工具，记录实际结果正确性。

这是一条可重放的受控研究路径。原生来源账本是另一个已测试组件；本目录的
Python观察受理器尚未成为生产owner的持久化在线接入服务。

## 结果与方法变化

完整逐版本表在[RESULTS.md](RESULTS.md)，机器可读结果在
[RESULTS.json](RESULTS.json)。该表由[summarize_experiments.py](summarize_experiments.py)
直接读取原始归档生成，包含全部七个候选比较和208次实际后续工具调用。

- V1：新表达改善，但出现六个保留任务退化，返回NoUpdate。
- V2：约束编辑保持32个训练锚点的全部类别，最大原生分数差一个Q24单位；
  未见保留表达仍有七个退化。三个候选均为NoUpdate。
- V3：新增局部特征使固定选择门通过，但实际后续任务只对19/32。保留该
  结果后，定位到短语子片段造成的额外动作匹配。
- V4：用训练数据导出的最长短语反链裁剪触发器；直接权重补丁在实际后续
  工具执行上为32/32，同表示ridge对照30/32。32个保留输入的原始分数不变。

V2–V4的简单词法对照均为满分。任务语法由同一操作者生成，新增任务ID
和模板不等于独立真实用户数据。各版本的协议和模型在本版本评分前冻结；
后续方法会根据前一版本结果改进，这种跨版本自适应已经明确记录。

## 推导与原始协议

| 内容 | 文件 |
|---|---|
| 初始任务、数据与选择门 | [PROTOCOL.md](PROTOCOL.md) |
| 观察到的真实teacher与公开事件边界 | [OBSERVED_AGENT_ADAPTER.md](OBSERVED_AGENT_ADAPTER.md) |
| CLI和远端恢复失败记录 | [EXECUTION_RECOVERY.md](EXECUTION_RECOVERY.md) |
| 固定特征、精确来源撤回、稀疏执行、通信与收益界 | [LEARNING_AND_WITHDRAWAL_THEORY.md](LEARNING_AND_WITHDRAWAL_THEORY.md) |
| 锚点行空间、未见输入与新增特征的严格范围 | [FINITE_ANCHOR_LIMITS.md](FINITE_ANCHOR_LIMITS.md) |
| V2约束编辑 | [ANCHOR_PROTOCOL_V2.md](ANCHOR_PROTOCOL_V2.md) |
| V3新增局部表示 | [FEATURE_EXPANSION_PROTOCOL_V3.md](FEATURE_EXPANSION_PROTOCOL_V3.md) |
| V4直接权重构造与对照 | [EXACT_PATCH_PROTOCOL_V4.md](EXACT_PATCH_PROTOCOL_V4.md) |
| 2026最新原始研究核对 | [CURRENT_RESEARCH_20261227.md](CURRENT_RESEARCH_20261227.md) |
| 独立推导复核、有限精度与逐版本适用范围 | [THEORY_REVIEW.md](THEORY_REVIEW.md) |
| Circuit组织、并发采纳、跨表示传输与条件补丁 | [CIRCUIT_ORGANIZATION_THEORY.md](CIRCUIT_ORGANIZATION_THEORY.md) |

独立复核的[原始代数检查](theory_formula_checks_review_v1.py)及其
[执行记录](theory_formula_checks_review_v1.json)使用精确有理数和整数验证
撤回、传输、补丁与截断恒等式；它们不是新增的Rust执行或用户实验。
[绘图程序](plot_trajectory_results.py)直接读取RESULTS.json，分别显示各冻结
比较的新任务准确率、保留任务退化与实际后续工具结果，不合并不同版本的任务总体。

## 精确补丁的形式

对旧特征phi和旧仿射头U,b，令h为零向量或一个动作的one-hot，g=sum(h)。
构造新特征psi=(phi,g*phi,h,g)，并设置权重(U,-U,I,-b)，保留偏置b。
g=0时输出等于旧头；g=1时旧整数乘积和偏置在除法之前精确抵消，输出为h。
这条构造本身不调用优化器。它实现的是已给定的触发器/动作映射；触发器
语义错误仍会造成错误动作。

若反复把补丁平铺进特征，宽度满足d_next=2d+m+1，因此不能把这个单步
构造当成无限持续扩容方案。原生实现需要既有宽度和参数上限；长期组织
应把局部覆盖表示成条件分支，另行测量路由与验证成本。

## 无损证据和复核

`evidence_pack/`用内容去重保存原始`frozen/`和`results/`。原始文件在当前
工作区继续存在，但不重复提交进Git。每个路径、权限、字节数和SHA256均
在manifest中；六个有界payload片段保存全部原始字节。它们不是重新生成的
预测，也没有删除失败、慢执行、重复执行或执行二进制。

在本目录运行：

```bash
python evidence_bundle.py verify evidence_pack
python evidence_bundle.py unpack evidence_pack /absolute/new/rehydrated
```

目标必须是不存在的新目录。恢复使用普通独立文件，不创建hardlink或symlink。
原始元数据中的执行路径、PID、时间和成本保持原样；解包不是再次执行。
[BUNDLE_REVIEW.json](BUNDLE_REVIEW.json)记录把七份完整归档恢复到另一个
目录后，用同一Chain读者重新复核的结果。

Chain读者位于源码检查点
`78d844dd500852ae80c5be6938f098a98edba8aa`，metadata子提交
`6e783177b8915b060792d0016b2c1d700b6d6bdc`保持读者源码不变。
在该仓库脚本环境中，可对恢复的每个归档运行：

```bash
python scripts/dev_native_head_evaluation.py review \
  --output /absolute/new/rehydrated/results/chain-exact-v4-direct_patch \
  --admission-sha256 14250d86db508741f787c369d8bffafc030e51750d2532553832889a6f1761e6
```

其余六份admission摘要在RESULTS.json中。研究代码和二进制来源由各归档的
build/source记录固定；这些完整性信息没有被当成执行者身份或训练授权证明。

## 版本、发布和验证范围

最初原生ELF构建记录以本地merge `ca83ebc…`及其working-tree overlay为锚，
包含244个源/上下文文件。ledger、eval-only和shared-router随后分别形成
本地提交`6b3f5ec…`、`0e95a127…`、`4481b10…`。

GitHub connector发布这四个阶段时保持全部树和有序父提交关系，生成远端
`a43e4bc…`、`f7c3454…`、`614e2de…`、`8cc9f8b…`。这是明确记录的提交ID
映射；没有改写原构建或实验归档。原生neuron资格为345项测试通过，首版
shared-router资格为110项通过；后续新库接口有各自独立的资格记录。

本目录的本地Selection用于研究比较。生产owner采纳、独立用户资格、完整
教师推理成本、跨表示学习、全模型BP替代、奖励结算和foundation-model能力
需要各自的实际证据。当前归档中的对应授权标志保持false。

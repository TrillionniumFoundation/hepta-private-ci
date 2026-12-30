# 三个固定历史样本的完整 CPU 前向与新鲜 ACT 复验

本轮在既有 HeptaRuntime Linux 入口完成一次固定矩阵：3 个事先选定的历史样本 × 2 个事先声明的选项顺序 × 6 个冻结参数配置，共得到 36 条 PRICE 与 36 条新鲜 ACT 记录。实际执行了 6 次原始 child 的完整 DecisionModel.forward，另外 30 条记录复用各自同一次前向的共同上游，再执行对应配置的 PRICE/ACT 下游。没有训练、搜索新参数、增加样本或改选 seed。

执行和接线门全部通过；模型结果是所有配置、两个顺序均为 **0/3 正确**。四个既有权重编辑在 24 个比较中全部改变了 ACT 输入标量，只有 8 个比较改变 ACT 输出浮点位，36 条记录的 ACT 类别全部为 0。这个结果补齐了“从实际 encoder 到新鲜 pooled、PRICE、ACT”的有限实测证据，并没有得到泛化、NDU 价值或金融收益提升。

主要证据：[冻结协议](PROTOCOL.declared.public.json)、[实际结果](RESULT.public.json)、[持久执行回执](EXECUTION.public.json)、[独立结果审查](CHECKPOINT_RESULT_REVIEW_ZH.md)。

## 1. 执行范围与冻结关系

固定样本索引为 0、15、31。它们来自之前的 32 行历史 TRAIN 数据，已经用于测量和方法选择，既不是未来样本，也不是 holdout。原顺序为 0—6；唯一反事实为左移后的 slot→semantic 映射 [1,2,3,4,5,6,0]。两种顺序共享原指令与 state 文本，七个完整选项 span 都在预先声明的位置，反事实 input IDs 与原顺序不同；未发生指令、选项或 state 截断。六次实际序列长度依次为 381、381、842、842、844、844。[实际 tokenization_records](RESULT.public.json)

六个参数配置为原 parent、原 child，以及之前已冻结的四个 A3 编辑：直接平方损失解与 normalized SGD 平方损失 seed 0，各含保护开/关。四个候选的其他 adapter 字节完全等于 child。原 parent 只有 scorer.1 与 scorer.3 的 A/B，没有 ACT adapter；parent 的 ACT 使用完整原 base。六个配置共有 encoder、type embedding、两层 optional head、scorer LayerNorm 与 base 参数；执行前后共同参数指纹一致，共覆盖 170 个固定状态张量。四个候选的身份和原预算准入还绑定之前 native_cached_price 的实际结果，SHA256 为 a14301db83cce150c6323f3914e4ce878fd3f4670e5b1ed54cd6fb77205bed66。[接线独立审查](CHECKPOINT_WIRING_REVIEW_ZH.md)、[实际 current_CPU_parent_norms](RESULT.public.json)

本轮四个执行源码在执行前冻结，入口先校验所有 helper 字节，再导入 helper：

|文件|SHA256|
|---|---|
|run_full_forward_cpu_v2.py|a8bead3cd913f0d5b3ae2fe02babcd8270f5a15f28b06aab3d74d19c36792cd2|
|forward_support.py|648585cf7be1810dfe669dd8953030f9c26188ff5b27a48dc1ca8a7e4d1ae5b5|
|forward_reporting.py|15978bafc0aa819ac9f0ac8ecd44ad4b1b398b8f558cf5f1cca1bb7140a8f012|
|forward_engine.py|af91c8929b9982fff2a71c88b8f91f48f6f7fb138873dd8dc5ce7e64e95adee9|

冻结协议 SHA256 为 2f13472b9dfe2212b3e8519e8ee3b09fbf93c84f3a3de27a29a24b9c2e96c9a1。原 child-only 云端设计保留在 [THREE_SAMPLE_PROTOCOL.declared.public.json](../laya_cloud_feasibility/THREE_SAMPLE_PROTOCOL.declared.public.json)。v2 在任何模型执行之前作了算子一致性修正：ACT 始终接收原 slot 顺序的 logits，逆置换只用于语义对齐后的报告。没有根据输出修改排列、输入、阈值或执行资源。

## 2. 完整前向与复用边界

每个“样本 × 顺序”首先执行原 common.py 中的 child 完整 forward，记录 scorer 的 LayerNorm **之前**的 marker 表示 m，以及原 ACT 输入的前 768 维 pooled。pooled 是 type embedding 与两层 head 之后的第 0 个 token 表示。该次原路径的 ACT 输入前缀还与 hook 结果逐位比较。

同一个输入下，另外五个配置复用这次新产生的 m 和 pooled，并从原 forward AST 提取的尾部执行 scorer、mask 与 ACT。没有复用历史 h1，也没有用旧 pooled 或旧 ACT 输出代替本次计算。所有配置处于 eval/no-grad，未启用 autocast。原 MaskedActionLinear 只对 ACT 末层前 64 列应用 A[1,64]、B[2,1]；没有替换成覆盖全部 256 列的近似层。[源码审查](CHECKPOINT_WIRING_REVIEW_ZH.md)、[实际 forward_counts/reuse_boundary](RESULT.public.json)

原 ACT 四标量严格按照原实现重算。令 p 为原 slot logits 的 detached softmax，k 为有效 marker 数经 min=2 限制后的值，输入依次为：

1. 最大概率 top1；
2. top1 − top2；
3. −Σ p log(max(p, 10⁻⁹)) / log(k)；
4. k / 255。

再将它们与同一次前向的 pooled 拼接，经原 772→256→GELU→2 路径得到 ACT logits。本路径没有 temperature 变换。ACT 的两个类别是 ACT/ESCALATE；这里的 ACT=0 不是买卖指令，也不是交易许可。[原路径与 AST 摘要](RESULT.public.json)

实际调用计数明确为：

|调用|次数|
|---|---:|
|原 child 完整 DecisionModel.forward|6|
|encoder|6|
|同源上游复用的其他配置下游|30|
|PRICE|36|
|ACT|36|
|新增拟合步、GPU 调用、生产写入|0|

这些记录共享样本、部分表示与固定参数，不能把 36 条记录当作 36 个独立统计样本。

## 3. PRICE 结果：得分变化未转化成分类修复

下表 CE 与 Brier 都是从实际 FP32 logits 用 float64 汇总的 raw 指标，分别在每种顺序的三个样本上取均值；每一格的正确数均为 0/3。[RESULT aggregate](RESULT.public.json)

|配置|原顺序 CE|左移顺序 CE|原顺序 Brier|左移顺序 Brier|
|---|---:|---:|---:|---:|
|child|2.94330225|3.27284001|1.11640169|1.20254900|
|parent|2.94814070|3.27947175|1.11753588|1.20394048|
|无保护直接解|2.91944883|3.24070606|1.11087174|1.19579260|
|无保护 NSGD-square seed 0|2.91944746|3.24070955|1.11087312|1.19579574|
|保护直接解|2.94324468|3.27268843|1.11637789|1.20250538|
|保护 NSGD-square seed 0|2.94325012|3.27271145|1.11638059|1.20251083|

直接解与 NSGD 的原顺序 CE 只差约 1.37×10⁻⁶，左移顺序的排序又相反。本轮只前向重放之前的两个冻结候选，没有新增计算预算匹配的训练对照。这三个已暴露样本上的微小差别不能支持方法优越性。此前的平方损失拟合目标与此处报告的 CE 也需要区分。

所有六个配置在原顺序的语义预测均为 [0,5,0]，在左移顺序均为 [2,2,0]；相应左移 slot 为 [1,1,6]。因此，固定反事实在前两个样本改变了语义预测。它说明本次具体输入具有选项顺序敏感性，不能独自识别其全部成因，也不支持“模型总选第一槽位”的说法。

原 child 对齐语义后的 logits 最大绝对差，三个样本分别为 0.6573181、0.7991557、0.7552859；三者 pooled 位均发生改变。相应 ACT logits 最大绝对差为 18.4913330、0.1884766、11.0130615，但 ACT 类别不变。[two_order_diagnostics](RESULT.public.json)

## 4. 新鲜 ACT：缓存依赖已实测，决策仍高度饱和

四个 A3 编辑相对 child 的 24 个输入比较中：

|观测|结果|
|---|---:|
|ACT 四标量发生位变化|24/24|
|ACT logits 发生位变化|8/24|
|ACT 四标量最大绝对变化|0.013348639011383057|
|ACT logits 最大绝对变化|0.000244140625（2⁻¹²）|
|ACT 类别变化|0/24|

这里的“旧缓存”比较只使用已执行的 child ACT 结果作诊断参照，没有增加 ACT 调用。四个候选共享 child 的 pooled 与 ACT 权重，但 PRICE 改变了原生四标量；本轮 24 次都实际重算了候选 ACT，因而观察到 8 次非零输出变化。PRICE 编辑后的旧 ACT 缓存不能以权重相同为由复用。[完整 records](RESULT.public.json)、[独立重聚合](CHECKPOINT_RESULT_REVIEW_ZH.md)

36 条 ACT 输出都极度饱和，float64 softmax 记录为 [1.0,0.0]，全部选择 ACT；这不是实数概率严格等于 1 的断言。以 child 的原顺序为例，三个 ACT logits 分别为 [1202.9674, −1441.4972]、[1166.9764, −1399.7581]、[1179.2501, −1412.2971]。本次小幅 PRICE 编辑改变了输入数值，却没有跨越 ACT 决策边界。这是当前三个样本上可以直接确认的现象；本轮没有分离 pooled、四标量及各 ACT 权重的因果贡献，也没有证明饱和是整体收益不足的唯一原因。三个样本没有另外提供并验证的同源 ACT 真值，因而这里不作 ACT 标签正确性判断。

## 5. 保护域、原预算与恢复

当前 CPU 环境重新物化原 parent 后，六个配置都满足原数值预算：逐层相对 L2 上限 0.005、全局相对 L2 上限 0.0025。四个候选 scorer.3 相对变化约为 0.004999993—0.004999996；全局约为 0.000333385。预算并未因为增加完整前向而放宽。[current_CPU_parent_norms](RESULT.public.json)

在本次固定三样本中，只有索引 0 的原顺序属于原保护锚域。两条相应保护配置的 centered-logit 最大漂移分别为 3.0653817351122825×10⁻⁷ 与 1.7029898469189675×10⁻⁷，均低于原工程门 2×10⁻⁶。其余十条保护配置记录位于不同样本或不同选项顺序，属于原保护域之外；这些记录较大的漂移不能写成原保护门失败，也不能写成已获得全域保护。原四个保护锚没有在本轮全部重新资格验证。[独立保护域检查](CHECKPOINT_RESULT_REVIEW_ZH.md)

finally 路径恢复了原 child factors，逐张量相等；共同固定参数的执行前后指纹相同。所有适配器都从冻结文件只读加载，本轮没有写回生产参数或生成新候选文件。[RESULT 恢复字段](RESULT.public.json)

## 6. 历史 GPU 对照只提供数值诊断

原顺序下，与历史 parent/child 捕获对照的六个 argmax 全部一致。当前 h1 与历史 h1 的最大绝对差，三个样本依次为 3.8146973×10⁻⁶、3.5166740×10⁻⁶、9.0599060×10⁻⁶；h3 最大差最高为 4.5776367×10⁻⁵，六个 logit 对照的最大差最高为 1.2218952×10⁻⁵。[historical_diagnostic](RESULT.public.json)

这次环境为官方 Torch 2.13.0+cpu，历史部署使用 ROCm 构建；历史 GPU 输入 token bytes 未保存。当前原顺序 tokenizer 摘要与已固定的重建结果一致，但无法反推历史 token bytes 位相等。新环境、token 重建和新激活均有单独身份，不能把历史冻结 h1 上的解析可达性界直接移用于这次新 h1，更不能把数值接近提升为位级复现。

## 7. 资源、失败保留与清理

科学作业只启动一次，job 为 1a2c532754d-49c7-1d01f，稳定 request digest 为 ee3daf6f4b5fbdc6589fd560dc4f93aafabb942f3ecb22fbdde93e2f4d94a931。原作业终态 succeeded、exit 0、output_complete 与 output_durable 均为 true，无超时或自动科学重试。[EXECUTION.public.json](EXECUTION.public.json)

|项目|预声明限制|实际|
|---|---:|---:|
|内存|8 GiB|cgroup peak 2,734,645,248 B|
|CPU 配额|100%|100000/100000；affinity 1|
|Torch intra/inter 线程|各 1|各 1|
|nice|15|15|
|科学超时|600 s|17.1933 s wall；15.2101 s CPU|
|OOM / GPU 调用|0|0 / 0|

Python connect/DNS guard 与 HF 离线标志在科学阶段启用；这不是内核级网络隔离证明。准备阶段曾有一次源码文件传输 SSH 中断；只读检查确认目标文件尚不存在后，按原 create-only 路径重传同一冻结字节。该传输失败保留在原始回执中，发生在模型执行之前。

原 ai395 ROCm 环境导入因 libamd_comgr.so 缺失失败，证据仍保留；没有改旧 venv，也没有绕过 _rocm_init。随后使用独立新 venv 安装精确官方 CPU wheel 和冻结依赖，详见 [依赖修复说明](../laya_cloud_feasibility/ai395_fallback/cpu_dependency_repair/README.md)。原未安装 NumPy 2.5.2 的 resolver 记录也保留，最终实际安装为原部署 NumPy 2.4.1。

五个公开模型/tokenizer 文件按原 repo/revision 下载，接收 678,201,614 B，逐文件大小与 SHA 校验通过；模型原件和私有样本没有公开上传。[下载结果](PUBLIC_BASE_DOWNLOAD_RESULT.public.json)

取得实际 RESULT、进度与私有输出摘要后，原清理作业 1a2c537302e-49c7-1d0df 成功退出。它再次校验 TASK_OWNER、原结果、新鲜张量 SHA、下载清单和目录内容，只删除本任务 public_base 内五个下载文件与一份 manifest，共六文件 678,203,030 B。pocket4 原件未访问或修改；私有输入 archive、独立 venv、科学结果和私有新鲜张量保留。删除后 RESULT 与私有新鲜张量再次 SHA 校验通过。[CLEANUP_RESULT.public.json](CLEANUP_RESULT.public.json)、[准备及清理持久终态](PREPARATION_AND_CLEANUP_EXECUTION.public.json)

私有新鲜 NPZ 保留于任务私有存储，593,891 B、132 arrays，SHA256 为 7d6f31c7e956e055ae934777945b0062a64b679b60e9902dc17116b273ed42f1。公开包只给出摘要，不包含原始样本文本、token IDs、激活数组或适配器权重文件。原始 H envelopes 在仓库外保留，其公开摘要见 [PRIVATE_RECEIPT_COMMITMENTS.public.json](PRIVATE_RECEIPT_COMMITMENTS.public.json)。

## 8. 结果身份与可用结论

|证据|SHA256|
|---|---|
|RESULT.public.json（127,859 B）|ec60840822dc3e0e762f645cb7ea01419332dd1148bc0cb5b86576511c8678bf|
|EXECUTION.public.json|b6d58356fa22b312a1029f679f7d13c5a43a9367eaaf83049cc3a51dd70996ca|
|PROGRESS.public.ndjson|da6bb4cf48669d32080a9888dfbc06fc4c2441daaf4713eb200192577a9eaa88|
|CLEANUP_RESULT.public.json|4bf021e5c70a9173065917c398b6298b228e1f4c963b2e50022658a34380980b|
|CHECKPOINT_WIRING_REVIEW_ZH.md|79dc3f650dbc0c58b2349a750699d2e4e00ce2b95198d3abe03e0e50e3c896e4|
|CHECKPOINT_RESULT_REVIEW_ZH.md|8b14ec85c3e836a381fa33d2e5f7ce9f1d0c02f2d687c3b2fe29d5503850aa00|

独立结果审查只读重聚合 36 条记录，CE/Brier 重算误差不超过 4.44×10⁻¹⁶，没有新增前向或拟合。全部本目录公开文件由 [FILE_MANIFEST.public.json](FILE_MANIFEST.public.json) 固定。

本轮支持把 Agent 编辑后的验证边界推进到“完整当前上游 + 新鲜依赖 ACT”，支持拒绝 PRICE 改变后仍复用旧 ACT 缓存，并定位到这三个具体样本上的选项顺序敏感与 ACT 饱和现象。没有足够证据把这些现象上升为所有端到端缺陷的唯一解释；没有完成真实未来样本、NDU 全局目标、收益、传统训练算力公平性或上线晋级验证。

# 六阶段 Beta retention 后续实验：开发集通过，held 泛化失败

**结论：本次预先冻结的唯一自适应增益方案没有补齐持续编辑的质量缺口。**
开发集从固定 Beta 的 17/18 提高到 18/18，但要求开发集和 held 同时通过时，
自适应方案只有 **11/18**，低于固定 Beta 的 **14/18**；实际重训的 BP 仍为
**18/18**。新方案改善了最终当前任务和历史任务的 NLL，同时损害了保护集。
这是一项完整保存的阴性实验，`scientific_goal_closed=false`，不构成部署采用、
FinalUse、奖励资格、替代 BP 或新 foundation model 已实现的证据。

父研究是 [hepta-private-ci #7278](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7278)，
本次工作基于精确提交 `3d4c70313ee605140d32f64e1b2db2d4f4776d58`，
不修改原分支、原结果、原质量门或原时钟。父研究的固定第三阶段 12 次 fresh
时钟中 1.398× 端到端比值是另一项限定范围的结果，不能移用于本次六阶段实验。

## 1. 具体假设及冻结边界

原固定 gain=0.25 的 Beta 在三个种子、六个阶段中有四个质量失败，均涉及
held 当前任务 NLL 收益小于原门槛 0.10；原保护约束均通过。因此本次只检验
一个假设：允许开发集为各个种子、各个阶段选择更大的部署增益，能否修补
当前任务收益，同时守住原保留约束。

原 held 结果在提出该假设前已经公开并被检查；本次使用相同的既有 actor 队列。
因此即使先冻结规则再执行新 held 评分，也只能称为**探索性复核**，不能称为
全新盲测。查看本次 held 结果后没有更改候选网格、筛选规则或再执行第二方案。

规则在 `PROTOCOL.json` 和 `PROTOCOL_ZH.md` 中完整记录：

- 候选增益只有 `0.125, 0.25, 0.3125, 0.375, 0.4375, 0.5, 0.625, 0.75, 1.0`。
- 对原 Beta 写入器的第 j 阶段 raw 权重，部署 `W0 + gain * (Wj - W0)`。
  原 raw 写入状态继续按原公式推进，部署增益不反馈进入后续写入器。
- 开发候选必须满足保护集 NLL 增加 ≤0.10、top-1 下降 ≤0.02、存在历史编辑时
  历史任务 NLL 收益 ≥0.05。在可行候选中最大化当前任务 NLL 收益；完全并列时
  先选历史收益较大者，再选 gain 较小者。没有可行候选时部署原父 head 并记失败。
- 最终成功仍要求开发集和 held **各自**满足上述三项约束，以及当前任务收益
  ≥0.10。`SELECTED` 只表示选出了候选，不能代替完整质量判定。
- 3 seeds ×6 stages ×9 gains，共 162 次开发候选评分；随后一次新的 held 复核，
  再按冻结协议运行四方法 ×三种子的 12 个完整新进程。

冻结协议 SHA-256：
`d5efe5540af8c57bb97a909f0a5012770b8775d0388a03420d8678ab57dda23c`。

原执行 runner SHA-256：
`e9507e6cf77484e4d078273b3391a4ff4e733b15aa3c8b36be51351d279c940b`。

开发选择文件在新 held 评分前冻结，SHA-256：
`b0205407a097dd65ef56a5cd46c7ac0eca412979e3bfaeae4393b84d0b59620f`。

完整选择过程、全部 162 个候选指标和规则决策保存在 `evidence/SELECTION.json`。
冻结增益如下，阶段在此表按 1–6 编号；原机器记录按 0–5 编号。

| Seed | 阶段 1 | 阶段 2 | 阶段 3 | 阶段 4 | 阶段 5 | 阶段 6 |
|---|---:|---:|---:|---:|---:|---:|
| 137 | 0.75 | 0.50 | 0.3125 | 0.3125 | 0.375 | 0.3125 |
| 311 | 1.00 | 0.625 | 0.50 | 0.4375 | 0.4375 | 0.4375 |
| 557 | 0.75 | 0.50 | 0.4375 | 0.375 | 0.375 | 0.4375 |

## 2. 模型、数据和公平对照

三个父模型各有 731,168 参数，使用原 96×256 的共享 audiovisual/text 投影 head。
保留原 4,984 train /1,147 development /1,311 held 样本划分、72 个文本锚点、
128 个受保护训练 clip 锚点、六个句子干预的顺序和目标、原 update guard、
FP64 求解及分块后的 FP32 写回。父模型最初训练所用的重复暴露次数和费用另列于
每个 fresh child 的 `parent_receipt`；4,984 是此处的独立训练样本数。

四个方法是本次 adaptive Beta、原 fixed Beta gain=0.25、原 RLSEdit μ=32 /gain=1，
以及原 downstream cross-entropy Adam /gain=0.25。BP 每阶段对累计干预数据做
128 次 Adam 更新，六阶段共 **768 次实际反向传播和优化器更新**。

这不是从零训练大模型的实验。头部写入利用已经经过训练的父表征和已缓存的
研究 basis；完整时钟另外真实重提取相同 train/dev/text/held 特征，并以原 basis
作一致性核对。原模型 checkpoint、basis、native data、源代码和全部选择 seal
均有强身份。`INPUT_IDENTITY.json`、`PROTOCOL.json`、原 source/seal 包以及
fresh child 的身份记录给出精确路径和 SHA-256。

投影输出仍是 `12 * normalize(x @ W) @ normalize(text @ W).T`。
因此把 `12 * W @ normalize(text @ W).T` 折叠成线性 readout 可以保持 argmax，
但若要复现校准 logits/NLL，还须保留查询侧 `norm(x @ W)` 及原 epsilon 语义。
本次没有把这个非线性边界冒充成任意 native 线性 head 的完全等价集成。

## 3. 开发集和 held 质量

| 方法 | 开发集通过 | 开发集与 held 同时通过 | 六阶段分别通过的种子数 |
|---|---:|---:|---|
| Adaptive Beta | 18/18 | **11/18** | 2, 1, 2, 1, 3, 2 |
| Fixed Beta | 17/18 | **14/18** | 3, 3, 3, 1, 2, 2 |
| RLSEdit μ=32 | 11/18 | **9/18** | 0, 3, 3, 0, 1, 2 |
| Task BP μ=32 | 18/18 | **18/18** | 3, 3, 3, 3, 3, 3 |

全部逐 seed、逐 stage、逐 protected/current/past 指标在
`evidence/EVALUATION.json`。固定对照的历史指标最大重放误差为
`9.5367431640625e-07`，所有原通过/失败判断均复现。

新增益修复了原四个失败中的两个：seed137 阶段6 当前收益达到 0.109845，
seed311 阶段5 达到 0.147184。另两个没有闭合：seed311 阶段4 的当前收益虽然
提高到 0.130161，held 保护集 top-1 损失却达到 0.0243478，超过 0.02；
seed557 阶段4 的当前收益仍只有 0.0968189，并且 top-1 损失 0.0208696。

同时引入五个原先通过的新失败：seed311 的阶段2和阶段3，seed557 的阶段1、
阶段2和阶段6。seed311 的两次还分别出现 protected NLL 增加 0.118125 和
0.104189；seed557 的新失败涉及 protected top-1 越界。总计两次修复、五次
回退，14/18 降为 11/18。开发约束在已见 actor 开发集通过，并未保证在 held
actor 上通过，不能以 18/18 开发结果宣布学习成功。

最终第六阶段的三种子平均 held NLL（越低越好）：

| 方法 | 当前任务 | 既往任务 | 保护集 |
|---|---:|---:|---:|
| Adaptive Beta | 4.338056 | 4.497440 | 3.310033 |
| Fixed Beta | 4.416401 | 4.597368 | 3.276321 |
| RLSEdit μ=32 | 4.440222 | 4.619903 | 3.257246 |
| Task BP μ=32 | 4.257170 | 4.305568 | 3.278117 |

对每个 held 样本先在三种子间取平均，再以原 16 个 actor 为簇进行预定的
4,000 次配对 bootstrap。`evidence/ACTOR_ALIGNMENT.json` 额外只读核验三种子的
1,311 个 held IDs 和 labels 完全同序，避免把不同样本误配成同一行。它不生成
新预测、不调整规则。原 actor 队列已经被研究过；区间仅描述此探索性比较。

| NLL 差值：adaptive 减对照 | 均值差 | actor bootstrap 95% 区间 |
|---|---:|---|
| 相对 fixed，当前任务 | -0.078345 | [-0.100887, -0.055932] |
| 相对 fixed，既往任务 | -0.099928 | [-0.118938, -0.082646] |
| 相对 fixed，保护集 | +0.033712 | [+0.022842, +0.043581] |
| 相对 BP，当前任务 | +0.080886 | [+0.042766, +0.117561] |
| 相对 BP，既往任务 | +0.191872 | [+0.157167, +0.223087] |
| 相对 BP，保护集 | +0.031916 | [+0.008595, +0.055672] |

这些结果支持一个窄结论：更大的部署增益在此模型中改变了编辑收益与保留的
权衡，本次开发规则未能找到可泛化到 held 的合格解。它既不是所有解析编辑
方法的不可行证明，也不是“解析编辑已经普遍替代 BP”的证据。

## 4. 12 个完整新进程的时钟

所有 12 个 child 都实际运行并退出 0，无超时，没有失败后重跑 child。
每个进程包括启动、导入 Torch、JSON 读取、原 source/seal/native input 哈希、
父模型构造和反序列化、真实 train/dev/text 特征提取、六阶段求解或 BP、
全部开发候选评分和 gain 选择、保存 head/state、真实 held 特征提取和六阶段
held 评分。完整启动至退出时钟包含控制脚本外部测量；阶段时钟供诊断使用。

| 方法 | 启动至退出中位数（秒） | 六阶段拟合中位数（秒） | 开发评分/选 gain 中位数（秒） | 联合质量通过 |
|---|---:|---:|---:|---:|
| Adaptive Beta | 6.172628 | 0.034942 | 0.051845 | 11/18 |
| Fixed Beta | 5.699179 | 0.037591 | 0.010178 | 14/18 |
| RLSEdit μ=32 | 6.745751 | 0.019178 | 0.010307 | 9/18 |
| Task BP μ=32 | 13.369572 | 4.885577 | 0.012003 | 18/18 |

三种子原始启动至退出时钟：

| Seed | Adaptive Beta | Fixed Beta | RLSEdit | Task BP |
|---|---:|---:|---:|---:|
| 137 | 6.172628 | 5.426703 | 8.173331 | 10.537415 |
| 311 | 6.040470 | 5.699179 | 5.888339 | 13.369572 |
| 557 | 6.380961 | 7.032839 | 6.745751 | 14.417925 |

统一使用 ai395 的 `/home/qq/.venvs/rocm10/bin/python`，Python3.14.4、
Torch2.13.0+rocm10.0.0、NumPy2.5.2；CPU、单线程、无 GPU。方法执行顺序随
seed 循环错开，每 seed/arm 只有一次。主机共享，OS 文件缓存未清空；这些是
探索时钟，不提供严格性能置信区间。分项中位数不必相加等于整体中位数。

父模型历史训练成本、先前方法发现和调研成本没有计入此次增量时钟，分别
保留原 receipts 和声明。准备阶段读取原控制 head 用于准确度重放，明确不把
读取算作训练；以上 fresh 时钟则全部真正重新训练/求解，BP 每个 child 都
记录 768 次优化器迭代。所有 fresh native features、raw state、deployed head
与冻结版本的实际最大误差均为 0。12 个 fresh `HEADS.npz` 与相应 prepared
容器也逐字节相同。

**这里不能给出“相同质量下比 BP 快多少倍”的成功结论：三个非 BP 方法均未
达到 BP 的 18/18 质量条件。** 闭式写入耗时很短是实测事实；整个在线持续
学习替代目标仍失败。原第三阶段 1.398× 的局部成功不能覆盖此六阶段负例。

## 5. 原始材料、完整权重和可复核性

- `retention_followup.py` 是原实际执行字节，不为了出版而重新格式化或改写。
  `PROTOCOL.json` 钉住它及原来源；`PROTOCOL_PIN.json` 保存外部协议 pin。
- `evidence/SELECTION.json`、`EVALUATION.json`、`TIMING.json` 保留完整原始
  选择、质量和 12 个 fresh 结果。三个控制进程的完整 receipts 也在该目录。
- `packages/raw-processes-seed-*.zip` 保存每个 seed 四个 child 的全部
  stdout、stderr、PROCESS、DEV_TRACE、CHILD_RESULT。空 stderr 也保留。
  `raw-controllers.zip` 保存准备、评分和总时钟的 stdout/stderr、原 MANIFEST、
  selection pin 和 actor alignment。
- `packages/heads-{arm}-{seed}-stages-{1-3,4-6}.zip` 是 24 个逻辑权重包。
  每包包含三个**完整**原 `.npy` payload 及其 SHA-256；覆盖四方法、三个种子、
  六阶段的全部 72 个 tensor。原 `.npz` 的身份和 prepared/fresh 相等证据保留在
  每个包的 `PACKAGE_MANIFEST.json` 中。完整六阶段原 `.npz` 约 541–549KB，
  超过原单 blob 上限；这里按完整阶段划分，不改上限或 allowlist。
- `original-source.zip`、`original-seal.zip`、`original-input-metadata.zip`
  保存所有执行来源、历史选择和原生模型输入的元信息。大规模原数据、父
  checkpoint 和 basis 本身保留在原研究路径，强 pin 和重建所需输入出处完整
  记录；本 PR 不把那些原训练数据冒充为新采集数据。
- `package_evidence.py` 只负责封存，不训练、不调 gain、不评分。
  `packages/PACKAGES.json` 给出 31 个包的尺寸、完整 SHA 和内部 manifest SHA。
  合计 6,784,713 bytes，最大单包 274,909 bytes，均小于原 512,000-byte 上限。
- `audit_evidence.py` 使用 Python 标准库检查文件/包身份、冻结选择、全部质量
  判定、12 个进程/拟合计数及汇总时钟，不调用模型。输出 `evidence/AUDIT.json`。

在 ai395 原目录保留完整初始封存包：
`/home/qq/.local/share/hepta-research/hcsn-beta-adaptive-481716a03823-v1.tar.gz`，
13,213,017 bytes，SHA-256：
`f54b5b27b6c38e6a62ed2fe0c0111962151f544f5e7029ef16020a02d49ced9e`。
它覆盖初始实验的 102 个文件，生成时间早于逻辑出版包；不是一个需要放入
Git 的超限 blob。原 manifest SHA-256：
`0859da7821c10f0473dad0f89dc8139246ac5d3492de8e2f7e57eb9a35ae75ca`。

### 复核与重新执行

在本目录运行 `python audit_evidence.py` 可以只读复核已出版材料；指定输出
文件时必须使用不存在的新路径，避免覆盖原审计结果。读取单个阶段 tensor
可以使用 `numpy.load` 对相应 ZIP 中的完整 `.npy` payload 解码。

重新运行真实模型需要原强 pin 数据和父 checkpoint，以及协议规定的运行时。
runner 使用原 `/home/qq/.local/share/hepta-research` 来源布局并主动校验身份，
不能把更换数据或更换源代码后的结果仍称为此固定实验。可在新的空输出路径
依次执行以下三个模式（这里的 `NEW_OUTPUT` 是调用者新建的独占路径变量）：

```bash
/home/qq/.venvs/rocm10/bin/python retention_followup.py prepare "$NEW_OUTPUT" \
  --protocol PROTOCOL.json \
  --protocol-sha256 d5efe5540af8c57bb97a909f0a5012770b8775d0388a03420d8678ab57dda23c
# 读取并在外部冻结 NEW_OUTPUT/prepared/SELECTION.json 的新 SHA-256 后，
# 把该 SHA 显式传给 evaluate 和 timing 的 --selection-sha256。
# 新 SELECTION 包含新计时/时间戳，其字节 SHA 不应冒充历史原 SHA。
/home/qq/.venvs/rocm10/bin/python retention_followup.py evaluate "$NEW_OUTPUT" \
  --protocol PROTOCOL.json \
  --protocol-sha256 d5efe5540af8c57bb97a909f0a5012770b8775d0388a03420d8678ab57dda23c \
  --selection-sha256 "$NEW_SELECTION_SHA256"
/home/qq/.venvs/rocm10/bin/python retention_followup.py timing "$NEW_OUTPUT" \
  --protocol PROTOCOL.json \
  --protocol-sha256 d5efe5540af8c57bb97a909f0a5012770b8775d0388a03420d8678ab57dda23c \
  --selection-sha256 "$NEW_SELECTION_SHA256"
```

这三条命令是重现路径，未因出版再次运行。本次只执行冻结预算内的原一次
方案、一次 held 复核和 12 个 fresh child；文件复制时的网络读取失败单独保留，
没有把传输重试当成新训练试验，也没有删除或重启原 UNKNOWN locate 请求。

## 6. 对原系统目标的含义

本次证据加强了把局部解析学习与全局表征学习分开的技术边界：固定表征上的
readout、局部校正、部分可精确表述的编辑目标可以使用快速解析写入；跨用户、
跨任务的保留与泛化仍须由独立数据和完整质量门证明。更多用户产生更多轨迹
不会自动消除这一缺口。Cell/Circuit 的拓扑增长、真实用户迁移收益以及可审计
的 useful-work 奖励也没有由这个 head 实验获得证明。

若未来继续研究保留约束，应使用另行冻结的新开发设计和真正未用于方法
构思的未来 cohort；不能继续在这一次 held 的七个失败上反复调网格，然后把
修好的分数称为新泛化证据。本次原阴性记录完整保留，原 BP 替代 blocker 仍开。

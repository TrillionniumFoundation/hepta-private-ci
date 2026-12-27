# 三个实际坏排序状态的同平台 H 捕获：实际结果

## 结果

唯一执行完成，状态为 **BRIDGE_WORDS_MATCHED**。三个固定状态各进行一次原 R3 完整 Actor 前向，以及一次原单轮 native 的仅头计算；总计300个 F64 输出字与原固定177世界实验保存值逐字相同。三份 H48/H49 已保存，原模型和解析表示不变，没有生成新 checkpoint。

这一步补上“已确认的根退化路径 → 实际状态表示 → 共享读出参数”的来源连接。它不是模型质量改善实验，也没有改变单轮 native 在原46,686门和固定177世界中的失败结论。尚未计算三点精确 Gram、精确实数读出 dot、参数移动量或新候选。

## 固定对象与原比较身份

原动作顺序是 STOP、WAIT、READ、REPAIR、SUBMIT_0、SUBMIT_1。三个选定路径终点的坏排序均发生在 WAIT 与 READ 之间。

| 状态 | 原 R3 → 单轮 native | 已冻结线性问题身份 | 本次来源核对 |
|---|---|---|---|
| old33_08_train_07:23 | WAIT(1) → READ(2) | 原比较5091，共同活动行2635，group2037 | R3全50字、native头8字、复用表示42字全同 |
| old33_10_train_09:4 | READ(2) → WAIT(1) | 原比较5740，共同活动行2898，group2287 | 三部分全同 |
| exposed128_iid_46:62 | READ(2) → WAIT(1) | 不是原old33＋fresh16世界直接成员；未检查跨域H别名 | 三部分全同 |

第三个世界属于此前已曝光的128世界集合，不是新holdout。Fresh6未读取。exposed128_iid_46:447还有 SUBMIT_0→WAIT 的退化，不在这三个捕获点中；原件和未来完整质量门继续保留它。

固定两份完整模型：

- 原R3：162023 B，SHA256 90bfccc4a25c7facf56fa960f6cd613ee994602a7ed7cc97b3e9ec8ea80b1aff。
- 原单轮native：162019 B，SHA256 fcfcab250494f24bdbf63d086aa6b8246ac35e13f4978cfb432eb033feb29348。

后来的八轮native没有替代本任务端点。

## 捕获方法及实际逐字门

执行采用原ai395任务venv及其原Python、NumPy core、BLAS完整文件身份。实际Python、NumPy版本、平台、数值库及线程环境等profile字段与原177记录相同，前后profile也未变化。完整保存值的逐字匹配仍独立执行；没有把“库文件相同”单独当作跨输入或全参数浮点证明。

原 predict AST 未改写。NumPy tanh观察器调用原 tanh 一次，随后只保存输入Z和返回H的原字，把同一个H对象返回给原R3头。native仅头读取这个同一H对象，以其原W2/b2执行原头表达式、clip和sigmoid。native的解析mass、bank、body没有再次执行；完整non-Q字段身份相同是复用这些表示的必要门。

实际门全部通过：

- R3完整network的4324个F64参数字，在实际数组构造后逐字绑定原JSON值。
- native完整W2/b2的196个F64参数字逐字绑定；没有重新F32量化。
- 完整模型全部non-Q字段的canonical对象相同。
- 三个原完整world文件、六份完整保存FORWARD文件，以及固定state/public/mask身份通过。
- 150个R3完整输出字、24个native新计算头字、126个复用mass/bank字，共300字全部相同。
- 原生过程/线程/网络与SDK限制没有产生任何denied事件。
- 没有mismatch、运行错误或自动重试。

原保存50字布局为 q6、belief、logit、mass33、bank9。本次没有action argmax；使用的是此前冻结的动作身份。prior中确实执行了6次argmin，其作用是构造先验mass，不能混称为动作选择。

## 实际新增计算与成本

| 项目 | 实际完整次数 |
|---|---:|
| 原R3完整Actor／解析represent | 各3 |
| prior linspace／prior argmin | 3／6 |
| 历史解析表mass乘法／未来解析表mass乘法 | 8／10 |
| mass×mask乘法 | 12 |
| confusion 2×2乘法／Bayes更新 | 各1 |
| W1 body乘法／tanh48 | 各3 |
| R3头乘法／native仅头乘法 | 各3 |
| clip／exp／sigmoid | 各6 |
| action argmax、Bellman行、DP、优化器、训练、新候选 | 全0 |

prior、tanh、native仅头dot、clip、exp和predict开始／返回均在journal中记录；完整解析表和body/head运算次数由已读原源与完整返回的固定路径推导。原调用前intent没有被当作完成计数。

真实父进程wait4给出：

| 成本 | 数值 |
|---|---:|
| child user CPU | 0.237068秒 |
| child system CPU | 0.036144秒 |
| child CPU合计 | 0.273212秒 |
| parent观察child wall | 0.8800231972709298秒 |
| child maxRSS | 83644 KiB |
| worker CPU增量 | 0.22669374100000003秒 |
| parent总CPU | 0.066757秒 |
| parent从START后的CPU增量 | 0.006505秒 |
| parent总wall | 0.9535560514777899秒 |

冻结child上限为soft5/hard6 CPU秒、15 wall秒、512MiB、单CPU0、nice15。外层controller、parent、child均按原身份终止，exit0，日志完整且durable。ENTRY_RESULT只是在child里的回执，不是独立watchdog；本次不是Colab attestation。

## 三份新H的原字来源

三份H49均为392 B，即原tanh返回的48个F64字加上原F64常数1：

| 状态 | H49 SHA256 |
|---|---|
| old33_08_train_07:23 | 27524a341fd84dc22f865a8da8b91b051e367976b4286086cdc462ca6bf863b1 |
| old33_10_train_09:4 | 7d679570982a84a1835a1ec590056b57f5a761b23ac5dd4da8f2dc46d13dcb65 |
| exposed128_iid_46:62 | 55f223c4c51e63922cfbde151b1aab1205d2976b3e062dd8879d949b6164156c |

各状态还保留H48、Z48、R3/native OUT4、原保存输出字和本次输出字。旧共同矩阵的H没有被覆盖或替换。

这些字可供下一项独立的精确有理数分析读取。该分析须分别比较精确实数读出与保存F64差分，不能把保存差分直接当精确dot；也不能仅由当前Q翻转推出状态表示不可分。三点Gram及H23−H4的精确平方范数仍待新的冻结检查。

## 对后续修复的限制

此前常数post-score校准不可能性的结论，针对的是指定的理想增量族。现在取得H后，可以研究WAIT/READ共享参数方向，但仍需保留以下区别：

1. 围绕保存F64分数的理想仿射增量，与重新计算真实头的浮点行为是两个合同。
2. 恢复原R3三点exact margin是诊断性目标，不是完整NDU目标，更不是所有未来策略必须恢复原动作的证明。
3. 未来价值允许动作集合或自由W下界可以允许局部负优势被下游收益补偿。
4. 单条负路径只是存在性见证；三个捕获点不是全部故障集合，state447及其余全部177支持仍需保护。
5. 原46,686门与177结果保持不变，任何新候选须接受新的完整实际验收；本项没有候选可部署。

## 完整证据

科学key：wsp601614-fixed177-three-state-h-20261220-v1。唯一controller job：1a296bcb658-d253-2225，由root启动；本代理仅执行原身份只读采集和字节恢复。

关键原件：

- RESULT.json：13650 B，3b3aad36c0dc5658dc06bf569d97490c946c5b55981f2de261aa1429152ed76f。
- PROCESS_RECEIPT.json：15935 B，b81e52a97b5cde8587158630393b0910cb24490d9d543b2b034b27f1c629b700。
- ENTRY_RESULT.json：647 B，571c6678d84572ee3c28a82e5ba7fd9da4fa117a454999fdc8471f3035b9b81d。
- 原父进程OUTPUTS.zip：27809 B，e80bd2b94a63c8f1c634da3d1387fccbd39eed018bae720eb97fcf5cde4d1121。

原ZIP包含37份完整work产物共44385 B，以及父进程生成的完整成员manifest；38个ZIP成员全部逐字核对。另已恢复全部8份control文件、claim与terminal，以及ZIP内manifest的原字副本。当地48份留存文件合计120648 B，其中一份是从父ZIP恢复的成员manifest，不把它另计作远端原有work文件。

准备源、16个完整输入成员、原始静态草稿及修订保留于完整准备包；实际输出、外终态、root准入／启动原件将随实际归档保全。新的保全操作只复制和核对字节，没有重跑Actor、dot、Gram、DP或参数搜索。


# 原 20,910 条 SCAN 全语法枚举：独立逐例复核

## 当前结论

独立读取全部 41 个原预测 NPZ，拼接后分别验证 base、child、gold 的完整 C-order SHA。没有调用模型、producer 的指标函数或训练程序。由独立写出的同一冻结语法产生 20,910 条命令，命令顺序 SHA 与原报告相同；逐位重建的 gold bytes 也完全相同。完整原 `tasks.txt` 回收后，再将每条保存的 gold 与其原标签直接比较，20,910 条全部一致。

对每条命令的全部 **48 个 OUT 位置**重新计数，所有分区和重叠 construction 指标与原报告一致：

| 固定有限分区 | 命令数 | 父模型正确 | 编辑 child 正确 | 修复 | 新损坏 | 输出改变的行 |
|---|---:|---:|---:|---:|---:|---:|
| 不含 jump 的旧域 | 13,203 | 13,193 | 13,193 | 0 | 0 | 0 |
| jump 组合 | 7,706 | 0 | 7,695 | 7,695 | 0 | 7,706 |
| 单独 jump | 1 | 1 | 1 | 0 | 0 | 0 |
| 全部 | 20,910 | 13,194 | 20,889 | 7,695 | 0 | 7,706 |

旧域全部 **633,744 个 OUT argmax** 保持相同，包括 TURN 和 END 位置；原有 10 条旧错误没有修复，也没有新损坏。新组合仍有 11 条错误，共 14 个错误 OUT 位置。整个有限域仍有 21 条错误，不能写成全语法完全正确。

这闭合的是该固定模型、固定 FP32 执行、固定公开有限语法上的动作保持测量。它不证明旧概率分布/KL 不变，不证明更长语法、真实用户任务或总体泛化。原编辑已经用全部旧域输入统计过无标签 margin；这里不是 20,910 个新独立样本。

## 11 条新组合错误的完整清单

下表缩写：J=I_JUMP，W=I_WALK，L=I_LOOK，R=I_RUN，TL=I_TURN_LEFT。这里 11 个 child 在动作序列之后的 END 位置均正确，没有首个 END 后又出现动作的情形；因此表中短序列完整表达这些错误。原 JSON 同时保留全部 48 个类别及每个错位。

| 命令 | 正确动作 | child 动作 |
|---|---|---|
| jump and jump | J J | W J |
| jump and look | J L | W L |
| jump and run | J R | W R |
| jump and run opposite left | J TL TL R | R TL TL R |
| jump and walk | J W | W J |
| jump thrice and walk | J J J W | J J W W |
| look after jump | J L | L L |
| look and jump | L J | W L |
| run after jump | J R | R R |
| run and jump | R J | W R |
| walk after jump | J W | W W |

九条是两个裸 primitive 的组合；另外两条分别包含 `opposite` 与 `thrice`。按结构计为八条 `and`、三条 `after`；没有失败包含 `around` 或 `twice`。十条在第一个 OUT 位置即出错，`jump thrice and walk` 在第三个动作出错。失败集中在 primitive 身份或次序，不能把这些剩余错误解释为自回归生成长度累积：这个固定任务直接预测各个 OUT 位置，复核也没有从生成出的动作构造后续输入。

同一目标动作也可能因语法写法而得到不同错误。例如 `jump and look` 与 `look after jump` 的正确动作都是 J L，child 分别输出 W L 与 L L。这是实际保存的不同响应，不是仅凭总体正确率提出的假说。

## 10 条旧错误的结构

六条为两个固定输出族：

| 旧命令族 | 具体第二 primitive | 父与 child 的相同输出 |
|---|---|---|
| look and X | look、run、walk | W L |
| run and X | look、run、walk | W R |

其中相同 primitive 的命令只有一个动作身份错位；交叉 primitive 的四条有两个错位，共十个错误 OUT 位置。

另外四条在应该为 END 的位置继续输出 TURN。下表位置从 **1** 开始；所有未列位置均正确，且父模型和 child 的全部 48 个 OUT 位置逐字节一致。

| 旧命令 | 正确 TURN 动作数 | 应为 END 却输出同方向 TURN 的位置 |
|---|---:|---|
| turn around left | 4 | 5、7、8 |
| turn around right | 4 | 5、7、8 |
| turn around left twice | 8 | 9 |
| turn around right twice | 8 | 9、10 |

四条共九个错误位置。`turn around left/right` 在位置 6 输出 END，随后 7、8 又输出 TURN；若只展示到首个 END 就会漏掉这部分错误。因此完整 exact-match 复核按全部 48 个位置进行，没有进行截断清洗。

## “继承原模型错误”能说到哪一步

为了检查这一说法，我们只使用已保存预测，对每个新失败把 jump 替换成原命令中没有出现的 walk/look/run，形成无符号碰撞的旧命令 analogue。原有其他 primitive 不会被混淆；将 analogue 的对应动作类重标为 J 后，可以直接比较全部 48 个输出。

结果是：11 个新失败中，**6 个**至少有一个错误的旧 analogue，但只有 **4 个**存在与 child 逐 48 位完全相同的重标输出：`jump and jump`、`jump and walk`、`look and jump`、`run and jump`。这是输出级结构相同的证据，仍不等于隐藏状态或 margin 的因果证明。

三个 `X after jump`，以及 `jump and run opposite left`、`jump thrice and walk` 的所有可用无碰撞旧 analogue 都正确。因此不能把全部 11 个剩余错误笼统归因为父模型已有同构错误。剩余解释可能涉及编辑后的 primitive 身份特征、竞争类分数或位置响应，但本次只保存 argmax，没有原 logits；不凭这些类别反推出不存在的 margin 数值，也不新增 forward 验证某个事后假说。

## 数量、身份、资源和推断范围

独立语法构造有 34 个 unit、102 个 phrase，总数为 `102 + 2×102² = 20,910`。不含 jump 时有 27 个 unit、81 个 phrase，共 `81 + 2×81² = 13,203`。扣除唯一 jump primitive 后，新组合为 7,706。六种重叠组人数分别为 and/after 各 3,843，around/opposite 各 3,822，twice/thrice 各 4,277；这些组不能相加当作新的独立样本量。

固定父参数 canonical 为 `9cee872c…`，child 为 `6c9bc3bd…`。原 census 报告 SHA 是 `955b63ed81c17db435a4e6cdd2287c39850769cdf989166558ae293c74d5b859`；原命令顺序、gold、base、child 全字节 SHA 均在独立结果中核对。41 批父/子各一次，共 82 次原 forward；这次复核的新增 forward 为 **0**。

从原始 cgroup 微秒数独立重算，census 内部 CPU 为 **935.729463 s**，独立 supervisor 范围为 **936.470172 s**；原子进程 wall 为 **359.554281602 s**，在事前 900 s 子进程、1,200 s 外层上限内。这是全语法检查成本，不是权重编辑训练成本或 BP 对照。

原包完整 80 成员及 79 项索引已独立校验；全 558 份官方源、12 份 HF 资产和七份 SCAN 文件也已按原固定 pins 重读。完整已知 child 的一次纯参数重建与八份新 delta 一致性由相邻 raw custody 报告记录。所有原件保持不变。

此分析在总体结果已知后完成，是固定原预测的事后诊断。没有调整语法、权重、阈值、任务划分或选择候选；错误结构不能充当新的预注册效果检验。

## 证据文件

- `review_census.py`：独立语法、gold、原 argmax 和逐例指标解析，不导入 producer 的指标实现。
- `census_raw_v1/CENSUS_INDEPENDENT_REVIEW.json`：所有分区及结构指标、完整 21 条错误、全部 48 个原类别、错位和逐个 analogue。
- `raw_custody_v1/RAW_CUSTODY_AND_CHILD_INDEPENDENT_REVIEW.json`：完整 ZIP/member 校验，八份 raw delta、完整原输入、原 `tasks.txt` 全标签及确定性 child 身份。
- `census_summary_v1/CENSUS_INDEPENDENT_REVIEW.json`：原数组到齐前的 metadata 范围，保留而未追改。

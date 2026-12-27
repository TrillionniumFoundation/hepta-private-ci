# T 模块下一批隔离训练／测试合同 v1

## 1. 当前状态与范围

本稿定义一个独立的后续方法资格：两个训练 context、两个测试 context，四个不同 participant group，保持现有 T v2 的物理算子、原 head、原 actor/kernel/ψ 和费用公式。不修改已经冻结的 `ndu.text-block.development-N2.depth1.v2`，也不授权获取新视频、编码、目标读取、训练或测试。

现有 16 行已作为 development 暴露；当前 ordinals 0、1 也属于这个集合。原两条 Stop 上界行、旧自然 bank 的训练／评价行，以及产生固定 owner 的其它已用样本，都必须进入下一批的历史暴露审计，不能只排除最近两个 observation identity。T v2 的 operator preparation 已实际完成：公开 16 文件已安装，另有两个 target descriptor 与八个 target payload 的上游读取及十个安装器验证读取。当前科学 gate 与 operator I/O 分开记录，不声称项目范围目标读取为零。

本稿未选择未来 episode，未读取未来输入或目标，不把未来四个样本的身份写成已存在。候选清单、资产版本、完整历史暴露 ledger、公开 producer 与 encoder 返回尚未绑定；这些是具体执行门，不能以旧 `prospective` 字符串替代。

这里 withheld 只表示测试标签不曾用于本次参数、超参数、策略、费用、停止规则或候选选择。第三方 foundation encoder 的预训练数据是否包含某 episode 仍未知，不作“模型从未见过”的声明。

## 2. 在任何新内容读取之前固定选择

### 2.1 最小 cohort 与只含身份的候选表

固定 N_train=2、N_test=2。每个 participant 最多一条 episode/window，训练与测试 participant 不相交。候选表只准入稳定 episode/participant/source-asset ID、窗口时间端点、公开 observation commitment 和权限状态；不允许文本标签、action class、目标 descriptor、模态质量、base loss、embedding、LP margin 或“继续是否有利”等字段。

候选表最多 4096 行，完整版本及 SHA 在选择前封存。exposure ledger 要覆盖所有旧科学输入、目标读取、人工或代理看过的标签／输出、固定 owner 的数据来源，以及与这些记录同 participant 或重叠窗口的排除。未知暴露状态不当作未暴露；无法审计完整时只能继续标为 development。

固定排序盐为 `ndu.text-block.withheld-train2-test2.selection.v1`。按盐与 participant ID 的 SHA256 排序取最前四组，每组按冻结规则取一条窗口；前两组训练，后两组测试。SHA 只固定排序及身份，不证明随机抽样或 iid。保留完整候选表、排除理由、四个身份和未选列表。

`metadata_selection.py` 是不做 I/O 的有限纯提案函数。它接收公开元数据与外部审计声明，不读取媒体或目标，也不能自行证明审计声明真实。输出不是运行许可。

### 2.2 不按输入表现补选

四个身份封存后，不能因 base quality 高、没有 missing text、LP 不可行、margin 小、动态落后 Direct 或目标难度不理想而替换。格式／来源不合法时记录固定样本未完成并停止本版本，不自动补齐。合法但无需或无法编辑的输入走冻结的零残差／基线保留分支，并计入报告。

窗口不能按新 action label、分数或成功预期筛选。若时间边界本由公开 annotation 产生，要明确 provenance；不能包装成完全 annotation-free 抽样。是否接受这种来源在内容读取前决定。

## 3. 三次封存与信息边界

### 3.1 封存 A：选择和算法

在未来媒体／embedding 被研究者或选择代码消费前，封存四个身份、算法源码、原 owner/kernel、encoder 模型环境、mask 规则、T 容量、两次 LP 预算、六个报告模式、训练选择规则及费用。原 owner 固定为 `f7b9ffd39ea958fa0addad90127884c603a9997ada709ba9e435130cb544ff66`，来源为已成功硬头训练的 `OWNER_shared_all_paths.npz`；旧 23 块不重新初始化。新增 T 的 6392 词明确全零初始化。

这不是根据未来 T v2 结果选择初点；若换 owner，必须另一个事前版本，不能读完测试结果再替换。

### 3.2 训练：实际输出先于监督

只打开两条训练输入。每条计算 root 与 A−/A+/B−/B+ 四个 paid state，实际进入原 readout/head，再进入 T，完整序列化四模态并保全返回。初始 12 bundles／48 payload 全部 typed readback 封口后，才打开两份训练 descriptor 与两个文本 target。

原 Range descriptor 的 row 本身含文本监督，trace 还含 hash 与 audio saturation 信息。新 gate 把 descriptor 整体视为监督释放，不能只统计随后 `0.raw`。训练仅消费已声明文本字段，不利用 trace 选参数、样本或动作。

固定两次 highs-ds：shared T 使用两行各五个实际状态，共十个 feature；strong Direct T 使用相同训练行的两个 root feature。两者容量、盒、零初始化、LP 时间／迭代上限相同。Direct 可以不用掉不需要的物理预算，不要求付费执行无用 ticks。

LP margin、精确保存词可分性与文本 DP 仅构成监督提案，不是 hard codec 梯度，也不是完整递归 NDU 精确梯度。最终同时生效的完整 T 重新进入实际 head/codec，全部候选四模态输出保全后，才打开另外六个训练模态 target，计算新的 hard quality、费用、external CE 和 fresh recursive NDU。同一固定图中可以复用原 head 中间值，但不能计成新跑 encoder/head。

### 3.3 封存 B：训练产物与测试前决定

在测试输入／标签进入评估前，封存两个 T、完整原 owner/kernel、算法环境费用 identity、训练全部返回、选中全局 mode 及所有失败／零残差回退。原 actor A/B 概率仍是固定预声明策略；本实验没有训练 actor，不能写成 learned policy。

训练选择 baseline 或 Direct 是合法结果。禁止为 dynamic 获胜改 ψ、价格、floor、LP 预算或测试集。测试六模式全表是预注册诊断，不用测试分数重新选择部署模式。

### 3.4 测试：冻结参数的一次完整评估

测试只有推理与评分，零 DP、LP、optimizer、VJP/FD。先对两条测试输入完成全部模式实际生成，保存 24 个 unique bundle／96 个硬 payload，验证可见部分、预算、owner 和完整 decode，再封存 C。此后读取测试 descriptor 与八个 target payload，一次评分完成。

若有独立 operator 私有文件搬运，优先仅在封存 B 后进行；转运仅返回身份及账本，不把 target 内容、base64 或标签展示给选择代码／研究者。封存 C 前科学消费者不能访问 descriptor 或目标。operator 原始字节读与后续科学 gate 读分别计数。只能声明训练和选择未消费测试标签，不能声称系统里从没有任何读取。

测试可给出事先固定的“证据不足，不采用”，不可挑另一 mode、重新训练或开第二次测试。后续修改需要新的未再消费测试 cohort。

## 4. 保持目标和费用同一把尺

原四模态 hard quality 为

\[
G(q)=\tfrac18\sum_{m=1}^4q_m+\tfrac12\min_m q_m.
\]

它由原 bytes、corruption law 和分母计算。T 只改文本时，另外三个模态仍逐字核对；不能以参数槽不重叠省略所有最终同时生效输出检查。若一条路径文本增量为 d≥0，令 r=min(other q)，则

\[
\Delta G=d/8+\tfrac12[\min(q_T+d,r)-\min(q_T,r)],
\quad d/8\le\Delta G\le5d/8.
\]

这个点态等式不能从训练行推广到测试行，且净收益须扣 T 调用费。

费用逐式继承 `tb2_objective.fee` 和 `FEE_CONTRACT`：名义 P=1/2000，Emit 9、16 tick refinement 18、static base 6／dynamic base 7、setup 1/1024、copy n_visible/2^24，新完整 T 调用 1 单位。额外 root fee 保持 F64 字 `3f589374bc6a7efa`，root 只扣一次；T 在每个 terminal 内扣一次。ψ 映射及原参数冻结。

上述单位是明确声明的规范效用成本。T 的 1 单位尚未测量为硬件时间，不能称已校准 tariff。全树枚举、共享中间值、DP、LP、codec、评分、记录和首次 encoder 的真实调用／CPU/wall／内存／I/O 另账。评估完整树所花工作不等于部署单路径规范账单。

Direct 与动态共享信息、参数来源、监督和同一上限资源向量；同上限不要求同实耗。“同硬件时间”需要另一冻结测量与匹配合同。

external CE 用完整物理路径 hard payoff 的指数矩；recursive NDU 用实际 child value、原 kernel law、原 ψ 与 fresh native factor，二者 posterior 不同。输入或 T 变化后不得复用训练 G/M 或旧 C0 handle；测试矩由本次 hard score 与同样费用重算。

## 5. 有限结论与不能证明的结论

### 命题 1：信息隔离不等于泛化保证

假定身份／算法在标签读取前固定，训练产物仅依赖训练信息，测试输出仅依赖封存 B 参数与测试可见输入，目标严格在封存 C 后读取。则测试标签不能通过本实现的参数更新、筛选或模式选择影响测试输出。

证明：训练信息产生冻结参数 θ̂，测试输出是固定函数 f(θ̂,O_test)。返回并封存时，test target 尚不在其信息集合中。descriptor 隐含文本也按 target 处理，因此没有另一路提前泄漏。这是需要来源／账本支持的可测性合同；函数签名不能证明外部人员没有暴露内容。

该命题不保证质量增加。构造两个目标机制：两条训练输入上的标签完全相同，在一个未见输入的缺失字符上要求不同 ASCII 字节。相同冻结模型在该输入输出同一字节，不能同时满足两种机制。训练 LP 正 margin、全训练输出通过或状态 Jacobian 满秩均不排除该反例。

### 命题 2：冻结测试有限菜单的含义

两条测试输入的输出、目标与费用实际保全后，逐行 exact hard reward、固定 law 的 external risk、fixed ψ 的 recursive NDU 是这个有限 cohort 的可复核量。正差只证明该固定集合上的改善。训练选中的 mode m̂ 必须单列；测试全表中更大的另一个 mode 不能静默替代 m̂。

保存 law 上实数 NDU 的严格改善还需在测试各节点重新核共同域、正事件质量／协方差秩、整盒单调门、收费位置和 terminal 条件，再用已资格有理区间或点态比较证明。普通 F64 大于关系不是整图 IEEE 误差外包。旧 development 门不能自动移到新输入。

### 可选统计命题：另有抽样假设时

已冻结候选／基线在 context X 的 external 矩为 M₁、M₀。若所有规范净 payoff 位于事先给定 [a,b]，则矩在 [exp(−4b),exp(−4a)]。令

\[
D_i=M_1(X_i)-M_0(X_i),\qquad R=e^{-4a}-e^{-4b}.
\]

若 X_i 来自同一群体且与训练／选择独立 iid，两个比较对象测试前固定，则 D_i∈[−R,R]。Hoeffding 给

\[
\Pr\{\mathbb ED>\overline D+R\sqrt{2\log(1/\delta)/n}\}\le\delta.
\]

右侧上界严格小于零才是 population external CE 改善的充分证据。对 recursive NDU，可以对有共同已证上下界的每 context 递归效用另做同样的外层矩比较；external 矩不能替代它。多个预注册比较需固定 δ/K 等 family-wise 分配，测试后择优不能省略校正。

固定哈希排序不是 iid 证明，participant 不相交也不自动保证独立。两条测试首先是方法资格，不宣称足够建立 population 结论。本稿不计算置信界；将来若给严格数值证书，指数、根号端点和矩均需向外包围。

## 6. 有限工作量与下一份源码边界

训练仍为 N2：两个 LP（各最多 10 秒／10000 iteration）、24 bundles／96 payload、24 hard score、8 fresh LINEARIZE，0 native VJP／FD／compile。测试另一个 N2：同六报告模式、24 bundles／96 payload、24 hard score、8 fresh LINEARIZE，但零 DP／LP／update。保留全部路径、模式与失败前缀，不依结果增删。

这固定的是高层矩阵。新测试 gate 不同，不能把当前 `1208/647/3063/3065` 原样冒充其 named-call／snapshot／frame 计数。下一包须从调用点逐项核自己的精确计数和失败上界。两批各自保持原 180 秒 science／240 秒 child wait／300 秒 normal、2 GiB、记录容量与最低磁盘门；总两批不伪装成一次预算。静态估计不足，先修独立未执行计划并重审，不执行中加时。

若未来四输入没有合格 encoder 缓存，还需单独冻结 4 context×4 modality 的编码来源阶段；本稿不授权这 16 次编码，也不计免费。复用须绑定输入、模型环境、raw／unit F32 和完整返回前缀；媒体取得／解码成本单列。

最小新模块是独立 `tw_inputs`、`tw_targets`、`tw_train_then_test` 及计数／准入，不改 `tb2_*`。T、物理、head、codec、ψ 和费用数值函数按原字复用；新模块处理可变 episode binding、名单隔离、封存 B/C、测试无训练调用和完整 realization。当前 tb2_targets 固定 ord0/1／SELECTED_SHA，不能放宽后就冒充新 cohort 门，须新 schema 与精确 provenance。

## 7. 执行前门

1. 审阅本合同与元数据选择源码；当前仅 source proposal。
2. 提交完整身份候选表与 exposure ledger，证明至少四个互异合格 group；未知时不读媒体／目标来补充挑选。
3. 固定四个身份及新 source/input identity；说明原 owner 历史训练／评价覆盖与 foundation 预训练未知边界。
4. 冻结 producer、runner、训练选择与测试无反馈门，给完整 named/capture/resource 清单。
5. 根主审后才有新的明确科学授权。失败不自动换样本、参数或重跑；当前 T v2 授权不延伸至此。

任何“测试通过”“新输入质量改善”“硬件同预算优势”“动态超过强静态”的结论都依后续实际原件，本稿未产生这些结果。

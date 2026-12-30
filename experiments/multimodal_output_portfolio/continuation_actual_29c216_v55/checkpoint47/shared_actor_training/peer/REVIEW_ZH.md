# e322 固定图共享 actor 训练：独立全文源码审阅

## 1. 结论与固定身份

**结论：ADMIT_CONDITIONAL_SOURCE_ONLY。本次已读范围内未发现必须修改冻结 e322 源码的确定阻断。**

它实现的是固定 W、固定 hard 表、固定 16 原子条件律及固定初始 μ 的有限共享策略学习。候选确实修改同一份 5×9 整数参数；最终参数是否改变、是否有一次严格改善，只能由未来实际训练及其独立保存验收回答。不能把这个源码结论称为训练已运行、DS 已完成、encoder 已训练、ordinary J 改善或 HIA 已部署。

本报告绑定以下完整原字，未编辑作者源、未调用任何作者函数，也未执行训练、原 gate、保存 reader、模型、native、H 或 Git：

| 对象 | 字节 | SHA256 |
|---|---:|---|
| SOURCE_MANIFEST.json | 16,727 | e322461c93d2fc75fdb9388b7c75f77128c8bd4642ef044278105db128a0656e |
| SOURCE_ORIGINALS.zip | 787,099 | 077ea31e54355a4e631eb81944affb5b7520794ee8bf06df771c79abe1b0b18b |
| COMPLETE_DELIVERY.zip | 1,694,938 | f0063f44cefd14c830f5a892ba084d04aba034333f992ce3f3dfdd3a3b0a1b25 |
| 原 witness manifest | 11,086 | 7787a9b660d7d01c85673dbaebcf7caa72928fb5a76335390b0f8ca5b4e7016c |
| 原算术 gate | 26,089 | 846e5ce819e374c885cea81538affcc3cb4939eb9818d09c3c89f6380710b347 |

作者目录是 `/workspace/library-files/hepta_private_ci_29c21622_work/repo_audit/ndu_shared_actor_training_v1`，交付在该目录内 `_delivery`。本次精确读本保存在 `author_source/` 与 `author_delivery/`。

## 2. 实际阅读范围与独立字节检查

全文阅读了全部 11 个新活跃 Python 模块：`at_contract`、`at_inference`、`at_policy`、`at_train`、`at_witness`、`at_data`、`at_gate`、`at_io`、`at_saved`、`RUN_TRAIN`、`READ_TRAIN_SAVED`；完整阅读外部 `INSTALL_SOURCE.py`。另全文阅读原依赖 `wa_contract`、`wa_graph`、`wa_actor`、`wa_risk`、`wa_chain`、`wa_io`、`wa_admission` 及完整 `VERIFY_ACTOR_INTERVALS.py`，用来核验新旧接口和实际保存算术的边界。

数学正文、README、资源及失败协议、输入执行说明、注册/资源 JSON、六份 source 模板也已全文读完。`SEMANTIC_READSET.json` 的 32 件共 180,926 字节是此次全文语义阅读范围；不是用全树路径索引代替正文阅读。

`VERIFY_METADATA.py` 只使用标准库作字节、AST、保存元数据和小整数/Fraction 常数核验，没有导入被审项目。实际退出 0，1,244 条独立关系全部通过，主要内容是：

- 99 个完整 source ZIP 成员与本地 manifest 的 98 个 payload 加 manifest 全字相等；逐成员长度、CRC、EOF、完整中央目录与精确 EOCD 位置通过。
- 原 witness 71 件，包括其 70 payload 与 manifest，既核自身 manifest，又逐一读取 COPY_MAP 声明的现有父原件，全部同字；不是仅比较作者给出的数量。
- 38 个源 Python 及外部安装器共 39 次 AST 解析。只解析，不执行模块初始化。
- 完整 14 成员交付 ZIP、gzip 解压、base64 transport、内联安装器与正式 normal 的 stdin/参数/资源逐字关联。
- 两个 pending normal 只从 source 模板填入新 MF；两份 pending review 也只填 MF，全部实际字段仍 null，全部 root flags 及 passed 仍 false。
- 保存入口的静态导入闭包不包含 trainer、proposal、actor 或 risk 构造器；该闭包没有 sqrt/isqrt 调用。原 gate 是另一个精确固定源码的算术子进程，不属于“零算术”。

全部其余父源也已完整读字节并保全，但本报告不把它们计为本次重新全文语义审阅。DS 的物理图、模型/target 关系和完整原档实际资格仍由原独立 reader、原提取器及 root 的真实前置准入负责；这里没有重放这些程序。

## 3. 数学目标、值盒和 own-policy 关系

### 3.1 风险函数与适用域

正文使用原正则化风险聚合

\[
G_{h,\beta}(p,v)=m-h\beta\left(\sqrt{1+\operatorname{Var}_p(v)/h}-1\right),\quad m=p\cdot v.
\]

flow 的参数为 h=1/4、β=1/2、外层 γ=4/5；两行初始聚合为 h=1/2、β=1/4、μ=(1/2,1/2)。这些量与 `wa_contract`、新 `at_witness` 及原 gate 的常数一致，没有将 mean−β·std 换入原目标。

固定 p 时的导数为

\[
\partial_iG=p_i\left(1-\beta(v_i-m)/\sqrt{1+\operatorname{Var}/h}\right).
\]

在 K=[−1/16,1] 中，直径为 17/16、分母至少 1，故 flow 的导数相对 p_i 落在 [15/32,49/32]，initial 落在 [47/64,81/64]；导数总和为 1。这足以证明 K 内线段上的单调性及 sup 范数非扩张性。现金平移等变由方差对共同平移不变直接给出。这个结论没有外推为任意实数子值或任意 β 的全域单调性。

现金不变盒的归纳也匹配实现：Stop 保留，hard∈[0,1]，所有成本非负，子节点 cash 已扣当前 decision、entry、flow/reset 支出。若子值下界至少负的子现金，reset 再扣其费用仍不低于负当前现金；flow 的 γ≤1 使这个下界不更差。root 的 common fee 最后按原位置扣除，总初始现金只有 1/16。上界由 hard≤1、非负费用与保持常数的单调聚合得到。因而与 K 求交是在已证明真值盒中收紧外包区间，不能被解释为允许裁掉不利真值。

### 3.2 baseline、proposal、optimal 三张表没有混用

`at_witness.py::evaluate` 对每个节点分别维护 baseline、proposal、optimal 三张子值表。baseline 只使用 baseline 的实际孩子，proposal 只使用 proposal 的实际孩子；即使两者当前节点选同一动作，后继策略仍分别评价。reset 费用、flow 的 16 个孩子、entry、decision 和 root common fee 都沿原递推顺序保留。

optimal 表对全部合法动作的区间分别取 max，并逐节点核同旧 teacher 的 `optimal_envelope`；最终初始 optimal 区间也核同原保存值。它没有被 proposal 的 selected-own 上界替换。新共享 head 的候选价值不从 teacher 的 greedy 值借来。

`at_saved.py::evaluation` 逐节点核原图字段、hard、p、children、cash/history、三张表 choice 与独立共享 head 推理，随后交原 gate 核完整同表孩子递推。原 gate 使用 pairwise variance 和平方见证检查，与生成见证的 centered variance / isqrt 构造不同。它检查 72 位外向网格、平方上下界、完整同表依赖及固定初始聚合；没有重新找平方根。

### 3.3 唯一接受门确为候选自己的严格改善

`at_train.py:42–57` 在两个候选都完成后，先核它们的 baseline 区间逐字等于当前 own 值，再检查

\[
L_{proposal}>U_{current}.
\]

两个候选都从同一 origin 的完整参数矩阵生成。candidate 0 的结果不会提前成为 candidate 1 的 origin。两个均 eligible 时选 lower 最大者，精确并列保留第一个；否则 HOLD。`at_saved.py:229–273` 用独立顺序循环复核同一规则，而不是信任 producer 的 eligible 或 selected 字段。

因此每个被接受更新在这个固定图目标上的真实增益至少为该步严格正的 `Lp−Uc`。接受步下界可以累加；未接受时参数保持不变。gate 额外计算的政策误差加强界没有取代这个直接严格门。区间未分离不等于价值下降，两个候选均 HOLD 也不意味着任何参数都不能改善。

## 4. 共享参数训练是否真实，以及其范围

`at_policy.py::edit` 对同一个 5×9 矩阵的 teacher 行加 ηz、competitor 行减 ηz，η 只能为 1 或 2，z_j=1{x_j≥1/2}。常数坐标使 z_0=1，且 teacher 与 competitor 是不同的合法动作，所以每个实际生成候选必有非零字变化。其余三行原样，没有每节点参数表，也没有只改变一个“已训练”标签。

完整当前矩阵用于两行的所有节点。每次接受最多改变一次 current；十六轮最多接受十六次。每个坐标每轮改变最多 2，起点为 stop 截距 1、其余 0，所以最后候选/最终词都在 [−32,33]，处于接口 [−64,64] 之内。这里没有 clipping 带来的隐含更新规则。

提议方法是明确的离线启发式：原 interval-max-lower teacher 标签、当前 margin violation、固定排序与轮次索引决定一个节点，再从同一 origin 提出两个步长。没有把 teacher 称为真实 Q argmax，也没有声称分差增加必使 U 增加。完整正 violation 排序、origin、两个矩阵、REGISTERED、结果和未选 eligible 项都会保存。

可部署纯函数 `at_inference.infer_head` 只有九个当前有理特征、合法 mask 和共同矩阵三个输入。它不读 target、hard、teacher、概率、孩子或文件。其公式、动作次序、first tie 与训练使用的原 `wa_actor.infer_current` 对应，saved 还有第三份独立实现。

但这些是源码与保存推理关系，不是本次已经运行该纯入口的声明。未来完整训练若零接受，最终矩阵和策略都可能不变；不能仅凭提出候选声称最终 head 已更新。九维特征的 Markov 充分性、线上合法 mask 获取、真实部署、泛化及全局最优均没有由本包证明。

普通 J 的完整旧结果、W 和 fixed head 身份只保留到 `ORDINARY_J_IDENTITY.json` 并在 reader 中重核。新目标是同一固定 DS 图上的 μ-policy value；没有新 ordinary 端点计算，没有 W/encoder 梯度或 shared-W 更新。

## 5. 独立保存 reader 的实际独立性和来源门

### 5.1 没有重跑生成

保存入口不导入 `at_train`、`at_policy`、`at_witness`、`at_inference`、`wa_actor`、`wa_risk` 或 `wa_extract`。它独立实现九维特征、线性分数、margin 排序、两行整数修改、first tie、十六轮选择和全部计数。新的模型、DS、native、codec 调用都不在该导入/调用路径中。

它会对每份已经保存的完整 witness 调用原 gate，最多 33 次；这新增了有理算术工作。新旧 gate 结果只排除 `elapsed_before_close_seconds` 这个运行耗时字段，其他完整字段和计数都要相等。故“零新 sqrt/见证生成/模型调用”成立于已读路径；“零检查运算”并不成立，也不是作者所声称的范围。

### 5.2 完整目录和实际生命周期

`TrainingFiles` 先核 RESULT/RECEIPT 成功，receipt 绑定 OUTPUT_MANIFEST 与新 MF。随后完整读每个清单文件、全长 SHA/EOF，扫描有限 namespace；缺件、额外文件、link、额外目录、预算越界、source before/after 不同或 owned child 未关闭都不能成为成功输入。RESULT 单独 descriptor 必须与清单中的同一原字相等。最终 manifest 和 receipt 也计入 4 GiB/1024 文件门。

`at_saved.verify` 再核训练的原 INPUT、REQUEST、NORMAL_EXPECTED、原 review 的五项 flags 与 input identity；读取四份实际 H normal/start/status/logs 原文。原 `wa_admission.lifecycle` 需要相同 job/key/argv/cwd/资源、终态 exit 0、完整且耐久日志、EOF/字节/offset 关系和 stdout receipt 全等。`content[].text` 唯一原文优先，拒绝只有 structuredContent 的替代物，整数用 Python int。

成功链仍有一个明确的外部前提：原 bfd325 的 source/两片大档/物理独立 reader，以及原 7787 extractor 必须确实完成并由 root 准入。这个新训练包读取完整已成功 extraction，不重新做一次 DS 物理验证。原结果的 SHA 本身不是该前提的证明；五项 root 审阅和真实来源必须落实，不能用本 peer 替代。

训练 schema 的 `actual_training=null` 和保存 schema 的 `actual_saved=null` 是入场前未执行标记，不是结果判定。保存 review 的 parameter/gate 审阅 flag 应表示根已审新检查方法及真实训练输入，不能被解释为未来 reader 已实际通过。

## 6. 有限工作量和资源边界

以下是注册上界及源码推导，不是实测运行时间：

| 项目 | 独立核对的上界 |
|---|---:|
| 轮数 / 候选 / 评价 | 16 / 32 / 33 |
| 每评价 enclosure / point-isqrt | 81 / 162 |
| 训练 enclosure / point-isqrt | 2,673 / 5,346 |
| 训练 centered variance 项 | 82,764 |
| 每个原 gate risk points / pairwise 项 | 162 / 19,440 |
| 每阶段共享预测遍历 / dot / scalar products | 82 / 3,280 / 29,520 |
| 候选完整参数词 / 两行赋值 | 1,440 / 576 |
| 训练原 gate / 保存原 gate | 各最多 33 次 |

图中的 26 个 flow 上界给出每评价 `3×26+3=81` enclosure；每次两个端点，centered 项是 `96×26+12=2508`。原 gate 的 19440 pairwise 上界比实际 26-flow 最大合计更保守，不能拿它当实际计数。原 Work 内 `parameter_updates=0` 只表示风险构造器没改参数，真正 head 接受数另列 `accepted_updates`，两者没有混用。

训练和保存 parent 各为 work 1800 s、close 120 s、绝对 1920 s、normal 1950 s；parent CPU 600/660 s，AS 768 MiB。最多一个 owned gate child，子 work 120 s、绝对 150 s，父监督 155 s；子 CPU 90/120 s、AS 512 MiB。父子继承同一单核 affinity，正常 memory 1536 MiB 大于两 AS 之和 1280 MiB。

这没有保证三十三个子进程的最坏耗时可以装进 1800 s。保守逐进程 CPU 上界是 `660+33×120=4620 s`，同时实际单核/绝对墙钟约束更紧；触发任何限制必须失败，不能少做候选或事后扩原时钟。

训练输出 4 GiB/1024 次文件尝试，保存输出 2 GiB/512 次；其 free gate 分别为 8/3 GiB。原完整 extraction 最多 128 MiB；每个 witness 输入至多 32 MiB。全训练不是一次读入 4 GiB，而是逐文件读取，不过 Python JSON 展开和实际峰值尚未运行资格化，资源超帽会失败。这个 source peer 不提供 AS 容量保证或文件系统独占保证。

每个 gate 在 Popen 前不可退款预留三个 16 MiB 文件，共 48 MiB，三十三次为 1,660,944,384 字节。它涵盖完整 stdout、stderr 和 RESULT/FAILED_PREFIX 的一个写位，REQUEST/PROCESS 等由普通 Store 另计。所有写入先预算后 O_EXCL，fsync 文件和直接父目录，再全读核同。部分写入不退款。清单/receipt 不是预算外原件。

## 7. 生命周期、安装和失败保存

外部安装器只解压完整 source，核所有成员与 manifest/AST，再 create-only 建新 task root。它对 root 的直接父目录执行 fsync，文件完整写后全读并再次遍历核相同，精确最终模式 0400；没有覆盖旧包或执行项目模块。787,099 字节 source ZIP、214,617 字节 gzip、286,663 字节 stdin 都满足自身硬帽。正式安装 normal 的内联 Python 与独立脚本逐字一致。

训练/保存入口固定新 root/output/key，source 和 output 不相交；正式 Python 必须是 root 资格化并与实际 `sys.executable` 相同的路径。源码使用 `BaseException.add_note`，因此执行前仍要选择满足文稿/安装约束的 Python 3.11 或更新解释器，不能随意把模板 executable 填成别的环境。

每个算术子进程 `start_new_session=True`，只将当前 owned child 放入 ACTIVE。等待结束或失败后 kill/wait 自有进程组、关闭并 fsync 两个 stream，完整收集原返回；不调用 H，不操作其他作业或 lease。源和 witness 在子进程前后都核原字，整个 parent 还会再读全源并核所有已读文件 token。

候选失败时保留可写下的 FAILED 记录并中止 parent，不把失败算成 HOLD。source-close、归档清单或 receipt 保存失败也使完整运行失败。硬截止、CPU 硬 kill、存储故障只能保证此前耐久前缀；没有承诺任何故障下必得完整 RESULT/receipt。saved reader 明确拒绝失败、未闭合和未完成十六轮的目录。旧 key 不自动重试。

## 8. 与最近 main 审计的研究定位

本线程已完成的 `main_2d7c_to_025e_incremental_audit_v1` 区分了新增研究报告、冻结接口与实际运行；其中 core `codex-rs` 树未变。当前 e322 在保存的真实 DS 有限图上给出新共享矩阵训练与独立算术检查源码，是一个具体的后继方法，不是由 main 新增文件数量推导出的能力。

若未来 e322 训练及 saved 均完整成功，可以报告实际接受次数、最终共同矩阵及在这个固定图、固定 μ 目标上的严格增益。它仍不能代替真实 encoder 更新、conditional calibration 的统计资格、动态权重连续控制全局最优、任意输入泛化或完整线上 HIA 合同。ordinary J 和 W 的原结果继续按各自已冻结目标/结果解读。

## 9. 剩余真实前提与可启动边界

没有要求修改本冻结源的 must-fix；本次也没有替 root 勾选任何执行 flag。启动前仍需逐项落实：

1. 原 DS producer、完整独立 saved reader 和 7787 extraction 的真实成功、全原字来源，不能使用 running/失败/source-only 代替。
2. 新完整安装与选定 Python 身份；当前单核、存储、内存和正常请求对应根审。
3. TRAIN_INPUT 的完整 descriptor、五项 root flag、MF、canonical input identity 和精确 normal；未来实际字段仍 null。
4. 训练真实终态后完整目录、四 normal 原件、source close、receipt 和全部候选；再准备三 flag 的 saved input，不能提前认定训练会有接受。
5. 新保存 reader 的真实全程成功，才能把上述条件性的目标改善提升为本次实际结果。

metadata 检查数量不是这些前提的替代。最终 actual_training、actual_saved、root_approval 在本报告及 HANDOFF 中全部保持 null。

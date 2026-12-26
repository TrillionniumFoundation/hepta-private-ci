# main e97eadd7：339 路径独立只读审计

## 结论

本次新增内容能支持三个实质进展：受限参数域的精确数值证书、有限策略负结果的完整保留，以及若干 HIA 原生算术与事务组件的实际资格。它们**没有证明直接编辑优于完整神经训练，也没有闭合样本外 encoder→forward→decoder 的全模态递归 NDU 优化**。

最关键的结果不是“Direct 已胜过 Adam”，而是同一编译二次问题的 Direct 解更准确之后，实际策略质量门仍未通过。新 LSQ159 的两个最终方法都选中相同的 zero159 fallback；这个 fallback 不是原 E6 策略。bias v4/v5 则真实写回原 E6 三偏置，节省调用但均值或原 J 门失败，并恢复完整原 gzip。原生部分必须分别记录：RN64 除法已经有限样本执行；LDL159 只编译/编码核验；扩展 Core 步数只完成微型工程测试。

在已声明的审查范围内，未发现必须改动这些冻结结果才能解释其主要结论的新增数学或实现阻断。不应将这一结论写成所有代码和私有原件均独立复算通过，或项目全部 blocker 已闭合。下面列出逐层依据和未覆盖范围。

## 1. 固定来源与完整增量

仓库：TrillionniumFoundation/hepta-private-ci。

- base：855ebf3181ba939eaaaecc7ef2339570c647a05d
- head：e97eadd75d6da5222614c97b18b021cb025544c8
- base root tree：8f1fdfb2d7cf5e7b05fd6c25cb705c88be145cff
- head root tree：829a43f9b2034c3ff828d84d842964a12a0eb2d7
- 完整差异：332 新增、7 修改、0 删除，共 339 个文件；其它根目录及 research 子项相同。
- Git compare 只返回 300 个文件，too_large 仍为 null；本审计使用未截断的递归 tree 对比补齐 39 项，不以 compare 的结果冒称全量。

完整 before/after Git SHA、mode、type 清单已经保全为不可变 blob e37fe7a7b6b7996ba5d04707454f43340c77e53b，114,043 B，SHA256 a0c4a7f1e2f62241e34c03c6adeec147c63f458e73a3b8468d53d1904273f084。339 项 head 内容全部实际取回、按字节长度与 SHA256 绑定，共 316 个不同 Git blob、4,425,074 路径字节。166 个 JSON 全部解析成功。

两个 publication manifest 对增量内的 337 个非 manifest 文件均逐项匹配；另两项是它们自身。旧记录中不属于本次增量的 212 项仅作为旧身份引用，不冒充本轮重新全文审查。

七个 modified 文件是 3b67 的研究报告、README、publication manifest、projection manifest，以及 e044 的 NDU 合同、README、publication manifest。根代理另修的 Q64 段位于第一个研究报告中；本次 base→head 的全部 diff 不触及该段，只改变头部、一个旧节标题并追加 §17。合并应保留根分支的 Q64 修订。

以下路径简写：
- A = research/wsp_continuation_20261225_3b67/
- B = research/wsp_continuation_20261225_e044/

本审计只做 Git 读取、文本/公式审查、JSON/元数据身份比对和不可变审查工件保存。没有导入或执行科学模块，没有生成世界、求解、重算 PMF/bootstrap、调用模型/HIA、访问 ROG、申请资源或修改 branch/ref。

## 2. 新 LSQ159：公平代理问题比较成立，策略优势不成立

### 2.1 模型和信息域

A/new_lsq159_matched_study/ 的 17 份一方 candidate Python 已完整审读；另一个 Python 是按身份固定的 threadpoolctl 第三方依赖。协议的 18 个源码条目全部与实际 Git 字节匹配。

这里的原 E6 是 85→48 tanh→4、4,324 个 F64 参数的模型，输入组成 public43+mass33+bank9。物理状态是 31 个 active 加两个 refractory 状态的有限 renewal 模型，不能叫作本 NDU 分支的完整 400 状态 HCSN。

159 参数是三个 continuation 输出各 53 个 residual 特征：原 hidden48、常数及费用/剩余 tick/shift/scale。共同 encoder 冻结；fit worker 只读编译的 G、b、c，不访问 world、Actor 或真值。这是特定线性头二次问题的 Direct/Adam 对照，不是训练整个大模型的对照。

TRAIN 为 128 worlds、selection 为 64 worlds，TEST 为 1,024 个 IID/OOD 配对即 2,048 worlds。候选在独立 law 加载之前封存；独立 law 用于转移/收益评价，控制动作仍使用已声明 learned belief。这里的 independent 是另一个有限模型，也共享部分观测机制，不等于真实市场或一般分布外真值。

### 2.2 数学证书的准确范围

三块对称 F64 Gram 及原数据构成共同编译目标。Direct 用共同 λ、三个谱分解及固定 96 次二分；Adam 为固定 4,096 次更新，保留 4,097 个逻辑目标点。实际保存参数由精确有理数重新解释，球、正定性和残差均另验。

对 G−mI 的精确正主元 LDL 支持 m=1/131072，实际保存候选的次优上界
λ(R²−||δ||²)+||((G+λI)δ−b)||²/(m+λ)
与当前二次目标约定一致。λ≥0、球内条件和原半径不可由搜索 reserve 替代；搜索 1−2^-40 预留不是新的数学接受门。

保存结果为：

| 项目 | Direct | Adam |
|---|---:|---:|
| 编译目标 | 0.007066439602597378 | 0.007718880851118679 |
| 目标差 | 优于 Adam 约 0.0006524412485213011 | — |
| Direct 保存解 gap 上界 | 约 1.899×10^-15 | — |
| 优化器内部 CPU 秒 | 0.004515368 | 0.112185333 |
| 完整 fit 阶段 CPU 秒 | 1.890704291 | 1.856836509 |

因此约 25 倍只描述小型优化器子步骤；完整 fit 包括共同精确正定证书、参数资格、导入与记录，不能写成端到端训练提速。代理目标相对降低约 8.45% 也不是 NDU 收益提高 8.45%。

精确证书针对保存的 F64 编译二次型，不自动等于理想逐样本 MSE。完整 TRAIN Gram→真实逐行风险的统一误差 κ_R、候选状态占用与实际分数误差未保存齐全；不能补写一份已经实测的 regret 数值证书。

### 2.3 zero159 的语义问题不能忽略

非 E6 策略用解析 posterior/hinge-shift terminal 规则，原 E6 则用自身第四输出。即使 159 维残差全零，decoder 仍不同。因此 zero159 不等于 E6；省略 residual matvec 只省算术，不能恢复旧 terminal 语义。

十个 selection 策略全部不 eligible，两个方法依冻结规则都选择同一 zero159，保存的两个 selected 文件相同。TEST 的 D、Adam、zero 行为等价来自这一选择，不是两种训练算法在整个假设类上等价。全部 30 组联合门、6 个主门均为 false。对两个最终相同策略要求严格 D>Adam 本身就不可能成立。

pooled 的 empirical J 相对 E6 在 learned/independent law 约增加 0.0083040/0.0089149，但 mean 约下降 0.0040430/0.0037206，calls 约增加 0.360881/0.360965。IID/OOD 方向不同。应同时保留这些点值和联合门失败，既不能把它写成整体优势，也不能把所有指标都写成下降。

### 2.4 统计与工作量

目标是 mean−pooled CVaR95(loss)/4−inclusive calls/100，不是本分支 η=4 的全局 CE 门，更不是一般递归 NDU 聚合。其固定 hinge η=1 与 CE 风险厌恶系数也不是同一参数。

paired 资格使用 1,024 个独立配对单位；pooled 配对变量含 IID/OOD 交叉平方项，不能把 2,048 worlds 或 16,384 PMF 请求当作独立样本数。15,150 个单侧坐标共用 α=1/20 的并集界。固定 log 上界 14、上包围方差、下包围均值、网格修正的方向一致；v1→v2 已明确单侧定理中的 2 不是双侧覆盖。没有在本审计重跑原统计引擎。

各阶段实际 CPU/wall 秒分别为 TRAIN 16.8229/19.5646、Direct fit 1.8907/1.9970、Adam fit 1.8568/3.1368、selection 1.1692/3.0853、TEST 27.6105/42.0171。保存账本共 78,661 次 Actor 调用，其中 TRAIN 57,635、selection 1,683、TEST 19,343；不能全部称为独立世界或完整 encoder 前向。

首个合成资格缺 threadpoolctl、后续实际资格与 metadata 门分别保留。fallback 明确是本地 CPU，不能叫 Colab 科学成功。完整私有 archive 的来源身份已给出，但本次没有下载它，因此不冒称独立核了全部 private PMF 的 CRC 或逐概率值。

主要依据：[A/new_lsq159_matched_study/](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/e97eadd75d6da5222614c97b18b021cb025544c8/research/wsp_continuation_20261225_3b67/new_lsq159_matched_study)，以及 A/lsq159_actual_progress_v1/ 的固定源只读 audit；后者明确不重算 15,150 个统计坐标。

## 3. bias v4/v5：真实原权重编辑与调用前缀已验，质量失败仍成立

两版源、host 包装器和 v4→v5 精确 diff 已审。v4 的 17 条、v5 的 18 条 protocol source pin 全部匹配；13 个核心执行依赖原字相同，统计实现仅 schema 改名。

五个固定 γ={1/1024,1/256,1/64,1/16,1/4} 只修改原 b2[:3]，保护其余 4,321 个网络 F64 字及非网络字段。实际变化按 Fraction(saved)−Fraction(before) 检查，原 gzip 零编辑保持及失败恢复均按 before bytes，而非浮点减回。

实数共同偏移不能证明机器 argmax 不变。保留的近 tie 反例正确：同一实际偏置下降仍可能因最后加法舍入翻转 continuation 胜者。因此源码逐完整有限图要求 candidate 若继续必须选择原策略同一动作，另外核 terminal/mask、score 和实际 PMF 的调用不等式。同 law 耦合下才能推出路径是 baseline 前缀，含最终调用的次数不增。它不保证提前 terminal 的答案相同，也不保证 mean、CVaR 或 J。

### 3.1 实际选择与失败

| 项目 | v4 | v5 |
|---|---|---|
| 新选择/测试世界 | 16/64 | 16/64 |
| 逻辑测试臂 | 8 | 9 |
| 选中 γ | 1/64 | strict 与 J-only 都是 1/64 |
| independent Δmean | −0.0133446912 | −0.0108324879 |
| independent Δcalls | −0.1260114287 | −0.2681072074 |
| independent ΔJ | −0.0116370244 | −0.0079336803 |
| J pointwise 95% 区间 | [−0.0325542907,0.0019667222] | [−0.0240127268,0.0028163073] |
| 原合同失败 | mean | strict: mean；J-only: J |

v5 在共同 selection 集上 strict 可选集合包含于 J-only 可选集合，加上 E6 fallback 后选择期 J 支配关系正确；不推出新 TEST 的支配关系。本轮两者碰巧选中相同完整 checkpoint，主差 0、区间 [0,0]，不能推广成选择算法一般等价。

两个 law 都是固定模型。bootstrap 是按完整 world 配对、先重池化 PMF 再算 CVaR 的 pointwise 近似区间，不是跨全部 γ/历史版本的同时优越性证明。区间跨零不撤销有限测试原门失败，也不能把负点值扩成总体必然退化。

immutable 候选为 162,015 B / SHA256 9968af3e356dc08bd096db64222c2ff0ccda7ad5f90a434b20c30b6ce11dad6d。v4 的一份和 v5 的两份 staging 全恢复 172,222 B 原 gzip / da7e77018f55126fe75cb83b1013ac117b444314228438a1e1abde866b620e3d；原失败臂继续保留。后验看见其它 γ 的正点值不能重选。

### 3.2 成本和历史边界

v4 TEST 有 184,884 次 predict，v5 有 177,024 次，各含 1,152 个未缓存 probe；逻辑 checkpoint alias 与实际唯一模型调用分开。v4 四阶段 CPU/wall=42.2064/44.5891 秒；v5=31.9523/32.6646 秒。两者使用每阶段 CPU45/46 秒、wall60 秒、AS1GiB、单核的显式本地 fallback；不能与不同样本量的旧 v3 作训练效率比例。

v4 初始功能资格的摘要字段修订与第二次资格都留存；没有伪装成只跑了一次。v5 的重复只读 audit 在 create-only 最后写入处 FileExistsError，原错误和未知 CPU 成本明确保留。

B/direct_vs_training_v1_v3/ 是旧三轮的原件恢复/索引，不是本次新跑三轮。它保留 504 文件、9 原 ZIP、去重但可逐字重建的目录；缺失的 v1 外层资源收据、未逐个保存的 α checkpoint recipe 都没有伪造补齐。其历史 v1–v3 的 32/16/64 与本次新 LSQ128/64/1024 pairs 必须分开。

主要依据：[B/bias3_v4/](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/e97eadd75d6da5222614c97b18b021cb025544c8/research/wsp_continuation_20261225_e044/bias3_v4)、[B/bias3_v5/](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/e97eadd75d6da5222614c97b18b021cb025544c8/research/wsp_continuation_20261225_e044/bias3_v5)、两篇结果报告、rollback 原 JSON 以及独立结果审计源码。私有 archive 在本轮仅核公开来源身份，没有再次取回重算。

## 4. 精确数值提议回执与可表达性证明

A/lsq159_numeric_receipt_v1/ 的核心、14 方法测试、实际 runner 和证明已读。原记录产生 17 个 review：6 NUMERIC_CERTIFIED_PROPOSAL、1 NUMERICAL_INADMISSIBLE、5 NOT_EVALUATED、4 UNKNOWN、1 NUMERIC_REFUSED。17 个保存 result 的 canonical hash 本轮仅作元数据重建，全部相等；每条 decision=null、quality=false、adoption=null、production=false。

球外不能接受；非有限、不正 LDL、陈旧 generation 或 done/request 身份不匹配不能变成数值成功。结束时实际 input/kernel metadata 变化会覆盖先前状态为 UNKNOWN，保留之前的数值记录。大 gap=8192 仍可成为“有界数值提议”，因为协议没有凭空增加 epsilon 门。

资格用 synthetic MemoryReader、不是实际 executable/owned invocation。可信 loader、kernel→ELF 来源、非别名 ABI、当前 native done 都是外部条件。数学证书不代替质量、采纳或全局优化权。

A/e6_zero_preserving_design_v1/ 是下一版设计和 AST 准备，0 新行为执行。它正确要求原 terminal decoder 保持，区分 residual 层与真实参数写回，保留 F64 累加/argmax 误差。特征 alias、半空间可行域、非负 Farkas 见证、候选占用加权 regret 等是有用的容量诊断接口；没有保存的分数/占用不能写成已有实测证书。TRAIN 的零占用碰撞不自动提供正根价值损失。

A/ndu_policy_mixture_geometry/ 的根部独立抽签策略与同次同时混合输出是不同控制。固定概率律混合下 CVaR 对 law 凹、当前 J 对 law 凸，所以无约束混合不能超过最佳纯策略；加入多分量或多 law 约束后，混合仍可能是唯一可行选择。这不是已完成 LP，也不能直接当作本 NDU 多模态“同时输出 portfolio”的定理。

## 5. HIA：必须保留四个完成层级

| 工件 | 已报告实际状态 | 不能替代的证据 |
|---|---|---|
| RN64 division | 224 固定 oracle cases，448 Core、448 native top-level calls，exit0 | 全输入机器 refinement、完整网络、当前普通 MCP 部署 |
| LDL159 | 1 import、Core admission、emit、encoding；0 算术 case | 数值解、scratch/拒绝前缀实际执行、矩阵工作量 |
| Core step budget v2 | 12 工程测试，5 direct+3 child tiny Core；0 RN64/LDL/native | 完整 LDL 在预算内完成、生产 authority 扩展 |
| numeric receipt | 14 synthetic tests/17 review records | 真 owned 核与外部 loader/lease 的闭环资格 |

### 5.1 RN64 division

完整 generator/reference/proof 已审，HIA 文本和 generator 身份绑定。有限 binary64 的 RN-even 是整数实现：明确 nonfinite、0/0、finite nonzero/0、overflow 状态；合法零和 subnormal、signed zero 保留。余数/商位循环不先计算未选择的负差，sticky/jam 与单次 RNE 避免双舍入。reference 是精确 Fraction 商再搜索可表示格点，不复用被测恢复商循环或 host 除法。

actual native image 26,280 B / 69e9dfc8ad69305056e097e7f59c2915cd4e092ff23f136123ba91537f67421d。reported wall10.0133 秒，coordinator CPU2.6277 秒不能当整个子进程系统 CPU。baseline/candidate 用同一 image，448 次不是两种不同实现的性能对照。

该入口建立 task-local HIAAgentService 并使用固定 source/dependency closure；不能据此改写“现在普通 MCP 服务已经部署此 profile”。原 encoding 是同实现再推导，源码也明确不是独立 backend refinement。当前审计没有再次执行原核，也没读私有的全部测量数组。

### 5.2 LDL159 和预算扩展

LDL source50,688 B、native image63,728 B 的真实编译收据存在。三块53维、固定 RN add/mul/div、严格正主元、非 FMA、成功前不写输出等设计有意义。旧输入/输出 scratch 大小、类型、范围及非别名条件都应原样保持。12 参考夹具和 895,491 个 RN 操作/backend 的菜单工作量是预定合同，不能计入已发生算术。

新的 Core 借用缓冲步数只能由 opt-in 研究构造器提供，范围 exact integer 1..100,000,000；旧10,000,000默认、scalar路径、native墙钟及内存不变。policy 入 context/replay/child report/ledger，不能单靠调用参数获得 authority。达到限额后的实际 prefix、已写缓冲区、未完成后续 case 均保留。q1 缺原 pyproject 发生在测试前，v2 恢复原文件后12方法通过；这不是绕过限制或扩大整个平台默认预算。

两个大 catalog 和五个继承 runtime 模块本轮是完整字节/结构与全部新增 patch 审查，不是把约百万字节旧系统重新作全语言证明。

## 6. Pocket A/B 几何与 Rust 事务：可复用工程边界，不是市场收益

B-only 的固定历史缓存合同精确为 RN32(BASE+RN32(TB))，不是 FMA。PRICE32 ACT2 字节保护下两个 B 分量各20个 F32，400对完整可行域内 ACT40 class0−class1 最小间隔 10329225/4096>0，不能改善原始 argmax 正确数；38行连 logits 字节也不变。A 的实数秩证书为 PRICE rank32、组合 rank36，因此 ker PRICE 维32、全72行 nullity28、ACT 响应限制维4。有限域非零子式与整数 Bareiss 复核匹配，但实数零空间不等于 F32 字节可行域，也不保证有效、预算内候选或未来数据收益。

最新 Rust MCP→Worker→HIA q3 保存 216 次质量核加 patch/inverse=218 owned 操作，另4 native/4 Core准入。baseline ACCEPT→stage PRICE字节门 REJECT→inverse ACCEPT，完整9,988 B恢复、两个 lease/owner关闭。冷 controller 沿原client身份拒绝同key异内容，不能推广成任意新owner的全局一次性保证。两次前置依赖/binary缺失、空WAL首次审计拒绝都保留；没有补跑原事务。

F64 P641 是浮点词的整数验证/替换；host 仍负责 Actor、矩阵、PMF、球、gzip。真实147候选桥接只复用已保存的负质量证据，不能写成新增质量验证，更不等于完整 F64 Rust authority dispatch。

单次 PAPER API 记录只证明该时点接口可达与三个 End 完成。没有订单 callback 不能补齐历史 accepted 生命周期 E5；没有新下单、重发或部署授权。本审计只读公开快照，不核当前账户状态或外部金融文献。综合报告中的最新论文/网站仍是原作者来源，不是本次重新网页验证的事实。

## 7. 对本 NDU 训练/推理路线的直接用途

可以直接复用的是合同和证据方法，而非数值结论的无条件迁移：

| 可以复用 | 接入时必须保留/补充 |
|---|---|
| 实际保存参数的精确有理半径、保护词、signed-zero 与原字恢复 | 绑定本 NDU 的具体参数布局、实际 F64 写回和当前 source，不把计划 δ 当实际 δ |
| 独立 consumer 重验正定性、KKT/残差、返回缓冲/owner/lease | 对真实 NDU 梯度/CE 门和完整代价计费；LS 最优不是 NDU 上升 |
| 完整条件 law、可见信息与评价 law 分离 | 本项目隐藏 Y 不传控制器；decoder/eta/费用不同必须另定合同 |
| 按候选占用和动作 margin 诊断代理失配 | 需实际保存分数、访问质量、同 law 的可达支持；不能由均匀 MSE 直接推根 NDU |
| 全菜单保留、固定 selection、TEST 后不改选 | 原测试已经曝光，后续方法需新冻结目标/数据；不能把 raw γ 正点值选作胜利 |
| RN64 原语、范围明确的 buffer ABI 和失败 prefix | 当前工具部署、完整 nonlinear/tensor/full400 状态 ABI、性能与 whole-program proof 仍另需实证 |
| exact binary32 可行域与实数响应几何 | 先区分表示容量、机器舍入和任务收益，不在已证不可能的 B-only 域重复拟合 |

不能从本批推出的项目包括：自然四模态 encoder 联合训练成功；移动边界完整400模型收敛；样本外多输出解码质量；正控制器成本下的递归 NDU 稳定优势；全 HIA F64 神经推理；通用无梯度方法替代训练；未来金融收益或生产采用。

本批强调的零159 decoder差异和冻结表示 alias，反而给出明确研究方向：先把“同一策略类/同一 decoder”的基线身份闭合，再用真实 NDU 梯度、CE预算和完整实际成本建立候选，而不是继续把更低代理二次损失当作目标已经达成。

## 8. 审查范围、归档与结论等级

附伴的逐文件覆盖清单给全部339条 before/after、SHA256与审查等级：
- 107 Python 路径中，101 路径对应80个不同一方源全文或已审base+完整精确delta；5个继承runtime模块为完整新增patch与接口审查；threadpoolctl为第三方身份/依赖合同。
- 54份 Markdown 的新增理论/设计/结果已读；四份修改的历史文档按全部diff及相关章节审，未冒称其未变旧内容全部重审。
- 166 JSON 完整解析并核结构、关键结论、计数/来源链；大型private law没有在本次下载或重算。
- 两份 HIA 绑定完整字节，审 generator 与静态合同，不重新生成、编译或证明机器码。
- 两份 SVG 绑定字节并审plot源，未重新渲染截图。
- 保留 source-only、compile-only、tiny工程资格、实际有限实验及private来源转述的区别。

本轮实际新增科学次数为0；元数据核验不算新的模型/求解/统计资格。不可变审查 blobs 也不修改任何研究源或分支。该批作为保留失败、来源清晰的研究进度可原样整合；质量门失败、未运行的 LDL 数值矩阵和剩余全模型部署缺口应继续在总报告中明确显示。

# Hepta Weight-Space Programming：实际权重、实验与原生实现进展

日期：2026-12-31；时区 America/New_York。本文给出当前接受状态。原始失败、成功观察、原文件可用性和新执行资格分别记账。**生产采用为0，全部blocker尚未闭合。**

## 核心结论

直接编辑已经能修复可定位的局部读出问题。当前证据尚不足以用它替代完整能力学习，或把解析算子正确直接转换成端到端收益。

- 真实HCSN重建checkpoint完成10臂对照。10%预算direct的测试MSE相对parent下降66.888%，仍是静音基线的1.5313倍；bias-only解释99.9026%的改善。
- 固定旧读出、仅加非负posterior的预算4家族已被精确不可行证明排除；联合编辑两份F32字段通过354条原训练约束，但新seed面板仍有两个high-hazard门失败。
- 一个四非零系数、相对parent六个F32字改变的解析控制，把high-hazard从180/256提高到202/256，却使其他场景退化。它只获得局部表达与事后诊断结论。
- 已实现HIA原生条件字节编辑/恢复核与Q16价值比较核。新联合字段shadow、installed owner及崩溃恢复仍未闭合。
- 新证明分别处理表示信息损失、头表达约束、优化缺口、Continuation Q误差和全局NDU目标。两个全局辅助标量及完整(d,f)策略矩库提供无需梯度、保留终值目标的规划接口；后者可去掉辅助参数网格，实际checkpoint的状态/参数预算与编译资格仍未完成。

执行环境反复断连，一次恢复后原临时研究目录缺失。完整1536条面板、原字段和源码已按哈希恢复，并保存为证据文件第3版；v4成功的真实外层终态保留，但完整原结果包尚未恢复。独立v5已实际执行：数值验证完成，严格封装因4次拒读而失败，关键原文和完整包现已恢复并保全。没有创建周期续研任务，也没有用长实验代替研究；本任务尚未达到“连续20小时且所有blocker闭合”的完成条件。

## 模型身份与Pocket4

Pocket4 Laya、ROG HCSN重建checkpoint、HCSN/EWMA posterior参数场是不同模型。ACT/ESCALATE不是已确认的金融Call/Put；重建decoder的改善不能直接作为交易收益。

Pocket4 base为643,835,514字节、170个tensor，含321,908,995个F16权重和3个F32 temperature buffer。全量扫描NaN/Inf=0、零值161、subnormal339,106、无全零tensor，temperature均为1；扫描没有加载模型或执行forward。[完整身份和数值扫描](pocket4/base_numeric_scan_v1/README_ZH.md)

Parent/child共有部分2,214个值改变，child新增66个ACT参数。必须在加载child前冻结parent zero-B ACT，避免只恢复scorer却残留child ACT。

最近成功的资源观察是纽约16:32:18：队列114完成、2失败、0运行；可用内存6,340,542,464字节，低于原8 GiB门槛，full PSI avg10=.11、avg60=.97。后续连接器不可达，当前资源未知。

原独立WATCH已正常收集并撤销，85条成熟评价标签继续封存。计划170次父子完整forward，实际0，覆盖0/85；新的accuracy、NLL、PnL、NDU未知。重叠horizon不等于85个独立市场试验。

当前正式Colab私有CPU合同每文件≤4 MiB、总输入≤8 MiB，不能接纳此base。Kaggle已有私有dataset/model引用仍须核实owner、版本和运行资格。没有拆分伪装、改profile或公开私有材料。[最新资源、主干及云路线复核](https://github.com/TrillionniumFoundation/heptatrader/blob/e27ad0088d798ffaef987ffbcee39d195629b015/docs/research/wsp_checkpoint_20261231_bd719/read_only_followup_v2/REVIEW_ZH.md)

## 真实 HCSN 实验

### 冻结对象、目标和预算

原始 checkpoint 为 2,842,143 字节。执行前后检查原始输入、checkpoint 和 33 个原始源码文件；本轮实验源码另外在 `SOURCE_FREEZE.json` 固定，事后机制诊断在 `POSTHOC_SOURCE_FREEZE.json` 固定。结果保留原始 JSON，未用表格摘要替代。

只允许修改 `speech.decoder.2.weight` 与 `speech.decoder.2.bias`，共 266,240 个可编辑标量；encoder、图像分支和所有其他参数固定。前缀输出是 64 维特征，末层含 tanh。每个 split 含 64 个图像样本与 64 个语音样本，语音误差按各样本有效长度归一。

共同有限律为 128 个等权原子：图像 `Y=-0.25-MSE`，语音 `Y=-0.25-0.5*MSE`。本轮标量目标为

\[
F(Y)=\mathbb E[Y]-0.1\bigl(\sqrt{1+\mathrm{Var}(Y)}-1\bigr),
\qquad 1.02U+0.005\log\cosh U=F.
\]

这固定的是声明的重建有限律及其单调价值变换，不是完整动态递归 NDU 的端到端实现。改变状态或策略会改变 law，不能继续沿用这个固定有限律。

预算始终相对同一个 parent 的联合 W+b 范数 37.028942148。两档半径为约 0.37028942148、3.7028942148；不把每次更新后的 parent 重新当成免费基点。

### 实际对照

直接编辑对 inverse-tanh target 解带 ridge 的球约束二次代理。45 个有效长度 mask 组共享一个 Lagrange multiplier，由 72 次标量二分求解；bias 纳入相同 ridge。匹配范数随机编辑使用冻结 seed。Adam 分别优化同一代理与真实共同 F，每臂 64 个投影步骤；两预算共 256 次 backward，encoder backward 为零。

| 方法 | 预算 | Validation MSE | Test MSE |
| --- | ---: | ---: | ---: |
| 原 checkpoint | 0 | 0.000897347193 | 0.000752214748 |
| 静音输出 | 控制 | **0.000306504550** | **0.000162656508** |
| 直接 ridge | 1% | 0.000634063161 | 0.000485252787 |
| 仅 bias ridge | 1% | 0.000653811813 | 0.000505161785 |
| 匹配范数随机 | 1% | 0.000898188016 | 0.000753019930 |
| Adam，代理 | 1% | 0.000789842664 | 0.000644265414 |
| Adam，共同 F | 1% | 0.000779321590 | 0.000633604752 |
| 直接 ridge | 10% | 0.000393075986 | 0.000249070494 |
| 仅 bias ridge | 10% | 0.000393643285 | 0.000249560557 |
| 匹配范数随机 | 10% | 0.000965895618 | 0.000819411210 |
| Adam，代理 | 10% | 0.000391727927 | 0.000246844680 |
| Adam，共同 F | 10% | 0.000386073529 | 0.000241358580 |

![实际 checkpoint 消融](actual/HCSN_Decoder_Ablation_20261231.png)

8/10 候选通过相对 parent 的开发集非退化门，0/10 通过静音基线门。直接编辑在 1% 预算下优于本轮两个 64 步 Adam；10% 预算下 Adam(F) 略好。它不是直接编辑普遍优于训练的证据。本轮没有把有限步、单设置 Adam 称为最强传统训练，也没有做到多 seed 或严格同 wall-time 搜索。

执行为 Python 3.12.3、Torch 2.9.1+cpu、单 CPU 线程、FP64。实验主体 3.4013 秒不含安装、导入、研究或工具等待。直接编辑计算含 Gram/eigh 分解约 0.074 秒；Adam 时间依臂约 0.31–1.10 秒，其中首个 optimizer 的初始化会影响比较。没有用这组时间声称整体 Agent 成本更低。

每个候选检查 8 个 TRAIN 样本的真实完整模型重放，缓存末层与完整前向最大误差为 `1.1796119636642288e-16`。所有 tensor bytes 恢复，parent 输出精确恢复；原始 checkpoint 未覆盖。其余固定数据上的候选评分使用已声明不变前缀的缓存；没有把 8 个重放样本写成全量生产 crash-recovery。

### 为何必须暂停扩大同类末层训练

事后只读诊断没有新候选、没有拟合或训练，重放原指标最大误差为零。10% direct 的 test MSE 为 0.000249070494；把样本特征循环错配后为 0.000249057655；用 TRAIN 均值特征替代后为 0.000247439380。输入置换没有造成任务退化。bias-only 的测试误差为 0.000249560557，几乎解释 direct 的全部改善。

TRAIN 静音 MSE 约 0.00492971，test 约 0.000162657，平均能量相差约 30.3 倍。测试特征的中心化 RMS 约 0.0004733，远小于未中心化 RMS 约 0.05759。现有误差结构与近常量输出修正相容，但尚不能唯一判定是 representation、目标弱化、分布差异还是输出 bias。下一步必须使用任务有效指标和合法状态干预，而不是继续追求更低同一代理损失。

所有候选实测点落入局部曲率检查区间，但整预算球的统一 slab 界失败：test 的 1%/10% 包络约为 0.4874/4.1584，大于 `0.5*log(2)`。因此二次代理的唯一最优解不能升级成全预算球上真实 NDU 的全局最优解。

全部旧 split 已在历史研究中暴露，本轮按开发资料使用。未见确认、自然任务语义、统计独立性与交易成本均没有由这些数字补足。

## Posterior字段：可达性、数值和质量

旧24维读出固定、只增加12个非负posterior residual的预算4家族，沿用原354条与μ。精确Farkas审核给出必要成本下界至少788.980226/787.700004，严格排除该预算家族。它不排除全部权重编辑。[可达性证据](positive_belief_residual/)

联合修改旧读出与非负q后，两份2×48 F32字段通过354/354条，成本.566591020556/.564267493778；最低可行成本下界.551429860698/.549492962525，相对最优成本差至多2.750%/2.689%。这是原合同的成本界，不是NDU全局最优或新数据通过。[实际字段](positive_belief_residual/joint_positive_v1/recovery_v1/)，[成本界](joint_cost_optimality/)

### 六个场景的完整1536条结果

每族128个独立镜像seed对、256条。独立统计单位是镜像对。原门要求两个静态族至少+5个百分点、四个动态族最多退化2个百分点；保留全部原门。

| 场景 | H parent | H联合字段 | E parent | E联合字段 | 解析last控制 |
| --- | ---: | ---: | ---: | ---: | ---: |
| static | 200 | 236 | 200 | 236 | 154 |
| markov | 216 | 220 | 216 | 220 | 212 |
| forced | 244 | 242 | 244 | 244 | 208 |
| long static | 184 | 230 | 184 | 232 | 160 |
| high hazard | 186 | 180 | 188 | 180 | 202 |
| double switch | 246 | 250 | 246 | 252 | 212 |

表中均为正确数/256。联合字段12门通过10门，high-hazard两门失败。解析控制是另一项事后诊断，12门仅4门通过，没有原354行/L1预算准入，未采用。

原主阶段、v2、v3均失败并保留。另立120秒保存数据审核v4后，完整q误差上界为2.286035893523952e−15，ideal-q歧义0；全局保守读出界为2.1655847927797853e−12，不能把q界当成读出界。v4新增科学11.515秒、Core/model/fit/cold均0；含原失败的四阶段总科学耗时369.0337秒。旧360秒合同保持CLOSED_FAILED。

v4真实外层exit0仍在，完整原包在临时目录缺失后尚未恢复。现已恢复完整1536行、原结果、字段和源码，新的v5随后完成独立数值验证，其严格封装仍失败，真实结果和保全范围见本节后半。旧审核的观察结果不能替代新输入消费所需的完整证据。[保存面板与27方法审核](fresh_validation_resume_v2/)，[原字恢复](RECOVERY_AND_MATH_APPEND.v1.json)

### 六个F32字为何能修复局部问题

初始均匀的对称二元HMM，若p>1/2、h∈[0,1/2]且p+h>1，最后观测是唯一终端MAP动作。预测概率落在[h,1−h]，Bayes更新给出严格符号；p=4/5,h=1/4时，反向动作的条件正确率损失至少1/7。

已有q-bank中的(.9,.3)分量满足条件。设置W[0,46]=−.5、W[0,47]=+.5、W[1,46]=+.5、W[1,47]=−.5，其余为0，使score等于该分量的正负joint posterior之差。四个非零系数加上清除parent第0列两字，实际改变六个F32字；宿主stage/restore每次复制完整384字节。

实际3076次C.score全部返回，6152个row-dot等价工作；两个target的parent字节、地址和探针输出恢复。无新Core、完整forward、拟合、梯度或native调用。high-hazard从180到202的改善与其他族退化全部保留。独立算术补充将同一1536行的正margin迁移到声明的ideal q，保守下界仍大于5.3964e−7。

它说明当前表示可表达这一局部动作，没有证明q等于真实环境posterior，也没有修改内部First-Passage/Reset或验证Continuation Q。[原控制源码与协议](recovered_original_artifacts/high_hazard_readout/)

### 强基线与状态消融

完整已存结果的独立复核还保留了10个无特权基线。逐族事后取最好的基线，static为majority 253/256、long static为majority 254/256、high hazard为last 202/256；联合字段分别为236、230/232、180。逐族取最大值是描述性比较，不能作为知道真实族标签的可部署选择器；known-process Bayes单独列为有特权参考。

五种终端缓存消融进一步提示读出与状态的混合问题。例如HCSN在static上erase_both从236提高到246，但high hazard从180降至166；reset_belief在static为178、double switch为172；两者都擦除后每族128/256来自256个零分数的平局规则。这些操作只改终端缓存，不能当成从序列开头重跑First-Passage/Reset的因果实验。[全部基线、12门和5项消融](saved_numeric_audit_v5_review/REVIEW_ZH.md)

### v5：数值结果已保全，严格执行仍失败

恢复后执行了一次新的完整保存数据审核。真实外部和叶子均exit 1，叶子已回收，109.157745688秒科学阶段在120秒预算内。原验证函数在失败前已完成1536条参考历史、122880次事件、1474560次假设更新、1536次seed重建、6次bootstrap和24576次读出包围；768个逐对、6个逐族持久化计数齐全。

已保存原报告的精确有理数q最大误差经独立BigInt比较满足原阈值；两字段的ideal-q动作歧义及浮点/精确q动作变化均0。报告记录最大读出包围为7.805105014948466e−15；逐对原字现已恢复并接受独审；保全报告未单独给出精确读出最大值，不补造字段。这与原v4的全局保守包围2.1655847927797853e−12是不同记录。

严格封装失败于4次已拒绝的未绑定任务文件读取尝试；历史未存路径，四条路径均UNKNOWN。不可变输入写尝试0。不存在pyc的导入是可能机制，不是已观察到的历史原因。NUMERIC_COMPLETION与ACTUAL_EXECUTION保持failed、counts_finalized=false；先前独立审查接受窄范围已存数值结果；完整归档恢复后的补充独审已另行确认所有逐对/逐族原字和数值摘要。严格v5失败仍保留，补充独审本身不放行原生shadow或候选。

此次29份关键原文已完整读回并保全；6,018,759字节完整ZIP已恢复并并入Library第4版；1647成员CRC通过，逐成员与本地原字核对通过，768/6份记录恢复。完整ZIP仍未作为Git blob上传。新的[完整归档独立复核](saved_numeric_audit_v5_archive_review/FULL_ARCHIVE_INDEPENDENT_REVIEW.v1.json)已核对1552份运行清单成员、92份绑定输入、全部768对与6族、精确q/readout累计界及最终摘要；通过的是新来源前提，原strict协议仍失败。包含此前失败阶段的总观测科学成本为478.191489684秒；Core区间仍[252230,252426]，本次没有重跑模型/Core/cold或训练。[真实执行原文](saved_numeric_audit_v5_execution/)，[独立数值与失败分层复核](saved_numeric_audit_v5_review/)

## 从局部算子到全局目标：新推导

### 表示、表达能力和优化必须分别定位

对真实二元任务，令完整许可历史为H、当前表示为Z=φ(H)、D为两动作条件收益差。完整历史与表示Bayes oracle之间的不可避免差为

\[
g=\tfrac12\{\mathbb E|D|-\mathbb E|\mathbb E[D\mid Z]|\}
=\mathbb E\min\{\mathbb E[D_+\mid Z],\mathbb E[D_-\mid Z]\}.
\]

若同一Z内有正概率的相反最优动作，g>0；任何只读取Z的头，包括梯度训练后的头，都不能消除这一差。两个零概率连续样本、相近向量或单纯不可逆encoder不足以证明g>0。

在指定的单步二值收益、共同成本和固定profile下，\(g\le\Delta F\le1.05g\)，\((40/41)g\le\Delta U\le(210/203)g\)。这不是实际encoder已经存在该缺陷的测量。[完整证明](new_math_supplements/REPRESENTATION_ALIAS_NDU_GAP_ZH.md)，[独立审查](new_math_supplements/SHADOW_INDEPENDENT_ALIAS_REVIEW.v1.json)。

当前联合字段使总体正确数增加82/1536、86/1536。原shadow目标使用128个pair-index原子，每原子平均12行；不是把所有行当成独立收益原子。由原子范围和方差上界，可证明aggregate F改善下界分别超过.0415820、.0441861；这仍不解除high-hazard两项失败。总体目标与分族鲁棒性是两个同时保留的要求。[推导](new_math_supplements/AGGREGATE_NDU_VS_FAMILY_GATES_ZH.md)

### Continuation Q：需要真实算子的全域误差

在固定真实belief/transition、充分状态、不变闭域、\(\beta M\le1\)、\(\rho>\lambda\ge0\)且\(\Delta>0\)等正文条件下，一步NDU算子有共同收缩因子

\[
\kappa=[1+\Delta(\rho-\lambda)]^{-1}<1.
\]

若真实全域残差不超过ε，真实动作greedy误差不超过η，则

\[
\|V-V^*\|_\infty\le\epsilon/(1-\kappa),\qquad
\|V^*-V^\pi\|_\infty\le(2\kappa\epsilon+\eta)/(1-\kappa).
\]

后一个直接策略界避免了较松推导中的平方分母。head、posterior、矩与逆函数的误差须先转换为同一Q值单位；有限缓存残差不能自行代表全域。修改状态、Reset或成本时，原算子证明和缓存是否仍有效必须重新判定。

更关键的是：稿件给出一个满足局部单调与收缩的精确两层反例，其中递归NDU与一次性终值law目标对随机策略和确定策略的偏好反转。当前系统必须先声明采用哪个目标。该反例不是对仓内目标等同于例中G的断言。[完整证明及反例](new_math_supplements/CONTINUATION_Q_NDU_GLOBAL_ACCEPTANCE_ZH.md)

### 全局NDU的两个辅助标量

固定初始法则、信息和同一可行策略集合Π，真实策略终值\(Y_\pi\in[-M,0]\)。对

\[
F(\pi)=\mathbb EY_\pi-\beta\Delta\{\sqrt{1+\operatorname{Var}(Y_\pi)/\Delta}-1\},
\]

存在精确表示

\[
F(\pi)=\max_{a,b}
\left[
\mathbb E_\pi\{Y_\pi-\frac{\beta}{2a}(Y_\pi-b)^2\}
-\frac{\beta\Delta}{2}(a+a^{-1}-2)
\right],
\]

其中\(1\le a\le\sqrt{1+M^2/(4\Delta)}\)、\(-M\le b\le0\)。β>0时最优\(b=\mathbb EY_\pi\)、\(a=\sqrt{1+\operatorname{Var}(Y_\pi)/\Delta}\)。

两个sup可交换；固定(a,b)后内层变成普通期望终端效用规划。a,b整次规划保持固定，常数项只扣一次。真实转移、First-Passage、Reset、动作成本和累计收益信息必须保留。

外层覆盖半径为δa、δb，内层实际可行策略差为εDP，所有候选同时满足估值误差εeval时，

\[
F^*-F(\pi_{\rm selected})
\le(\beta M^2/2)\delta_a+\beta M\delta_b+\epsilon_{\rm DP}+2\epsilon_{\rm eval}.
\]

统一模型/状态近似差ηstate增加2ηstate，实际可行权重编译损失增加εcompile。这些界要由实际系统给出；无约束DP解不能冒充原F32/L1预算头族的最优权重。该路线已经完成解析审阅，真实checkpoint规划与编译尚未执行。[完整证明](global_ndu_planning_v1/GLOBAL_NDU_AUXILIARY_DP_INDEPENDENT_REVIEW_ZH.md)

未知regime的三步精确例已完成256个确定策略枚举，分类minimax regret为516/13375；两个冲突历史各以43/107概率选末次。新增推导进一步证明：在同一指定二值收益下，F、U与0–1 regret的最优混合不同，\(0<t_F<t_U<t_{01}=86/107\)。共同单调变换保留固定law内的排序，却不保留跨law、相对不同oracle的minimax regret权重。[原N=3材料](recovered_original_artifacts/unknown_regime_three_step/)，[新价值目标证明](global_ndu_planning_v1/N3_VALUE_MINIMAX_REGRET_MIXTURE_ORDER_ZH.md)

### 可直接检查的状态和接受条件

对有限隐藏状态X与加性累计收益R，如果真实转移/观测/收益增量核在给定X和动作后不依赖旧R，可以定义联合矩\(p_i=P(X=i\mid H)\)、\(s_i=\mathbb E[R1_{\{X=i\}}\mid H]\)、\(t_i=\mathbb E[R^21_{\{X=i\}}\mid H]\)。由核的0、1、2阶矩K0/K1/K2，未归一化更新恰为

\[
\widetilde p=pK_0,\quad
\widetilde s=sK_0+pK_1,\quad
\widetilde t=tK_0+2sK_1+pK_2,
\]

再除同一观测概率q。固定(a,b)后，终端二次效用在这组矩上精确闭合。若动作/停止许可也只依赖(p,s)、公开状态及时间，值函数还能分解为\(-\beta\sum_i t_i/(2a)+W(p,s)\)，固定(a,b)的最优动作只需(p,s)；外层选择(a,b)和完整值仍需初始二阶矩。这给出由真实核直接构造的块三角参数结构。

反例表明：两个历史即使隐藏状态边际、累计收益边际、均值和方差都相同，仍可能因收益与隐藏状态的相关性不同而需要相反动作。因而单补一个全局均值/方差槽并不充分。这个定理针对满足局部许可的反馈策略；固定神经网络预算等跨状态约束要另验，实际HCSN的状态身份尚未确认。[状态推导](global_ndu_planning_v1/GLOBAL_NDU_MOMENT_STATE_ZH.md)

对旧策略的真实均值m0、方差v0，令\(A_0=\sqrt{1+v_0/\Delta}\)。任意a>0、b的锚定缺口有精确公式

\[
\tau=F(\pi_0)-\Psi(\pi_0;a,b)
=\frac{\beta}{2a}\{\Delta(a-A_0)^2+(m_0-b)^2\}.
\]

因此真实候选满足

\[
F(\pi_1)-F(\pi_0)\ge
\Psi(\pi_1;a,b)-\Psi(\pi_0;a,b)-\tau.
\]

精确旧锚点使τ=0；矩区间可给出τ上界。必须读取实际新策略诱导的收益law，双方估值和编译误差另扣。这支持无梯度单调改进，但反复通过不等于全局最优，分族质量门仍有效。[完整接受条件与停滞反例](global_ndu_planning_v1/anchored_acceptance/ANCHORED_UTILITY_ACCEPTANCE_AND_ROLLBACK_ZH.md)

另一个编译界使用同一真实过程中的首次动作分歧概率d。参考分数margin为γ_t、全域编译分数误差为δ_t时，\(d\le\min\{1,\sum_tP_\pi(\gamma_t\le2\delta_t)\}\)。当双方真实收益均在[−M,0]，

\[
|\Delta F|\le(M+\beta M^2/2)d,\qquad
|\Delta\Psi|\le(M+\beta M^2/(2a))d.
\]

它把权重写入后的动作误差接到全局目标误差上；有限缓存的零分歧不足以证明真实过程d=0。[编译误差推导](global_ndu_planning_v1/GLOBAL_NDU_COMPILATION_TRANSFER_ZH.md)

在动作许可仅依赖时间和有限公开状态、且允许按观测分支拼接策略树的更强条件下，\(W(p,s)\)还可精确写成有限个\(p\alpha+s\gamma\)的最大值。终端系数和后向系数备份均已给出，形成无需梯度的参数银行构造；朴素策略树数可能随时域爆炸，现有固定头是否装得下仍要验证。单次量化选树的误差可由系数和矩误差控制，不能套成逐步重选策略的完整误差界。[系数推导与独审](global_ndu_planning_v1/max_affine/MOMENT_MAX_AFFINE_INDEPENDENT_REVIEW_ZH.md)

### 1. (d,f)策略矩库：取消辅助参数网格，保留完整策略成本

对固定真实有限模型、有限时域/动作/观测和完整合法策略树π，定义：

- dπ(z)=E[Gπ|Z=z]；
- fπ(z)=E[Gπ²|Z=z]。

Gπ为从现在起的未来收益，含终端奖励。矩核K0/K1/K2必须来自同一转移、观测和本步增量的联合测度。选择动作并在每个观测o后接合法树j_o时：

d'=Σo(K1ᵒ1+K0ᵒd_j)，
f'=Σo(K2ᵒ1+2K1ᵒd_j+K0ᵒf_j)。

交叉项K1*d保留增量与新状态的关联，不能用两个边际均值乘积替代。递推不含辅助参数θ、β或Δ，因此可以先构造共同系数来源，免除外层θ网格近似。零概率分支直接用非归一化零贡献，无须除零。

给定联合矩p=P(Z)、s=E[R1_Z]、t=E[R²1_Z]，τ=t1：

mπ=s1+p dπ，
qπ=τ+2s dπ+p fπ，
vπ=qπ-mπ²，
Fπ=mπ-βΔ(√(1+vπ/Δ)-1)。

完整有限库中比较Fπ得到此固定law/策略类的最优值，无梯度训练。若h严格递增，最大化绝对h⁻¹(F)与F同序；跨law的regret尺度不能因此混同。

随机反馈的内部随机数可预抽成合法纯树混合；总方差=组内平均方差+均值间方差，平方根凹性给F(mix)≤ΣwF_i≤maxF_i。因此单一固定law下有纯树最优；未知law下minimax-regret是不同量词问题，随机化仍可能有用。

这条路线消除网格误差，没有消除组合复杂度。完整树库可能随观察树指数增长；每树需2n个矩系数及结构指针。原2×48字段、F32/L1预算、共享网络和实际许可未必容纳理论最优树。固定θ下可删除的平面，也不能自动从全θ的F库删除。

来源：[矩库全文](global_ndu_planning_v1/moment_bank/THETA_INDEPENDENT_POLICY_MOMENT_BANK_ZH.md)、[root数学独审](global_ndu_planning_v1/POLICY_MOMENT_AND_RELU_ROOT_REVIEW.json)。

### 2. 状态充分性：根读出与在线过滤不能混同

矩库对固定初始根问题只用(p,s,τ)，不必每次输入完整t向量；但观测条件更新含tK0ᵒ1，通常不能仅由τ恢复。因此不能把“固定θ内层动作省去共同项t”推广为“任意时刻局部重优化都不需二阶信息”。

已审反例保持p=1、s=-2和相同未来核：A中R=-2确定，t=4；B中R=-1/-3等概率，t=5。β=1/10、Δ=1，动作0增量0；动作1独立增量1/100±1/2。所有终值在[-4,0]，动作1相对0的目标差分别为：

A：(11-5√5)/100<0；
B：(5√2-7)/50>0。

故统一动作函数若只能读相同(p,s)，不能对两个当前law都最优。这不证明交易累计收益不可见；若R精确可见，s=Rp、t=R²p，二阶信息可冗余。实际checkpoint必须先核真实输入语义。

### 3. ReLU直接编译与仿射头下界

已知有限库W(x)=max_j(a_jᵀx+b_j)，利用σ(z)=max(z,0)：

max(u,v)=σ(u-v)+σ(v)-σ(-v)。

把叶子补成2的幂，补已有平面副本，再作二叉比较树，可在实数算术下直接编译权重。N'为补齐数时，比较部分3(N'-1)个ReLU、最多ceil(log2N)层非线性，结构权重只需0、±1；没有训练。按首动作分组可生成分通道Q，但连续值网络不自动输出离散策略树指针，实际执行/平局规则须另验。

F32减法、加法仍会舍入。若初始平面误差e0，每层比较块误差e_l，max的1-Lipschitz性给最终误差≤e0+Σe_l。简单结构系数不等于零误差，更不保证能塞入原固定形状。

对实际固定head输入，若三个可行点满足x0=(x1+x2)/2，定义δ=(W(x1)+W(x2))/2-W(x0)>0，则任何仿射L都满足max_i|W(x_i)-L(x_i)|≥δ/2。区间证书可用(下界W1+下界W2)/2-上界W0建立δ下界。这个限制与梯度、解析求解或Agent改权重无关；只要函数类不变就无法突破。

它是值逼近下界，不能直接当动作错误或有限面板准确率下界。三点必须在真实可行输入域，中点关系必须针对实际head输入；上游非线性或编辑后表示变化会改变前提。状态alias更早：信息已经丢失时，加非线性读出也不能恢复。本文没有实测checkpoint碰撞、三点曲率或F32编译误差。

来源：[ReLU与仿射下界全文](global_ndu_planning_v1/relu_compilation/ANALYTIC_RELU_COMPILATION_AND_AFFINE_HEAD_GAP_ZH.md)。


## 最新文献与实际复现范围

检索日期2026-12-31。以下12月成果按arXiv预印本和作者仓库记录；论文中的作者结果与本项目执行结果分别列出。[此前检索与源码审计](LITERATURE_REVIEW.md)、[12月更新](WSP_DECEMBER_UPDATE_ZH.md)。

| 工作 | 公开结果与对本项目的作用 | 本项目做到的范围 |
| --- | --- | --- |
| [CoreTab，2612.01168](https://arxiv.org/abs/2612.01168) | 作者在30个二分类表格任务报告稀疏手写网络、同架构梯度对照；可读取样本/统计、开发反馈不等于完全不使用数据。 | 用于设计同预算、bias-only、错误特征和静音对照，未复现30任务。 |
| [WSP Needs a Standard Library，2612.22773](https://arxiv.org/abs/2612.22773)；[官方工具](https://github.com/Exorust/wsp-toolkit) | 9个工具、34个函数，覆盖电路定位、参数法证、受保护更新、删减和编辑前检查；234次执行中222次完成并通过验证，另12次timeout计零。工具可执行与模型行为提升须分别验证。 | 选择模块化inspect/plan/stage/evaluate/restore接口；未把其全套工具移植为HIA。 |
| [Can WSP Replace GRPO，2612.25872](https://arxiv.org/abs/2612.25872) | 作者所测基础子集WSP成功1/20、GRPO12/20；不少改善来自终止/格式，迁移受限。 | EOS官方闭式更新核做过4个参考核对；不声称完成整个LM任务或胜过GRPO。 |
| [LoopedWSP，2612.41432](https://arxiv.org/abs/2612.41432)；[官方仓库](https://github.com/mbzuai-oryx/LoopedWSP) | 循环结构提供计算过程，直接写入权重能实现算法；公开Maze规模结果是作者报告。 | 固定官方commit，完成16个5×5可解maze、3臂加恢复探针，共49个真实forward；全循环16/16，单循环及一个权重清零均0/16。不是完整MazeHard复现，单循环也不是梯度基线。 |
| [WSP as Compilation，2612.46094](https://arxiv.org/abs/2612.46094) | 将已知算法/结构编译为权重，与从数据发现未知行为是不同任务。 | 对官方编译器的边界、dead-unit和大M条件做过定向源码/功能审核；不能直接推为checkpoint质量提升。 |
| [Systematic Study，2612.48142](https://arxiv.org/abs/2612.48142)；[官方仓库](https://github.com/Jiawen-Dai/Systematic-Study-WSP) | 直接观察权重、少量标签和工具反馈下，能力受任务与表示约束；数据拟合和教师信息的作用必须计账。 | 用来校准“无需梯度”的定义，未冒充作者全部任务复现。 |

这些结果支持将GPT用作结构化编辑规划器：阅读架构、追踪真实参数消费、调用闭式解/约束求解器、构造候选，再用目标任务与回滚证据验收。它们没有证明任意大模型的缺陷可以从权重数值中直接读出并保证修复。

本项目同时区分四类计算：解析写权重；闭式/LP数据拟合；基于反馈的搜索；梯度优化。前三类可以没有backprop，但仍消耗数据、参考求解和候选选择预算。不能把“零梯度”写成“零训练信息”或“零计算”。

LoopedWSP原49-call执行的外层终态仍保存；原完整输入、调用日志和独审报告尚未从临时目录损失中恢复。已归档的历史报告生成脚本没有重跑，也没有用它生成替代旧报告。[历史脚本的保存范围](new_math_supplements/historical_scripts/LOOPED_REVIEW_WRITER_PRESERVATION.json)

## HIA原生子系统：已有组件和缺口

当前已经从设计推进到两个执行过的HIA原生组件，但完整REA类闭环尚未交付。

- **Q16价值比较核**：52次VM、55次native调用，其中36次有限收益law比较、16个控制和3个长度拒绝。结果27改善、3下降、6不确定；27个改善中包含3个静音对照。固定profile与收益范围内，整数阈值有严格F/U误差桥，不能泛化为任意NDU参数。
- **96字F32条件编辑/恢复核**：230次native、41次VM；8个成功、219个Core拒绝和3个ABI拒绝；两份旧字段完成stage/restore。证明范围要求有效、非重叠且稳定的独占buffer；当前不是并发原子CAS，也不是崩溃恢复。
- **宿主receipt边界**：289个检查，175个错误输入；旧接受27、新接受0。该原型不能作为正式Rust或全链路运行时已安全的结论。
- **新联合字段shadow**：仍为0。恢复的v2执行源、69角色映射和草稿输入绑定是准备材料，不是已完成stage→同target读取→价值评价→restore。
- **installed owner**：旧安装任务仍UNKNOWN；现有future retirement工具不能在身份映射未证明时清除或重用原任务。没有创建替代key掩盖未知执行。

[子系统接口设计](WSP_SYSTEM_DESIGN_ZH.md)、[原生组件接线说明](WSP_NATIVE_COMPONENT_INTEGRATION_ZH.md)、[Runtime实现与恢复源](https://github.com/TrillionniumFoundation/hepta-runtime/pull/764)。

建议的实际闭环是：固定模型与目标身份→定位结构和可编辑参数→生成有预算约束的候选→独占暂存→同一真实target读取候选→固定质量门评价→采用或恢复→核验parent字节与输出。Agent可以自主提出和筛选候选，但接受标准由已声明的目标、预算、数据划分和事务规则决定。

当前两个原生核仍需接入正式Worker、内存所有权、任务身份和发布路径。科学上的候选收益与工程上的参数消费/恢复要同时通过；单个组件通过不会自动解除另一个方面的失败。


### 导入机制的新实际结果

纯stdlib新夹具外部exit 0：标准CPython导入记录4次pyc拒读；仅源加载器为0。双方读取4个绑定源码、返回相同值3，拒写为0。新夹具未导入NumPy/模型、未运行数值参考或RNG API。源加载器不开放未知路径，保持绑定源码和SHA校验。[完整实际材料](guard_fixture_validation_v1/)，[两份独立审查](guard_fixture_validation_v1_review/INDEPENDENT_METADATA_REVIEW.json)。

四条路径只属于新夹具；旧v5拒读路径仍UNKNOWN，原strict失败不改写。新联合字段shadow的19份源、18份输入和完整来源合同已完成最终绑定审查；执行宿主在root派发前离线，科学命令尚未启动，新增9216头读出与18次native均为计划数、实际0。

## 仓内相关主线的最新核对

本次最后固定核对的actual main为4a5867e73cb34d5ce532768e6c295c4739046b57，观察最晚时间2027-01-01 00:13:28 UTC，即纽约12月31日19:13:28。相对ce800679前进59个commit；比较API恰返300文件，另核相关目录身份，未声称全仓增量完整。PR的base SHA不是最新main。[固定版本、范围及25份上游原文](read_only_main_increment_v1/MAIN_INCREMENT_REVIEW_ZH.md)

新增有限观察头显式保存(k,h)，重基继承剩余额度h，不能因后验回到旧值而补回预算。指定b=1/2、p=3/4、c=1/64的小模型中，h=0的值为1/2、h=1为47/64；若实际encoder将两者压成相同输入，只读该输入的标量头至少一处误差15/128。该条件性下界没有证明现checkpoint存在alias。原资格限静态隐态、IID/hazard=0，不修复high-hazard。

新32-bit saved-Bellman头把求策略与加载后的Bellman核验分开；严格continue、平局stop的有限算法至多N+1次策略评价，O(N²)是有理API数，不能忽略整数位长。其他64-bit、有限终端效用profile有不同格式和资格，不能交换采用结论。有限原生桥的合成buffer检查也不等于实际native调用。

PRED主线区分下一观察forecast与当前隐态读出，已有联合权重及协方差项。新增旧512行诊断是launched-unobserved，且不是本任务1536行面板；其计数与终态未知，未自动重放。NDU V6更新了TV24和普通测试的实际发布：这些数字是读取上游原记录，本文未重验整包。新目标四模态接口仍source-reviewed；Gap22、Natural46未有成功科学资格。若目标只依赖进度/费用/未完成罚值而不依赖decoder内容，它无法辨别保持这些量不变的内容权重改进，需要先建立内容质量叶值与真实联合law。

这些进展支持完整状态、保存Bellman语义、同目标误差与原owner事务。真实Call/Put支付、费用和Continue动作映射，真实市场的状态/目标身份以及未暴露样本保持质量仍需建立。

## 六个目标模块的实际状态

| 模块 | 已得到的证据 | 剩余闭合条件 |
| --- | --- | --- |
| 状态表示 | 真实decoder的bias/错特征/均值特征对照；表示alias与价值差定理 | 在真实任务中定位有正概率的表示冲突，或验证充分状态；不能从近常量特征直接下唯一根因结论 |
| First-Passage/Reset | 原解析及有限状态研究已核对；高hazard读出可在不改内部reset时改变终端动作 | 真实因果干预、停止/重置法则身份、无限循环误差或期限条件；终端特征擦除不算完整dynamics重跑 |
| Call/Put双通道 | 2×48字段及固定二元对称支付可直接编辑 | 真实Call/Put支付、价差、费用、执行和Continue语义映射；ACT/ESCALATE不等同于Call/Put |
| Belief | 精确预算不可行性、联合可行字段、1536行数值与质量结果 | high-hazard两门、真实环境law/未知regime推断、长期数值及实际矩状态消费 |
| Continuation Q | 全域残差—值—策略误差定理，含边界、selector及数值转换 | 实际充分状态、统一收缩/有效有限期限、真实全域误差；缓存logit误差不能直接代替Q误差 |
| NDU价值控制 | 原生Q16核；总体改善与分族失败的区分；两标量全局规划和目标反转反例 | 原目标的递归/终值定义、同一策略法则、实际规划及可行权重编译，全部原质量门 |

## 当前接受状态与可执行工作

执行宿主再次offline，root只读pwd请求被拒：exec-server transport disconnected，恢复超时。原生v3r2科学命令尚未派发，没有生成新的科学会话；不能把最终源/输入审查通过当成实际运行。HeptaRuntime最近hosts/config仍返回tunnel_client_not_seen。GitHub读写仍可用，新增材料继续推送；没有创建自动续研任务。


仍开放的硬阻塞有：Pocket4完整父子forward和成熟标签覆盖；合格云路由；全局目标与真实状态/动作/成本的身份；两个high-hazard质量门；旧v5拒读路径未知、真实包source-only集成；新联合字段的同target原生shadow；installed owner终态和崩溃恢复；编译后的可行全局策略质量。

执行宿主在23:31 UTC恢复并完成v5，随后断连，又恢复了完整归档；HeptaRuntime最后复核仍不可用。没有假定资源已释放，没有用只读扫描替代170个forward，没有启动无人跟进的长实验。连接恢复以后，先检验已有任务身份和文件原字，再执行新的明确预算步骤；旧UNKNOWN任务仍保持UNKNOWN。

v5审核只读取保存的1536条样本并做独立数值核验，不生成新的统计样本。它仍会消耗真实参考计算和随机数生成：完整执行记录1536次seed回放与6次bootstrap；依据已完成的冻结控制流，显式操作计数为1542个Generator/PCG64构造、4614个显式RNG方法调用、4,055,040个浮点值及1,536,000个bootstrap整数值；raw PCG words未instrument，保持未知。这些显式RNG次数可由完成的控制流推出；原typed报告的counts_finalized仍为false，底层raw words仍未知。不能用“没有新样本”写成“零RNG”。

科学总预算、每次失败、outer/leaf终态和来源分别保留。任何新的准入需要完成代码/输入绑定、独立审查和实际环境检查；保存源或产生Git对象本身不构成执行资格。

## 交付和证据

- [hepta-private-ci PR #8903](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8903)：真实重建实验、posterior字段与完整保存面板、源码审计、数学推导和本报告。
- [hepta-runtime PR #764](https://github.com/TrillionniumFoundation/hepta-runtime/pull/764)：原生组件、接线与恢复源；截至本文核对的head为d1e6f5664614818cbf44a5696df3ca7555ce96d9。
- [heptatrader PR #548](https://github.com/TrillionniumFoundation/heptatrader/pull/548)：Pocket4身份、资源、封存标签和最新只读复核；head为e27ad0088d798ffaef987ffbcee39d195629b015。
- [原文件恢复清单](RECOVERY_AND_MATH_APPEND.v1.json)与[本次完整目录清单](ARTIFACT_MANIFEST.json)：逐文件字节、SHA-256与Git blob身份。顶层清单排除自身哈希，冻结的旧实验源码不重写。
- Library证据包WSP_Hepta_Checkpoint_Evidence_20261231.private.zip第4版，18,707,346字节，SHA-256 3b2970ac2c2903de59f8fca11a6f4e265be58fd72f91087f8c54633a621ea283，542成员CRC核验通过；新增嵌入的v5原包含1647成员。它是恢复检查点，不包含其后全部数学与草稿更新；新增内容以本研究分支为准。Library报告已更新到第2版（c364cbc快照）；其后增量以当前研究分支的本报告和原文为准。

这些仓库的当前GitHub可见性实际为public；仅研究源码、合成实验和允许发布的聚合结果进入研究分支。Pocket原始checkpoint、私有市场材料和凭据没有随本次追加上传。没有合并共享main、force push或删除其他分支。


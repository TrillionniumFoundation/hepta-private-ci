# HCSN 干细胞：架构选择、直接赋权与接入设计

日期：2026-12-29（America/New_York）。固定审计基线为
`hepta-private-ci@4d328bcbf01400e869a8cb0206411a577e471ec0`。
本文件是实现与研究判断；实际运行指标另见同目录结果文件。

## 1. 选定的架构

选定输入条件化的两状态 HCSN renewal 核，配合独立多尺度正记忆、可寻址事实记忆、
共享参数基底和各角色增量，作为下一阶段干细胞基座。目标事件接口应绑定时间、
来源、作用域和候选动作合同。本轮Event实现五个结构信号与真实时长，模型和
状态携带scope；来源、动作合同与生产owner的完整绑定仍属接入工作。文本生成
只是可能的一个器官，不要求整个系统成为自回归语言模型或BERT。既有episodic
存储尚未与本轮紧凑核心组成已验收的一体化模型。

这是基于当前可执行性、直接编辑性、状态管理和任务证据的工程选择。仓库没有
所有架构同任务、同资源、同信息条件的完整比较，不能给它贴上全局最优的结论。

本轮落地的是紧凑可验证构件：四个两状态通道、十二个低通记忆状态、26维特征、
十一种四维角色输出和1,144个实际读出系数。所有初值与权重来自明确公式；
后续修改来自CPU等式约束求解。没有GPU训练、梯度调用或预训练LLM蒸馏。
原始文本、图像、声音到这些特征的语义映射仍是独立的研究与实现缺口。
实现见[源码说明](../../tools/hcsn/stem_cell_20261229/README.md)，
条件证明见[独立理论审查](CONDITIONAL_THEORY_REVIEW.md)。

## 2. 审计覆盖与版本约束

组织级清点枚举37个可见仓库及默认分支头，并对全部37仓进行HCSN关键词发现。
对主研究仓枚举6,285个分支引用，其中257个分支名包含HCSN；固定主线树有
24,303条文件路径，其中2,547条路径含HCSN。关键词索引、文件树和分支头清点
分别保留，不把它们合称逐文件语义审查。部分搜索达到25或100条返回上限。

深入审读集中于HCSN各代骨干、直接构造、隐式控制、theta记忆、可寻址记忆、
causal stem、PFT、细胞运行时与HIA，并补读NDU和hepta-runtime的关联研究。
历史结果按原来源引用；没有把读取旧报告计作本轮重新执行GPU训练。
原始清点与分支引用保存在本目录`audit/`，深入来源和逐项判定见
[架构审计](ARCHITECTURE_AUDIT_ZH.md)。

并发主线随后到达`24bc6b3d7f50cb6fad647b50b2218c488c79b545`。
与基线比较，新增的是`tools/hcsn/cell_graph_20261229`四个研究文件，
所用CellHead、共享encoder、Population和身份合同没有变化。
该七维图的条件误差验算尚不是已经测量过的完整细胞网络收益。

后续固定刷新到 `a73eafa8c5b99c4383c07b321d3d71b3c6f9c798`：本轮依赖的
Cell、Population、artifact owner 和 PFT 接口仍未改变；新增 Bellman 有限模型
策略改进、图/HIA执行记录及 Temporal V2 量化推导已分别审阅。详见
[主线增量复核](MAIN_DELTA_a73eafa_ZH.md)。逐条文件和分支引用见
[完整清点方法及清单](audit/HCSN_INVENTORY_METHOD_ZH.md)。

最终增量审计截止 `08224d23147d45716c604c9da0f314483bba46b7`，见
[最终主线增量](MAIN_DELTA_08224d2_ZH.md)。相对a73eafa的17个提交、130条净变更
没有改变本轮依赖的codex-rs或PFT生产接口。视频V2另有真实梯度训练的有限未来帧
正面证据，同时MLP基线的聚合误差和梯度更新时间更好；不能从结构优势推出
HCSN在所有任务上的性能最优，也不能把这项训练转记为本轮零步直接构造。

## 3. 现有架构的取舍

| 路线 | 已有实质能力 | 对本次基座的定位 |
|---|---|---|
| 输入条件化两状态HCSNStem | 大参数真实权重、CPU直接编程、事件状态、冷恢复 | 共享动态骨干的主要来源 |
| 三状态moving-implicit Call/Risk | 已知边界目标的反解、可达性与局部能量分析 | 控制/风险专用细胞；不把其理论移植给所有状态反馈 |
| compact projective/解析策略 | 小型已知世界上的历史与预算控制 | 强基线；应先证明dense结构有额外任务收益 |
| protected dense/DCT嵌入 | 真实大矩阵、隔离的解析读出 | 保护基线；隔离若令动态支路无法影响输出，就没有动态任务价值 |
| positive theta/低通记忆 | 已知核的正指数近似和常值输入更新 | 时间记忆；单位DC低通与原卷积必须分开 |
| episodic K/V权重记忆 | 构造后写入、撤销、scope、revision、expiry与冷恢复 | 复用现有精确事实记忆，不重新发明存储接口 |
| 最新causal stem与editor | 动态读出、累计编辑、HIA状态更新、真实文本2×2对照 | 优先继承真实任务耦合；保留其未过质量门的结果 |
| oscillatory continuation | 局部相位与节律控制研究 | 专项调度组件，不能据此宣布通用认知骨干闭合 |

既有三档直接构造参数数为100,824,092、503,687,196、996,692,508。
生成这些系数、加载和GPU前向均是真实进展，但32维坐标探针不等于语言知识。
第一层输入至多落在32维子空间时，drive/time/gate三个D×D矩阵至少存在
3D(D−32)个该层输入无法辨识的方向。后层可以增加非线性状态维度；上述结论
不能被误写成整个网络只有32维，更不能把存储参数数量当成已获得知识量。
来源：[原直接构造程序](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/eb4b1fef3bc7c8ff2cd762485eba0481ea0bde0e/tools/hcsn/direct_stem_20261227/program.py)。

最新causal分支固定于`eda95bc614cf91035549a9d077f0312c22b95279`，已经有
动态方向秩、长短窗口、累计约束和改进器继承研究。因此本轮不声称首次提出
顺序编辑、SPD最小改动或HIA状态核。新增内容是物理时间状态、明确分化输出、
共享基底/角色图度量的一体化硬约束、实际候选身份隔离，以及真实消费者验证。

## 4. 为什么选择HCSN作为事件基座

对外生通道c、p、h∈[0,1]，本轮沿用的核是

\[
\dot a=\tfrac12(1-a)-ha,\qquad
\dot b=\tfrac34\bigl((3c+9p)/16+ha/4-b\bigr).
\]

它在[0,1]²内正向不变；相同输入历史下两状态差以至少exp(−t/2)收缩。
冻结输入区间可直接解析推进，不必把物理等待时间替换为token数或隐含时钟。
这适合稀疏事件、设备反馈、恢复状态与明确预算等控制接口。

另外设置

\[
\dot m_j=(s-m_j)/\tau_j,\qquad\tau_j\in\{0.25,2,16\}\;\text{秒}.
\]

正低通状态有界且支持不规则事件间隔。完整20维数值状态的统一同输入收缩率
是1/16，而不是1/2；clock、scope与身份标签不在收缩变量内。若动作改变环境，
后续输入也改变，因此这个定理不是整个RSI闭环的稳定性证明。

强收缩会抹去远期初值影响，所以短期恢复、长时间尺度状态与精确可寻址事实
记忆要各司其职。有限指数模式不保证无限时间域上的幂律相对误差；增加慢谱也
未必提高语言质量。HCSN的优势在可解释状态、解析推进、可编辑控制和可核验
数值合同，尚无证据支持其已普遍超过Transformer的语义能力或效率。

## 5. 七族与十一角色如何落实

当前main已有七个`CellFamilyV1`和十一角色，generic kernel、typed V2绑定、
mixed kernel和inference-only更新拒绝均已存在。下面同时列出真正需求与
本轮提供的有限数值部件，避免把角色名称当作已经训练出的技能。

| 家族 | 角色 | 基座要求 | 本轮实际输出 |
|---|---|---|---|
| Perception | Representation | 多模态来源、缺失、语义编码 | 四个已给定结构信号 |
| Memory | MemoryRead | 时间状态、事实更新/撤销、作用域隔离 | 风险三时间尺度与慢证据状态 |
| Prediction | Predictor | 动作条件预测与校准不确定性 | 指定b/ready状态读出 |
| Control | Value/Decision/Planner/Router | NDU价值、合法策略、规划与预算 | 明确价值公式、四动作评分和有限规划/路由指标 |
| Action | ActionProposal | 观测绑定动作、真实执行与结果 | 四个数值动作评分；后续接入已完成一项显式 UI 合同下的真实隔离表单输入与提交 |
| Verification | Evaluator | 独立误差、OOD和任务结果判断 | 有限证据、风险、恢复与预算指标 |
| Learning | Plasticity | 参数候选、保持、采用与未来任务改进 | 可编辑指标和累计约束编辑器 |

Communication是第十一角色，可绑定明确家族；它不是通配权限。本轮输出四个
通信信号并保存独立角色快照。`differentiate`只计算选定角色，避免仅改标签。
七路split复制实际状态并分配独立scope；它是研究模型克隆，不冒充生产
`cell_split.rs`的状态分区、writer交接、artifact发布与CAS迁移。

后续接入分别完成了[原始事件的真实HIA状态更新与跨进程续算](stateful_owner/REPORT.md)、
[隔离桌面表单效果](desktop_effect/REPORT_ZH.md)和[26→27→28维特征增长](feature_growth/REPORT_ZH.md)。
前两条使用冻结的26维模型；增长版另有真实HIA读出资格，尚未取得完整encoder/owner/GPU/设备资格。
三条研究验证路径不能合称一个已完成生产部署的器官网络。

## 6. 从明确知识到实际权重

例如ACT和OBSERVE的原始评分是

\[
q_{act}=a_{risk}-0.6-0.3m_{risk,16}-0.5r+0.2e+0.1B,
\]
\[
q_{observe}=u-0.5-0.2e.
\]

本轮新知识要求提高不确定性引起的观察倾向，将第二式的u系数明确写为2。
Decision和ActionProposal分别改写；其他九个角色的完整算子在数值容差内保留。
整个编辑过程不把27个行为验收案例送入求解器，而是在26维坐标基上写入
明确规定的算子。案例可被开发者看到，因而这是有限已知规则的行为资格，
不是开放领域盲测。
这项已知改写也可以直接逐项赋值；参数场在此负责累计约束、冲突拒绝、
共享参数一致性与可审计采用，不以这个例子宣称优于直接赋值的质量或速度。

可以进一步把明确算法、约束、类型关系、动作合同和精确事实编译成权重。
但直接填数并不会自动提供缺失的语义编码或世界信息。本助手可将能够明确
表达的知识写成公式和程序，不能导出自身内部神经权重或把全部知识自动映射
到任意新网络的所有参数。Tracr的程序到权重编译是相关的正面实例；它也不
把已知算法编译扩大为从空白网络得到开放领域语义的结论。

## 7. Parameter Field Theory的具体落点

把每个角色的权重写作W_r=B+D_r，将共同基底与角色增量组成参数场T。
以细胞家族图L_G定义

\[
H=I+\lambda(L_G\otimes I),\quad\lambda\geq0,
\qquad\min_T\|T-T_0\|_H^2\;\text{subject to}\;CT=D.
\]

H正定时，设H=LLᵀ、A=CL^(−T)、R=D−CT₀，则可行时

\[
T_*=T_0+L^{-T}A^\dagger R.
\]

代码使用Cholesky、三角求解和SVD，检查物化F64权重的残差、旧约束漂移和
步长能量。固定祖先、固定特征、固定度量且累计约束相同时，精确算术下分批与
一次求解等价。浮点截断与每步预算可能使接受路径不同，不能省略这些条件。

本例每输出312个参数场坐标、累计约束秩286。剩余26维只有
B→B+G、D_r→D_r−G这样的表示自由度，不改变任何有效输出。它不是尚可写入
26个新任务的容量。所有完整角色算子锁定后，真正新增行为需要扩展有效特征、
增加处于新任务作用域的分支并独立验收，或明确版本化地修订旧合同。仅向同一
受锁算子增加delta不会创造新行为自由度；矛盾目标不能平均后仍声称精确写入。

这是一项有限维、固定特征的参数场实现。完整非线性FBSDE逆问题、语义可达性、
改变状态生成元后的长期保持与跨器官效用尚需额外推导和证据。

## 8. 近期权重编辑研究如何使用

| 文献 | 可采用的思想 | 本次必须保留的条件 |
|---|---|---|
| AlphaEdit，ICLR 2025 | 在保留键零空间内修改 | 官方目标隐向量流程含Adam/backward；不能把全流程称为无梯度 |
| OTE–SE Alignment，ICML 2026 | 累计约束、一次/连续编辑对齐 | 固定表示、目标与可行性条件 |
| StableEdit，ICML 2026 | 长期漂移、尺度与正则化控制 | 不把其梯度步骤隐藏为直接赋权 |
| BetaEdit，IJCAI 2026 | 近似零空间泄漏与历史约束 | 直接检查物化旧输出漂移 |
| RLSEdit，IJCAI 2026 | 累计统计、递推求解 | 软最小二乘与精确硬约束分开 |
| Tracr，NeurIPS 2023 | 明确程序编译成网络参数 | 先有可表达程序；不凭此证明未知语义获得 |

官方资料见同目录外部研究核查。以上方法的局部编辑效果大多建立在已有表示上。
本次采用其约束与维护思想，保持完全CPU直接构造，不使用隐藏的神经目标优化。
一手来源：[AlphaEdit论文](https://proceedings.iclr.cc/paper_files/paper/2025/hash/29c8c615b3187ee995029284702d3f43-Abstract-Conference.html)、
[OTE–SE Alignment](https://proceedings.mlr.press/v306/wang26ki.html)、
[StableEdit](https://proceedings.mlr.press/v306/ma26f.html)、
[BetaEdit](https://ijcai.org/proceedings/2026/508)、
[RLSEdit](https://ijcai.org/proceedings/2026/265)、
[Tracr](https://proceedings.neurips.cc/paper_files/paper/2023/hash/771155abaae744e08576f1f3b4b7ac0d-Abstract-Conference.html)。
其余官方论文与实现链接见[外部研究核查](WEIGHT_EDITING_RESEARCH_ZH.md)。

## 9. 必须保留的研究反证

现有episodic实验中，compact精确K/V基线误差为0，dense残差反而增加重建误差。
自然文本慢谱保留了更长前缀影响，但部分任务NLL变差。最新causal改进器的
21作者、84任务研究中，强父模型上的主要继承对比未通过既定门：13胜8负，
符号检验p=0.3833，平均差约−0.000228 nat/byte。
来源：[episodic记忆报告](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/eb4b1fef3bc7c8ff2cd762485eba0481ea0bde0e/tools/hcsn/episodic_memory_20261228/README.md)、
[自然文本慢谱实验](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f49b329c57c5ac812d5a6dbf1a5c3675b64e538c/research/ndu_portfolio_continuation_20261229/natural_inputs/memory_v2/README_ZH.md)、
[causal编辑器研究报告](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/eda95bc614cf91035549a9d077f0312c22b95279/tools/hcsn/causal_editor_20261229/README_ZH.md)。

这些不是否定HCSN路线，而是规定下一步真正需要超过的对照：紧凑解析实现、
精确记忆、同表示线性解以及更强父模型。不能用新增参数、日志代数或测试条数
替代新任务质量与全成本净收益。

## 10. 尚未闭合的原目标

1. 原始多模态输入的语义grounding、可组合表示及其来源成本。
2. 足够丰富且能审计的知识/程序到权重编译，覆盖跨任务组合与未知输入。
3. 文本、图像、音频、视频的实际解码器与质量验证；有presence mask不等于生成。
4. HCSN状态核进入普通生产owner、journal、迁移和Agentd provider的完整接线。
5. 完整Cell自编辑的诚实构造合同：普通artifact的DatasetIndependent路径已允许无数据构造，
   但CellUpdate、后继bundle、生命周期与iteration coordinator仍需明确Constructed路径；
   零optimizer步不能伪造为训练步，inference-only保持原约束。
6. 开放任务、多应用桌面及手机的原始观测、动作执行、独立结果、超时/部分效果和冷恢复；
   本轮已经取得一项显式 UI 合同下的真实隔离表单效果证据。
7. 增加状态生成元或丰富语义表示后的旧任务轨迹保持与容量增长；本轮26→27→28维增长
   已在新特征于旧域恒零的条件下保留旧算子，并保存有限锚点不足以保证全域保持的反例。
8. RSI的强父模型×改进器2×2、未参与设计的未来任务、全部计算/验证/回滚成本。

这些目标不能由本轮有限控制测试推定完成。新增实现与执行证据使直接赋权、
真实数值执行和细胞读出接入更具体；全模态foundation model与通用RSI仍是
需要继续解决的研究目标。
生产接口依据见[细胞与HIA审计](CELL_HIA_REQUIREMENTS_ZH.md)和
[直接构造接入计划](DIRECT_CONSTRUCTION_ADMISSION_ZH.md)。PFT发布也没有一律禁止
零外层迭代；真实初始已收敛结果仍须满足DatasetDerived、实际owner和完整证据。

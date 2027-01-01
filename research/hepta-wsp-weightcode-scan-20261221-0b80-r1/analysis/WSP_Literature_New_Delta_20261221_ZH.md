# WSP 本轮新增核验：匹配训练比较与可移植原语

## 接续范围

已读取既有 R12 研究报告、Literature Refresh 与 R13 Addendum。本稿只补充先前未详细核查的 WSP–GRPO 原始研究、Toolkit 的具体代码语义和 WeightCode 重放入口。既有 Hepta、Pocket 和 Qwen 科学事件不因本稿重算或改变状态。文献结果是作者结果；本轮 SCAN 的实际结果另存运行回执。

## 1. WSP–GRPO：同一评价协议不等于所有资源都相同

[Ding 等，2026-12-16，arXiv:2612.25872v1](https://arxiv.org/html/2612.25872v1) 比较五个小语言模型、四个任务。作者报告 GRPO 在18/20设置显著提高严格准确率，WSP为12/20；只看原模型已能被解析的回答，分别为12/20与1/20。原文的范围是其选定编辑器、50次工具预算、贪心且非thinking的任务协议，不能推出所有结构化网络或所有权重程序都只能修格式。

其主对照共享父模型、训练来源和评分，但 WSP 与 GRPO 的可修改参数族、步骤数和总计算预算并不相同。原文把LLM调用与GPU成本分别报告，且说明价格是当时的目录价等价额。我们应借鉴其成本分账，而不是拿其金额充当当前运行成本。[原方法、附录A/B](https://arxiv.org/html/2612.25872v1#S3)

作者的分解为严格准确率 S、宽松准确率 L、正确但未解析比例 U 满足 S=L−U。故 ΔS=ΔL+U_base−U_edit。该恒等式有用，但宽松评分仍是一个具体测量器，不能等同于模型潜在知识或完整推理机制。作者对200个未解析答案的复核一致158个，尤其截断答案需要谨慎解释。[原文3.3与附录C](https://arxiv.org/html/2612.25872v1#A3)

### 对 Hepta 的具体推论（本研究判断）

应把“输出已存在但被门槛挡住”与“状态/价值预测本身错误”分开。Pocket ACT 温度、阈值及 PRICE 校准可属于第一类；First-Passage 状态丢失、错误 reset 时序、Belief 混淆或 continuation value 偏差可能属于第二类。仅观察动作通过率变化不能定位属于哪类。先固定原图，保存门前值、门后动作、真实标签和外部NDU收益，再作配对分析。

新增评价应至少同时报告门前内容质量、门后有效输出比例、真正的任务收益、成本和保留项。禁止通过改变评分器或阈值，让同一预测被重新记为模型新学到的能力。也不能把所有门控修复贬为无意义：若有效输出确实改善真实任务，它就是可用的工程收益，只是机制应解释准确。

已有曝光测试不能继续选编辑；原研究中的 FCS 不能替代 Hepta 原生目标，也不能改变已冻结的实验。

## 2. Toolkit 的两处具体接口限定

核查官方树 `ca2afba7a241038b22952af3921e6131fb4e285f` 后，必须把接口语义分开。

1. [`nullspace_linear_patch`](https://github.com/Exorust/wsp-toolkit/blob/ca2afba7a241038b22952af3921e6131fb4e285f/src/wsp_toolkit/linear_patch.py) 默认取背景协方差最小35%的特征子空间。它是低方差近似保护，不自动满足严格零漂移；代码也返回实际背景漂移诊断。严格保护须根据原背景矩阵构造真实数值零空间，并显式计算投影残差及存储舍入后的漂移。
2. [`fit_zero_leak_gate`](https://github.com/Exorust/wsp-toolkit/blob/ca2afba7a241038b22952af3921e6131fb4e285f/src/wsp_toolkit/swiglu_compiler.py) 使用手写梯度、semismooth Newton、Armijo和有限迭代凸拟合。它虽不调用神经网络BP，也不能标为“不求梯度、不迭代拟合”。这是额外SDK实现的代码事实，不代表论文全部222次实验使用过它。

[`rank1_steer.py`](https://github.com/Exorust/wsp-toolkit/blob/ca2afba7a241038b22952af3921e6131fb4e285f/src/wsp_toolkit/rank1_steer.py) 的主体是两次受保护ridge求解和外积，门函数使用0.72斜率近似。该数值不是 Hepta reset/first-passage 的天然常数，移植时必须用实际算子及实际输入验证，不宜照搬。[原论文](https://arxiv.org/pdf/2612.22773)

### HIA 原语需要记录的协议层级（本研究判断）

| 层级 | 可用信息与计算 | 可准确声称的性质 |
|---|---|---|
| 解析编译 | 明确公式、合法域、参数关系 | 无样本拟合；仍需功能验证 |
| 闭式数据拟合 | 已记录特征、标签/目标、ridge/投影 | 无BP；使用了数据和目标 |
| 迭代数值求解 | 梯度/Hessian/线搜索或其他迭代 | 不一定使用BP；确实发生优化 |
| 端到端训练 | 原网络forward/backward及优化器 | 训练基线，完整计入数据和计算 |

这些层级均可有工程价值，关键是让运行记录忠实标注。HIA执行闭式求解本身不会解决“改哪一组参数”的定位，也不会自动把固定缓存保护提升为未来数据保护。

## 3. WeightCode 的本轮新复现入口

官方仓库 `Gen-Verse/WeightCode` 当前重定向到 [`Gen-Verse/Weight-Intelligence`](https://github.com/Gen-Verse/Weight-Intelligence)。本轮固定代码commit `297c24db4b63c09a78d3552ac5f90865eaf95c9a`，固定HF数据revision `4c27541829737b8a4c438634d12792043409706d`，固定SCAN代码revision `c4b756cbc010d75c912f16c42c8f15dc6b7e6c8f`。

选择作者公开 `scan` 例程：实例 `ncc5c260f`、session `s9be29c2c302e4daa`，重放最终已发表程序 `centroid_meanrow_floor.py`。这会读取真实已训练小网络、构造权重差分、验证已发表子模型身份，并在2,568新命令和1,000旧命令上执行原forward。它没有新一次LLM发现或新训练。

程序代码本身会运行网络来计算结构/边界统计，包含生成语法命令后的前向调用。因此“无API、无BP重放”不能写成“零forward”或“零数据”。原程序访问64个旧训练样本标签，但数据流审计发现该统计以及964个目标命令和964个参考命令的诊断只被打印；最终返回的delta不依赖这些标签值或目标诊断，而依赖权重、布局、基本命令输出长度和13,203条无jump语法命令的模型边界。这里的“不依赖”指本次合法输入执行路径，不排除诊断分支在非法输入上抛出异常。下载、构造、原模型评价、编辑模型评价须分别记账，且所有前向工作都包含在进程CPU统计内。

按冻结源码和输入数组尺寸重建，完整重放需要20次forward、22,396行求值：证据复核2次/65行，编辑程序10次/15,195行，测试读数8次/7,136行。该数字是静态执行结构核算，不是实时插桩计数。原程序的语法枚举会覆盖官方测试的输入域，但未读取其测试标签；因而不可声称编辑从未接触过任何测试输入模式。

原程序只用winner属于WALK/LOOK/RUN的输出位置定义旧命令margin floor，其bias界不能单独证明turn/EOS位置的保持。完整旧测试无退化属于实测结果；推广到所有状态、所有输出通道仍需要更强证书。

作者的CPU重放承诺已在源码核实；本轮是否实际成功以 `replay_receipt.json` 与官方运行目录内的 `result.json` 为准，不能用README预期值代替运行输出。

## 4. ASPIRE：本轮新增论文与严格范围

[ASPIRE，arXiv:2612.29914v1](https://arxiv.org/html/2612.29914v1)于12月18日提交，先前三份报告未涵盖。固定响应下的闭式子问题适合先移植；整个框架也含CG、downstream梯度、Adam/AdamW及蒸馏，不能把全部实验称作无梯度成功。

[官方仓库固定tree](https://github.com/NJU3DV-HumanoidGroup/ASPIRE/tree/c9a1ca50a6ac16796e4503f48a6d6ab2a266f78f)已只读核实：83项、未截断，内容是项目网页和媒体，没有G-Schur可执行实现。本轮未clone大型媒体仓库，也未把同名NVlabs项目误当作者实现。

Hepta映射及真实保存响应的精确一列秩诊断另见 `aspire_closed_form_mapping/ASPIRE_Hepta_Finite_Protection_and_Reachable_Rank_ZH.md`。其保护条件是Q读出完全保持，强于动作保持；未声称全家族不可修复或NDU最优。

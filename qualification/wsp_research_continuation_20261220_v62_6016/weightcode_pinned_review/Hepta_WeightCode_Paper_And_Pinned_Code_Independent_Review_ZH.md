# WeightCode 论文与作者代码独立审阅

## 结论与审阅范围

WeightCode 提供了有实质内容的权重编程证据：程序在已有网络的参数空间内重建计算，安装后由原网络独立推理；公开代码也确实区分了程序、参数差量和已安装 checkpoint。它支持“可重用的权重生成程序”这一研究方向，但不能替代共享权重可实现性、全状态价值保护或 NDU 验收。

本次完整阅读 arXiv v2 主文及附录 A.1–A.11 的 HTML 文本，并对下列固定提交的关键执行、选择、转移和复现路径作静态审阅。没有安装项目、运行作者程序、模型、训练、原生内核或测试；没有重算 Hepta 的任何结果。代码库并非全部模块均已全文审阅，逐文件范围见 SOURCE_REVIEW_SCOPE.json。

| 来源 | 固定身份 | 本次能确认的范围 |
| --- | --- | --- |
| 论文 | arXiv:2611.25476v2，2026-11-26；v1 为 2026-11-19 | 论文报告和方法口径，不是本次独立复现 |
| 作者代码 | Gen-Verse/Weight-Intelligence，297c24db4b63c09a78d3552ac5f90865eaf95c9a | 下文列出的源码路径和函数 |
| 代码树 | 554c809685c73b0fad6467cc3ec28968e4b3ca67 | 已读取完整 tree 元数据，文件原字另核 Git blob |
| 示例绑定的数据版 | Boom5426/WeightCode，4c27541829737b8a4c438634d12792043409706d | 由 examples/fetch.py 固定；未下载完整数据集 |
| 数据校验清单 | SHA256SUMS：31edb7a83866bb9950e527a8f2d7d55826089a75552f1a34efa6a8247faba0e4 | 是源码中声明的预期身份，不冒充已取回并验证该远端清单 |

Git 提交时间为 2026-11-21，早于论文 v2。原 WeightCode 仓库链接重定向到 Weight-Intelligence。不能将当前代码快照称为已经逐项验证过的 v2 全实验实现。[P][C0][C10]

## 1. 容量是否增加：执行契约支持“固定架构”，但允许重写已有计算

核心接口是 update(student, experience) 返回既有张量名到差量的映射。program.load_deltas 要求每个键已经存在、形状与原张量完全相同、差量类型为允许的浮点类型且所有值有限。executor.apply_patch 以原参数的键和形状构造结果；输出只包含原张量。它不会把程序写出的任意文件接入推理图。[C1][C2]

因此，主接口下“增加一个门”“写入一个输出行”指重用已存在的参数位置，并不允许扩展矩阵维度、增加网络宽度或添加额外推理程序。对 SCAN 的理解尤其需要准确：公开复现绑定的是原有 803,975 参数网络，程序改变 257 个条目；源码不允许创建额外参数行。[C8]

执行器的存储语义也明确：在浮点64工作副本中应用差量，最终一次转换为浮点32；数值未改变的条目保留父参数原始位字，包括正负零。改变条目数以最终浮点32数值差异计，不是 Python 程序长度、差量文件大小或低秩因子个数。不同参数化或压缩文件不能隐去实际改变的网络条目。[C2]

固定架构仍不等于零代价。可以牺牲低使用率单元的旧计算，将其重写为新检测器；主接口既不要求所有中间激活保持，也不要求未测试任务不退化。这一点使它与我们的两条路线有清楚区别：

- 48 宽网络中回收、合并、重写单元，与固定容量方向相近，仍须计算旧计算损失及完整交叉项。
- 在原网络外新增 residual ReLU 单元，是独立容量消融。其活跃参数、存储和推理费用应保留，不能借论文的固定架构结果称新增容量免费。
- 固定 H 的 Q147 头编辑更窄。论文允许改变 body 的成功例，不能直接证明某个固定 H 的动作标签族可由共同 Q147 实现。

以上后两点是方法边界推论，不是作者实验的新增测量。

### 参数限制的三个不同口径

| 入口或量 | 源码所定义的限制 | 不能替代的量 |
| --- | --- | --- |
| 论文 LEARN 路径 | arms.applied_limits 使用 max_changed_frac=0.20 | 不是任意所有接口都默认 20% |
| 一般 patch 与应用技能 | Limits 默认信息条目比例及 README 应用默认为 5%，与 LEARN 特设分开 | 不能把技能默认门说成论文实际门 |
| 每张量相对 Frobenius 门 | 最终浮点32差量相对父张量范数；默认只对 rank≥2 张量应用，另有明确豁免 | 不是全模型统一 L2 球，更不是本项目原 196 维 R4 合同 |
| max_ops、差量文件容量 | LEARN 可提高到足以表达原模型全部张量的格式容量 | 格式容量提高不自动改变 20% 实际条目门 |

这些规则来自 limits.py、arms.py 与 executor.py 的实际分流。范数门由 NumPy 浮点运算计算，本次没有把它升级为精确有理数全域证明。[C1][C2][C3]

## 2. “复用程序”与“重放数字编辑”是三种不同交付

设源网络为 W，信息为 I，程序为 p。

| 交付方式 | 在新网络上做什么 | 代码位置 |
| --- | --- | --- |
| 已编辑 checkpoint | 直接评估保存的 W' | examples/imagenet.py |
| 固定差量 | 将源网络的数值差量加到另一个网络 | 论文的数字复制对照；不是 transfer.run_update 的定义 |
| 冻结程序 | 对目标 W_t、目标 I_t 重新执行 p，生成其自己的差量与 W'_t | harness/transfer.py |

transfer.stage_student 重新绑定目标模型原字、forward.py、模型规格和目标 experience；transfer_one 再调用 run_update。它既不是复制源 checkpoint，也不是把源差量按位置盲加。因此，“无新 LLM 调用”成立的同时，目标网络仍需新的程序执行、前向/统计计算及质量评估。[C4]

作者 README 报告冻结程序在五个独立训练 ViT 上保留源收益的 83–110%，并报告复制差量对照很弱。应保留“作者报告、跨目标均值比例”的口径，不能解释为每个网络均无退化，也不能解释成安装只需要复制若干常数。[C0]

公开 transfer 实现还有一个需要审计者保留的字段区别：_child 在受限应用被拒后，可以计算无 max_rel_frob/max_changed_frac 的诊断子模型，记录 within_limits=false 和 readout_child="unbounded"，随后仍产生评估指标。这是明确标记的诊断分支。仅凭 status="ok" 或存在收益数字，不能认定该次转移通过编辑限制。本次没有取得全部转移原始记录，故不声称报告中的所有转移逐条满足这些字段，也不反向指控作者把诊断分支混入结果。[C4]

相同输入上的重建与跨网络重建也不同。examples/replay.py 要求原模型、experience、程序和 session 限制匹配，重新生成差量后比较 child hash。程序在另一网络上成功，应生成适配该网络的新权重，而非追求与源 checkpoint 相同。[C9]

## 3. retention 的精确定义：净正确数门，不是逐样本不退化

evalkit.metrics.summarize 定义

S = fixed - broken，

其中 fixed 是父模型错而子模型对的样本数，broken 是父模型对而子模型错的样本数。finalize.select_final 先按 score_old 下界过滤，再最大化 score_new+score_old；原模型以零分参加。平分时优先改变条目更少，再优先更早的检查。[C5][C6][C7]

由此可以直接推出一个易被概述掩盖的事实：若 clean 门是净损失最多 20 个正确样本，它并不等于 broken≤20。例如 fixed=80、broken=100 仍得到 -20。这是计分公式的纸面例子，不是运行作者代码或任何真实数据。

相同净正确数也不能推出错误位置相同、每类别不退化、每个状态的价值不降或路径风险不增。即便下游报告记录了 per_class_acc_delta，该字段被报告并不等于选择规则对每个类别都施加了硬门。[C5]

源码中的保留门可用比例或明确行数指定；比例通过 -round(frac*n_old) 生成。它支持历史不同门，必须读取具体 session.kept_rule，不能用注释中的示例比例替代某次实验的实际设置。[C6]

这与本项目 NDU 的关系应表述为：二者都需要先声明保留对象和选择规则，但保留对象不同。有限 check 集上的聚合准确率门不蕴含完整共同 law 上的逐状态 Bellman 门；反过来，过强的逐状态门失败也不能否定某个经验任务存在有用改进。

## 4. ImageNet 与微调对照：确有完整任务，但“匹配”不是所有成本相等

公开 ImageNet 示例绑定 torchvision 原生 1,000 类 ResNet-18，不是缩小分类头。两个噪声子模型及父模型各有明确 canonical hash；记录对应 38,000 个测试图像。默认只读前 500 个，样本按原次序取，不能把默认演示当全测试复现。[C11]

作者记录的 ImageNet 噪声净增益为 +10.47、+17.62 个百分点，最佳已选微调为 +8.67；对比度两次为 +8.84、+14.26，对照为 +3.38。这些是各自冻结条件与选择规则下的报告值，不是本次测得，也不代表所有可能训练方法的上界。[C0][C11][P，表 8]

该示例明确 RERUNS_PROGRAM=false：它下载已编辑 checkpoint，重新生成规定的图像变换，并逐图像核对正确性记录。SCAN 示例则 RERUNS_PROGRAM=true，重建测试划分、执行程序并检验与发布模型位字相同。前者验证评估链，后者还验证程序重建链，两者证据不同。[C8][C9][C11]

八种微调是完整微调、最后层、归一化参数、两种 LoRA rank、无 clean replay、LwF、L2-SP。ftcompare.py 的六种新增配置与另两种既有轨迹共同构成八种；每种比较八个配置，使用共同 experience 和联合检查。T04 的较小学习率扩展在源码中单独标识。[C12]

还有一个对公平性的有利事实应保留：微调对照并未被强制卡在程序的参数条目/相对范数限制内，代码记录它们是否落在门内，但以更宽的更新能力评估。这避免把程序优势简单归因于给微调施加过窄的参数门。不过它仍只是所枚举的优化器、学习率、步数与正则化配置，不能成为“任意微调都不可能达到”的数学证明。[C12]

本次能支持的“匹配”是数据、检查及保留选择口径。不能据此推断编辑器大模型的先验、生成 token、宿主分析计算与反向传播开销已经逐项等价。

## 5. LLM 与搜索预算：可定位记录字段，不能虚构论文总额

固定代码的默认编辑器是 claude-opus-5-5，Python cell 上限 150，单 cell 默认 120 秒，4 线程与 8 GiB 内存；具体会话还有独立 wall_timeout_s 和检查预算。程序单次执行与编辑器会话是两层预算。launch.claude_argv 未设置一个美元总额或 token 总额命令行门，session.budget 主要记录检查、cell 和 wall 上限。[C13][C14]

论文 v2 披露：单轮带标签候选计数不包含零权重改动探测和程序内部选择，后续轮次可评估更多设置；该计数规则有设定时间及已读会话背景。它还将三次涉及有限差分的探索会话排除在主协议证据之外。作者给出若干任务单会话约 5–13 美元的 API 价格成本，而非一份已经核验的全项目总额。[P，A.1、A.11]

代码提供了计算总额所需的接口：stream.result_view 保留 total_cost_usd、墙钟/API 时间与回合数；usage_view 分列输入、输出、cache creation、cache read 和可能存在的 thinking tokens；finalize_session 把这些写入 session_result。缺失 result 或截断行不会被该解析器自动当作零费用。[C15]

数据卡说明发布了 88 个 LLM 会话文本，23 个实例和 21 个最终权重集合；它不是完整可直接运行的原实验目录。微调/固定参考的约 48 GB 轨迹、数据集像素及会话工作目录等未随包包含，部分文本还作了账户标识替换，原文内旧 hash 与发布后 hash 可能不同。[D]

因此，可信的总预算统计必须先固定纳入范围，再按唯一 session 汇总完整/失败/超时/探索记录，区分 API 价格估计与实际订阅计费，并另计程序重建及评估成本。本次没有下载并核对这 88 个会话；Hugging Face 固定版本原件的读取在当前工具返回不可访问。不能将“会话数×典型价格”、只成功会话的和或十个主表行的和称为论文全部 LLM 费用。

可复用的费用表达是：

C(m)=C_synthesis + sum_t [C_instantiate(t)+C_validate(t)]。

只有取得这些实际分量，才可讨论 m 次复用是否摊薄生成成本。无新 LLM 调用并不使后两项自动为零。这是计费分解，不是新增实验数据。

## 6. 可复现性已经做到哪一层

公开工程链有几个扎实之处：参数和 forward 来源绑定；程序形状、有限值与参数更新门；最终模型再应用及 hash 核对；明确的 base-kept 选择；按程序/目标保留运行记录；数据下载绑定版本及整文件 SHA。[C1][C2][C4][C5][C8–C11]

但需要分清三个尚未由本审覆盖的层次。

第一，论文是 v2、代码固定提交早于 v2，不能以仓库存在为由替代版本对应审计。第二，本次读取了复现脚本及关键实现，没有实际执行复现，不能把脚本的 expected 值称为本次观测。第三，公开数据卡说明记录包有所排除，完整训练轨迹、运行环境和所有被选程序必须按需要逐件取回；当前未取得的会话源和数字不能凭论文摘要补造。[D]

架构不变、程序可读和报告成功，也不共同推出全任务无副作用。论文另有跨条件损失及不成功的能力设置，并未主张所有编辑总能无损组合。[P，A.7、A.10] 在新网络上运行冻结程序时仍应重复该网络的质量验收，而不是只核程序 hash。

## 7. 对当前 WSP 研究最直接的用法

应采用的启发是“程序描述可重建的权重操作”，并将下列工件分开保存：原模型身份、程序身份、该输入上生成的数值差量、最终存储模型、实际行为验收。已有共享逆像、HIA 规划器和精确域接口可以成为程序的实现部件，但尚未实现的共同权重标签不能由抽象策略收益替代。

对 six-state 闭包方案，根策略定理已经回答抽象策略能否提高根值；Q147 可实现性仍由共同隐藏表示、合法集合、严格 tie、原参数域及实际浮点语义约束。WeightCode 的成功经验既不消除交叉世界相同特征冲突，也不把全参数最优性或 NDU 判定交给聚合测试分数。

对容量比较，应把固定架构回收单元路线与新增 residual 单元路线分别报告。对成本比较，应明确哪些计算是源程序设计、目标实例化、候选选择、最终验收，以及总失败费用。论文的可重用程序思路值得纳入；其聚合保留条件不能直接替换本项目已经冻结的门。

## 来源与定位

[P] [WeightCode，arXiv v2](https://arxiv.org/html/2611.25476v2)，重点 §3–4、A.1–A.11。

下列 C 链接全部固定于同一 Git 提交，不随 main 漂移：

- [C0：README 与复现范围](https://github.com/Gen-Verse/Weight-Intelligence/blob/297c24db4b63c09a78d3552ac5f90865eaf95c9a/README.md)
- [C1：program.py，load_deltas / run_update](https://github.com/Gen-Verse/Weight-Intelligence/blob/297c24db4b63c09a78d3552ac5f90865eaf95c9a/weightcode/harness/program.py)
- [C2：executor.py，apply_patch](https://github.com/Gen-Verse/Weight-Intelligence/blob/297c24db4b63c09a78d3552ac5f90865eaf95c9a/weightcode/patch/executor.py)
- [C3：arms.py 与 limits.py](https://github.com/Gen-Verse/Weight-Intelligence/blob/297c24db4b63c09a78d3552ac5f90865eaf95c9a/weightcode/harness/arms.py)
- [C4：transfer.py，stage_student / _child / transfer_one](https://github.com/Gen-Verse/Weight-Intelligence/blob/297c24db4b63c09a78d3552ac5f90865eaf95c9a/weightcode/harness/transfer.py)
- [C5：finalize.py，select_final / write_final](https://github.com/Gen-Verse/Weight-Intelligence/blob/297c24db4b63c09a78d3552ac5f90865eaf95c9a/weightcode/harness/finalize.py)
- [C6：retention.py](https://github.com/Gen-Verse/Weight-Intelligence/blob/297c24db4b63c09a78d3552ac5f90865eaf95c9a/weightcode/harness/retention.py)
- [C7：metrics.py，summarize / choose_final](https://github.com/Gen-Verse/Weight-Intelligence/blob/297c24db4b63c09a78d3552ac5f90865eaf95c9a/weightcode/evalkit/metrics.py)
- [C8：SCAN 复现入口](https://github.com/Gen-Verse/Weight-Intelligence/blob/297c24db4b63c09a78d3552ac5f90865eaf95c9a/weightcode/examples/scan.py)
- [C9：程序重建与模型原字校验](https://github.com/Gen-Verse/Weight-Intelligence/blob/297c24db4b63c09a78d3552ac5f90865eaf95c9a/weightcode/examples/replay.py)
- [C10：固定数据版本与 SHA 清单](https://github.com/Gen-Verse/Weight-Intelligence/blob/297c24db4b63c09a78d3552ac5f90865eaf95c9a/weightcode/examples/fetch.py)
- [C11：ImageNet checkpoint 评估入口](https://github.com/Gen-Verse/Weight-Intelligence/blob/297c24db4b63c09a78d3552ac5f90865eaf95c9a/weightcode/examples/imagenet.py)
- [C12：微调族与配置](https://github.com/Gen-Verse/Weight-Intelligence/blob/297c24db4b63c09a78d3552ac5f90865eaf95c9a/weightcode/baselines/fit/ftcompare.py)
- [C13：会话入口及预算字段](https://github.com/Gen-Verse/Weight-Intelligence/blob/297c24db4b63c09a78d3552ac5f90865eaf95c9a/weightcode/harness/runner.py)
- [C14：编辑器启动参数](https://github.com/Gen-Verse/Weight-Intelligence/blob/297c24db4b63c09a78d3552ac5f90865eaf95c9a/weightcode/harness/launch.py)
- [C15：API 成本与 token 解析](https://github.com/Gen-Verse/Weight-Intelligence/blob/297c24db4b63c09a78d3552ac5f90865eaf95c9a/weightcode/harness/stream.py)

[D] [作者数据卡](https://huggingface.co/datasets/Boom5426/WeightCode)。其当前网页内容已读；本审未取得完整 88 会话原件，未独立汇总总价。

代码证据副本保留原 MIT LICENSE；报告是静态研究审阅，不构成复现实验通过记录。

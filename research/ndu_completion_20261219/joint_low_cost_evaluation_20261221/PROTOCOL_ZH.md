# 联合学习后固定验证：全部训练组、完整生成规律与实际路径

本协议在本轮12次联合学习拟合开始前写定。训练协议与源码固定为 `ecbb793d13f54ffd9f432f40f889abe613f8a0e5`，SOURCE_FREEZE为 `6495e0d549b6cb5e325916b7ca598b8bd87442610b4f469a2df0037fef74355b`；实际数值资格已报告通过，完整原件正在关闭。本协议不选择拟合、checkpoint、学习率或评估子集。

## 数据和完整比较集合

使用既有359条validation输入及其独立保存的目标文件，所有行均保留。该集合在早期工作中已经使用；本轮结果是重复使用的机制验证，不能声称全新独立泛化。此次不读旧test或external文件。输入端程序只接受x/id，先写完公开生成结果，再由独立评分阶段打开target/label/id；生成策略不得读取标签、目标、评分或按样本选择较好的路线。

三个seed各比较六种策略身份：初始dynamic、训练后actor_only、generator_only、joint、训练后static_T，以及初始static_T。前四种分别报告stochastic控制与greedy控制的完整终端概率；greedy只改变actor，初始和T后的文本仍随机。两种static_T只报告其自身固定路线，无actor费用。所有拟合使用预定第600步的最终参数，未完成拟合不得冒充完成，不能以训练/validation排名筛除某组。

初始generator与actor取该seed actor_only拟合的initial导出；须核另外三组的初始参数身份与之相同。训练后模型取相应generator.npz/actor.npz。所有来源必须由真实成功训练终态、完整manifest及7,200次实际更新记录绑定；文件在运行中或训练失败时不进入本次完整比较。

## 数值路径和费用

输入端使用已固定的 NumPy FrozenGenerator 与 linear_actor 参考实现读取最终导出的F64参数。标准化α/β先按冻结μ/scale折回已保存raw W/b，确认其代数数值对应后执行；不能套用旧权重的整数HIA资格。预先记录代码、输入、全部checkpoint及其来源清单；输出后再核全部身份不变。

四个dynamic身份在每输入生成320叶的完整联合终端分布，给出五条路线概率；static_T为100叶且不混入其它路线。全部合法集合固定在B=18,000。dynamic五路线线性MAC为6080/9568/14496/11296/14496，static_T为8992；这描述单条推理路径，不把导出程序枚举整棵树的计算当作廉价推理。

同时执行所有六种策略身份的实际单条greedy路径，共3×6×359=6,462条。每个seed/输入用 `SeedSequence([20261221,seed,input_id])` 派生PCG64种子；dynamic的actor不采样，只有初始文本及真正执行T时各抽一次。STOP保留现有token/图像。实际线性调用和预算、已选refiner、随机状态、路径与最终payload逐项记录并核对；不运行未选择的生成分支来决定实际路线。static_T实际执行一次T，无actor。

同seed和输入的策略共享种子配方，不宣称不同生成概率会得到相同token；主要比较使用完整期望，实际样本另报。完整期望的stochastic控制结果对应训练目标；greedy及单次样本明确分开，避免把确定化的部署策略当作同一个分布。

## 评分、负结果与解释

评分固定为与训练相同的 `G=1{token=label}×(1−foreground_weighted_MSE)`，`J=G−5e−6×linear_MACs`。对每一策略保留每个seed、每个输入的G/J/MAC/路线；同时报告文本正确率和加权图像误差作为分解指标。先逐输入平均三个seed，再做配对差值；全部359行、正负计数和每类结果均保留。seed数量为3，不将seed×输入当作相互独立样本夸大精度。

预定主要比较为joint对actor_only、generator_only、训练后static_T及初始dynamic；其余完整表同时展示。报告完整训练集与本validation的差距，以及每组真实训练CPU/墙钟、参数变化与实际更新数。相同步数并非等算力，static_T每输入前向37,792 MAC、dynamic全树646,432 MAC；不据此自动推断实际训练墙钟比例。

不因负结果改预算、效用价格、学习率、种子或输入集合；本轮不把任何结果称为Merton式全局最优解、自然四模态基础模型或端到端延迟提升。后续若更换目标/结构/数据，须建立新的研究问题和固定方案，保留本轮全部结果。

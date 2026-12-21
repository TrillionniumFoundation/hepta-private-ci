# Encoder、生成器和低成本控制器的联合 NDU 学习

这是既有真实手写数字机制实验的继续研究。输出为一个随机数字token与一幅8×8图像；它用于检验联合学习机制，不能代替自然文本、声音、图像、视频基础模型。候选阶段尚未执行。本协议在新训练之前固定，不依据本轮结果调整超参数或选择checkpoint。

## 问题与固定目标

初态由128维观测（64个受损像素及64个可见标记）经encoder产生16维表示，随后生成初始文本分布和图像。路径为STOP、T、TI、I、IT，完整概率树有320叶；STOP保留当前token和图像。控制器只读取公开的生成状态、已用通道、固定18,000 MAC坐标及当前文本置信度；目标图像和标签只进入训练后的终端评分公式。

优化 `J = E[1{token=label} × (1−foreground_weighted_MSE) − 5e−6 × executed_linear_MACs]`。这个目标是现有NDU的仿射实例。既有原生成器三个seed为1103/2207/3301；各自从先前joint.npz的encoder、两head和两refiner开始，旧1536-MAC actor不用。新的96×3控制器从对应已完成preconditioned confidence actor开始。原float32生成权重精确提升为float64，保持初始参数值；不承诺跨Torch/NumPy运算逐位相等。

actor的训练坐标固定为 `z=(features−mean)/scale`，其中mean/scale来自已保存的训练统计且scale≥0.001；本轮不重估统计，不随theta变化更新normalizer。theta可通过features、confidence、生成概率和连续图像影响最终期望；冻结phi仍保留这些theta导数。导出时精确代数折回 `W=alpha/scale, b=beta−mean@W`，公开输入端仍是96维、一次288个线性MAC。训练中的逐叶标准化开销另计，不把它当作原生推理优化。

## 同初值比较

四个固定arm：actor_only只更新alpha/beta；generator_only更新encoder、两head、两refiner而固定alpha/beta；joint同时更新两组；static_T仅按T路径训练同初始encoder、两head与text_refiner，完全没有actor调用。static_T不更新未使用的image_refiner。另保留不更新的初始策略和初始static_T作参考。

每seed/arm固定600步、每步64条有放回抽样训练数据。四arm使用完全相同的 `default_rng(seed+1200000).integers(1078,size=(600,64))`。总计12次拟合、7,200次更新。Adam参数固定beta=(0.9,0.999)、eps=1e−8、weight_decay=0；theta学习率1e−4，phi学习率1e−3；不调度、不早停、不添加CE、熵奖励或梯度裁剪。出现非有限值或梯度错误时原样失败，保留首个失败，停止后续拟合。学习率是执行前设计选择，不宣称最优或与旧600步优化器连续衔接；优化器状态重新初始化。

训练输入固定为既有train.npz的1078条及其标签；只用该训练文件作梯度资格检查。使用完整有限树对随机文本和动作求期望，没有采样动作梯度估计。static_T只计算自身路径。相同步数不等于相同FLOPs、墙钟或显存：记录每arm真实CPU/墙钟、全部更新与模型字节变化，单独解释训练开销。部署每条路径的MAC分别是6080、9568、14496、11296、14496；static_T为8992，最大均低于18,000。该路线费用不包括非线性、内存、调度或传输，不称端到端延迟。

## 执行前资格与后续评分

先在每seed既有训练数组的前两条数据上核对Torch与独立NumPy生成树、全部320叶概率、终端收益和MAC；核phi梯度与旧独立解析梯度；核每个theta张量和alpha/beta的固定方向中心差分，包含encoder、生成概率、图像和actor状态的联合链式导数。两种差分步长及误差门槛将在资格源码中提前固定。confidence排序在严格排序邻域内可微；资格必须记录最小相邻概率差并检测差分扰动是否跨越排序，否则不能把不光滑点的中心差分当作导数证明。任一资格失败先保留并修复，训练不能越过。

冻结源、数据及初始checkpoint，发布并确认字节后才执行唯一资格。资格真实退出且原件完整后才开始一次固定训练。每次拟合保存完整600行更新日志、初末参数、实际批次、优化器状态及全训练集评分；没有成绩选择。训练程序不打开validation/test/external文件。

训练全部关闭后，另行冻结输入端导出及评分器，再在既有359条validation上比较所有12个final checkpoint与初始基线；该集合以前使用过，明确报告为重复使用的机制验证，不称全新独立泛化结果。本协议不打开旧test或external目标，也不根据本轮validation选择下一次学习率。自然四模态、真实延迟目标、连续空间Q校准与全局最优性仍需单独研究。

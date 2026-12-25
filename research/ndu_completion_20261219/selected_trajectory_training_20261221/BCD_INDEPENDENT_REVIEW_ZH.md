# Selected-path B/C/D 独立静态审阅

## 结论与范围

已逐文件审阅 B 的输入/资格接线、C 的梯度与真实退出门、D 的九组训练驱动，并核对 root 的 canonical 完整律诊断。15 份科学源全部保存为快照，11 份 Python AST 与原模型参照 AST 均通过，读取首末字节相同。修正下述确定错误后，未发现其余确定错误。

本审阅没有 import 候选、解码训练/目标数组、构造模型、执行标量检查、强制枚举、资格或训练。计数均从源计算，不是已执行结果。实际资格、真实退出、完整原件与后继训练授权仍是独立步骤；协作静态审阅不等于形式验证。

## 已发现并保留的确定错误

首次读取 `complete_diagnostics.py`（SHA `b4d51f5c7bde225019071218eb826587ef7e2c30287145a94217666a6f7e5256`）发现 after-I actor 费用使用 IMAGE，但顶部没有导入该常量，首次执行会触发 NameError。AST 本身不会发现此未绑定名称。

root 仅加入既有 IMAGE 导入，现 SHA `a9b05825f60317eeddf918c13f79a7decc6205bd468aa25588447a0932008ada`。本审核逐字节确认唯一变化为 import，保留原错误源、修正记录和现源。此前没有执行该候选。C 梯度原清单引用旧诊断身份，D 清单及修正收据明确绑定新版本；没有把已纠正错误改写成从未有问题。

## 输入与三方路径参照

experiment_io 绑定15源、原 model.py、七个固定 NPZ、3 seed 和专用 CPU 工具链。未来 read_training 会解码完整1078行的四个数组；仅行0/1、ID1059/205进入数值资格，不能描述为仅读取两行。路径 API 没有目标参数，目标只参与终端评分及控制变量。

selected、旧完整树、canonical 完整律模型参数值相同而存储不同，live 图独立。强制历史比较图像、质量、效用、概率、公共特征、greedy 支持、费用；第三图又比较叶律、H、lower及梯度。原模型 SHA 与先前 A 审阅相同。

叶序为 STOP10/T100/TI100/I10/IT100。TI 图片按 T 后 token，IT 图片按初始 token；forced leaf/route另与metadata核对。五路线费用6080/9568/14496/11296/14496，显式STOP收actor费，两个refiner后的强制停止不增加第三决策。

预定资格1920 forced π、12真实sampled π、6 greedy控制路径；greedy token仍采样。RNG重放用同版本Torch multinomial及保存概率/状态，不称独立PRNG算法重实现。p=exp(log_softmax)与旧softmax只按预定容差比较，不声称逐位或F64采样解析恒等。

## 联合梯度与基线

完整律外层概率detach；F连续路径导数、token和actor状态链保留。path_surrogate只停止score系数与交叉基线梯度，保留费用乘score。direct、token score、actor score分别保存，其和核对旧完整树梯度。

LOO资格用同输入条件均值作为对独立第二副本取期望后的基线，内部继续detach。event目标的基线含F与D·I_A，直接项仍是F。H分别用π事件score，以及greedy token质量下的W direct加W token score检查；后一外层使用detached greedy token mass，没有误用π mass。

全部18张量逐项比较三方图。两个既定步长核J和局部固定支持lower，18×2×2×3=216项差分比较；每seed扰动forward72次。旧图求导先于copy_扰动，每个扰动及整段finally恢复参数。排序/支持只检查锚点与端点，不提升为整个区间或训练全程的光滑性证明。

真实双副本API用于4个标量有序pair、3 arm共12项梯度，以及自含均值偏差和pathwise/score相消方差反例。平局标量例只验证J/基线，不声称event梯度成立。这些检查均未在本审阅运行。

## 训练、Adam与费用

9 fits各600步，每步64输入、2副本，全部完成时5400更新、691200条训练π路径。三arm同seed使用相同初值、批次与流初态，后续随机流依各自实际路径推进。没有额外greedy训练rollout或完整树更新；完整律仅做每seed初始及每成功fit最终诊断，预定12次全训练集诊断。

checked_gradients只允许实际Work未执行的refiner Linear参数为None，并显式补零，使Adam动量衰减和时钟继续推进。已执行层、encoder、heads、alpha/beta的意外断链仍失败，18个Adam时钟每步核对。实际记录区分attempt、backward returned、optimizer returned与closed update；失败不把未完成操作计成完成。

共享draft只减少实际训练forward，每条部署路径仍按独立账本收费。forward/backward/optimizer/转换/哈希/保存/journal计时分开；backward MAC未知，RSS为进程累计高水位。scope没有把forward MAC替代所有费用。

训练static T诊断是当前同一θ的反事实固定T，费用8992；由T/TI概率消去第二actor再除首个T概率得到。代码明确未载入旧已训练static_T或旧exact-joint成品，此列不能冒充后继冻结评估对旧工件的比较。

## 退出与失败原件

训练门核qualification实际成功退出、无超时、输出完整/持久、publication/freeze、driver身份和完整成员集合/SHA，同时核全部seed、路径、差分、标量计数。内部passed不够放行。

失败证据只取候选自有白名单帧，保留路径、参数、Work和RNG；NPZ保留合法mask负无穷及失败非有限值，JSON用类型化引用。部分失败与已完成操作分开记录。源/输入首末复核、首失败停止、finally恢复及无自动重试接线未见确定错误。

正式结果仍需实际资格与外层退出。本静态审阅没有新增质量、方差、延迟、greedy改善或全局最优结论。

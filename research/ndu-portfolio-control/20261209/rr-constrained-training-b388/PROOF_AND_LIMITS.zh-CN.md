# 实际 RR NDU 与 proper risk 的生成器训练：目标、接线与证据边界

## 1. 本轮研究对象

本轮训练原 Hepta 小型四模态生成器的55个参数块、589968个标量。生成调度固定为三次 shared、一次 STOP，encoder只读原七个公开输入字段，actor和critic冻结。研究中的一棵树复用计算前缀以估计递归价值；部署时的一条输出路径仍按原185服务积分完成四种媒体。训练尚不学习动态计算分配，也不因为共享前缀而宣称单条部署路径降本。

沿用 d5b7 封版并完成真实资格的 positive-complement RR：每层偏好收入为1/16、beta为1、深度3、几何级数硬cap L=4、终端逆值为完整条件Q下的 `E_Q[1/(1+k_native_joint)]`。该收入是明确的实验偏好，并非已证明适合所有生成任务的计算奖励。

记总体递归逆价值为 `W_theta(x)`，有界RR树样本为 `T_theta^4(x)`，实际有限目标为 `J_theta^4(x)=E[T_theta^4(x)]`。在原数学假设下：

`0 <= W_theta(x)-J_theta^4(x) <= 14889869210549701/345873152871063405088200`。

这约为4.30501e-8的**价值**偏差界，不是梯度偏差界。优化有限J的梯度不能直接称为总体W的精确梯度。原数值实现还包含binary64、离散PRNG、终端区间中点和各原始数值guard；真实资格验证并未给出所有参数和尾部的统一数值导数证书。

若在输入揭示前加收入0、beta1的identity层，全局目标是 `W_bar=E_X W_theta(X)`，utility为 `1/W_bar`。这与 `E_X[1/W_theta(X)]` 不同。本研究的TRAIN集合是30个固定公开输入，按15mask×2顺序循环四轮；当前步是其当前输入的条件增量优化，不是每步重新抽取全局输入law的IID梯度。未来接受门需要另行冻结总体输入law并使用新独立输入块。

## 2. 四根完整RR与四条原生成law路径

每个case先固定公开输入，再用四个独立namespace产生完整RR根。辅助几何变量与模型参数无关，完整的本job几何在任何新模型调用前抽取并落盘。encoder仅执行一次，值相同的完整状态clone保留所有祖先导数。

RR每个活跃节点至少有一个孩子。对第i根预先指定每层第0个孩子，得到地址000的终叶。选择规则不看生成值、不看几何大小、不看target。由于shape、core与emission使用不同的独立创新坐标，所选路径具有原三shared+STOP完整生成路径的条件law。条件于固定输入，四根的所选路径独立；同一根的其他终叶通常相关，不能代替四个独立原路径。

`risk_bridge.select`只收集该所选路径的三个唯一core_H分数、一次完整媒体分数和原text head。额外分枝不进入risk的因子或样本。NDU仍使用所有实际分枝、所有唯一因子和各自完整root值，然后平均四个root surrogate；不能把四根拼成一棵带额外外层harmonic变换的树。

为了核验这项新的工程组合，PREFLIGHT的每个mask有四根：第一根首层强制两个孩子，其后N1，其余根全N1。这样明确产生一条额外完整旁支。还用原`complete_path_with_cv_factors`独立重放四条000路径。全部候选和全部参考交付后才读取Q。三mask共27个输出、81次core、15次encoder。

## 3. Proper risk及其合法RB

给定公开输入，proper joint kernel risk为：

`R(theta)=E[k(Y,Y')]-2 E[k(Y,T)]+E[k(T,T')]`。

四条独立生成路径的PP使用全部六个无序对，系数1/6；每个路径与完整Q的PQ系数为-1/2；完整QQ保留。对生成器因子分数，粒子i的系数只包含涉及i的PP和PQ项，QQ是与生成器参数无关的常数。

原`target_text_rb`对这个**线性期望**的风险泛函使用完整目标Q和原有限text head表的Rao–Blackwell代数，保留两个PP端点及实际返回head质量。其直接text导数来自live head polynomial；不能再添加一份被积分掉的sampled categorical score。原Gaussian CV同样保持其风险primal，原core leave-one-out项和Gaussian传输修正不改变注册的理想期望导数。

NDU的非线性RR乘积不做这项text RB。其text已经实际采样，然后进入原生交付payoff和整树乘积。对NDU先积分text再做非线性递归会改变J。本轮在同一case同时保留这两个不同但一致定义的目标，分别使用各自合法的梯度构造。

资格中实际比较两条独立计算图：原四条CV路径的risk梯度，以及RR所选路径的risk梯度。保留全部55块，最大scaled误差门1e-9；全部完整state/core/STOP/decoder/emission/native媒体逐值hash相等；路径score绝对差门1e-10；额外旁支的终端head导数必须为None。额外独立因子乘全risk的score在理想期望中也可均值为零，但它不属于本次原路径逐样本相等的接口，并会引入额外随机项，因此不加入。

## 4. 四种更新

每个TRAIN case的原始surrogate为 `L=J_hat+lambda*(R_hat-rho)`，rho固定0.65。四臂依次是raw NDU、CV NDU、CV NDU加固定lambda1、CV NDU加动态lambda。前两臂lambda0。动态臂从1开始，完成当前primal步后用**更新前**已保存的风险估计执行：

`lambda_next=clip(lambda+0.1*(R_hat-0.65),0,10)`。

lambda在当前primal导数中是Python float，完全detached；不经过未来dual更新反传。这是对min_theta、max_lambda的正确符号约定。但lambda限制在[0,10]、有限迭代、非凸神经网络、随机risk和梯度裁剪共同使其成为候选产生方法，不能据此证明约束可行、KKT成立或找到全局解。即便最终lambda不再变化，也不能充当上述证明。

所有臂使用相同Adam设置，学习率1e-4，beta(.9,.999)，epsilon1e-8，weight_decay0，原始完整梯度保存后按norm5裁剪。裁剪显式引入偏差。两种训练创新种子分别在四臂间配对；30个公开输入相同，后续四epoch的创新不重复。学习率受此前MMD研究观察启发，因此不存在“未见任何相关结果而先验选择”的宣称。

PREFLIGHT每case保留五个完整梯度：原路径risk、RR所选risk、NDUraw、NDUCV、NDUCV加半权risk。组合梯度必须与两个完整梯度的线性组合在注册scaled容差内相等；所有实际终端text head与原NDU系数加risk解析偏导一致。PREFLIGHT总15次autograd、0更新，所有样本排除于TRAIN/FIT/CONF。

## 5. 原完整状态与阶段冻结

八个run各120步，15步一片，共64训练片、960实际更新。每片保存原完整模型、所有persistent/nonpersistent buffers、全部Adam moments、55个step counter、连续case IDs、执行profile及完整dual状态。55个counter全部严格等于已完成步数；恢复先调用冻结原`Experiment.restore`逐字段核对，再核本轮dual和原case前缀。每片末另建实际第二model/Adam实例重读完整checkpoint。它不是仅校验文件名或只读最终权重。

64片全部完成后，另一次freeze重读全部链，并实际恢复八个完整终点和原ancestor；九模型身份固定后才执行18片FIT。选择只按30个FIT case：在经验risk<=.65的训练终点中选最小J，依次按risk、注册顺序破同值；若无经验合格者，则选最小risk，再按J、注册顺序。无论哪种结果，都只是一个proposal。

18片FIT完成、选择落盘并冻结之后，再执行九模型各120case的18片CONF。所有九个模型全部保留；不能只报告FIT胜者，也不能删掉失败臂换种子。共101个科学job，9252个候选RR根、12条参考路径、2325次encoder、975次autograd、960次更新；真实输出、core、媒体和积分由预抽几何及实际operation日志核对，绝不把期望成本写成实际执行次数。

## 6. 统计解释与未覆盖问题

确认分析保留四指标：有限RR逆价值J、target-text-RB joint risk、同估计器marginal risk、实际sampled-text/fullQ joint risk。九个完整终点、16组注册模型比较、四指标共64个nominal95% percentile bootstrap区间。按15mask均匀加权，在每mask的8case内配对重采样，使用同一2000×15×8索引矩阵。它们是描述性区间，不是家族多重校正或候选接受证书。两个训练种子也不能估计一般重训不确定性。

分析重新核对所有原artifact清单、真实媒体、完整loss primal、NDU outward区间、每次Adam/dual递推和原选择规则。该核对不会重新执行神经梯度，不等于独立证明整个浮点导数正确。原数据仍为已知64-template/560-public有限体系，新的namespace或case不构成未见自然任务或未见潜类。

本轮没有同120步同成本risk-only训练臂，不能由四臂比较声称全面优于单风险训练。原此前MMD终点可作为研究上下文，不能拼入本轮配对因果比较。

选中的proposal尚需新的fresh-OS输入/根与冻结联合NDU/risk接受门；本研究没有消耗该门的alpha预算、没有自动替换旧模型。数值失败吸收law、动态随机STOP RR、开放自然语义与大模型尺度训练仍是独立目标，不能悄悄并入本轮已冻结profile。
